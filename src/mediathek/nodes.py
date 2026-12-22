"""The graph's nodes: the planner (§8) and the search worker (§9), their models and prompts.

The planner turns the question into search briefs through a `Plan` tool call and owns the
plan. It makes one request, one more when the reply is invalid, and otherwise ends partial
with the gap stated; it never raises for a bad or missing plan.

A search worker runs one brief's queries, asks the cheap model once to choose and rank up to 8
hits through a `WorkerReply` tool call, and returns a `WorkerResult`. The same retry and
partial-result rules apply; it never raises for a failed search or reply.
"""

import functools
import json
import time
from collections.abc import Callable
from importlib.resources import files
from typing import Any, Protocol

from langchain_core.language_models import BaseChatModel
from langchain_core.messages import AIMessage, BaseMessage, HumanMessage, SystemMessage
from langchain_core.runnables import RunnableConfig
from pydantic import ValidationError

from mediathek.baseline import hit_line, make_model, wrap_result
from mediathek.config import Settings
from mediathek.search import Hit, MediathekError, SearchQuery, SearchResult, broader_terms
from mediathek.spend import SpendLine, Tally, add_tallies
from mediathek.state import (
    Brief,
    GraphState,
    Plan,
    WorkerReply,
    WorkerResult,
    WorkerTask,
    build_worker_result,
    candidates,
    validate_plan,
)

ATTEMPTS = 2  # B7: the first request and one retry
GAP_MAX = 300  # B9: characters of the problems or of the error message in a gap line

NO_PLAN = "plan: the reply carried no plan (no `Plan` tool call)"


class PlannerNode(Protocol):
    """A LangGraph node taking the state and the run's config."""

    def __call__(self, state: GraphState, config: RunnableConfig) -> dict[str, Any]: ...


def load_planner_prompt() -> str:
    """The planner's system prompt, read from the installed package (`prompts/planner.md`)."""
    return (files("mediathek") / "prompts" / "planner.md").read_text(encoding="utf-8")


def planner_model(settings: Settings) -> BaseChatModel:
    """The planner's chat model: the strong model, `planner_max_output_tokens`, and no
    sampling parameter (B6, B12). A missing key stops here, before any request."""
    return make_model(settings, "strong", max_tokens=settings.planner_max_output_tokens)


def _system_prompt(state: GraphState, settings: Settings) -> str:
    return (
        load_planner_prompt()
        .replace("{today}", state.today.isoformat())
        .replace("{channels}", ", ".join(settings.planner_channels))
        .replace("{max_briefs}", str(settings.max_workers))
    )


def _bound(model: BaseChatModel) -> Any:
    """The model with the `Plan` tool bound, not forced (B6), so the raw reply always comes back.

    Interpretation (§8 round 1, owner's option 1a): langchain-anthropic refuses a forced
    `tool_choice` on claude-sonnet-5-5, and `with_structured_output` would then raise when no
    tool is called, losing the reply and its tokens. We bind with `bind_tools` and validate
    ourselves; a reply without a `Plan` call is a reply with no plan.
    """
    return model.bind_tools([Plan])


def _refusal(message: BaseMessage | None) -> str | None:
    """The refusal's text (possibly empty) when the reply stopped as a refusal, else None."""
    if isinstance(message, AIMessage) and message.response_metadata.get("stop_reason") == "refusal":
        return message.text.strip()
    return None


def _usage(message: object) -> Tally:
    """The tokens of one reply (missing counts as 0), as a tally of no calls."""
    usage = getattr(message, "usage_metadata", None) or {}
    return Tally(
        input_tokens=int(usage.get("input_tokens") or 0),
        output_tokens=int(usage.get("output_tokens") or 0),
    )


def _tool_args(message: BaseMessage | None, tool: str) -> object:
    """The arguments of the reply's call of `tool`, or None when it made none."""
    if not isinstance(message, AIMessage):
        return None
    for call in message.tool_calls:
        if call["name"] == tool:
            return call["args"]
    return None


def _cut(text: str) -> str:
    return text[:GAP_MAX]


def _correction(
    args: object, problems: list[str], tool: str = "Plan", noun: str = "plan"
) -> HumanMessage:
    shown = f"no {noun}" if args is None else json.dumps(args, ensure_ascii=False, default=str)
    lines = "\n".join(f"- {problem}" for problem in problems)
    return HumanMessage(
        f"Your previous reply was not a valid {noun}.\n"
        f"Your reply: {shown[:2000]}\n"
        f"Problems:\n{lines}\n"
        f"Call the `{tool}` tool again with a corrected {noun}."
    )


def make_planner(model: BaseChatModel, settings: Settings) -> PlannerNode:
    """The planner node with its model and limits closed over (LangGraph passes state and
    config only). It returns only its own fields: `plan`, `plan_gaps` and `tally` (I5)."""
    bound = _bound(model)

    def planner(state: GraphState, config: RunnableConfig) -> dict[str, Any]:
        if state.tally.total_tokens > settings.run_token_budget:
            gap = f"planner: token budget of {settings.run_token_budget} spent"
            return {"plan": (), "plan_gaps": (gap,), "tally": Tally()}
        messages: list[BaseMessage] = [
            SystemMessage(_system_prompt(state, settings)),
            HumanMessage(state.question),
        ]
        spent = Tally()
        problems: list[str] = []
        for attempt in range(ATTEMPTS):
            spent = add_tallies(spent, Tally(model_calls=1))  # a failed call still counts
            try:
                raw = bound.invoke(messages, config)
            except Exception as error:
                gap = "planner: model call failed: " + _cut(f"{type(error).__name__}: {error}")
                return {"plan": (), "plan_gaps": (gap,), "tally": spent}
            spent = add_tallies(spent, _usage(raw))
            refusal = _refusal(raw)
            if refusal is not None:  # B9: a refusal ends at once, its tokens counted
                shown = f"refusal: {refusal}" if refusal else "refusal"
                gap = "planner: model call failed: " + _cut(shown)
                return {"plan": (), "plan_gaps": (gap,), "tally": spent}
            args = _tool_args(raw, "Plan")
            checked = validate_plan(
                args, max_briefs=settings.max_workers, channels=settings.planner_channels
            )
            if isinstance(checked, Plan):
                return {"plan": checked.briefs, "plan_gaps": (), "tally": spent}
            problems = [NO_PLAN] if args is None else checked
            if attempt + 1 < ATTEMPTS:
                messages.append(_correction(args, problems))
        gap = f"planner: no valid plan after {ATTEMPTS} attempts: " + _cut("; ".join(problems))
        return {"plan": (), "plan_gaps": (gap,), "tally": spent}

    return planner


# --- one spend line per node instance (§17 B1) ---------------------------------------------


class NodeBody[S](Protocol):
    """A node as LangGraph calls it: its input and the run's config."""

    def __call__(self, state: S, config: RunnableConfig) -> dict[str, Any]: ...


def with_spend[S](
    node: str, model_id: str, body: NodeBody[S], position: Callable[[S], int] | None = None
) -> NodeBody[S]:
    """`body` whose update also carries its `spend` line, timed around the whole call.

    Interpretation (§17 B1, B2): the node "returns" its line as the registered node does. The
    counts are the update's own `tally`, never counted a second time, so the sums over `spend`
    equal `tally` by construction and each node still adds only its own increment (§8 I6).
    """

    @functools.wraps(body)  # LangGraph reads the body's signature and type hints
    def spending(state: S, config: RunnableConfig) -> dict[str, Any]:
        started = time.monotonic()
        update = body(state, config)
        seconds = round(time.monotonic() - started, 3)
        spent: Tally = update["tally"]
        line = SpendLine(
            node=node,
            position=None if position is None else position(state),
            model=model_id,
            seconds=seconds,
            **spent.model_dump(),
        )
        return {**update, "spend": (line,)}

    return spending


# --- the search worker (§9) ---------------------------------------------------------------

NO_REPLY = "reply: the reply carried no `WorkerReply` tool call"


class Searcher(Protocol):
    """The worker's view of the shared `MediathekClient` (which satisfies it as is)."""

    def search(self, query: SearchQuery) -> SearchResult: ...


class WorkerNode(Protocol):
    """A LangGraph node taking a `WorkerTask` (what `Send` carries) and the run's config."""

    def __call__(self, state: WorkerTask, config: RunnableConfig) -> dict[str, Any]: ...


def load_worker_prompt() -> str:
    """The worker's system prompt, read from the installed package (`prompts/search_worker.md`)."""
    return (files("mediathek") / "prompts" / "search_worker.md").read_text(encoding="utf-8")


def worker_model(settings: Settings) -> BaseChatModel:
    """The worker's chat model: the cheap model, `worker_max_output_tokens`, and no sampling
    parameter (B7). A missing key stops here, before any request."""
    return make_model(settings, "cheap", max_tokens=settings.worker_max_output_tokens)


def _worker_message(brief: Brief, pool: tuple[Hit, ...]) -> HumanMessage:
    """The brief and the candidates, framed as data. The user's question is not in it (B7)."""
    lines = (
        f"goal: {brief.goal}",
        f"expected: {brief.expected}",
        f"terms (German): {brief.terms_de}",
        f"terms (English): {brief.terms_en}",
        f"channel: {brief.channel or 'any'}",
        f"since: {brief.since.isoformat() if brief.since else 'any'}",
    )
    found = wrap_result("search", "\n".join(hit_line(hit) for hit in pool))
    return HumanMessage("Brief:\n" + "\n".join(lines) + f"\n\nCandidates ({len(pool)}):\n{found}")


def _reply_problems(args: object) -> WorkerReply | list[str]:
    if args is None:
        return [NO_REPLY]
    try:
        return WorkerReply.model_validate(args)
    except ValidationError as error:
        return [f"{'.'.join(map(str, e['loc']))}: {e['msg']}" for e in error.errors()]


def make_search_worker(model: BaseChatModel, client: Searcher, settings: Settings) -> WorkerNode:
    """The `search_worker` node with its model, client and limits closed over. It returns only
    its own fields: one `worker_results` element and `tally` (B10).

    Interpretation (spec I1): "filters, ranks" is §13's exact channel and the `since` filter
    in the client, plus the model dropping what is off-brief; the model's order is the rank.
    Interpretation (spec I6): workers dispatched together cannot see each other's spend, so
    each checks the tally it was sent with; its own spend is bounded by 2 calls of
    `worker_max_output_tokens`.
    """
    bound = model.bind_tools([WorkerReply])  # not forced, as the planner's (§8 B6)

    def search_worker(state: WorkerTask, config: RunnableConfig) -> dict[str, Any]:
        task = state
        brief, n = task.brief, task.position
        tag = f"worker {n}: "

        def done(result: WorkerResult, spent: Tally) -> dict[str, Any]:
            return {"worker_results": (result,), "tally": spent}

        if task.tally.total_tokens > settings.run_token_budget:
            gap = tag + f"token budget of {settings.run_token_budget} spent"
            return done(WorkerResult(brief=n, gaps=(gap,)), Tally())
        gaps: list[str] = []
        results: list[SearchResult] = []
        searches = 0

        def search(query: SearchQuery) -> SearchResult | None:
            nonlocal searches
            searches += 1
            try:
                return client.search(query)
            except MediathekError as error:
                shown = _cut(f"{type(error).__name__}: {error}")
                gaps.append(tag + f'search "{query.terms}" failed: {shown}')
                return None

        for query in brief.queries():
            sized = query.model_copy(update={"size": settings.worker_search_size})
            found = search(sized)
            if found is None:
                continue
            results.append(found)
            broader = broader_terms(sized.terms)
            if not found.hits and broader is not None:  # once: the retry is not itself retried
                retry = search(sized.model_copy(update={"terms": broader}))
                if retry is not None:
                    results.append(retry)
        pool = candidates(results)

        def partial(gap: str, spent: Tally) -> dict[str, Any]:
            result = WorkerResult(
                brief=n, gaps=(*gaps, tag + gap), searches=searches, candidates=len(pool)
            )
            return done(result, spent)

        if not pool:
            return partial(f'no hits for "{brief.terms_de}"', Tally())
        messages: list[BaseMessage] = [
            SystemMessage(load_worker_prompt()),
            _worker_message(brief, pool),
        ]
        spent = Tally()
        problems: list[str] = []
        for attempt in range(ATTEMPTS):
            spent = add_tallies(spent, Tally(model_calls=1))  # a failed call still counts
            try:
                raw = bound.invoke(messages, config)
            except Exception as error:
                return partial(
                    "model call failed: " + _cut(f"{type(error).__name__}: {error}"), spent
                )
            spent = add_tallies(spent, _usage(raw))
            refusal = _refusal(raw)
            if refusal is not None:
                shown = f"refusal: {refusal}" if refusal else "refusal"
                return partial("model call failed: " + _cut(shown), spent)
            args = _tool_args(raw, "WorkerReply")
            checked = _reply_problems(args)
            if isinstance(checked, WorkerReply):
                built = build_worker_result(n, pool, checked, searches=searches, gaps=gaps)
                return done(built, spent)
            problems = checked
            if attempt + 1 < ATTEMPTS:
                messages.append(_correction(args, problems, "WorkerReply", "result"))
        return partial(
            f"no valid result after {ATTEMPTS} attempts: " + _cut("; ".join(problems)), spent
        )

    return search_worker


# --- the shared request loop (§15) --------------------------------------------------------


def ask_checked[T](
    bound: Any,
    messages: list[BaseMessage],
    config: RunnableConfig,
    *,
    tool: str,
    noun: str,
    check: Callable[[object], T | list[str]],
) -> tuple[T | None, Tally, str]:
    """One request, one more with the problems when the reply is invalid, a refusal or an error
    ends at once, and every call and token is counted, failed ones too. Returns the checked
    value (or None), what was spent and, on failure, the gap detail: `model call failed: ...`
    or `no valid result after 2 attempts: ...`. It never raises for a model error. The
    subtitle reader and the synthesiser share it; the planner and the worker keep their own
    loops (their gap wording differs, and §16 edits the worker)."""
    spent = Tally()
    problems: list[str] = []
    for attempt in range(ATTEMPTS):
        spent = add_tallies(spent, Tally(model_calls=1))
        try:
            raw = bound.invoke(messages, config)
        except Exception as error:
            return None, spent, "model call failed: " + _cut(f"{type(error).__name__}: {error}")
        spent = add_tallies(spent, _usage(raw))
        refusal = _refusal(raw)
        if refusal is not None:
            return (
                None,
                spent,
                "model call failed: " + _cut(f"refusal: {refusal}" if refusal else "refusal"),
            )
        args = _tool_args(raw, tool)
        checked = check(args)
        if not isinstance(checked, list):
            return checked, spent, ""
        problems = checked
        if attempt + 1 < ATTEMPTS:
            messages.append(_correction(args, problems, tool, noun))
    return None, spent, f"no valid result after {ATTEMPTS} attempts: " + _cut("; ".join(problems))
