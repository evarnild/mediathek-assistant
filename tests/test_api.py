import itertools
import json
import threading
from datetime import date
from pathlib import Path
from typing import Any

import httpx
import pytest

from harness import MockClientFactory
from mediathek.api import ENDPOINT, MediathekClient, RequestFailed
from mediathek.config import Settings
from mediathek.search import MalformedResponse, MediathekError, SearchQuery, ServiceError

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


@pytest.mark.parametrize(
    "content",
    ["{not json", "", "[]", '{"request": {}}', '{"request": null, "response": null}'],
)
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
    path.mkdir()  # reading a directory raises OSError
    with pytest.raises(OSError):
        h.client.search(QUERY)  # the miss refetches, then cannot overwrite a directory
    assert h.calls == 2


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


def test_threads_are_spaced(mock_client: MockClientFactory) -> None:
    h = mock_client(ok)
    start = threading.Barrier(4)
    errors: list[BaseException] = []

    def work(index: int) -> None:
        try:
            start.wait()
            h.client.search(SearchQuery(terms=f"term{index}"))
        except BaseException as error:
            errors.append(error)

    threads = [threading.Thread(target=work, args=(i,)) for i in range(4)]
    for thread in threads:
        thread.start()
    for thread in threads:
        thread.join(timeout=10)
    assert errors == []
    assert h.calls == 4
    starts = sorted(h.starts)
    gaps = [later - earlier for earlier, later in itertools.pairwise(starts)]
    assert all(gap >= 1.0 - 1e-9 for gap in gaps), starts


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
