"""The graph's nodes (§8): today the planner, its model and its prompt.

The planner turns the question into search briefs through structured output and owns the
plan. It makes one request, one more when the reply is invalid, and otherwise ends partial
with the gap stated; it never raises for a bad or missing plan.
"""

import json
import warnings
from collections.abc import Mapping
from importlib.resources import files
from typing import Any, Protocol

from langchain_core.exceptions import OutputParserException
from langchain_core.language_models import BaseChatModel
from langchain_core.messages import AIMessage, BaseMessage, HumanMessage, SystemMessage
from langchain_core.runnables import RunnableConfig

from mediathek.baseline import make_model
from mediathek.config import Settings
from mediathek.state import GraphState, Plan, Tally, add_tallies, validate_plan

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


def _structured(model: BaseChatModel) -> Any:
    """The model bound to the `Plan` schema, with the raw reply kept (we validate it ourselves).

    Interpretation (§8 finding): `with_structured_output` is the one binding for the real
    model and the test fake. langchain-anthropic forces the tool call where the model
    accepts that and not on claude-sonnet-5-5, where it binds the tool unforced, warns, and
    raises when no tool is called; this module treats that as a reply without a plan.
    """
    with warnings.catch_warnings():
        warnings.filterwarnings("ignore", message="You are attempting to use structured output")
        return model.with_structured_output(Plan, include_raw=True)


def _usage(message: object) -> Tally:
    """The tokens of one reply (missing counts as 0), as a tally of no calls."""
    usage = getattr(message, "usage_metadata", None) or {}
    return Tally(
        input_tokens=int(usage.get("input_tokens") or 0),
        output_tokens=int(usage.get("output_tokens") or 0),
    )


def _plan_args(message: BaseMessage | None) -> object:
    """The arguments of the reply's `Plan` tool call, or None when it made none."""
    if not isinstance(message, AIMessage):
        return None
    for call in message.tool_calls:
        if call["name"] == "Plan":
            return call["args"]
    return None


def _cut(text: str) -> str:
    return text[:GAP_MAX]


def _correction(args: object, problems: list[str]) -> HumanMessage:
    shown = "no plan" if args is None else json.dumps(args, ensure_ascii=False, default=str)
    lines = "\n".join(f"- {problem}" for problem in problems)
    return HumanMessage(
        "Your previous reply was not a valid plan.\n"
        f"Your reply: {shown[:2000]}\n"
        f"Problems:\n{lines}\n"
        "Call the `Plan` tool again with a corrected plan."
    )


def make_planner(model: BaseChatModel, settings: Settings) -> PlannerNode:
    """The planner node with its model and limits closed over (LangGraph passes state and
    config only). It returns only its own fields: `plan`, `plan_gaps` and `tally` (I5)."""
    structured = _structured(model)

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
            args: object = None
            try:
                result: Mapping[str, Any] = structured.invoke(messages, config)
            except OutputParserException:
                problems = [NO_PLAN]  # the unforced binding raises when no tool was called
            except Exception as error:
                gap = "planner: model call failed: " + _cut(f"{type(error).__name__}: {error}")
                return {"plan": (), "plan_gaps": (gap,), "tally": spent}
            else:
                raw = result.get("raw")
                spent = add_tallies(spent, _usage(raw))
                args = _plan_args(raw)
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
