from typing import Any

import pytest
from langchain_core.callbacks import BaseCallbackHandler

from mediathek import tracing
from mediathek.config import Settings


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
    monkeypatch.setattr(tracing, "CallbackHandler", fake_handler)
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
