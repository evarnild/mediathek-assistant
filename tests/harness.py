"""Test doubles for the MediathekViewWeb client: a fake clock, a mock-transport harness and
the recorded fixtures."""

import json
import threading
from collections.abc import Callable
from dataclasses import dataclass
from pathlib import Path
from typing import Any

import httpx

from mediathek.api import MediathekClient

FIXTURES = Path(__file__).parent / "fixtures" / "mediathekviewweb"
SUBTITLES = Path(__file__).parent / "fixtures" / "subtitles"


def fixture_document(name: str) -> dict[str, Any]:
    """A recorded fixture: `{"request": ..., "response": ...}`."""
    data: dict[str, Any] = json.loads((FIXTURES / name).read_text(encoding="utf-8"))
    return data


def fixture_response(name: str) -> dict[str, Any]:
    """A recorded fixture's service response."""
    response: dict[str, Any] = fixture_document(name)["response"]
    return response


class FakeClock:
    """A clock that only moves when told to or when `sleep` is called; sleeps are recorded."""

    def __init__(self) -> None:
        self._lock = threading.Lock()
        self._now = 0.0
        self.sleeps: list[float] = []

    def now(self) -> float:
        with self._lock:
            return self._now

    def advance(self, seconds: float) -> None:
        with self._lock:
            self._now += seconds

    def sleep(self, seconds: float) -> None:
        with self._lock:
            self.sleeps.append(seconds)
            self._now += seconds


@dataclass
class Harness:
    """A client on a mock transport, a fake clock and a temporary cache."""

    client: MediathekClient
    clock: FakeClock
    cache_dir: Path
    requests: list[httpx.Request]
    starts: list[float]

    @property
    def calls(self) -> int:
        return len(self.requests)

    def cache_files(self) -> list[Path]:
        return sorted(self.cache_dir.glob("*.json")) if self.cache_dir.exists() else []

    @property
    def subtitle_dir(self) -> Path:
        return self.cache_dir.parent / "subtitles"

    def subtitle_files(self, pattern: str = "*") -> list[Path]:
        folder = self.subtitle_dir
        return sorted(folder.glob(pattern)) if folder.exists() else []


Handler = Callable[[httpx.Request], httpx.Response]
MockClientFactory = Callable[..., Harness]
