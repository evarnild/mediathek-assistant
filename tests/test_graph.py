"""The graph (spec B11, AC6, AC8): `START -> planner -> END` on a scripted fake model."""

from datetime import date
from typing import Any

import pytest
from langgraph.graph import END, START, StateGraph

from fakes import Recorder, reply, scripted
from mediathek.config import Settings
from mediathek.graph import RUN_NAME, build_graph, run_graph
from mediathek.state import GraphState, Tally

TODAY = date(2026, 12, 9)
QUESTION = "Gibt es etwas über Leuchttürme?"
BRIEF = {
    "goal": "g",
    "terms_de": "Leuchtturm",
    "terms_en": "lighthouse",
    "channel": None,
    "since": None,
    "expected": "e",
}
KEYS: Any = {"langfuse_public_key": "pk-sentinel", "langfuse_secret_key": "sk-sentinel"}


def test_run_graph_returns_the_plan() -> None:
    model = scripted(reply(("Plan", {"briefs": [BRIEF]}), tokens=(50, 10)))
    final = run_graph(QUESTION, Settings(), model, today=TODAY)
    assert isinstance(final, GraphState)
    assert final.question == QUESTION
    assert final.today == TODAY
    assert [b.terms_de for b in final.plan] == ["Leuchtturm"]
    assert final.plan_gaps == ()
    assert final.tally == Tally(model_calls=1, input_tokens=50, output_tokens=10)
    assert final.answer is None
    assert final.approval == "pending"


def test_a_failed_plan_ends_normally_with_the_gap() -> None:
    final = run_graph(QUESTION, Settings(), scripted(TimeoutError("slow")), today=TODAY)
    assert final.plan == ()
    assert final.plan_gaps == ("planner: model call failed: TimeoutError: slow",)


def test_one_run_nests_the_planner(monkeypatch: pytest.MonkeyPatch) -> None:
    recorder = Recorder()
    monkeypatch.setattr("mediathek.tracing._make_handler", lambda settings: recorder)
    model = scripted(reply(("Plan", {"briefs": [BRIEF]})))
    run_graph(QUESTION, Settings(**KEYS), model, today=TODAY)
    roots = {recorder.root_of(e).run_id for e in recorder.events}
    assert len(roots) == 1
    root = recorder.root_of(recorder.events[0])
    assert (root.kind, root.name) == ("chain", "mediathek-graph")
    assert RUN_NAME == "mediathek-graph"
    assert recorder.chain_inputs[0] == QUESTION
    planner = next(e for e in recorder.events if e.name == "planner")
    chat = [e for e in recorder.events if e.kind == "chat_model"]
    assert len(chat) == 1
    by_id = {e.run_id: e for e in recorder.events}
    ancestors = []
    parent = chat[0].parent_run_id
    while parent is not None:
        ancestors.append(by_id[parent])
        parent = by_id[parent].parent_run_id
    assert planner in ancestors
    assert ancestors[-1] is root


def test_without_langfuse_keys_nothing_is_recorded(monkeypatch: pytest.MonkeyPatch) -> None:
    recorder = Recorder()
    monkeypatch.setattr("mediathek.tracing._make_handler", lambda settings: recorder)
    run_graph(QUESTION, Settings(), scripted(reply(("Plan", {"briefs": [BRIEF]}))), today=TODAY)
    assert recorder.events == []


def test_the_tally_reducer_adds_increments_through_the_graph() -> None:
    def first(state: GraphState) -> dict[str, Any]:
        return {"tally": Tally(model_calls=1, input_tokens=10, output_tokens=1)}

    def second(state: GraphState) -> dict[str, Any]:
        return {"tally": Tally(model_calls=2, input_tokens=20, output_tokens=2)}

    builder = StateGraph(GraphState)
    builder.add_node("first", first)
    builder.add_node("second", second)
    builder.add_edge(START, "first")
    builder.add_edge("first", "second")
    builder.add_edge("second", END)
    result = builder.compile().invoke(GraphState(question="q", today=TODAY))
    assert GraphState.model_validate(result).tally == Tally(
        model_calls=3, input_tokens=30, output_tokens=3
    )


def test_the_graph_has_one_node() -> None:
    graph = build_graph(scripted(), Settings())
    assert set(graph.get_graph().nodes) == {"__start__", "planner", "__end__"}
