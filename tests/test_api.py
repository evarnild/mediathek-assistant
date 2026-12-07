import itertools
import json
import threading
import time
from datetime import date
from pathlib import Path
from typing import Any

import httpx
import pytest

from harness import FakeClock, MockClientFactory
from mediathek.api import ENDPOINT, MediathekClient, RequestFailed
from mediathek.config import Settings
from mediathek.search import (
    MalformedResponse,
    MediathekError,
    SearchQuery,
    ServiceError,
    build_request,
)

FIXTURES = Path(__file__).parent / "fixtures" / "mediathekviewweb"


def fixture_response(name: str) -> dict[str, Any]:
    data: dict[str, Any] = json.loads((FIXTURES / name).read_text(encoding="utf-8"))
    response: dict[str, Any] = data["response"]
    return response


HITS = fixture_response("hits_hitzewelle_zdf.json")
QUERY = SearchQuery(terms="hitzewelle", channel="zdf", size=3)
OTHER = SearchQuery(terms="hitze", size=3)


def ok(request: httpx.Request) -> httpx.Response:
    return httpx.Response(200, json=HITS)


def test_fetch_then_cache(mock_client: MockClientFactory) -> None:
    h = mock_client(ok)
    first = h.client.search(QUERY)
    assert (h.calls, first.from_cache, len(first.hits), first.total) == (1, False, 3, 167)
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
    assert (h.calls, result.from_cache, len(result.hits), result.filtered_out) == (1, True, 1, 2)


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
    assert (h.calls, result.from_cache, len(result.hits)) == (2, False, 3)
    assert list(h.cache_dir.glob("*.tmp")) == []


def test_failed_rename_is_not_fatal(
    mock_client: MockClientFactory, monkeypatch: pytest.MonkeyPatch
) -> None:
    h = mock_client(ok)

    def refuse(source: Any, target: Any) -> None:
        raise PermissionError("[WinError 5] Access is denied")

    monkeypatch.setattr("mediathek.api.os.replace", refuse)
    result = h.client.search(QUERY)
    assert (h.calls, result.from_cache, len(result.hits)) == (1, False, 3)
    assert list(h.cache_dir.glob("*")) == []  # no entry, no .tmp left behind


def test_uncreatable_cache_folder_is_not_fatal(mock_client: MockClientFactory) -> None:
    h = mock_client(ok)
    h.cache_dir.parent.write_text("a file where the cache folder should go", encoding="utf-8")
    result = h.client.search(QUERY)  # mkdir raises; the answer still comes back
    assert (h.calls, result.from_cache, len(result.hits)) == (1, False, 3)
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
    assert (h.calls, len(result.hits), h.clock.sleeps) == (2, 3, [2])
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
