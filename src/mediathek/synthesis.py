"""The subtitle reader and the synthesiser (§15): the graph's last two model steps.

A reader fetches one programme's subtitles, asks the cheap model for up to 3 quotes through a
`ReaderReply` tool call and keeps only those that match the cues it was shown. The synthesiser
asks the strong model once for the overview through the baseline's `answer` tool and builds
`state.Answer` with `build_answer`, so it can cite only hits a worker returned and quotes a
reader verified. Both end partial with the gap stated and never raise for a model or fetch error.
"""

from collections.abc import Callable
from importlib.resources import files
from typing import Any, Protocol

from langchain_core.language_models import BaseChatModel
from langchain_core.messages import BaseMessage, HumanMessage, SystemMessage
from langchain_core.runnables import RunnableConfig
from langchain_core.tools import StructuredTool
from pydantic import BaseModel, ValidationError

from mediathek.answering import (
    GAP_MAX,
    ReaderReply,
    ReadTask,
    all_gaps,
    as_sources,
    budget_gap,
    check_quotes,
    cue_line,
    fallback_answer,
    no_hits_answer,
    quote_evidence,
    shown_cues,
    single_verified,
)
from mediathek.baseline import TEXTS, _line, make_model, wrap_result
from mediathek.config import Settings
from mediathek.nodes import Searcher, ask_checked
from mediathek.search import MediathekError, format_duration
from mediathek.spend import Tally
from mediathek.state import (
    Draft,
    GraphState,
    build_answer,
)
from mediathek.subtitles import Subtitles, SubtitlesUnavailable, format_timestamp


class Client(Searcher, Protocol):
    """The shared `MediathekClient` as the graph uses it: search and subtitles."""

    def subtitles(self, url: str) -> Subtitles: ...


class ReaderNode(Protocol):
    """A LangGraph node taking a `ReadTask` (what `Send` carries) and the run's config."""

    def __call__(self, state: ReadTask, config: RunnableConfig) -> dict[str, Any]: ...


class SynthesiserNode(Protocol):
    def __call__(self, state: GraphState, config: RunnableConfig) -> dict[str, Any]: ...


def _prompt(name: str) -> str:
    return (files("mediathek") / "prompts" / name).read_text(encoding="utf-8")


def load_reader_prompt() -> str:
    """The reader's system prompt (`prompts/subtitle_reader.md`)."""
    return _prompt("subtitle_reader.md")


def load_synthesiser_prompt() -> str:
    """The synthesiser's system prompt (`prompts/synthesiser.md`)."""
    return _prompt("synthesiser.md")


def reader_model(settings: Settings) -> BaseChatModel:
    """The reader's chat model: the cheap model, `reader_max_output_tokens`, no sampling
    parameter (B4). A missing key stops here, before any request."""
    return make_model(settings, "cheap", max_tokens=settings.reader_max_output_tokens)


def synthesiser_model(settings: Settings) -> BaseChatModel:
    """The synthesiser's chat model: the strong model, `synthesiser_max_output_tokens`, no
    sampling parameter (B10)."""
    return make_model(settings, "strong", max_tokens=settings.synthesiser_max_output_tokens)


def _checker[M: BaseModel](schema: type[M], tool: str) -> Callable[[object], M | list[str]]:
    """The `check` for `ask_checked`: the `tool` call's arguments as `schema`, or the problems."""

    def check(args: object) -> M | list[str]:
        if args is None:
            return [f"reply: the reply carried no `{tool}` tool call"]
        try:
            return schema.model_validate(args)
        except ValidationError as error:
            return [f"{'.'.join(map(str, e['loc']))}: {e['msg']}" for e in error.errors()]

    return check


type DraftCheck = Callable[[object], Draft | list[str]]


def _once_each(check: DraftCheck) -> DraftCheck:
    """The draft check plus B10: a `hit_id` named in more than one item, in a group or across
    groups, is a problem naming the repeated ids, so the retry and the fallback apply."""

    def check_once(args: object) -> Draft | list[str]:
        checked = check(args)
        if isinstance(checked, list):
            return checked
        seen: set[str] = set()
        repeated: list[str] = []
        for group in checked.groups:
            for item in group.items:
                if item.hit_id in seen and item.hit_id not in repeated:
                    repeated.append(item.hit_id)
                seen.add(item.hit_id)
        if repeated:
            return [f"groups: hit {', '.join(repeated)} appears more than once"]
        return checked

    return check_once


def _reader_message(task: ReadTask, subtitles: Subtitles, shown: int) -> HumanMessage:
    """The question and goal, then the programme's fields and its cues, both framed as data."""
    hit = task.entry.hit
    fields = " | ".join(
        (
            _line(hit.title),
            _line(hit.channel),
            hit.broadcast_at.strftime("%Y-%m-%d"),
            f"why found: {_line(hit.why)}",
        )
    )
    cues = subtitles.cues
    lines = "\n".join(cue_line(cue) for cue in cues[:shown])
    cut = len(cues) - shown
    note = f" ({cut} more cues cut off, not shown)" if cut else ""
    return HumanMessage(
        f"Question: {task.question}\n"
        f"Search goal: {task.goal}\n\n"
        f"Programme:\n{wrap_result('search', fields)}\n\n"
        f"Subtitles, {shown} of {len(cues)} cues shown{note}:\n{wrap_result('subtitles', lines)}"
    )


def make_subtitle_reader(model: BaseChatModel, client: Client, settings: Settings) -> ReaderNode:
    """The `subtitle_reader` node with its model, client and limits closed over. It returns only
    its own fields: `quotes`, `reader_gaps`, `quotes_unsupported` and `tally` (B8).

    Interpretation (spec I2): "has no other tools; returns structured quotes only": its one
    tool is the quote schema, and what leaves it is a verified `Quote`, never free text, so a
    reply cannot carry an instruction onwards.
    Interpretation (spec I7): it sees the start of the subtitles, as the baseline does.
    """
    bound = model.bind_tools([ReaderReply])  # not forced, as the planner's (§8 B6)
    check_reply = _checker(ReaderReply, "ReaderReply")

    def subtitle_reader(state: ReadTask, config: RunnableConfig) -> dict[str, Any]:
        entry = state.entry
        hit = entry.hit
        tag = f"reader {hit.id}: "

        def done(
            gap: str | None = None, spent: Tally | None = None, **found: Any
        ) -> dict[str, Any]:
            gaps = ((entry.position, tag + gap),) if gap else ()
            return {
                "quotes": found.get("quotes", ()),
                "reader_gaps": gaps,
                "quotes_unsupported": found.get("unsupported", 0),
                "tally": spent or Tally(),
            }

        if state.tally.total_tokens > settings.run_token_budget:
            return done(f"token budget of {settings.run_token_budget} spent")
        if hit.subtitle_url is None:
            return done("no subtitles")
        try:
            subtitles = client.subtitles(hit.subtitle_url)
        except SubtitlesUnavailable:
            return done("no subtitles")
        except MediathekError as error:
            shown_error = f"{type(error).__name__}: {error}"[:GAP_MAX]
            return done(f"subtitles failed: {shown_error}")
        shown = shown_cues(subtitles.cues, settings.reader_subtitle_chars)
        if not shown:
            return done("no cues")
        messages: list[BaseMessage] = [
            SystemMessage(load_reader_prompt()),
            _reader_message(state, subtitles, len(shown)),
        ]
        reply, spent, failure = ask_checked(
            bound, messages, config, tool="ReaderReply", noun="result", check=check_reply
        )
        if reply is None:
            return done(failure, spent)
        quotes, unsupported = check_quotes(hit, entry.position, shown, reply)
        return done(spent=spent, quotes=quotes, unsupported=unsupported)

    return subtitle_reader


# --- the synthesiser ----------------------------------------------------------------------


def _answer_tool() -> StructuredTool:
    """The baseline's `answer` tool (same schema and description), never invoked: the node reads
    its arguments (B10)."""
    return StructuredTool(
        name="answer",
        description=TEXTS["answer"],
        args_schema=Draft,
        func=lambda **_: "",
    )


def _synthesiser_message(state: GraphState, gaps: tuple[str, ...]) -> HumanMessage:
    """The condensed handoff and nothing else (spec I3): no description, no subtitle text beyond
    the verified quotes. Film-list and subtitle text, and the gaps, are framed as data."""
    parts = [f"Question: {state.question}"]
    for result in state.worker_results:
        brief = state.plan[result.brief - 1] if result.brief <= len(state.plan) else None
        goal = brief.goal if brief else ""
        head = f"Brief {result.brief}: {goal}\nconfidence: {result.confidence}"
        rows = "\n".join(
            " | ".join(
                (
                    f"id: {hit.id}",
                    hit.broadcast_at.strftime("%Y-%m-%d"),
                    _line(hit.channel),
                    format_duration(hit.duration_s),
                    _line(hit.title),
                    f"why: {_line(hit.why)}",
                )
            )
            for hit in result.hits
        )
        parts.append(f"{head}\nProgrammes:\n{wrap_result('search', rows) if rows else '(none)'}")
    if state.quotes:
        rows = "\n".join(
            f'id: {q.hit_id} | [{format_timestamp(q.start_s)}] "{_line(q.text)}"'
            for q in state.quotes
        )
        parts.append(f"Verified quotes:\n{wrap_result('subtitles', rows)}")
    if gaps:
        parts.append("Gaps:\n" + wrap_result("gaps", "\n".join(f"- {gap}" for gap in gaps)))
    return HumanMessage("\n\n".join(parts))


def make_synthesiser(model: BaseChatModel, settings: Settings) -> SynthesiserNode:
    """The `synthesiser` node with its model and limits closed over. It returns only its own
    fields: `answer` and `tally` (B15).

    Interpretation (spec I3): "from state only" is the condensed handoff: the workers' results
    and the verified quotes. Interpretation (spec I4): every claim tied to a hit id or quote is
    enforced by `build_answer`, not the prompt. Interpretation (spec I6): when the model fails
    the workers' ranked hits still go out as a model-free, partial answer.
    """
    bound = model.bind_tools([_answer_tool()])  # not forced, as the planner's (§8 B6)
    check_draft = _once_each(_checker(Draft, "answer"))

    def synthesiser(state: GraphState, config: RunnableConfig) -> dict[str, Any]:
        results = state.worker_results
        gaps = all_gaps(state.plan_gaps, results, [text for _, text in state.reader_gaps])
        unsupported = state.quotes_unsupported
        if not any(result.hits for result in results):
            answer = no_hits_answer(state.question, gaps, unsupported=unsupported)
            return {"answer": answer, "tally": Tally()}
        goals = {n: brief.goal for n, brief in enumerate(state.plan, start=1)}

        def fallback(reason: str, spent: Tally) -> dict[str, Any]:
            answer = fallback_answer(
                state.question,
                results,
                goals,
                state.quotes,
                gaps,
                stop_reason=reason,
                unsupported=unsupported,
            )
            return {"answer": answer, "tally": spent}

        if state.tally.total_tokens > settings.run_token_budget:
            return fallback(f"token budget of {settings.run_token_budget} spent", Tally())
        messages: list[BaseMessage] = [
            SystemMessage(load_synthesiser_prompt()),
            _synthesiser_message(state, gaps),
        ]
        draft, spent, failure = ask_checked(
            bound, messages, config, tool="answer", noun="answer", check=check_draft
        )
        if draft is None:
            return fallback(f"synthesiser failed: {failure}", spent)
        draft, spliced = single_verified(draft, state.quotes)
        limit = budget_gap(gaps)  # B14: a recorded budget gap makes the answer partial
        built = build_answer(
            state.question,
            draft,
            as_sources(results),
            quote_evidence(state.quotes),
            complete=limit is None,
            stop_reason=limit,
        )
        built = built.model_copy(update={"unsupported": built.unsupported + unsupported + spliced})
        return {"answer": built, "tally": spent}

    return synthesiser
