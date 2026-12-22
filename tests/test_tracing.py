import json
from typing import Any
from uuid import uuid4

import httpx
import pytest
from langchain_core.callbacks import BaseCallbackHandler
from langfuse.api.core.api_error import ApiError
from langfuse.langchain import CallbackHandler

from fakes import Recorder
from mediathek import tracing
from mediathek.answering import ReadEntry, ReadTask
from mediathek.config import Settings
from mediathek.state import Brief, CondensedHit, WorkerTask


class FakeHandler(BaseCallbackHandler):
    pass


def test_no_keys_means_no_callbacks() -> None:
    assert tracing.run_callbacks(Settings()) == []


@pytest.mark.parametrize("key", ["LANGFUSE_PUBLIC_KEY", "LANGFUSE_SECRET_KEY"])
def test_one_key_means_no_callbacks(monkeypatch: pytest.MonkeyPatch, key: str) -> None:
    monkeypatch.setenv(key, "junk")
    assert tracing.run_callbacks(Settings()) == []


def test_both_keys_give_one_handler(monkeypatch: pytest.MonkeyPatch) -> None:
    monkeypatch.setenv("LANGFUSE_PUBLIC_KEY", "pk-junk")
    monkeypatch.setenv("LANGFUSE_SECRET_KEY", "sk-junk")
    monkeypatch.setenv("LANGFUSE_HOST", "https://lf.example")
    fake = FakeHandler()
    seen: list[Settings] = []

    def make(settings: Settings) -> BaseCallbackHandler:
        seen.append(settings)
        return fake

    monkeypatch.setattr(tracing, "_make_handler", make)
    settings = Settings()
    assert tracing.run_callbacks(settings) == [fake]
    assert seen == [settings]
    assert settings.langfuse_host == "https://lf.example"


def test_make_handler_passes_keys_and_host(monkeypatch: pytest.MonkeyPatch) -> None:
    monkeypatch.setenv("LANGFUSE_PUBLIC_KEY", "pk-junk")
    monkeypatch.setenv("LANGFUSE_SECRET_KEY", "sk-junk")
    monkeypatch.setenv("LANGFUSE_HOST", "https://lf.example")
    client_calls: list[dict[str, Any]] = []
    handler_calls: list[dict[str, Any]] = []

    def fake_client(**kwargs: Any) -> None:
        client_calls.append(kwargs)

    def fake_handler(**kwargs: Any) -> FakeHandler:
        handler_calls.append(kwargs)
        return FakeHandler()

    monkeypatch.setattr(tracing, "Langfuse", fake_client)
    monkeypatch.setattr(tracing, "_Handler", fake_handler)
    result = tracing.run_callbacks(Settings())
    assert len(result) == 1
    assert client_calls == [
        {"public_key": "pk-junk", "secret_key": "sk-junk", "base_url": "https://lf.example"}
    ]
    assert handler_calls == [{"public_key": "pk-junk"}]


def test_whitespace_secret_key_means_tracing_off(monkeypatch: pytest.MonkeyPatch) -> None:
    monkeypatch.setenv("LANGFUSE_PUBLIC_KEY", "pk-junk")
    monkeypatch.setenv("LANGFUSE_SECRET_KEY", " ")
    assert tracing.run_callbacks(Settings()) == []


# --- readable runs (§17 B9, AC6) ----------------------------------------------------------

BRIEF = Brief(goal="the goal", terms_de="a", terms_en="b", expected="e")


def read_task() -> ReadTask:
    hit = CondensedHit(
        id="h",
        title="t",
        channel="ZDF",
        broadcast_at="2025-07-01T20:15:00Z",
        duration_s=60,
        url="https://example.invalid/h",
        subtitle_url=None,
        why="w",
    )
    entry = ReadEntry(position=2, brief=1, hit=hit)
    return ReadTask(entry=entry, goal="the reader's goal", question="q")


@pytest.mark.parametrize(
    ("task", "position", "goal"),
    [(WorkerTask(brief=BRIEF, position=3), 3, "the goal"), (read_task(), 2, "the reader's goal")],
)
def test_the_langfuse_handler_gets_position_goal_and_json(
    monkeypatch: pytest.MonkeyPatch, task: Any, position: int, goal: str
) -> None:
    seen: list[tuple[Any, Any]] = []

    def on_start(self: Any, serialized: Any, inputs: Any, **kwargs: Any) -> None:
        seen.append((inputs, kwargs["metadata"]))

    def on_end(self: Any, outputs: Any, **kwargs: Any) -> None:
        seen.append((outputs, None))

    monkeypatch.setattr(CallbackHandler, "on_chain_start", on_start)
    monkeypatch.setattr(CallbackHandler, "on_chain_end", on_end)
    handler = object.__new__(tracing._Handler)  # no client: only the two hooks are called
    metadata = {"langgraph_node": "n"}
    handler.on_chain_start(None, task, run_id=uuid4(), metadata=metadata)
    handler.on_chain_end({"brief": BRIEF, "n": (1, 2)}, run_id=uuid4())
    (inputs, sent), (outputs, _) = seen
    assert sent == {"langgraph_node": "n", "position": position, "goal": goal}
    assert metadata == {"langgraph_node": "n"}  # the caller's dict is not touched
    assert isinstance(inputs, dict)
    json.dumps(inputs)
    assert json.loads(json.dumps(outputs)) == {"brief": BRIEF.model_dump(mode="json"), "n": [1, 2]}


class Boom(Recorder):
    def on_chain_start(self, *args: Any, **kwargs: Any) -> None:
        raise RuntimeError("start")

    def on_chain_end(self, *args: Any, **kwargs: Any) -> None:
        raise RuntimeError("end")


def test_an_error_in_the_handlers_hook_is_dropped() -> None:
    class Broken(tracing.ReadableRuns, Boom):
        pass

    handler = Broken()
    handler.on_chain_start(None, "q", run_id=uuid4())
    handler.on_chain_end({}, run_id=uuid4())


def test_a_value_that_cannot_be_converted_goes_on_untouched() -> None:
    class Kept(tracing.ReadableRuns, Recorder):
        pass

    handler, odd, run = Kept(), object(), uuid4()
    handler.on_chain_start(None, odd, run_id=run)
    handler.on_chain_end(odd, run_id=run)
    assert handler.chain_inputs == [odd]
    assert handler.chain_outputs == {run: odd}


# --- the trace that was not sent (§17 B11, AC7) -------------------------------------------

HOST = "http://localhost:3000"


class Client:
    def __init__(self, outcome: bool | Exception) -> None:
        self.outcome, self.checks = outcome, 0

    def auth_check(self) -> bool:
        self.checks += 1
        if isinstance(self.outcome, Exception):
            raise self.outcome
        return self.outcome


def built(monkeypatch: pytest.MonkeyPatch, client: Client) -> None:
    """Build a handler for the run, as `run_callbacks` does, on a fake client and handler."""
    monkeypatch.setenv("LANGFUSE_PUBLIC_KEY", "pk-junk")
    monkeypatch.setenv("LANGFUSE_SECRET_KEY", "sk-junk")
    monkeypatch.setenv("LANGFUSE_HOST", HOST)
    monkeypatch.setattr(tracing, "Langfuse", lambda **_: client)
    monkeypatch.setattr(tracing, "_Handler", lambda **_: FakeHandler())
    tracing.run_callbacks(Settings())


def test_without_a_run_there_is_no_problem() -> None:
    assert tracing.trace_problem() is None


@pytest.mark.parametrize(
    ("outcome", "reason"),
    [
        (httpx.ConnectError("refused"), "could not be reached"),
        (ApiError(status_code=401), "rejected the keys"),
        (ApiError(status_code=403), "rejected the keys"),
        (ApiError(status_code=500), "could not be reached"),
        (Exception("no project found"), "could not be reached"),
        (False, "could not be reached"),
    ],
)
def test_the_problem_names_the_host_and_the_reason_once(
    monkeypatch: pytest.MonkeyPatch, outcome: bool | Exception, reason: str
) -> None:
    client = Client(outcome)
    built(monkeypatch, client)
    assert tracing.trace_problem() == f"trace not sent: Langfuse at {HOST} {reason}"
    assert tracing.trace_problem() is None
    assert client.checks == 1


def test_a_passing_check_is_no_problem(monkeypatch: pytest.MonkeyPatch) -> None:
    client = Client(True)
    built(monkeypatch, client)
    assert tracing.trace_problem() is None
    assert client.checks == 1
