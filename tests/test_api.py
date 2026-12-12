import hashlib
import itertools
import json
import threading
import time
from collections.abc import Iterator
from datetime import date
from pathlib import Path
from typing import Any

import httpx
import pytest

from harness import SUBTITLES, FakeClock, MockClientFactory, fixture_response
from mediathek.api import ENDPOINT, MediathekClient, RequestFailed
from mediathek.config import Settings
from mediathek.search import (
    MalformedResponse,
    MediathekError,
    SearchQuery,
    ServiceError,
    build_request,
)
from mediathek.subtitles import MAX_BYTES, SubtitleError, SubtitlesUnavailable

HITS = fixture_response("hits_hitzewelle_zdf.json")
QUERY = SearchQuery(terms="hitzewelle", channel="zdf", size=3)
OTHER = SearchQuery(terms="hitze", size=3)


def ok(request: httpx.Request) -> httpx.Response:
    return httpx.Response(200, json=HITS)


def test_fetch_then_cache(mock_client: MockClientFactory) -> None:
    h = mock_client(ok)
    first = h.client.search(QUERY)
    assert (h.calls, first.from_cache, len(first.hits), first.total) == (1, False, 2, 167)
    files = h.cache_files()
    assert len(files) == 1
    entry = json.loads(files[0].read_text(encoding="utf-8"))
    assert set(entry) == {"request", "fetched_at", "response"}
    assert entry["request"]["queries"][1] == {"fields": ["channel"], "query": "zdf"}
    assert entry["fetched_at"].endswith("+00:00")
    assert entry["response"] == HITS
    second = h.client.search(QUERY)
    assert (h.calls, second.from_cache) == (1, True)
    assert second.hits == first.hits
    assert len(h.cache_files()) == 1
    assert list(h.cache_dir.glob("*.tmp")) == []


def test_distinct_queries_have_distinct_files(mock_client: MockClientFactory) -> None:
    h = mock_client(ok)
    h.client.search(QUERY)
    h.client.search(OTHER)
    assert len(h.cache_files()) == 2


def test_cached_result_applies_since_without_a_request(mock_client: MockClientFactory) -> None:
    h = mock_client(ok)
    h.client.search(QUERY)
    result = h.client.search(QUERY.model_copy(update={"since": date(2026, 12, 6)}))
    assert (h.calls, result.from_cache, len(result.hits), result.filtered_out) == (1, True, 0, 2)
    assert result.other_channel == 1


def test_refresh_refetches(mock_client: MockClientFactory) -> None:
    bodies = iter(
        [HITS, {"result": {"results": [], "queryInfo": {"totalResults": 0}}, "err": None}]
    )
    h = mock_client(lambda request: httpx.Response(200, json=next(bodies)))
    h.client.search(QUERY)
    path = h.cache_files()[0]
    before = path.read_text(encoding="utf-8")
    result = h.client.search(QUERY, refresh=True)
    assert (h.calls, result.from_cache, result.hits) == (2, False, ())
    assert path.read_text(encoding="utf-8") != before
    assert json.loads(path.read_text(encoding="utf-8"))["response"]["result"]["results"] == []
    assert h.cache_files() == [path]


def corrupt_contents() -> list[Any]:
    """Entry texts that must read as a miss; the structured ones are built from real parts."""
    other = {"request": build_request(OTHER), "fetched_at": "x", "response": HITS}
    mismatched = {"request": build_request(QUERY), "fetched_at": "x"}
    return [
        pytest.param("{not json", id="not-json"),
        pytest.param("", id="empty"),
        pytest.param("[]", id="list"),
        pytest.param('{"request": {}}', id="no-response"),
        pytest.param('{"request": null, "response": null}', id="nulls"),
        pytest.param("{}", id="empty-object"),
        pytest.param(json.dumps(other), id="valid-response-for-another-request"),
        pytest.param(
            json.dumps({**mismatched, "response": fixture_response("service_error.json")}),
            id="matching-request-holding-a-service-error",
        ),
    ]


@pytest.mark.parametrize("content", corrupt_contents())
def test_corrupt_cache_is_a_miss(mock_client: MockClientFactory, content: str) -> None:
    h = mock_client(ok)
    h.client.search(QUERY)
    path = h.cache_files()[0]
    path.write_text(content, encoding="utf-8")
    result = h.client.search(QUERY)
    assert (h.calls, result.from_cache) == (2, False)
    assert json.loads(path.read_text(encoding="utf-8"))["response"] == HITS


def test_unreadable_cache_entry_is_a_miss(mock_client: MockClientFactory) -> None:
    h = mock_client(ok)
    h.client.search(QUERY)
    path = h.cache_files()[0]
    path.unlink()
    path.mkdir()  # reading a directory raises OSError; so does writing over it
    result = h.client.search(QUERY)  # the miss refetches; the failed write is not fatal
    assert (h.calls, result.from_cache, len(result.hits)) == (2, False, 2)
    assert list(h.cache_dir.glob("*.tmp")) == []


def test_failed_rename_is_not_fatal(
    mock_client: MockClientFactory, monkeypatch: pytest.MonkeyPatch
) -> None:
    h = mock_client(ok)

    def refuse(source: Any, target: Any) -> None:
        raise PermissionError("[WinError 5] Access is denied")

    monkeypatch.setattr("mediathek.api.os.replace", refuse)
    result = h.client.search(QUERY)
    assert (h.calls, result.from_cache, len(result.hits)) == (1, False, 2)
    assert list(h.cache_dir.glob("*")) == []  # no entry, no .tmp left behind


def test_uncreatable_cache_folder_is_not_fatal(mock_client: MockClientFactory) -> None:
    h = mock_client(ok)
    h.cache_dir.parent.write_text("a file where the cache folder should go", encoding="utf-8")
    result = h.client.search(QUERY)  # mkdir raises; the answer still comes back
    assert (h.calls, result.from_cache, len(result.hits)) == (1, False, 2)
    assert h.cache_dir.parent.is_file()
    assert list(h.cache_dir.parent.parent.rglob("*.tmp")) == []


def test_write_failing_part_way_leaves_the_old_entry(
    mock_client: MockClientFactory, monkeypatch: pytest.MonkeyPatch
) -> None:
    h = mock_client(ok)
    h.client.search(QUERY)
    path = h.cache_files()[0]
    before = path.read_text(encoding="utf-8")
    real_write_text = Path.write_text

    def fail_halfway(self: Path, data: str, *args: Any, **kwargs: Any) -> int:
        real_write_text(self, data[: len(data) // 2], *args, **kwargs)
        raise OSError("disk full")

    monkeypatch.setattr(Path, "write_text", fail_halfway)
    result = h.client.search(QUERY, refresh=True)
    monkeypatch.undo()
    assert (h.calls, result.from_cache) == (2, False)
    assert path.read_text(encoding="utf-8") == before
    assert json.loads(before)["response"] == HITS
    assert h.cache_files() == [path]
    assert list(h.cache_dir.glob("*.tmp")) == []


def test_service_error_not_cached(mock_client: MockClientFactory) -> None:
    err = fixture_response("service_error.json")
    h = mock_client(lambda request: httpx.Response(200, json=err))
    with pytest.raises(ServiceError) as info:
        h.client.search(QUERY)
    assert info.value.messages == ["Query syntax error: unexpected token"]
    assert (h.calls, h.cache_files()) == (1, [])


def test_malformed_not_cached_not_retried(mock_client: MockClientFactory) -> None:
    bad = fixture_response("malformed.json")
    h = mock_client(lambda request: httpx.Response(200, json=bad))
    with pytest.raises(MalformedResponse):
        h.client.search(QUERY)
    assert (h.calls, h.cache_files()) == (1, [])


def test_non_json_body_is_malformed(mock_client: MockClientFactory) -> None:
    h = mock_client(lambda request: httpx.Response(200, text="<html>nope</html>"))
    with pytest.raises(MalformedResponse):
        h.client.search(QUERY)
    assert (h.calls, h.clock.sleeps, h.cache_files()) == (1, [], [])


def test_headers_and_timeout(mock_client: MockClientFactory) -> None:
    h = mock_client(ok, user_agent="test-agent/9", http_timeout_s=7.5)
    h.client.search(QUERY)
    request = h.requests[0]
    assert str(request.url) == ENDPOINT == "https://mediathekviewweb.de/api/query"
    assert request.method == "POST"
    assert request.headers["User-Agent"] == "test-agent/9"
    assert request.headers["Content-Type"] == "text/plain"
    assert request.extensions["timeout"] == {"connect": 7.5, "read": 7.5, "write": 7.5, "pool": 7.5}
    assert "cookie" not in request.headers
    assert "authorization" not in request.headers
    body = json.loads(request.content)
    assert body["queries"][0] == {
        "fields": ["title", "topic", "description"],
        "query": "hitzewelle",
    }
    assert (body["size"], body["sortBy"], body["future"]) == (3, "timestamp", False)


def test_default_user_agent_comes_from_settings(mock_client: MockClientFactory) -> None:
    h = mock_client(ok)
    h.client.search(QUERY)
    assert h.requests[0].headers["User-Agent"] == Settings().user_agent


# -- rate limit -----------------------------------------------------------------------


def test_spacing_sleeps_exactly(mock_client: MockClientFactory) -> None:
    h = mock_client(ok)
    h.client.search(QUERY)
    assert h.clock.sleeps == []  # the first request has nothing to wait for
    h.clock.advance(0.3)
    h.client.search(OTHER)
    assert h.clock.sleeps == pytest.approx([0.7])
    assert h.starts == pytest.approx([0.0, 1.0])


def test_no_sleep_when_enough_time_passed(mock_client: MockClientFactory) -> None:
    h = mock_client(ok)
    h.client.search(QUERY)
    h.clock.advance(1.0)
    h.client.search(OTHER)
    assert h.clock.sleeps == []


def test_cache_hit_does_not_count(mock_client: MockClientFactory) -> None:
    h = mock_client(ok)
    h.client.search(QUERY)
    h.clock.advance(0.3)
    hit = h.client.search(QUERY)
    assert (hit.from_cache, h.clock.sleeps) == (True, [])
    h.client.search(OTHER)
    # Measured from the one real request at t=0, so 0.7 s, not a full second.
    assert h.clock.sleeps == pytest.approx([0.7])


def test_interval_comes_from_settings(mock_client: MockClientFactory) -> None:
    h = mock_client(ok, api_min_interval_s=2.5)
    h.client.search(QUERY)
    h.client.search(OTHER)
    assert h.clock.sleeps == pytest.approx([2.5])


class ThreadedRig:
    """A client for thread tests: a fake clock whose sleep yields to other threads.

    The fake `sleep` also really sleeps a moment, so without the limiter's lock the threads
    interleave. A request's start is the clock value its thread read last, which is where
    the limiter sets `_last_start` (the transport handler runs after the lock is released).
    """

    def __init__(self, tmp_path: Path, handler: Any, interval: float = 1.0) -> None:
        self.clock = FakeClock()
        self.starts: list[float] = []
        self.backoff_started = threading.Event()
        self.release_backoff = threading.Event()
        self.hold_backoff = False
        self._seen = threading.local()
        self._record = threading.Lock()
        self._handler = handler
        self.client = MediathekClient(
            Settings(cache_dir=tmp_path / "cache", api_min_interval_s=interval),
            transport=httpx.MockTransport(self._transport),
            clock=self._read_clock,
            sleep=self._sleep,
        )

    def _read_clock(self) -> float:
        now = self.clock.now()
        self._seen.last = now
        return now

    def _sleep(self, seconds: float) -> None:
        if self.hold_backoff and seconds >= 2:  # a retry backoff, not a spacing wait
            self.backoff_started.set()
            self.release_backoff.wait(timeout=10)
        self.clock.sleep(seconds)
        time.sleep(0.01)

    def _transport(self, request: httpx.Request) -> httpx.Response:
        with self._record:
            self.starts.append(self._seen.last)
        response: httpx.Response = self._handler(request)
        return response


def test_threads_are_spaced(tmp_path: Path) -> None:
    rig = ThreadedRig(tmp_path, ok)
    start = threading.Barrier(4)
    errors: list[BaseException] = []

    def work(index: int) -> None:
        try:
            start.wait()
            rig.client.search(SearchQuery(terms=f"term{index}"))
        except BaseException as error:
            errors.append(error)

    threads = [threading.Thread(target=work, args=(i,)) for i in range(4)]
    for thread in threads:
        thread.start()
    for thread in threads:
        thread.join(timeout=10)
    rig.client.close()
    assert errors == []
    assert len(rig.starts) == 4
    starts = sorted(rig.starts)
    gaps = [later - earlier for earlier, later in itertools.pairwise(starts)]
    assert all(gap >= 1.0 - 1e-9 for gap in gaps), starts


def test_backoff_does_not_hold_up_other_threads(tmp_path: Path) -> None:
    calls: list[str] = []

    def handler(request: httpx.Request) -> httpx.Response:
        slow = b"slow" in request.content
        calls.append("slow" if slow else "fast")
        if slow and calls.count("slow") == 1:
            return httpx.Response(503)
        return httpx.Response(200, json=HITS)

    rig = ThreadedRig(tmp_path, handler)
    rig.hold_backoff = True
    slow = threading.Thread(target=rig.client.search, args=(SearchQuery(terms="slow"),))
    fast = threading.Thread(target=rig.client.search, args=(SearchQuery(terms="fast"),))
    slow.start()
    assert rig.backoff_started.wait(timeout=10)  # the slow thread is now in its 2 s backoff
    fast.start()
    fast.join(timeout=2)
    finished_during_backoff = not fast.is_alive()
    rig.release_backoff.set()
    slow.join(timeout=10)
    fast.join(timeout=10)
    rig.client.close()
    assert finished_during_backoff
    assert calls == ["slow", "fast", "slow"]


def test_no_cookies_are_stored_or_sent(tmp_path: Path) -> None:
    seen: list[str | None] = []

    def handler(request: httpx.Request) -> httpx.Response:
        seen.append(request.headers.get("cookie"))
        return httpx.Response(200, json=HITS, headers={"Set-Cookie": "lb=node7; Path=/"})

    with MediathekClient(
        Settings(cache_dir=tmp_path, api_min_interval_s=1.0),
        transport=httpx.MockTransport(handler),
        clock=FakeClock().now,
        sleep=lambda seconds: None,
    ) as client:
        client.search(QUERY)
        client.search(OTHER)
        client.fetch_raw(QUERY)
    assert seen == [None, None, None]


# -- retries --------------------------------------------------------------------------


def sequence(*steps: httpx.Response | Exception) -> Any:
    remaining = list(steps)

    def handler(request: httpx.Request) -> httpx.Response:
        step = remaining.pop(0)
        if isinstance(step, Exception):
            raise step
        return step

    return handler


def test_retry_timeout_then_success(mock_client: MockClientFactory) -> None:
    h = mock_client(sequence(httpx.ReadTimeout("slow"), httpx.Response(200, json=HITS)))
    result = h.client.search(QUERY)
    assert (h.calls, len(result.hits), h.clock.sleeps) == (2, 2, [2])
    assert len(h.cache_files()) == 1


def test_retry_connection_error_then_success(mock_client: MockClientFactory) -> None:
    h = mock_client(sequence(httpx.ConnectError("down"), httpx.Response(200, json=HITS)))
    h.client.search(QUERY)
    assert (h.calls, h.clock.sleeps) == (2, [2])


@pytest.mark.parametrize("status", [429, 500, 503])
def test_retry_status_then_success(mock_client: MockClientFactory, status: int) -> None:
    h = mock_client(sequence(httpx.Response(status), httpx.Response(200, json=HITS)))
    h.client.search(QUERY)
    assert (h.calls, h.clock.sleeps) == (2, [2])


def test_retry_three_503s_fail(mock_client: MockClientFactory) -> None:
    h = mock_client(lambda request: httpx.Response(503))
    with pytest.raises(RequestFailed) as info:
        h.client.search(QUERY)
    assert (h.calls, h.clock.sleeps) == (3, [2, 4])
    assert info.value.attempts == 3
    assert "503" in info.value.cause
    assert "3 attempts" in str(info.value)
    assert isinstance(info.value, MediathekError)
    assert h.cache_files() == []


def test_retry_timeouts_fail_and_name_the_cause(mock_client: MockClientFactory) -> None:
    h = mock_client(lambda request: (_ for _ in ()).throw(httpx.ReadTimeout("slow")))
    with pytest.raises(RequestFailed) as info:
        h.client.search(QUERY)
    assert h.calls == 3
    assert "ReadTimeout" in info.value.cause


def test_retries_stay_under_the_rate_limit(mock_client: MockClientFactory) -> None:
    h = mock_client(lambda request: httpx.Response(503), api_min_interval_s=5.0)
    with pytest.raises(RequestFailed):
        h.client.search(QUERY)
    # backoff 2, wait 3 more; backoff 4, wait 1 more: starts are 5 s apart.
    assert h.clock.sleeps == pytest.approx([2, 3, 4, 1])
    assert h.starts == pytest.approx([0.0, 5.0, 10.0])


def test_no_retry_on_404(mock_client: MockClientFactory) -> None:
    h = mock_client(lambda request: httpx.Response(404))
    with pytest.raises(RequestFailed) as info:
        h.client.search(QUERY)
    assert (h.calls, h.clock.sleeps, info.value.attempts) == (1, [], 1)
    assert "404" in info.value.cause


def test_no_retry_on_service_error(mock_client: MockClientFactory) -> None:
    err = fixture_response("service_error.json")
    h = mock_client(lambda request: httpx.Response(200, json=err))
    with pytest.raises(ServiceError):
        h.client.search(QUERY)
    assert (h.calls, h.clock.sleeps) == (1, [])


# -- fetch_raw and lifecycle ----------------------------------------------------------


def test_fetch_raw_bypasses_the_cache(mock_client: MockClientFactory) -> None:
    h = mock_client(ok)
    assert h.client.fetch_raw(QUERY) == HITS
    assert h.client.fetch_raw(QUERY) == HITS
    assert (h.calls, h.cache_files()) == (2, [])
    assert h.clock.sleeps == pytest.approx([1.0])
    assert h.requests[0].headers["Content-Type"] == "text/plain"


def test_context_manager_closes(tmp_path: Path) -> None:
    transport = httpx.MockTransport(ok)
    with MediathekClient(Settings(cache_dir=tmp_path), transport=transport) as client:
        assert client.search(QUERY).from_cache is False
    with pytest.raises(RuntimeError):
        client.search(OTHER)


# -- subtitles (spec B6-B8, AC5, AC6) -------------------------------------------------

SUBTITLE_URL = "https://utstreaming.example/mtt/F1055451_hoh_deu.xml"
TTML = SUBTITLES / "zdf_ebu_tt_d.xml"
TTML_BYTES = TTML.read_bytes()


def ttml_ok(request: httpx.Request) -> httpx.Response:
    return httpx.Response(200, content=TTML_BYTES, headers={"Content-Type": "application/xml"})


def digest(url: str) -> str:
    return hashlib.sha256(url.encode("utf-8")).hexdigest()


def test_subtitles_fetch_then_cache(mock_client: MockClientFactory) -> None:
    h = mock_client(ttml_ok)
    first = h.client.subtitles(SUBTITLE_URL)
    assert (h.calls, first.from_cache, len(first.cues), first.dropped) == (1, False, 20, 0)
    assert first.url == SUBTITLE_URL
    assert first.cues[0].text == "* Abenteuerliche Musik *"
    request = h.requests[0]
    assert (request.method, str(request.url)) == ("GET", SUBTITLE_URL)
    assert request.headers["user-agent"] == Settings().user_agent
    assert request.headers["accept-encoding"] == "identity"  # no decompression bomb
    assert "cookie" not in request.headers
    path = h.subtitle_dir / f"{digest(SUBTITLE_URL)}.xml"
    assert h.subtitle_files() == [path]  # no .tmp, no marker
    assert path.read_bytes() == TTML_BYTES
    assert h.cache_files() == []  # the search cache folder is a different one
    second = h.client.subtitles(SUBTITLE_URL)
    assert (h.calls, second.from_cache) == (1, True)
    assert second.cues == first.cues


def test_subtitles_no_cookie_even_after_set_cookie(tmp_path: Path) -> None:
    seen: list[str | None] = []

    def handler(request: httpx.Request) -> httpx.Response:
        seen.append(request.headers.get("cookie"))
        return httpx.Response(200, content=TTML_BYTES, headers={"Set-Cookie": "lb=node7; Path=/"})

    with MediathekClient(
        Settings(cache_dir=tmp_path),
        transport=httpx.MockTransport(handler),
        clock=FakeClock().now,
        sleep=lambda seconds: None,
    ) as client:
        client.subtitles(SUBTITLE_URL)
        client.subtitles(SUBTITLE_URL + "?2")
    assert seen == [None, None]


def test_subtitles_refresh_refetches(mock_client: MockClientFactory) -> None:
    h = mock_client(ttml_ok)
    h.client.subtitles(SUBTITLE_URL)
    again = h.client.subtitles(SUBTITLE_URL, refresh=True)
    assert (h.calls, again.from_cache) == (2, False)
    assert len(h.subtitle_files()) == 1


def test_corrupt_cached_file_is_refetched(mock_client: MockClientFactory) -> None:
    h = mock_client(ttml_ok)
    h.client.subtitles(SUBTITLE_URL)
    path = h.subtitle_files("*.xml")[0]
    path.write_bytes(b"this is not xml")
    result = h.client.subtitles(SUBTITLE_URL)
    assert (h.calls, result.from_cache, len(result.cues)) == (2, False, 20)
    assert path.read_bytes() == TTML_BYTES  # overwritten


@pytest.mark.parametrize(
    "url",
    [
        "http://example.org/a.xml",
        "file:///etc/passwd",
        "ftp://example.org/a.xml",
        "HTTP://example.org/a.xml",
        "//example.org/a.xml",
        "example.org/a.xml",
        "https:///a.xml",
        "https://user:secret@example.org/a.xml",
        "https://user@example.org/a.xml",
        "https://example.org:notaport/a.xml",
        "",
    ],
)
def test_subtitles_refuse_other_urls_without_a_request(
    mock_client: MockClientFactory, url: str
) -> None:
    h = mock_client(ttml_ok)
    with pytest.raises(SubtitleError):
        h.client.subtitles(url)
    assert (h.calls, h.subtitle_files()) == (0, [])


def test_https_scheme_is_case_insensitive(mock_client: MockClientFactory) -> None:
    h = mock_client(ttml_ok)
    assert len(h.client.subtitles("HTTPS://example.org/a.xml").cues) == 20


class CountingStream(httpx.SyncByteStream):
    """A body of `total` bytes in `chunk`-byte pieces that counts what was pulled."""

    def __init__(self, total: int, chunk: int) -> None:
        self.total, self.chunk, self.yielded = total, chunk, 0

    def __iter__(self) -> Iterator[bytes]:
        remaining = self.total
        while remaining > 0:
            size = min(self.chunk, remaining)
            remaining -= size
            self.yielded += size
            yield b"a" * size


def test_oversized_body_is_refused_and_not_fully_read(mock_client: MockClientFactory) -> None:
    stream = CountingStream(total=MAX_BYTES * 5, chunk=1000)
    h = mock_client(lambda request: httpx.Response(200, stream=stream))
    with pytest.raises(SubtitleError, match="too large"):
        h.client.subtitles(SUBTITLE_URL)
    assert MAX_BYTES < stream.yielded <= MAX_BYTES + 1000  # stopped within one chunk of the cap
    assert (h.calls, h.subtitle_files()) == (1, [])


def test_body_exactly_at_the_cap_is_accepted(mock_client: MockClientFactory) -> None:
    head = b'<tt><body><p begin="0s" end="1s">x</p></body></tt><!--'
    body = head + b"a" * (MAX_BYTES - len(head) - 3) + b"-->"
    assert len(body) == MAX_BYTES
    h = mock_client(lambda request: httpx.Response(200, content=body))
    assert len(h.client.subtitles(SUBTITLE_URL).cues) == 1


def test_a_redirect_is_not_followed(mock_client: MockClientFactory) -> None:
    h = mock_client(
        lambda request: httpx.Response(302, headers={"Location": "https://other.example/a.xml"})
    )
    with pytest.raises(RequestFailed) as info:
        h.client.subtitles(SUBTITLE_URL)
    assert (h.calls, info.value.attempts, info.value.cause) == (1, 1, "HTTP 302")
    assert h.subtitle_files() == []


def test_other_client_errors_are_not_retried_or_cached(mock_client: MockClientFactory) -> None:
    h = mock_client(lambda request: httpx.Response(403))
    with pytest.raises(RequestFailed) as info:
        h.client.subtitles(SUBTITLE_URL)
    assert (h.calls, info.value.cause) == (1, "HTTP 403")
    assert h.subtitle_files() == []


def test_a_search_then_a_subtitle_fetch_are_spaced(mock_client: MockClientFactory) -> None:
    def handler(request: httpx.Request) -> httpx.Response:
        if request.method == "POST":
            return httpx.Response(200, json=HITS)
        return httpx.Response(200, content=TTML_BYTES)

    h = mock_client(handler)
    h.client.search(QUERY)
    h.client.subtitles(SUBTITLE_URL)
    h.client.subtitles(SUBTITLE_URL + "?other")
    assert h.starts == pytest.approx([0.0, 1.0, 2.0])


@pytest.mark.parametrize("status", [404, 410])
def test_missing_subtitles_are_remembered(mock_client: MockClientFactory, status: int) -> None:
    h = mock_client(lambda request: httpx.Response(status))
    for _ in range(2):
        with pytest.raises(SubtitlesUnavailable):
            h.client.subtitles(SUBTITLE_URL)
    assert h.calls == 1
    assert h.subtitle_files() == [h.subtitle_dir / f"{digest(SUBTITLE_URL)}.missing"]


def test_refresh_asks_again_after_a_marker_and_a_success_removes_it(
    mock_client: MockClientFactory,
) -> None:
    answers = [httpx.Response(404), httpx.Response(200, content=TTML_BYTES)]
    h = mock_client(lambda request: answers.pop(0))
    with pytest.raises(SubtitlesUnavailable):
        h.client.subtitles(SUBTITLE_URL)
    assert len(h.subtitle_files("*.missing")) == 1
    result = h.client.subtitles(SUBTITLE_URL, refresh=True)
    assert (h.calls, result.from_cache) == (2, False)
    assert h.subtitle_files("*.missing") == []
    assert len(h.subtitle_files("*.xml")) == 1
    assert h.client.subtitles(SUBTITLE_URL).from_cache is True


def test_a_marker_beats_an_older_xml(mock_client: MockClientFactory) -> None:
    answers = [httpx.Response(200, content=TTML_BYTES), httpx.Response(410)]
    h = mock_client(lambda request: answers.pop(0))
    h.client.subtitles(SUBTITLE_URL)
    with pytest.raises(SubtitlesUnavailable):
        h.client.subtitles(SUBTITLE_URL, refresh=True)
    with pytest.raises(SubtitlesUnavailable):
        h.client.subtitles(SUBTITLE_URL)
    assert h.calls == 2


def test_server_errors_leave_no_marker_and_no_xml(mock_client: MockClientFactory) -> None:
    h = mock_client(lambda request: httpx.Response(503))
    with pytest.raises(RequestFailed) as info:
        h.client.subtitles(SUBTITLE_URL)
    assert (h.calls, info.value.attempts) == (3, 3)
    assert h.subtitle_files() == []


def test_a_body_that_is_not_ttml_is_not_cached(mock_client: MockClientFactory) -> None:
    h = mock_client(lambda request: httpx.Response(200, content=b"<html><body/></html>"))
    with pytest.raises(SubtitleError, match="not TTML") as info:
        h.client.subtitles(SUBTITLE_URL)
    assert not isinstance(info.value, SubtitlesUnavailable)
    assert h.subtitle_files() == []


def test_a_hostile_body_is_refused_and_not_cached(mock_client: MockClientFactory) -> None:
    hostile = (SUBTITLES / "doctype_entity.xml").read_bytes()
    h = mock_client(lambda request: httpx.Response(200, content=hostile))
    with pytest.raises(SubtitleError, match="not allowed"):
        h.client.subtitles(SUBTITLE_URL)
    assert h.subtitle_files() == []


def test_failed_subtitle_writes_are_not_fatal(
    mock_client: MockClientFactory, monkeypatch: pytest.MonkeyPatch
) -> None:
    h = mock_client(ttml_ok)

    def refuse(source: Any, target: Any) -> None:
        raise PermissionError("[WinError 5] Access is denied")

    monkeypatch.setattr("mediathek.api.os.replace", refuse)
    result = h.client.subtitles(SUBTITLE_URL)
    assert (h.calls, result.from_cache, len(result.cues)) == (1, False, 20)
    assert h.subtitle_files() == []  # no entry and no .tmp left behind


def test_failed_marker_write_is_not_fatal(
    mock_client: MockClientFactory, monkeypatch: pytest.MonkeyPatch
) -> None:
    h = mock_client(lambda request: httpx.Response(404))

    def refuse(source: Any, target: Any) -> None:
        raise PermissionError("[WinError 5] Access is denied")

    monkeypatch.setattr("mediathek.api.os.replace", refuse)
    with pytest.raises(SubtitlesUnavailable):
        h.client.subtitles(SUBTITLE_URL)
    assert h.subtitle_files() == []


def test_stream_stops_once_the_cap_is_passed_at_a_chunk_boundary(
    mock_client: MockClientFactory,
) -> None:
    stream = CountingStream(total=MAX_BYTES * 2, chunk=1024)  # MAX_BYTES is a multiple of 1024
    h = mock_client(lambda request: httpx.Response(200, stream=stream))
    with pytest.raises(SubtitleError, match="too large"):
        h.client.subtitles(SUBTITLE_URL)
    assert MAX_BYTES < stream.yielded <= MAX_BYTES + 1024


def test_a_cache_hit_keeps_the_dropped_count(mock_client: MockClientFactory) -> None:
    body = (SUBTITLES / "end_before_begin.xml").read_bytes()
    h = mock_client(lambda request: httpx.Response(200, content=body))
    first = h.client.subtitles(SUBTITLE_URL)
    second = h.client.subtitles(SUBTITLE_URL)
    assert (first.from_cache, first.dropped) == (False, 1)
    assert (second.from_cache, second.dropped, len(second.cues)) == (True, 1, 1)


def test_a_marker_that_cannot_be_removed_does_not_fail_a_refresh(
    mock_client: MockClientFactory, monkeypatch: pytest.MonkeyPatch
) -> None:
    answers = [httpx.Response(404), httpx.Response(200, content=TTML_BYTES)]
    h = mock_client(lambda request: answers.pop(0))
    with pytest.raises(SubtitlesUnavailable):
        h.client.subtitles(SUBTITLE_URL)

    def refuse(self: Path, missing_ok: bool = False) -> None:
        raise PermissionError("[WinError 5] Access is denied")

    monkeypatch.setattr(Path, "unlink", refuse)
    result = h.client.subtitles(SUBTITLE_URL, refresh=True)
    assert (h.calls, result.from_cache, len(result.cues)) == (2, False, 20)


def test_attempts_count_after_a_retry_for_subtitles(mock_client: MockClientFactory) -> None:
    answers = [httpx.Response(503), httpx.Response(403)]
    h = mock_client(lambda request: answers.pop(0))
    with pytest.raises(RequestFailed) as info:
        h.client.subtitles(SUBTITLE_URL)
    assert (h.calls, info.value.attempts, info.value.cause) == (2, 2, "HTTP 403")


def test_attempts_count_after_a_retry_for_search(mock_client: MockClientFactory) -> None:
    answers = [httpx.Response(503), httpx.Response(404)]
    h = mock_client(lambda request: answers.pop(0))
    with pytest.raises(RequestFailed) as info:
        h.client.search(QUERY)
    assert (h.calls, info.value.attempts, info.value.cause) == (2, 2, "HTTP 404")


def test_a_body_that_cannot_be_decoded_is_a_failed_request(
    mock_client: MockClientFactory,
) -> None:
    def broken(request: httpx.Request) -> httpx.Response:
        return httpx.Response(
            200, stream=httpx.ByteStream(b"not gzip at all"), headers={"Content-Encoding": "gzip"}
        )

    h = mock_client(broken)
    with pytest.raises(RequestFailed) as info:
        h.client.subtitles(SUBTITLE_URL)
    assert (h.calls, info.value.attempts) == (3, 3)
    assert "DecodingError" in info.value.cause
    assert h.subtitle_files() == []


def test_a_search_body_that_cannot_be_decoded_is_retried_then_fails(
    mock_client: MockClientFactory,
) -> None:
    def broken(request: httpx.Request) -> httpx.Response:
        return httpx.Response(
            200, stream=httpx.ByteStream(b"not gzip at all"), headers={"Content-Encoding": "gzip"}
        )

    h = mock_client(broken)
    with pytest.raises(RequestFailed) as info:
        h.client.search(QUERY)
    assert (h.calls, info.value.attempts) == (3, 3)
    assert "DecodingError" in info.value.cause
    assert h.cache_files() == []
