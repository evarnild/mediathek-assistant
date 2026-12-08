"""The MediathekViewWeb client: HTTP, the on-disk cache, the rate limit and retries.

Adapter (I/O). The pure query building and parsing live in `search.py`. Be a good citizen
(outline): every good response is cached, request starts are at least
`api_min_interval_s` apart, the User-Agent is descriptive and carries no personal data, and
videos are never downloaded.
"""

import contextlib
import hashlib
import json
import os
import threading
import time
import urllib.request
from collections.abc import Callable
from dataclasses import dataclass
from datetime import UTC, datetime
from http.cookiejar import Cookie, CookieJar, CookiePolicy
from pathlib import Path
from types import TracebackType
from typing import Any, Self
from urllib.parse import urlsplit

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
from mediathek.subtitles import (
    MAX_BYTES,
    SubtitleError,
    Subtitles,
    SubtitlesUnavailable,
    parse_ttml,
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


@dataclass(frozen=True)
class _Reply:
    """A final answer: its status, its (possibly cut) body and the attempt that got it."""

    status: int
    body: bytes
    attempt: int


def _read(response: httpx.Response, limit: int | None) -> bytes:
    chunks: list[bytes] = []
    total = 0
    for chunk in response.iter_bytes():
        chunks.append(chunk)
        total += len(chunk)
        if limit is not None and total > limit:
            break
    body = b"".join(chunks)
    return body if limit is None else body[: limit + 1]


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


def _check_url(url: str) -> None:
    """Only a plain `https` URL with a host and no credentials is fetched."""
    try:
        parts = urlsplit(url)
        usable = (
            parts.scheme.lower() == "https"
            and bool(parts.hostname)
            and parts.username is None
            and parts.password is None
        )
        _ = parts.port  # raises ValueError for a malformed port
    except ValueError:
        usable = False
    if not usable:
        raise SubtitleError(f"not a plain https URL: {url}")


def _read_subtitles(path: Path, url: str) -> Subtitles | None:
    """The cached subtitles, or None: an unreadable or no longer parsable entry is a miss."""
    try:
        result = parse_ttml(path.read_bytes())
    except (OSError, SubtitleError):
        return None
    return Subtitles(url=url, cues=result.cues, dropped=result.dropped, from_cache=True)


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
        self._subtitles_dir = settings.cache_dir / "subtitles"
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

    def subtitles(self, url: str, *, refresh: bool = False) -> Subtitles:
        """The subtitles at an `https` URL as timestamped cues, from the cache unless `refresh`.

        Interpretation (spec): "at most one request per second" is read per client, whichever
        host, so this goes through the same limiter as `search` (stricter than per host).
        Redirects are not followed, and the body is read only up to the size cap. HTTP 404
        and 410 leave a `.missing` marker and raise `SubtitlesUnavailable`; any other failure
        is not cached.
        """
        _check_url(url)
        xml_path = self.subtitle_cache_file(url)
        missing_path = xml_path.with_suffix(".missing")
        if not refresh:
            if missing_path.exists():
                raise SubtitlesUnavailable(url)
            cached = _read_subtitles(xml_path, url)
            if cached is not None:
                return cached
        try:
            # Identity encoding: a compressed body could expand far past the cap in one chunk.
            reply = self._request(
                "GET", url, limit=MAX_BYTES, headers={"Accept-Encoding": "identity"}
            )
        except httpx.InvalidURL as error:
            raise SubtitleError(f"not a usable URL: {url}") from error
        if reply.status in (404, 410):
            self._write_atomic(missing_path, datetime.now(UTC).isoformat())
            raise SubtitlesUnavailable(url)
        if not 200 <= reply.status < 300:
            raise RequestFailed(reply.attempt, f"HTTP {reply.status}")
        result = parse_ttml(reply.body)  # refuses an oversized or hostile body: nothing cached
        self._write_atomic(xml_path, reply.body)  # only a body that parsed is cached
        with contextlib.suppress(OSError):
            missing_path.unlink(missing_ok=True)
        return Subtitles(url=url, cues=result.cues, dropped=result.dropped, from_cache=False)

    def subtitle_cache_file(self, url: str) -> Path:
        """Where the subtitles of `url` are cached (its `.missing` marker sits beside it)."""
        name = hashlib.sha256(url.encode("utf-8")).hexdigest()
        return self._subtitles_dir / f"{name}.xml"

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
        self._write_atomic(
            self._cache_dir / f"{key}.json", json.dumps(entry, ensure_ascii=False, indent=2)
        )

    @staticmethod
    def _write_atomic(target: Path, data: str | bytes) -> None:
        """Write `data` to `target`: a temporary file in the same folder, then a rename.

        Best effort (spec B9): on failure the temporary file is removed and nothing is
        written; the caller still has its answer.
        """
        temporary = Path(f"{target}.{os.getpid()}.{threading.get_ident()}.tmp")
        try:
            target.parent.mkdir(parents=True, exist_ok=True)
            if isinstance(data, str):
                temporary.write_text(data, encoding="utf-8")
            else:
                temporary.write_bytes(data)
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
        """POST the body; return the decoded JSON."""
        reply = self._request("POST", ENDPOINT, content=json.dumps(body))
        if reply.status >= 400 or reply.status < 200:
            raise RequestFailed(reply.attempt, f"HTTP {reply.status}")
        try:
            return json.loads(reply.body)
        except ValueError as error:
            raise MalformedResponse("response body is not JSON") from error

    def _request(self, method: str, url: str, *, limit: int | None = None, **kwargs: Any) -> _Reply:
        """Send one request with up to MAX_ATTEMPTS attempts (timeouts, connection errors, a
        body that cannot be decoded, 429 and 5xx are retried with backoff; spec B6) and return
        the first other answer, whatever its status. The body is read as a stream, at most
        `limit + 1` bytes of it when `limit` is set, so a response larger than the limit is
        detectable and never fully downloaded."""
        cause = ""
        for attempt in range(1, MAX_ATTEMPTS + 1):
            if attempt > 1:
                # Outside the lock, so other threads are not held up; each attempt still
                # passes the limiter below.
                self._sleep(2 ** (attempt - 1))
            self._wait_turn()
            try:
                with self._http.stream(method, url, **kwargs) as response:
                    if _retryable(response.status_code):
                        cause = f"HTTP {response.status_code}"
                        continue
                    return _Reply(response.status_code, _read(response, limit), attempt)
            except (httpx.TransportError, httpx.DecodingError) as error:
                cause = f"{type(error).__name__}: {error}"
        raise RequestFailed(MAX_ATTEMPTS, cause)
