from datetime import UTC, date, datetime
from typing import Any

import pytest
from pydantic import ValidationError

from harness import fixture_document, fixture_response
from mediathek.search import (
    Hit,
    MalformedResponse,
    MediathekError,
    SearchQuery,
    SearchResult,
    ServiceError,
    broader_terms,
    build_request,
    cache_key,
    format_duration,
    parse_response,
)

QUERY = SearchQuery(terms="hitzewelle", channel="zdf")


@pytest.mark.parametrize(
    ("kwargs", "field"),
    [
        ({"terms": ""}, "terms"),
        ({"terms": "   "}, "terms"),
        ({"terms": "x" * 201}, "terms"),
        ({"terms": "a", "size": 0}, "size"),
        ({"terms": "a", "size": 51}, "size"),
        ({"terms": "a", "offset": -1}, "offset"),
        ({"terms": "a", "fields": ()}, "fields"),
        ({"terms": "a", "fields": ("channel",)}, "fields"),
        ({"terms": "a", "bogus": 1}, "bogus"),
    ],
)
def test_query_invalid(kwargs: dict[str, Any], field: str) -> None:
    with pytest.raises(ValidationError) as info:
        SearchQuery(**kwargs)
    assert field in str(info.value)


def test_query_bounds_accepted() -> None:
    assert SearchQuery(terms="x" * 200, size=50, offset=0).size == 50
    assert SearchQuery(terms="  a  ").terms == "a"
    assert SearchQuery(terms="a", size=1).size == 1


def test_query_defaults_and_frozen() -> None:
    query = SearchQuery(terms="a")
    assert query.fields == ("title", "topic", "description")
    assert (query.size, query.offset, query.channel, query.since) == (25, 0, None, None)
    with pytest.raises(ValidationError):
        setattr(query, "size", 3)  # noqa: B010


def test_build_request_matches_outline() -> None:
    assert build_request(QUERY) == {
        "queries": [
            {"fields": ["title", "topic", "description"], "query": "hitzewelle"},
            {"fields": ["channel"], "query": "zdf"},
        ],
        "sortBy": "timestamp",
        "sortOrder": "desc",
        "future": False,
        "offset": 0,
        "size": 25,
    }


def test_build_request_without_channel() -> None:
    body = build_request(SearchQuery(terms="a", fields=("title",), size=5, offset=10))
    assert body["queries"] == [{"fields": ["title"], "query": "a"}]
    assert (body["size"], body["offset"]) == (5, 10)


def test_build_request_matches_recorded_request() -> None:
    recorded = fixture_document("hits_hitzewelle_zdf.json")
    assert (
        build_request(SearchQuery(terms="hitzewelle", channel="zdf", size=3))
        == (recorded["request"])
    )
    empty = fixture_document("empty_no_match.json")
    assert build_request(SearchQuery(terms="xqzvnomatchzzq", size=3)) == empty["request"]


def test_parse_recorded_hits() -> None:
    query = SearchQuery(terms="hitzewelle")
    result = parse_response(fixture_response("hits_hitzewelle_zdf.json"), query, from_cache=False)
    assert [h.title for h in result.hits] == [
        "Versumpft (S01/E17)",
        "Hitzewelle (S07/E05)",
        "Hitzewelle (S07/E05) (Audiodeskription)",
    ]
    first, _, third = result.hits
    assert first.broadcast_at == datetime(2026, 12, 6, 3, 0, tzinfo=UTC)
    assert first.broadcast_at.utcoffset() is not None
    assert first.duration_s == 653
    assert first.channel == "ZDF-tivi"
    assert first.url_subtitle is not None
    assert third.url_subtitle is None
    assert result.total == 167
    assert (result.skipped, result.filtered_out, result.from_cache) == (0, 0, False)
    assert result.query == query
    assert not any("video" in name for name in Hit.model_fields)
    assert "url_video" not in result.model_dump_json()


def test_parse_empty_response() -> None:
    result = parse_response(
        fixture_response("empty_no_match.json"), SearchQuery(terms="x"), from_cache=True
    )
    assert result.hits == ()
    assert result.total == 0
    assert result.from_cache is True


def test_incomplete_hit_skipped() -> None:
    result = parse_response(fixture_response("incomplete_hit.json"), QUERY, from_cache=False)
    assert result.skipped == 1
    assert [h.id for h in result.hits] == ["hand-written-1"]
    assert result.hits[0].description is None
    assert result.hits[0].url_subtitle is None


@pytest.mark.parametrize("missing", ["id", "title", "timestamp", "url_website"])
def test_each_required_field_is_required(missing: str) -> None:
    hit = fixture_response("incomplete_hit.json")["result"]["results"][0]
    del hit[missing]
    raw = {"result": {"results": [hit, "not a dict"]}, "err": None}
    result = parse_response(raw, QUERY, from_cache=False)
    assert (result.hits, result.skipped) == ((), 2)


def test_since_filters_and_counts() -> None:
    raw = fixture_response("hits_hitzewelle_zdf.json")
    query = SearchQuery(terms="hitzewelle", since=date(2026, 12, 6))
    result = parse_response(raw, query, from_cache=False)
    assert [h.title for h in result.hits] == ["Versumpft (S01/E17)"]
    assert result.filtered_out == 2
    # Inclusive: a hit on the since date stays.
    same_day = SearchQuery(terms="hitzewelle", since=date(2026, 9, 27))
    assert len(parse_response(raw, same_day, from_cache=False).hits) == 3
    after = SearchQuery(terms="hitzewelle", since=date(2026, 12, 7))
    result = parse_response(raw, after, from_cache=False)
    assert (result.hits, result.filtered_out) == ((), 3)


def test_service_error() -> None:
    raw = fixture_response("service_error.json")
    with pytest.raises(ServiceError) as info:
        parse_response(raw, QUERY, from_cache=False)
    assert info.value.messages == ["Query syntax error: unexpected token"]
    assert "Query syntax error" in str(info.value)
    assert isinstance(info.value, MediathekError)


def test_service_error_as_string() -> None:
    with pytest.raises(ServiceError) as info:
        parse_response({"err": "boom", "result": None}, QUERY, from_cache=False)
    assert info.value.messages == ["boom"]


@pytest.mark.parametrize("err", [None, [], ""])
def test_empty_err_is_success(err: Any) -> None:
    raw: dict[str, Any] = {"err": err, "result": {"results": []}}
    assert parse_response(raw, QUERY, from_cache=False).hits == ()


def test_malformed() -> None:
    with pytest.raises(MalformedResponse):
        parse_response(fixture_response("malformed.json"), QUERY, from_cache=False)
    bad: list[Any] = [[], {"result": None}, {"result": {"results": "x"}}, {}]
    for raw in bad:
        with pytest.raises(MalformedResponse):
            parse_response(raw, QUERY, from_cache=False)


def _one_hit(**overrides: Any) -> dict[str, Any]:
    hit = fixture_response("incomplete_hit.json")["result"]["results"][0]
    return {**{k: v for k, v in hit.items() if k != "duration"}, **overrides}


@pytest.mark.parametrize(
    ("overrides", "kept", "duration", "total"),
    [
        pytest.param({"timestamp": True}, False, None, 5, id="bool-timestamp-skipped"),
        pytest.param({"timestamp": 1790000000.5}, True, None, 5, id="float-timestamp-accepted"),
        pytest.param({"timestamp": -630720000}, True, None, 5, id="pre-1970-timestamp-accepted"),
        pytest.param({"timestamp": float("nan")}, False, None, 5, id="nan-timestamp-skipped"),
        pytest.param({"timestamp": float("inf")}, False, None, 5, id="inf-timestamp-skipped"),
        pytest.param({"timestamp": 1e20}, False, None, 5, id="huge-timestamp-skipped"),
        pytest.param({"duration": True}, True, None, 5, id="bool-duration-unknown"),
        pytest.param({"duration": 90.0}, True, 90, 5, id="float-duration-truncated"),
        pytest.param({}, True, None, "167", id="string-total-unknown"),
        pytest.param({}, True, None, True, id="bool-total-unknown"),
        pytest.param({}, True, None, 167.0, id="float-total-unknown"),
    ],
)
def test_type_guards(
    overrides: dict[str, Any], kept: bool, duration: int | None, total: Any
) -> None:
    raw = {"result": {"results": [_one_hit(**overrides)], "queryInfo": {"totalResults": total}}}
    result = parse_response(raw, QUERY, from_cache=False)
    assert (len(result.hits), result.skipped) == ((1, 0) if kept else (0, 1))
    if kept:
        assert result.hits[0].duration_s == duration
    expected_total = total if isinstance(total, int) and not isinstance(total, bool) else None
    assert result.total == expected_total


def _parse_one(**overrides: Any) -> Hit:
    raw = {"result": {"results": [_one_hit(**overrides)]}}
    return parse_response(raw, QUERY, from_cache=False).hits[0]


def test_pre_1970_timestamp_is_the_right_utc_date() -> None:
    assert _parse_one(timestamp=-630720000).broadcast_at == datetime(1950, 1, 6, tzinfo=UTC)


def test_float_timestamp_equals_fromtimestamp() -> None:
    expected = datetime.fromtimestamp(1790000000.5, tz=UTC)
    assert _parse_one(timestamp=1790000000.5).broadcast_at == expected


def test_unusable_timestamp_skips_only_that_hit() -> None:
    good = _one_hit()
    bad = [_one_hit(id="bad", timestamp=ts) for ts in (float("nan"), float("inf"), 1e20)]
    raw = {"result": {"results": [bad[0], good, bad[1], bad[2]]}}
    result = parse_response(raw, QUERY, from_cache=False)
    assert [h.id for h in result.hits] == [good["id"]]
    assert result.skipped == 3


def test_total_unknown_when_absent() -> None:
    raw: dict[str, Any] = {"result": {"results": []}}
    assert parse_response(raw, QUERY, from_cache=False).total is None


def test_cache_key_stable_under_key_order() -> None:
    body = build_request(QUERY)
    reordered = dict(reversed(list(body.items())))
    assert list(reordered) != list(body)
    assert cache_key(body) == cache_key(reordered)
    assert len(cache_key(body)) == 64


def test_cache_key_changes_with_sent_fields() -> None:
    base = cache_key(build_request(QUERY))
    for other in (
        SearchQuery(terms="hitzewelle", channel="ard"),
        SearchQuery(terms="hitzewelle"),
        SearchQuery(terms="hitzewelle", channel="zdf", size=10),
        SearchQuery(terms="hitzewelle", channel="zdf", offset=25),
        SearchQuery(terms="hitzewelle", channel="zdf", fields=("title",)),
    ):
        assert cache_key(build_request(other)) != base


def test_cache_key_ignores_since() -> None:
    with_since = SearchQuery(terms="hitzewelle", channel="zdf", since=date(2025, 1, 1))
    assert cache_key(build_request(with_since)) == cache_key(build_request(QUERY))


@pytest.mark.parametrize(
    ("seconds", "text"),
    [
        (None, "--:--"),
        (0, "00:00"),
        (59, "00:59"),
        (3599, "59:59"),
        (3600, "60:00"),
        (6125, "102:05"),
        (-5, "00:00"),
    ],
)
def test_format_duration(seconds: int | None, text: str) -> None:
    assert format_duration(seconds) == text


def test_channel_filter_keeps_only_that_channel() -> None:
    result = parse_response(fixture_response("hits_hitzewelle_zdf.json"), QUERY, from_cache=False)
    assert [h.title for h in result.hits] == [
        "Hitzewelle (S07/E05)",
        "Hitzewelle (S07/E05) (Audiodeskription)",
    ]
    assert {h.channel for h in result.hits} == {"ZDF"}
    assert result.other_channel == 1


def test_without_a_channel_every_channel_stays() -> None:
    result = parse_response(
        fixture_response("hits_hitzewelle_zdf.json"),
        SearchQuery(terms="hitzewelle"),
        from_cache=False,
    )
    assert len(result.hits) == 3
    assert result.other_channel == 0


def test_channel_match_ignores_case_of_the_query() -> None:
    for spelling in ("ZDF", "Zdf"):
        query = SearchQuery(terms="hitzewelle", channel=spelling)
        result = parse_response(
            fixture_response("hits_hitzewelle_zdf.json"), query, from_cache=False
        )
        assert len(result.hits) == 2
        assert result.other_channel == 1


def test_hit_failing_channel_and_since_counts_once_as_other_channel() -> None:
    query = QUERY.model_copy(update={"since": date(2026, 12, 7)})
    result = parse_response(fixture_response("hits_hitzewelle_zdf.json"), query, from_cache=False)
    assert (len(result.hits), result.other_channel, result.filtered_out) == (0, 1, 2)


def test_other_channel_defaults_to_zero() -> None:
    result = SearchResult(
        query=SearchQuery(terms="x"),
        hits=(),
        skipped=0,
        filtered_out=0,
        total=None,
        from_cache=False,
    )
    assert result.other_channel == 0


@pytest.mark.parametrize(
    ("terms", "expected"),
    [
        ("Bienensterben Dokumentation", "Bienensterben"),
        ("Leuchtturm Dokumentation Nordsee Ostsee", "Leuchtturm Nordsee"),
        ("Leuchtturm Nordsee Ostsee", "Leuchtturm Nordsee"),
        ("Leuchtturm Nordsee", "Leuchtturm"),
        ("Leuchtturm", None),
        ("Dokumentation Reportage", None),
        ("Dokumentation", None),
        ("lighthouse documentary Heligoland", "lighthouse Heligoland"),
        ("lighthouse documentary", "lighthouse"),
        ("Bienensterben DOKU, Imker", "Bienensterben Imker"),
        ("Bienensterben DOKU,", "Bienensterben"),
        ("Bienensterben Magazin Imker", "Bienensterben Imker"),
        ("Bienensterben Sendung Imker", "Bienensterben Imker"),
        ("Bienensterben Series Imker", "Bienensterben Imker"),
        ("Bienensterben Film Imker", "Bienensterben Imker"),
        ("Bienensterben Reportage Imker", "Bienensterben Imker"),
        ("  Leuchtturm \t  Nordsee  ", "Leuchtturm"),
        ("", None),
        ("   ", None),
    ],
)
def test_broader_terms(terms: str, expected: str | None) -> None:
    assert broader_terms(terms) == expected
