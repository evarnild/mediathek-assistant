"""The single-agent baseline: one tool-calling model answers a question with `search` and
`subtitles`, and its draft is checked against what the tools returned (`state.build_answer`).

Interpretation (spec): the outline's "ReAct-style agent" is read as this tool-calling loop:
the model reasons and acts through native tool calls until it calls `answer`. A free-text
Thought/Action format is not used.

The loop is hand-written, so every limit is visible and testable with a
scripted fake model; LangGraph arrives with the multi-agent graph.
"""

import re
import time
from collections.abc import Sequence
from dataclasses import dataclass, field
from datetime import date
from importlib.resources import files
from typing import Any, Literal

from langchain_anthropic import ChatAnthropic
from langchain_anthropic.chat_models import (
    _supports_forced_tool_choice,  # the library's own rule; private, so an upgrade fails loudly
)
from langchain_core.language_models import BaseChatModel
from langchain_core.messages import AIMessage, BaseMessage, HumanMessage, SystemMessage, ToolMessage
from langchain_core.messages.tool import ToolCall
from langchain_core.runnables import Runnable, RunnableConfig, RunnableLambda
from langchain_core.tools import StructuredTool
from pydantic import BaseModel, ConfigDict, Field, ValidationError, create_model

from mediathek.api import MediathekClient
from mediathek.config import Settings
from mediathek.search import (
    Hit,
    MediathekError,
    SearchQuery,
    format_duration,
)
from mediathek.state import Answer, Draft, build_answer
from mediathek.subtitles import Cue, SubtitlesUnavailable, format_timestamp
from mediathek.tracing import run_callbacks

RUN_NAME = "mediathek-baseline"
DESCRIPTION_CHARS = 300
FORCE_AT_PERCENT = 80  # spec B8: force the answer once this share of the token budget is used
MODEL_RETRIES = 2
CHARS_PER_TOKEN = 3  # a deliberately low figure, so the cost estimate runs high
_ERROR_MAX = 300

ModelChoice = Literal["strong", "cheap"]


class BaselineError(MediathekError):
    """The run could not go on (provider error, missing key). Carries the numbers so far."""

    def __init__(self, reason: str, stats: "RunStats | None" = None) -> None:
        self.stats = stats
        super().__init__(reason)


class RunStats(BaseModel):
    """What one run cost, for the later comparison with the multi-agent graph."""

    model_config = ConfigDict(frozen=True)

    model: str
    model_calls: int
    tool_calls: int
    input_tokens: int
    output_tokens: int
    searches: int
    subtitle_reads: int
    latency_s: float


class BaselineRun(BaseModel):
    model_config = ConfigDict(frozen=True)

    answer: Answer
    stats: RunStats


@dataclass
class RunState:
    """What the tools returned in this run, and the counters."""

    seen: dict[str, Hit] = field(default_factory=dict)
    read: dict[str, tuple[Cue, ...]] = field(default_factory=dict)
    model_calls: int = 0
    tool_calls: int = 0
    input_tokens: int = 0
    output_tokens: int = 0
    last_call_tokens: int = 0  # input + output of the latest model call
    pending_chars: int = 0  # characters of tool results and replies added since that call
    searches: int = 0
    subtitle_reads: int = 0

    @property
    def tokens(self) -> int:
        return self.input_tokens + self.output_tokens


def load_texts() -> dict[str, str]:
    """The model-facing texts of `prompts/baseline_tools.md`, by `## <name>` section."""
    raw = (files("mediathek") / "prompts" / "baseline_tools.md").read_text(encoding="utf-8")
    raw = re.sub(r"<!--.*?-->", "", raw, flags=re.DOTALL)
    sections = re.split(r"^## (\S+)[ ]*$", raw, flags=re.MULTILINE)
    return {name: body.strip() for name, body in zip(sections[1::2], sections[2::2], strict=True)}


TEXTS = load_texts()


class SearchArgs(BaseModel):
    terms: str = Field(description=TEXTS["search.terms"])
    channel: str | None = Field(default=None, description=TEXTS["search.channel"])
    since: str | None = Field(default=None, description=TEXTS["search.since"])
    size: int = Field(default=10, ge=1, le=25, description=TEXTS["search.size"])


class SubtitlesArgs(BaseModel):
    hit_id: str = Field(description=TEXTS["subtitles.hit_id"])


# --- tool results: untrusted text framed as data (spec B5) ---------------------------------

_CLOSING_TAG = re.compile(r"</\s*(tool_result)", re.IGNORECASE)


def wrap_result(tool: str, body: str) -> str:
    """Frame third-party text as data. A closing tag inside it is defused (`</ tool_result`).

    The defusing runs on the exact string that goes into the message.
    """
    return f'<tool_result tool="{tool}">{_CLOSING_TAG.sub(r"</ \1", body)}</tool_result>'


def _line(text: str) -> str:
    return " ".join(text.split())


def hit_line(hit: Hit) -> str:
    description = _line(hit.description or "")
    if len(description) > DESCRIPTION_CHARS:
        description = description[:DESCRIPTION_CHARS] + "…"
    fields = (
        f"id: {_line(hit.id)}",
        hit.broadcast_at.strftime("%Y-%m-%d"),
        _line(hit.channel),
        format_duration(hit.duration_s),
        _line(hit.title),
        f"topic: {_line(hit.topic)}",
        f"subtitles: {'yes' if hit.url_subtitle else 'no'}",
        description,
    )
    return " | ".join(fields)


def _search(state: RunState, client: MediathekClient, args: SearchArgs) -> str:
    try:
        since = None if args.since is None else date.fromisoformat(args.since.strip())
        query = SearchQuery(terms=args.terms, channel=args.channel, since=since, size=args.size)
    except ValidationError as error:  # before ValueError: pydantic's error is a ValueError
        return _invalid_arguments(error)
    except (ValueError, OverflowError):
        return TEXTS["bad_date"]
    state.searches += 1
    try:
        result = client.search(query)
    except MediathekError as error:
        return _client_error("search_failed", error)
    state.seen.update({hit.id: hit for hit in result.hits})
    if not result.hits:
        return TEXTS["no_hits"]
    return "\n".join(hit_line(hit) for hit in result.hits)


def _subtitles(
    state: RunState, client: MediathekClient, settings: Settings, args: SubtitlesArgs
) -> str:
    hit = state.seen.get(args.hit_id)
    if hit is None:
        return TEXTS["unknown_hit"]
    if hit.url_subtitle is None:
        return TEXTS["no_subtitles"]
    state.subtitle_reads += 1
    try:
        result = client.subtitles(hit.url_subtitle)
    except SubtitlesUnavailable:
        return TEXTS["subtitles_unavailable"]
    except MediathekError as error:
        return _client_error("subtitles_failed", error)
    lines: list[str] = []
    used = 0
    shown = 0
    for cue in result.cues:
        line = f"[{format_timestamp(cue.start_s)}] {_line(cue.text)}"
        if used + len(line) + 1 > settings.baseline_subtitle_chars:
            break
        lines.append(line)
        used += len(line) + 1
        shown += 1
    # Only the cues the model saw can back a quote (spec B2: "what the tools returned").
    state.read[hit.id] = result.cues[:shown]
    cut = len(result.cues) - shown
    if cut:
        lines.append(TEXTS["cut"].format(count=cut))
    return "\n".join(lines) if lines else TEXTS["no_cues"]


def _problems(error: ValidationError) -> str:
    return "; ".join(
        f"{'.'.join(str(part) for part in item['loc'])}: {item['msg']}" for item in error.errors()
    )[:_ERROR_MAX]


def _invalid_arguments(error: ValidationError) -> str:
    """The reply to a tool call whose arguments do not validate (spec B4)."""
    return TEXTS["invalid_arguments"].format(problems=_problems(error))


def _client_error(name: str, error: MediathekError) -> str:
    """The text `name` with the client's error as `{detail}`, cut like every error text."""
    return TEXTS[name].format(detail=error)[:_ERROR_MAX]


def make_tools(
    state: RunState, client: MediathekClient, settings: Settings
) -> dict[str, StructuredTool]:
    """The three tools by name. `answer` is never invoked: the loop reads its arguments."""

    described = TEXTS["search.channel"].replace("{channels}", ", ".join(settings.planner_channels))
    field: Any = (str | None, Field(default=None, description=described))
    search_args = create_model("SearchArgs", __base__=SearchArgs, channel=field)

    def search(**arguments: Any) -> str:
        return wrap_result("search", _search(state, client, SearchArgs(**arguments)))

    def subtitles(**arguments: Any) -> str:
        args = SubtitlesArgs(**arguments)
        return wrap_result("subtitles", _subtitles(state, client, settings, args))

    def answer(**_: Any) -> str:
        return ""

    return {
        "search": StructuredTool(
            name="search",
            description=TEXTS["search"],
            args_schema=search_args,
            func=search,
        ),
        "subtitles": StructuredTool(
            name="subtitles",
            description=TEXTS["subtitles"],
            args_schema=SubtitlesArgs,
            func=subtitles,
        ),
        "answer": StructuredTool(
            name="answer",
            description=TEXTS["answer"],
            args_schema=Draft,
            func=answer,
        ),
    }


# --- the model ----------------------------------------------------------------------------


def make_model(
    settings: Settings,
    which: ModelChoice,
    *,
    max_tokens: int | None = None,
    thinking: dict[str, str] | None = None,
) -> BaseChatModel:
    """The chat model for a run. Spec B7: the strong model plans and synthesises, so it is
    the baseline's default; `cheap` serves the comparison's variants. `max_tokens` is the
    output limit per call (default: the baseline's); the graph's planner (§8) passes its own,
    so one function owns how a `ChatAnthropic` is built. `thinking` None sends no such key."""
    if settings.anthropic_api_key is None:
        raise BaselineError("ANTHROPIC_API_KEY is not set (see .env.example)")
    return ChatAnthropic(
        model=settings.model_strong if which == "strong" else settings.model_cheap,
        max_tokens=max_tokens or settings.baseline_max_output_tokens,
        timeout=settings.http_timeout_s * 3,  # model calls are slower than the film-list API
        max_retries=MODEL_RETRIES,
        api_key=settings.anthropic_api_key,
        thinking=thinking,
    )


def load_prompt() -> str:
    """The system prompt, read from the installed package (`prompts/baseline.md`)."""
    return (files("mediathek") / "prompts" / "baseline.md").read_text(encoding="utf-8")


# --- the loop ----------------------------------------------------------------------------


def _now() -> float:
    return time.monotonic()


def _usage(response: AIMessage) -> tuple[int, int]:
    usage = response.usage_metadata
    if usage is None:
        return 0, 0
    return usage.get("input_tokens", 0), usage.get("output_tokens", 0)


def bind_for_call(
    model: BaseChatModel, tools: Sequence[Any], *, forced: bool
) -> Runnable[Any, AIMessage]:
    """The model bound for one call: all tools, and `answer` forced on the last call.

    Interpretation (§11): on a model that can't be forced (the library's rule), the last call
    offers only `answer`, unforced; a reply that doesn't call it is the partial outcome.
    """
    if not forced:
        return model.bind_tools(tools, tool_choice=None)
    if _supports_forced_tool_choice(getattr(model, "model", "")):
        return model.bind_tools(tools, tool_choice="answer")
    return model.bind_tools([t for t in tools if getattr(t, "name", "") == "answer"])


class _Loop:
    def __init__(
        self,
        question: str,
        settings: Settings,
        client: MediathekClient,
        model: BaseChatModel,
        model_name: str,
    ) -> None:
        self.question = question
        self.settings = settings
        self.model = model
        self.model_name = model_name
        self.state = RunState()
        self.tools = make_tools(self.state, client, settings)
        self.started: float | None = None  # set at the first model call (spec B10)

    def stats(self) -> RunStats:
        s = self.state
        return RunStats(
            model=self.model_name,
            model_calls=s.model_calls,
            tool_calls=s.tool_calls,
            input_tokens=s.input_tokens,
            output_tokens=s.output_tokens,
            searches=s.searches,
            subtitle_reads=s.subtitle_reads,
            latency_s=0.0 if self.started is None else round(_now() - self.started, 3),
        )

    def partial(self, reason: str) -> Answer:
        """No usable answer: no groups, the gap stated in `stop_reason`."""
        return build_answer(
            self.question, Draft(), self.state.seen, self.state.read,
            complete=False, stop_reason=reason,
        )  # fmt: skip

    def predicted_cost(self) -> float:
        """Spec B8: what the next call will probably add to the tokens used.

        The last call's input and output, plus the tool results since (a third of a token per
        character), plus the output limit. Before the first call it is 0.
        """
        if self.state.model_calls == 0:
            return 0.0
        return (
            self.state.last_call_tokens
            + self.state.pending_chars / CHARS_PER_TOKEN
            + self.settings.baseline_max_output_tokens
        )

    def forced_reason(self) -> str | None:
        """Spec B8: why the next call must be the `answer` call, if it must.

        "token budget" wins when both reasons hold.
        """
        budget = self.settings.run_token_budget
        # Interpretation (spec): tokens, not money; the step limit covers a loop of small calls.
        # Forced at 80 % of the budget, or when a second call of this size would not fit.
        if (
            self.state.tokens * 100 >= budget * FORCE_AT_PERCENT
            or self.state.tokens + 2 * self.predicted_cost() > budget
        ):
            return "token budget"
        if self.state.model_calls + 1 >= self.settings.baseline_max_steps:
            return "step limit"
        return None

    def call_model(
        self, messages: list[BaseMessage], forced: bool, config: RunnableConfig
    ) -> AIMessage:
        bound = bind_for_call(self.model, list(self.tools.values()), forced=forced)
        if self.started is None:
            self.started = _now()
        try:
            response = bound.invoke(messages, config)
        except Exception as error:  # provider, network and langchain errors alike (spec B9)
            reason = f"model call failed: {type(error).__name__}: {error}"[:_ERROR_MAX]
            raise BaselineError(reason, self.stats()) from error
        self.state.model_calls += 1
        added_in, added_out = _usage(response)
        self.state.input_tokens += added_in
        self.state.output_tokens += added_out
        self.state.last_call_tokens = added_in + added_out
        self.state.pending_chars = 0
        return response

    def run_tool(self, call: ToolCall, config: RunnableConfig) -> str:
        self.state.tool_calls += 1
        name = str(call["name"])
        tool = self.tools.get(name)
        if tool is None:  # never echo a model-chosen name into the frame
            return wrap_result("unknown", TEXTS["no_such_tool"])
        try:
            return str(tool.invoke(call["args"], config))
        except ValidationError as error:
            return wrap_result(name, _invalid_arguments(error))

    def add(self, messages: list[BaseMessage], new: Sequence[BaseMessage]) -> None:
        """Append messages for the next call, and count their characters for the estimate."""
        messages.extend(new)
        self.state.pending_chars += sum(len(str(m.content)) for m in new)

    def run(self, config: RunnableConfig) -> Answer:
        messages: list[BaseMessage] = [SystemMessage(load_prompt()), HumanMessage(self.question)]
        misses = 0
        while True:
            if self.state.tokens + self.predicted_cost() > self.settings.run_token_budget:
                return self.partial("token budget")  # no call that would cross the budget
            reason = self.forced_reason()
            response = self.call_model(messages, reason is not None, config)
            messages.append(response)
            calls = response.tool_calls
            answer_call = next((c for c in calls if c["name"] == "answer"), None)
            replies: list[BaseMessage] = []
            if answer_call is not None:
                try:
                    draft = Draft.model_validate(answer_call["args"])
                except ValidationError as error:
                    text = TEXTS["invalid_answer"].format(
                        problems=_problems(error), reminder=TEXTS["reminder"]
                    )
                    replies.append(_reply(answer_call, text))
                    replies.extend(
                        _reply(c, TEXTS["not_run"]) for c in calls if c is not answer_call
                    )
                else:
                    return build_answer(
                        self.question, draft, self.state.seen, self.state.read,
                        complete=reason is None, stop_reason=reason,
                    )  # fmt: skip
            if reason is not None:
                return self.partial(reason)  # the forced call gave nothing usable
            if answer_call is None and calls:
                results = [_reply(c, self.run_tool(c, config)) for c in calls]
                self.add(messages, results)
                continue
            misses += 1
            if misses >= 2:
                return self.partial("no structured answer")
            self.add(messages, replies)
            if answer_call is None:
                self.add(messages, [HumanMessage(TEXTS["reminder"])])


def _reply(call: ToolCall, text: str) -> ToolMessage:
    return ToolMessage(text, tool_call_id=call["id"] or "", name=call["name"])


def run_baseline(
    question: str,
    settings: Settings,
    client: MediathekClient,
    model: BaseChatModel,
    *,
    model_name: str | None = None,
) -> BaselineRun:
    """Answer one question with one tool-calling agent. Raises `BaselineError` on model errors.

    Everything runs inside one parent run named `mediathek-baseline`, with the question as its
    input; the model and tool calls receive its config, so a trace shows them nested (B11).
    """
    name = model_name or getattr(model, "model", None) or settings.model_strong
    loop = _Loop(question, settings, client, model, str(name))

    def execute(text: str, config: RunnableConfig) -> Answer:
        del text
        return loop.run(config)

    runner = RunnableLambda(execute, name=RUN_NAME)
    answer = runner.invoke(question, {"callbacks": run_callbacks(settings), "run_name": RUN_NAME})
    return BaselineRun(answer=answer, stats=loop.stats())
