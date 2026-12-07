"""The MediathekViewWeb client: HTTP, the on-disk cache, the rate limit and retries.

Adapter (I/O). The pure query building and parsing live in `search.py`. Be a good citizen
(outline): every good response is cached, request starts are at least
`api_min_interval_s` apart, the User-Agent is descriptive and carries no personal data, and
videos are never downloaded.
"""

import contextlib
import json
import os
import threading
import time
import urllib.request
from collections.abc import Callable
from datetime import UTC, datetime
from http.cookiejar import Cookie, CookieJar, CookiePolicy
from pathlib import Path
from types import TracebackType
from typing import Any, Self

import httpx

from mediathek.config import Settings
from mediathek.search import (
    MalformedResponse,
    MediathekError,
    SearchQuery,
    SearchResult,
    build_request,
    cache_key,
    parse_response,
)

ENDPOINT = "https://mediathekviewweb.de/api/query"
MAX_ATTEMPTS = 3


class RequestFailed(MediathekError):
    """The service could not be reached or refused the request."""

    def __init__(self, attempts: int, cause: str) -> None:
        self.attempts = attempts
        self.cause = cause
        noun = "attempt" if attempts == 1 else "attempts"
        super().__init__(f"request failed after {attempts} {noun}: {cause}")


class _NoCookies(CookiePolicy):
    """A cookie policy that stores nothing and returns nothing: the client sends no cookies."""

    netscape = True
    rfc2965 = False
    hide_cookie2 = False

    def set_ok(self, cookie: Cookie, request: urllib.request.Request) -> bool:
        return False

    def return_ok(self, cookie: Cookie, request: urllib.request.Request) -> bool:
        return False

    def domain_return_ok(self, domain: str, request: urllib.request.Request) -> bool:
        return False

    def path_return_ok(self, path: str, request: urllib.request.Request) -> bool:
        return False


def _retryable(status: int) -> bool:
    return status == 429 or status >= 500


class MediathekClient:
    """Search MediathekViewWeb with a disk cache. Safe to share across threads.

    `transport`, `clock` and `sleep` exist for tests: a mock transport, a fake clock and a
    sleep that advances it.
    """

    def __init__(
        self,
        settings: Settings,
        *,
        transport: httpx.BaseTransport | None = None,
        clock: Callable[[], float] = time.monotonic,
        sleep: Callable[[float], None] = time.sleep,
    ) -> None:
        self._interval = settings.api_min_interval_s
        self._cache_dir = settings.cache_dir / "mediathekviewweb"
        self._clock = clock
        self._sleep = sleep
        self._lock = threading.Lock()
        self._last_start: float | None = None
        self._http = httpx.Client(
            transport=transport,
            cookies=CookieJar(policy=_NoCookies()),
            timeout=settings.http_timeout_s,
            headers={"User-Agent": settings.user_agent, "Content-Type": "text/plain"},
        )

    def close(self) -> None:
        self._http.close()

    def __enter__(self) -> Self:
        return self

    def __exit__(
        self,
        exc_type: type[BaseException] | None,
        exc: BaseException | None,
        traceback: TracebackType | None,
    ) -> None:
        self.close()

    def search(self, query: SearchQuery, *, refresh: bool = False) -> SearchResult:
        """The cached result when there is one (unless `refresh`), else a fetched one."""
        body = build_request(query)
        key = cache_key(body)
        if not refresh:
            cached = self._read_cache(key, body, query)
            if cached is not None:
                return cached
        raw = self._fetch(body)
        result = parse_response(raw, query, from_cache=False)
        self._store(key, body, raw)  # only a response that parsed is cached
        return result

    def fetch_raw(self, query: SearchQuery) -> Any:
        """The service's raw JSON for the query, bypassing the cache.

        For `tools/record_fixtures.py`: same limiter, headers and retries as `search`.
        """
        return self._fetch(build_request(query))

    # -- the cache --------------------------------------------------------------------

    def _read_cache(
        self, key: str, body: dict[str, Any], query: SearchQuery
    ) -> SearchResult | None:
        """A hit from the cache, or None. An unreadable or stale entry is a miss."""
        try:
            entry = json.loads((self._cache_dir / f"{key}.json").read_text(encoding="utf-8"))
            if entry["request"] != body:
                return None
            return parse_response(entry["response"], query, from_cache=True)
        except (OSError, ValueError, KeyError, TypeError, MediathekError):
            return None

    def _store(self, key: str, body: dict[str, Any], raw: Any) -> None:
        """Write the entry atomically: a temporary file in the same folder, then a rename.

        Best effort (spec B9): when the write or the rename fails, the temporary file is
        removed and the entry is simply not written; the caller still has its answer.
        """
        entry = {
            "request": body,
            "fetched_at": datetime.now(UTC).isoformat(),
            "response": raw,
        }
        target = self._cache_dir / f"{key}.json"
        temporary = Path(f"{target}.{os.getpid()}.{threading.get_ident()}.tmp")
        try:
            self._cache_dir.mkdir(parents=True, exist_ok=True)
            temporary.write_text(json.dumps(entry, ensure_ascii=False, indent=2), encoding="utf-8")
            os.replace(temporary, target)
        except OSError:
            with contextlib.suppress(OSError):
                temporary.unlink(missing_ok=True)

    # -- the service ------------------------------------------------------------------

    def _wait_turn(self) -> None:
        """Block until a request may start, then record its start; one lock for both.

        Interpretation (spec): "at most one request per second" is a minimum spacing between
        request starts per client, retries included. Cache hits never come here.
        """
        with self._lock:
            if self._last_start is not None:
                remaining = self._last_start + self._interval - self._clock()
                if remaining > 0:
                    self._sleep(remaining)
            self._last_start = self._clock()

    def _fetch(self, body: dict[str, Any]) -> Any:
        """POST the body, with up to MAX_ATTEMPTS attempts; return the decoded JSON."""
        payload = json.dumps(body)
        cause = ""
        for attempt in range(1, MAX_ATTEMPTS + 1):
            if attempt > 1:
                # Outside the lock, so other threads are not held up; each attempt still
                # passes the limiter below.
                self._sleep(2 ** (attempt - 1))
            self._wait_turn()
            try:
                response = self._http.post(ENDPOINT, content=payload)
            except httpx.TransportError as error:
                cause = f"{type(error).__name__}: {error}"
                continue
            if _retryable(response.status_code):
                cause = f"HTTP {response.status_code}"
                continue
            if response.status_code >= 400 or response.status_code < 200:
                raise RequestFailed(attempt, f"HTTP {response.status_code}")
            try:
                return response.json()
            except ValueError as error:
                raise MalformedResponse("response body is not JSON") from error
        raise RequestFailed(MAX_ATTEMPTS, cause)
