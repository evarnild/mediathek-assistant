import os
from collections.abc import Iterator
from pathlib import Path
from typing import Any

import httpx
import pytest

from harness import FakeClock, Handler, Harness, MockClientFactory
from mediathek import tracing
from mediathek.api import MediathekClient
from mediathek.config import Settings


@pytest.fixture(autouse=True)
def isolated_environment(monkeypatch: pytest.MonkeyPatch, tmp_path: Path) -> None:
    """No developer environment or `.env` reaches a test."""
    for name in list(os.environ):
        if name.startswith(("MEDIATHEK_", "ANTHROPIC_", "LANGFUSE_", "LANGSMITH_", "LANGCHAIN_")):
            monkeypatch.delenv(name)
    monkeypatch.chdir(tmp_path)
    monkeypatch.setattr(tracing, "_built", None)  # no earlier test's client is checked


@pytest.fixture
def mock_client(tmp_path: Path) -> Iterator[MockClientFactory]:
    """Build a MediathekClient whose every request goes to `handler`; nothing is networked."""
    made: list[MediathekClient] = []

    def make(handler: Handler, **settings: Any) -> Harness:
        clock = FakeClock()
        cache_root = tmp_path / "cache"
        requests: list[httpx.Request] = []
        starts: list[float] = []

        def recording(request: httpx.Request) -> httpx.Response:
            requests.append(request)
            starts.append(clock.now())
            return handler(request)

        client = MediathekClient(
            Settings(cache_dir=cache_root, **settings),
            transport=httpx.MockTransport(recording),
            clock=clock.now,
            sleep=clock.sleep,
        )
        made.append(client)
        return Harness(client, clock, cache_root / "mediathekviewweb", requests, starts)

    yield make
    for client in made:
        client.close()
