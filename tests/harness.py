"""Test doubles for the MediathekViewWeb client: a fake clock and a mock-transport harness."""

import threading
from collections.abc import Callable
from dataclasses import dataclass
from pathlib import Path

import httpx

from mediathek.api import MediathekClient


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


Handler = Callable[[httpx.Request], httpx.Response]
MockClientFactory = Callable[..., Harness]
