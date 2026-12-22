"""The graph (spec B11, AC6, AC8): `START -> planner -> END` on a scripted fake model."""

import json
import threading
import time
from datetime import UTC, date, datetime
from typing import Any

import pytest
from langgraph.graph import END, START, StateGraph

from fakes import KeyedChatModel, Recorder, reply, scripted
from mediathek.config import Settings
from mediathek.graph import RUN_NAME, build_graph, run_graph
from mediathek.search import Hit, SearchQuery, SearchResult
from mediathek.spend import Tally
from mediathek.state import (
    GraphState,
)
from mediathek.subtitles import Cue, Subtitles
from mediathek.tracing import ReadableRuns

TODAY = date(2026, 12, 9)


class NamedKeyed(KeyedChatModel):
    model: str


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


# --- the workers fanned out (§9: AC7) -----------------------------------------------------

NAMES = ("alpha", "beta", "gamma")


def named_brief(name: str) -> dict[str, Any]:
    return {**BRIEF, "goal": f"goal {name}", "terms_de": name, "terms_en": name}


def one_hit(name: str) -> SearchResult:
    hit = Hit(
        id=f"id-{name}",
        channel="ZDF",
        topic="t",
        title=f"title {name}",
        description="d",
        broadcast_at=datetime(2025, 7, 1, 20, 15, tzinfo=UTC),
        duration_s=60,
        url_website=f"https://example.invalid/{name}",
        url_subtitle=None,
    )
    return SearchResult(
        query=SearchQuery(terms=name),
        hits=(hit,),
        skipped=0,
        filtered_out=0,
        total=None,
        from_cache=False,
    )


class StubClient:
    """A `Searcher` that records the terms it saw, optionally waiting on a barrier or a delay."""

    def __init__(self, barrier: threading.Barrier | None = None, slow: str | None = None) -> None:
        self.barrier, self.slow = barrier, slow
        self.seen: list[str] = []
        self.finished: list[str] = []

    def search(self, query: SearchQuery) -> SearchResult:
        self.seen.append(query.terms)
        if self.barrier is not None:
            self.barrier.wait()
        if query.terms == self.slow:
            time.sleep(0.3)  # the first brief finishes last
        self.finished.append(query.terms)
        return one_hit(query.terms)

    def subtitles(self, url: str) -> Subtitles:
        raise AssertionError("no hit here has subtitles")


def worker_model() -> KeyedChatModel:
    by_key = {
        f"goal: goal {name}": reply(
            (
                "WorkerReply",
                {"hits": [{"id": f"id-{name}", "why": f"why {name}"}], "confidence": "high"},
            ),
            tokens=(10, 5),
        )
        for name in NAMES
    }
    return KeyedChatModel(by_key=by_key)


def plan_model(*names: str) -> Any:
    """The strong model: the planner's reply, then the synthesiser's empty draft (§15)."""
    briefs = [named_brief(name) for name in names]
    return scripted(
        reply(("Plan", {"briefs": briefs}), tokens=(50, 10)), reply(("answer", {}), tokens=(7, 3))
    )


def test_three_briefs_give_three_results_in_brief_order() -> None:
    client = StubClient(slow="alpha")
    final = run_graph(
        QUESTION,
        Settings(),
        plan_model(*NAMES),
        today=TODAY,
        workers=(worker_model(), client),
    )
    assert [r.brief for r in final.worker_results] == [1, 2, 3]
    assert [r.hits[0].id for r in final.worker_results] == [f"id-{n}" for n in NAMES]
    assert client.finished[-1] == "alpha"  # it really finished last
    assert final.tally == Tally(model_calls=5, input_tokens=87, output_tokens=28)
    assert final.plan_gaps == ()
    assert final.answer is not None  # the synthesiser ends the run (§15)


def test_the_workers_run_at_the_same_time() -> None:
    client = StubClient(barrier=threading.Barrier(3, timeout=5))
    final = run_graph(
        QUESTION, Settings(), plan_model(*NAMES), today=TODAY, workers=(worker_model(), client)
    )
    # A serial graph fails earlier: the barrier times out and BrokenBarrierError propagates.
    assert [r.gaps for r in final.worker_results] == [(), (), ()]
    assert all(r.hits for r in final.worker_results)


def test_a_worker_is_sent_the_tally_at_dispatch_and_stops_on_a_spent_budget() -> None:
    model = worker_model()
    settings = Settings(run_token_budget=40)  # the planner's 60 tokens already exceed it
    final = run_graph(
        QUESTION, settings, plan_model("alpha"), today=TODAY, workers=(model, StubClient())
    )
    assert model.messages_seen == []
    assert final.worker_results[0].gaps == ("worker 1: token budget of 40 spent",)


def test_an_empty_plan_dispatches_no_worker() -> None:
    client = StubClient()
    planner = scripted(TimeoutError("slow"))
    final = run_graph(QUESTION, Settings(), planner, today=TODAY, workers=(worker_model(), client))
    assert client.seen == []
    assert final.worker_results == ()
    assert final.plan_gaps == ("planner: model call failed: TimeoutError: slow",)


def test_one_run_nests_each_worker_with_its_model_call(monkeypatch: pytest.MonkeyPatch) -> None:
    recorder = Recorder()
    monkeypatch.setattr("mediathek.tracing._make_handler", lambda settings: recorder)
    run_graph(
        QUESTION,
        Settings(**KEYS),
        plan_model(*NAMES),
        today=TODAY,
        workers=(worker_model(), StubClient()),
    )
    root = recorder.root_of(recorder.events[0])
    assert {recorder.root_of(e).run_id for e in recorder.events} == {root.run_id}
    assert root.name == RUN_NAME
    by_id = {e.run_id: e for e in recorder.events}
    workers = [e for e in recorder.events if e.name == "search_worker"]
    assert len(workers) == 3
    chats = [e for e in recorder.events if e.kind == "chat_model"]
    assert len(chats) == 5  # the planner's, one per worker and the synthesiser's
    owners = []
    for chat in chats:
        parent = chat.parent_run_id
        while parent is not None and by_id[parent].name != "search_worker":
            parent = by_id[parent].parent_run_id
        owners.append(parent)
    assert sorted(str(o) for o in owners if o) == sorted(str(w.run_id) for w in workers)
    assert all(w.parent_run_id is not None for w in workers)


def test_the_planner_only_graph_has_one_node() -> None:
    graph = build_graph(scripted(), Settings())
    assert set(graph.get_graph().nodes) == {"__start__", "planner", "__end__"}
    with_workers = build_graph(scripted(), Settings(), (worker_model(), StubClient()))
    assert "search_worker" in with_workers.get_graph().nodes


# --- the readers and the synthesiser (§15: AC6) -------------------------------------------


class ReadingClient:
    """Every hit has subtitles; a barrier or a slow name shapes when readers finish."""

    def __init__(self, barrier: threading.Barrier | None = None, slow: str | None = None) -> None:
        self.barrier, self.slow = barrier, slow
        self.fetched: list[str] = []
        self.finished: list[str] = []

    def search(self, query: SearchQuery) -> SearchResult:
        result = one_hit(query.terms)
        hit = result.hits[0].model_copy(update={"url_subtitle": f"https://x.invalid/{query.terms}"})
        return result.model_copy(update={"hits": (hit,)})

    def subtitles(self, url: str) -> Subtitles:
        name = url.rsplit("/", 1)[1]
        self.fetched.append(name)
        if self.barrier is not None:
            self.barrier.wait()
        if name == self.slow:
            time.sleep(0.3)
        self.finished.append(name)
        cue = Cue(start_s=5.0, end_s=6.0, text=f"Satz {name}")
        return Subtitles(url=url, cues=(cue,), dropped=0, from_cache=False)


def reading_model() -> KeyedChatModel:
    """The readers' own model. Its keys hold the question and the goal, so a reader whose message
    lacks either gets no reply and its quote is missing."""
    by_key: dict[str, Any] = {}
    for name in NAMES:
        quote = {"start_s": 5.0, "text": f"Satz {name}"}
        key = f"Question: {QUESTION}\nSearch goal: goal {name}"
        by_key[key] = reply(("ReaderReply", {"quotes": [quote]}))
    return KeyedChatModel(by_key=by_key)


def run_reading(
    client: Any, settings: Settings | None = None, reader: Any = None
) -> tuple[GraphState, KeyedChatModel, KeyedChatModel]:
    workers, readers = worker_model(), reader or reading_model()
    final = run_graph(
        QUESTION,
        settings or Settings(),
        plan_model(*NAMES),
        today=TODAY,
        workers=(workers, client),
        reader=readers,
    )
    return final, workers, readers


def test_one_reader_per_listed_hit_and_the_quotes_keep_reading_order() -> None:
    client = ReadingClient(slow="alpha")
    final, workers, readers = run_reading(client)
    assert sorted(client.fetched) == list(NAMES)
    assert client.finished[-1] == "alpha"  # the first reader finished last
    assert [q.text for q in final.quotes] == [f"Satz {n}" for n in NAMES]
    assert [q.position for q in final.quotes] == [1, 2, 3]
    assert final.reader_gaps == ()
    assert final.answer is not None
    assert final.tally.model_calls == 1 + 3 + 3 + 1  # planner, workers, readers, synthesiser
    # the readers ran on their own model (G05), and each message held the question (G02)
    assert len(readers.messages_seen) == 3
    assert all(QUESTION in seen for seen in readers.messages_seen)
    assert len(workers.messages_seen) == 3
    assert not any("Search goal" in seen for seen in workers.messages_seen)


def test_the_readers_run_at_the_same_time() -> None:
    final, _, _ = run_reading(ReadingClient(barrier=threading.Barrier(3, timeout=5)))
    # A serial graph fails earlier: the barrier times out and a reader's fetch raises.
    assert len(final.quotes) == 3 and final.reader_gaps == ()


def test_the_limit_caps_the_readers() -> None:
    client = ReadingClient()
    run_reading(client, Settings(reader_hits=2))
    assert sorted(client.fetched) == ["alpha", "beta"]


def test_an_empty_reading_list_skips_the_readers_and_still_ends_with_an_answer() -> None:
    final = run_graph(
        QUESTION,
        Settings(),
        plan_model(*NAMES),
        today=TODAY,
        workers=(worker_model(), StubClient()),  # no hit has subtitles
    )
    assert final.quotes == () and final.reader_gaps == ()
    assert final.answer is not None


def test_one_run_nests_each_reader_and_the_synthesiser(monkeypatch: pytest.MonkeyPatch) -> None:
    recorder = Recorder()
    monkeypatch.setattr("mediathek.tracing._make_handler", lambda settings: recorder)
    run_graph(
        QUESTION,
        Settings(**KEYS),
        plan_model(*NAMES),
        today=TODAY,
        workers=(worker_model(), ReadingClient()),
        reader=reading_model(),
    )
    root = recorder.root_of(recorder.events[0])
    assert {recorder.root_of(e).run_id for e in recorder.events} == {root.run_id}
    assert len([e for e in recorder.events if e.name == "subtitle_reader"]) == 3
    assert len([e for e in recorder.events if e.name == "synthesiser"]) == 1
    assert len([e for e in recorder.events if e.kind == "chat_model"]) == 8


def test_the_graph_has_the_reading_nodes_only_with_workers() -> None:
    names = set(
        build_graph(scripted(), Settings(), (worker_model(), StubClient())).get_graph().nodes
    )
    assert {"subtitle_reader", "synthesiser", "reading_list"} <= names
    assert "synthesiser" not in build_graph(scripted(), Settings()).get_graph().nodes


def test_quotes_dropped_by_the_readers_add_up_in_state_and_answer() -> None:
    """Three readers each drop one quote that matches no cue (B8: `quotes_unsupported` adds up)."""
    miss = {"start_s": 99.0, "text": "Nie gesagt."}
    keyed = {
        f"Search goal: goal {name}": reply(("ReaderReply", {"quotes": [miss]})) for name in NAMES
    }
    final, _, _ = run_reading(ReadingClient(), reader=KeyedChatModel(by_key=keyed))
    assert final.quotes == ()
    assert final.quotes_unsupported == 3
    assert final.answer is not None and final.answer.unsupported == 3


# --- one spend line per node instance (§17: AC1) ------------------------------------------

# The scripted model names itself; a `KeyedChatModel` has no id, so the configured one is used.
STRONG, CHEAP = "fake-model", "claude-haiku-5-5"
Row = tuple[str, int | None, str, int, int, int]


def rows(state: GraphState) -> list[Row]:
    return sorted(
        (
            (s.node, s.position, s.model, s.model_calls, s.input_tokens, s.output_tokens)
            for s in state.spend
        ),
        key=lambda row: (row[0], row[1] or 0),
    )


def assert_spend_adds_up(state: GraphState) -> None:
    assert (
        Tally(
            model_calls=sum(s.model_calls for s in state.spend),
            input_tokens=sum(s.input_tokens for s in state.spend),
            output_tokens=sum(s.output_tokens for s in state.spend),
        )
        == state.tally
    )


def keyed_workers(**replies: Any) -> KeyedChatModel:
    return KeyedChatModel(by_key={f"goal: goal {name}": r for name, r in replies.items()})


def picked(name: str, tokens: tuple[int, int]) -> Any:
    args = {"hits": [{"id": f"id-{name}", "why": "w"}], "confidence": "high"}
    return reply(("WorkerReply", args), tokens=tokens)


def test_every_node_instance_leaves_its_own_line() -> None:
    workers = keyed_workers(
        alpha=picked("alpha", (11, 1)), beta=picked("beta", (12, 2)), gamma=picked("gamma", (13, 3))
    )

    class TwoRead(ReadingClient):
        def search(self, query: SearchQuery) -> SearchResult:
            return one_hit(query.terms) if query.terms == "gamma" else super().search(query)

    readers = KeyedChatModel(
        by_key={
            f"Search goal: goal {name}": reply(("ReaderReply", {"quotes": []}), tokens=tokens)
            for name, tokens in (("alpha", (21, 4)), ("beta", (22, 5)))
        }
    )
    final = run_graph(
        QUESTION,
        Settings(),
        plan_model(*NAMES),
        today=TODAY,
        workers=(workers, TwoRead()),
        reader=readers,
    )
    assert rows(final) == [
        ("planner", None, STRONG, 1, 50, 10),
        ("search_worker", 1, CHEAP, 1, 11, 1),
        ("search_worker", 2, CHEAP, 1, 12, 2),
        ("search_worker", 3, CHEAP, 1, 13, 3),
        ("subtitle_reader", 1, CHEAP, 1, 21, 4),
        ("subtitle_reader", 2, CHEAP, 1, 22, 5),
        ("synthesiser", None, STRONG, 1, 7, 3),
    ]
    assert all(s.seconds >= 0 for s in final.spend)
    assert_spend_adds_up(final)


def test_each_line_names_the_model_its_node_called() -> None:
    def named(model: Any, name: str) -> Any:
        return model.model_copy(update={"model": name})

    final = run_graph(
        QUESTION,
        Settings(),
        named(plan_model("alpha"), "planner-model"),
        today=TODAY,
        workers=(NamedKeyed(by_key=worker_model().by_key, model="worker-model"), ReadingClient()),
        reader=NamedKeyed(by_key=reading_model().by_key, model="reader-model"),
        synthesiser=named(scripted(reply(("answer", {}))), "synthesiser-model"),
    )
    assert {s.node: s.model for s in final.spend} == {
        "planner": "planner-model",
        "search_worker": "worker-model",
        "subtitle_reader": "reader-model",
        "synthesiser": "synthesiser-model",
    }


def test_a_failed_worker_call_and_a_worker_without_hits_add_up() -> None:
    class NoneForBeta(StubClient):
        def search(self, query: SearchQuery) -> SearchResult:
            found = super().search(query)
            return found.model_copy(update={"hits": ()}) if query.terms == "beta" else found

    class Failing(KeyedChatModel):
        def _generate(
            self, messages: Any, stop: Any = None, run_manager: Any = None, **kwargs: Any
        ) -> Any:
            if "goal: goal gamma" in str(messages[-1].content):
                raise TimeoutError("slow")
            return super()._generate(messages, stop, run_manager, **kwargs)

    final = run_graph(
        QUESTION,
        Settings(),
        plan_model(*NAMES),
        today=TODAY,
        workers=(Failing(by_key={"goal: goal alpha": picked("alpha", (11, 1))}), NoneForBeta()),
    )
    assert rows(final) == [
        ("planner", None, STRONG, 1, 50, 10),
        ("search_worker", 1, CHEAP, 1, 11, 1),
        ("search_worker", 2, CHEAP, 0, 0, 0),
        ("search_worker", 3, CHEAP, 1, 0, 0),
        ("synthesiser", None, STRONG, 1, 7, 3),
    ]
    assert_spend_adds_up(final)


def test_a_spent_budget_leaves_lines_without_calls() -> None:
    final = run_graph(
        QUESTION,
        Settings(run_token_budget=40),
        plan_model("alpha"),
        today=TODAY,
        workers=(worker_model(), StubClient()),
    )
    assert rows(final) == [
        ("planner", None, STRONG, 1, 50, 10),
        ("search_worker", 1, CHEAP, 0, 0, 0),
        ("synthesiser", None, STRONG, 0, 0, 0),
    ]
    assert_spend_adds_up(final)


def test_the_planner_only_graph_has_exactly_one_line() -> None:
    model = scripted(reply(("Plan", {"briefs": [BRIEF]}), tokens=(50, 10)))
    final = run_graph(QUESTION, Settings(), model, today=TODAY)
    assert rows(final) == [("planner", None, STRONG, 1, 50, 10)]


# --- a readable trace (§17: AC6) ----------------------------------------------------------

NODES = ("planner", "search_worker", "subtitle_reader", "synthesiser")


class ReadableRecorder(ReadableRuns, Recorder):
    pass


def recorded(monkeypatch: pytest.MonkeyPatch) -> ReadableRecorder:
    recorder = ReadableRecorder()
    monkeypatch.setattr("mediathek.tracing._make_handler", lambda settings: recorder)
    return recorder


def test_the_trace_is_readable(monkeypatch: pytest.MonkeyPatch) -> None:
    recorder = recorded(monkeypatch)
    run_graph(
        QUESTION,
        Settings(**KEYS),
        plan_model(*NAMES),
        today=TODAY,
        workers=(worker_model(), ReadingClient()),
        reader=reading_model(),
    )
    root = recorder.root_of(recorder.events[0])
    assert (root.name, recorder.chain_inputs[0]) == (RUN_NAME, QUESTION)
    assert root.metadata["command"] == "research"
    by_id = {e.run_id: e for e in recorder.events}
    for node in ("search_worker", "subtitle_reader"):
        runs = [e for e in recorder.events if e.name == node]
        assert sorted((e.metadata["position"], e.metadata["goal"]) for e in runs) == [
            (n, f"goal {name}") for n, name in enumerate(NAMES, start=1)
        ]
    node_runs = [e for e in recorder.events if e.name in NODES]
    assert len(node_runs) == 8
    for run in node_runs:
        shown = json.dumps(recorder.chain_outputs[run.run_id])
        assert " object at " not in shown
    answer = recorder.chain_outputs[root.run_id]
    assert list(answer) == ["answer"]
    assert json.loads(json.dumps(answer))["answer"]["question"] == QUESTION
    for chat in (e for e in recorder.events if e.kind == "chat_model"):
        parent = by_id[chat.parent_run_id]  # type: ignore[index]
        assert parent.name in NODES


def test_the_planner_only_trace_ends_with_the_plan(monkeypatch: pytest.MonkeyPatch) -> None:
    recorder = recorded(monkeypatch)
    model = scripted(reply(("Plan", {"briefs": [BRIEF]})))
    run_graph(QUESTION, Settings(**KEYS), model, today=TODAY)
    root = recorder.root_of(recorder.events[0])
    assert root.metadata["command"] == "plan"
    output = json.loads(json.dumps(recorder.chain_outputs[root.run_id]))
    assert list(output) == ["plan", "worker_results"]
    assert [b["terms_de"] for b in output["plan"]] == ["Leuchtturm"]
    assert output["worker_results"] == []
