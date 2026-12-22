"""The multi-agent graph on LangGraph, run as one traced run.

`START -> planner -> END` (§8), and with workers (§9) `planner -> search_worker x n`, one worker
per brief fanned out with `Send`. Then (§15) `reading_list -> subtitle_reader x m -> synthesiser
-> END`: one reader per hit on the reading list, or straight to the synthesiser when the list
is empty. More nodes (verifier) join in later steps; no checkpointer yet.
"""

from datetime import date
from typing import Any

from langchain_core.language_models import BaseChatModel
from langchain_core.runnables import RunnableConfig, RunnableLambda
from langgraph.graph import END, START, StateGraph
from langgraph.graph.state import CompiledStateGraph
from langgraph.types import Send

from mediathek.answering import ReadTask, reading_list
from mediathek.config import Settings
from mediathek.nodes import make_planner, make_search_worker, with_spend
from mediathek.state import GraphState, WorkerTask
from mediathek.synthesis import Client, make_subtitle_reader, make_synthesiser
from mediathek.tracing import run_callbacks

RUN_NAME = "mediathek-graph"

Workers = tuple[BaseChatModel, Client]  # the workers' model and the shared client


def _fan_out(state: GraphState) -> list[Send] | str:
    """One `Send` per brief (B11), carrying the brief, its 1-based position and the tally at
    dispatch. An empty plan sends none and ends the run. The plan is already cut to
    `max_workers` by the planner's validation (§8 B2)."""
    if not state.plan:
        return END
    return [
        Send("search_worker", WorkerTask(brief=brief, position=position, tally=state.tally))
        for position, brief in enumerate(state.plan, start=1)
    ]


def _read_fan_out(state: GraphState, settings: Settings) -> list[Send] | str:
    """One `Send` per reading-list entry (§15 B2), carrying the hit, its brief's goal, the
    question and the tally at dispatch. An empty list goes straight to the synthesiser."""
    entries = reading_list(state.worker_results, settings.reader_hits)
    if not entries:
        return "synthesiser"
    return [
        Send(
            "subtitle_reader",
            ReadTask(
                entry=entry,
                goal=state.plan[entry.brief - 1].goal,
                question=state.question,
                tally=state.tally,
            ),
        )
        for entry in entries
    ]


def _reading_list(state: GraphState) -> dict[str, Any]:
    """A join: it runs once, after every worker, so the readers fan out from one place."""
    return {}


def _model_id(model: BaseChatModel, configured: str) -> str:
    """The id a spend line is priced by: the model's own, else the configured one."""
    return str(getattr(model, "model", None) or configured)


def build_graph(
    model: BaseChatModel,
    settings: Settings,
    workers: Workers | None = None,
    *,
    reader: BaseChatModel | None = None,
    synthesiser: BaseChatModel | None = None,
) -> CompiledStateGraph[Any, Any, Any, Any]:
    """The planner alone (`workers` None, what `mediathek plan` runs) or the planner with the
    workers, the readers and the synthesiser after it. The readers default to the workers'
    model and the synthesiser to the planner's; the CLI passes models with their own limits."""
    builder = StateGraph(GraphState)
    strong, cheap = settings.model_strong, settings.model_cheap
    builder.add_node(
        "planner",
        with_spend("planner", _model_id(model, strong), make_planner(model, settings)),
    )
    builder.add_edge(START, "planner")
    if workers is None:
        builder.add_edge("planner", END)
        return builder.compile()
    worker_model, client = workers
    search_worker = with_spend(
        "search_worker",
        _model_id(worker_model, cheap),
        make_search_worker(worker_model, client, settings),
        lambda task: task.position,
    )
    builder.add_node("search_worker", search_worker, input_schema=WorkerTask)
    builder.add_conditional_edges("planner", _fan_out, ["search_worker", END])
    builder.add_node("reading_list", _reading_list)
    builder.add_edge("search_worker", "reading_list")
    reading = reader or worker_model
    subtitle_reader = with_spend(
        "subtitle_reader",
        _model_id(reading, cheap),
        make_subtitle_reader(reading, client, settings),
        lambda task: task.entry.position,
    )
    builder.add_node("subtitle_reader", subtitle_reader, input_schema=ReadTask)
    writing = synthesiser or model
    builder.add_node(
        "synthesiser",
        with_spend("synthesiser", _model_id(writing, strong), make_synthesiser(writing, settings)),
    )
    builder.add_conditional_edges(
        "reading_list",
        lambda state: _read_fan_out(state, settings),
        ["subtitle_reader", "synthesiser"],
    )
    builder.add_edge("subtitle_reader", "synthesiser")
    builder.add_edge("synthesiser", END)
    return builder.compile()


def _trace_output(state: dict[str, Any]) -> dict[str, Any]:
    """The root run's output (§17 B9): the answer, else the plan and what the workers found."""
    if state.get("answer") is not None:
        return {"answer": state["answer"]}
    return {"plan": state.get("plan", ()), "worker_results": state.get("worker_results", ())}


def run_graph(
    question: str,
    settings: Settings,
    model: BaseChatModel,
    *,
    today: date,
    workers: Workers | None = None,
    reader: BaseChatModel | None = None,
    synthesiser: BaseChatModel | None = None,
) -> GraphState:
    """Run the graph once and return the final state.

    Everything runs inside one parent run named `mediathek-graph`, with the question as its
    input, so a trace shows the planner, and with workers each `search_worker`, `subtitle_reader`
    and the `synthesiser`, and their model calls nested under it (§9 B11, B12; §15 B16).
    """
    graph = build_graph(model, settings, workers, reader=reader, synthesiser=synthesiser)

    final: dict[str, Any] = {}

    def execute(text: str, config: RunnableConfig) -> dict[str, Any]:
        final.update(graph.invoke(GraphState(question=text, today=today), config))
        return _trace_output(final)

    runner = RunnableLambda(execute, name=RUN_NAME)
    # §17 B9: the command is derived, not passed in: `plan` is exactly the planner-only graph.
    command = "plan" if workers is None else "research"
    runner.invoke(
        question,
        {
            "callbacks": run_callbacks(settings),
            "run_name": RUN_NAME,
            "metadata": {"command": command},
        },
    )
    return GraphState.model_validate(final)
