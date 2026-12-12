"""The multi-agent graph on LangGraph, run as one traced run.

`START -> planner -> END` (§8), and with workers (§9) `planner -> search_worker x n -> END`,
one worker per brief fanned out with `Send`. More nodes (reader, synthesiser, verifier) join
in later steps; no checkpointer yet.
"""

from datetime import date
from typing import Any

from langchain_core.language_models import BaseChatModel
from langchain_core.runnables import RunnableConfig, RunnableLambda
from langgraph.graph import END, START, StateGraph
from langgraph.graph.state import CompiledStateGraph
from langgraph.types import Send

from mediathek.config import Settings
from mediathek.nodes import Searcher, make_planner, make_search_worker
from mediathek.state import GraphState, WorkerTask
from mediathek.tracing import run_callbacks

RUN_NAME = "mediathek-graph"

Workers = tuple[BaseChatModel, Searcher]  # the workers' model and the shared client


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


def build_graph(
    model: BaseChatModel, settings: Settings, workers: Workers | None = None
) -> CompiledStateGraph[Any, Any, Any, Any]:
    """The planner alone (`workers` None, what `mediathek plan` runs) or the planner with the
    workers fanned out after it."""
    builder = StateGraph(GraphState)
    builder.add_node("planner", make_planner(model, settings))
    builder.add_edge(START, "planner")
    if workers is None:
        builder.add_edge("planner", END)
        return builder.compile()
    worker_model, client = workers
    builder.add_node(
        "search_worker", make_search_worker(worker_model, client, settings), input_schema=WorkerTask
    )
    builder.add_conditional_edges("planner", _fan_out, ["search_worker", END])
    builder.add_edge("search_worker", END)
    return builder.compile()


def run_graph(
    question: str,
    settings: Settings,
    model: BaseChatModel,
    *,
    today: date,
    workers: Workers | None = None,
) -> GraphState:
    """Run the graph once and return the final state.

    Everything runs inside one parent run named `mediathek-graph`, with the question as its
    input, so a trace shows the planner, and with workers each `search_worker`, and their model
    calls
    nested under it (B11, B12).
    """
    graph = build_graph(model, settings, workers)

    def execute(text: str, config: RunnableConfig) -> dict[str, Any]:
        return graph.invoke(GraphState(question=text, today=today), config)

    runner = RunnableLambda(execute, name=RUN_NAME)
    final = runner.invoke(question, {"callbacks": run_callbacks(settings), "run_name": RUN_NAME})
    return GraphState.model_validate(final)
