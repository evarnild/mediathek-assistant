"""The multi-agent graph (§8): `START -> planner -> END` on LangGraph, run as one traced run.

More nodes (workers, reader, synthesiser, verifier) join in later steps; no checkpointer yet.
"""

from datetime import date
from typing import Any

from langchain_core.language_models import BaseChatModel
from langchain_core.runnables import RunnableConfig, RunnableLambda
from langgraph.graph import END, START, StateGraph
from langgraph.graph.state import CompiledStateGraph

from mediathek.config import Settings
from mediathek.nodes import make_planner
from mediathek.state import GraphState
from mediathek.tracing import run_callbacks

RUN_NAME = "mediathek-graph"


def build_graph(model: BaseChatModel, settings: Settings) -> CompiledStateGraph[Any, Any, Any, Any]:
    builder = StateGraph(GraphState)
    builder.add_node("planner", make_planner(model, settings))
    builder.add_edge(START, "planner")
    builder.add_edge("planner", END)
    return builder.compile()


def run_graph(
    question: str, settings: Settings, model: BaseChatModel, *, today: date
) -> GraphState:
    """Run the graph once and return the final state.

    Everything runs inside one parent run named `mediathek-graph`, with the question as its
    input, so a trace shows the planner and its model call nested under it (B11).
    """
    graph = build_graph(model, settings)

    def execute(text: str, config: RunnableConfig) -> dict[str, Any]:
        return graph.invoke(GraphState(question=text, today=today), config)

    runner = RunnableLambda(execute, name=RUN_NAME)
    final = runner.invoke(question, {"callbacks": run_callbacks(settings), "run_name": RUN_NAME})
    return GraphState.model_validate(final)
