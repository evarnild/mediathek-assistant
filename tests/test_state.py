"""The answer schema and the citation check (spec B1, B2, AC1). Pure: no I/O."""

from datetime import UTC, date, datetime
from typing import Any

import pytest
from pydantic import ValidationError

from mediathek.search import Hit, SearchQuery, SearchResult
from mediathek.spend import Tally, add_tallies
from mediathek.state import (
    Brief,
    CondensedHit,
    Draft,
    GraphState,
    Plan,
    WorkerReply,
    WorkerResult,
    build_answer,
    build_worker_result,
    candidates,
    merge_worker_results,
    validate_plan,
)
from mediathek.subtitles import Cue

HIT = Hit(
    id="h1",
    channel="ZDF",
    topic="Terra X",
    title="Echte Hitze",
    description="d",
    broadcast_at=datetime(2025, 7, 1, 20, 15, tzinfo=UTC),
    duration_s=2700,
    url_website="https://www.zdf.de/real",
    url_subtitle="https://example.invalid/s.xml",
)
SEEN = {"h1": HIT}
CUES = (
    Cue(start_s=10.0, end_s=12.0, text="Es war  die heißeste"),
    Cue(start_s=12.0, end_s=14.0, text="Woche seit Jahren."),
    Cue(start_s=30.0, end_s=32.0, text="Ganz anderer Satz"),
)
READ = {"h1": CUES}


def draft(**parts: Any) -> Draft:
    return Draft.model_validate(parts)


def quote(text: str = "Ganz anderer Satz", start_s: float = 30.0, hit_id: str = "h1") -> Draft:
    return draft(quotes=[{"hit_id": hit_id, "start_s": start_s, "text": text}])


def build(d: Draft, read: Any = READ) -> Any:
    return build_answer("Frage?", d, SEEN, read, complete=True, stop_reason=None)


def test_unknown_hit_is_dropped_and_counted() -> None:
    d = draft(
        groups=[
            {
                "label": "Doku",
                "items": [{"hit_id": "h1", "summary": "s"}, {"hit_id": "nope", "summary": "x"}],
            }
        ]
    )
    answer = build(d)
    assert [i.hit_id for i in answer.groups[0].items] == ["h1"]
    assert answer.unsupported == 1


def test_item_fields_come_from_the_hit() -> None:
    d = draft(
        groups=[
            {
                "label": " Doku ",
                "items": [
                    {
                        "hit_id": "h1",
                        "summary": " kurz ",
                        "url": "https://evil.example/x",
                        "title": "FAKE",
                        "channel": "ARD",
                    }
                ],
            }
        ]
    )
    answer = build(d)
    item = answer.groups[0].items[0]
    assert answer.groups[0].label == "Doku"
    assert (item.title, item.channel, item.url) == ("Echte Hitze", "ZDF", "https://www.zdf.de/real")
    assert item.broadcast_at == HIT.broadcast_at
    assert item.duration_s == 2700
    assert item.summary == "kurz"
    assert "evil" not in answer.model_dump_json()
    assert "FAKE" not in answer.model_dump_json()


def test_empty_group_is_dropped() -> None:
    d = draft(
        groups=[
            {"label": "leer", "items": []},
            {"label": "alle falsch", "items": [{"hit_id": "x", "summary": "s"}]},
        ]
    )
    answer = build(d)
    assert answer.groups == ()
    assert answer.unsupported == 1


def test_quote_matches_ignoring_case_and_whitespace() -> None:
    answer = build(quote("  GANZ   anderer\nsatz "))
    assert [(q.hit_id, q.start_s) for q in answer.quotes] == [("h1", 30.0)]
    assert answer.unsupported == 0


def test_quote_across_two_cues() -> None:
    answer = build(quote("heißeste Woche seit", start_s=10.0))
    assert len(answer.quotes) == 1
    assert answer.unsupported == 0


def test_quote_across_two_cues_needs_the_first_cue_start() -> None:
    # The join is cue + next cue only; the match is anchored at the cue that starts on time.
    answer = build(quote("heißeste Woche seit", start_s=12.0))
    assert answer.quotes == ()
    assert answer.unsupported == 1


def test_matched_start_replaces_the_models() -> None:
    answer = build(quote("Ganz anderer Satz", start_s=30.9))
    assert answer.quotes[0].start_s == 30.0


@pytest.mark.parametrize(
    ("start", "kept"), [(30.99, True), (29.01, True), (31.01, False), (28.99, False)]
)
def test_start_tolerance_is_one_second(start: float, kept: bool) -> None:
    answer = build(quote(start_s=start))
    assert bool(answer.quotes) is kept
    assert answer.unsupported == (0 if kept else 1)


def test_quote_text_not_in_cue_is_dropped() -> None:
    answer = build(quote("etwas Erfundenes"))
    assert answer.quotes == ()
    assert answer.unsupported == 1


def test_blank_quote_is_dropped() -> None:
    assert build(quote("   ")).unsupported == 1


def test_quote_needs_subtitles_read_in_this_run() -> None:
    answer = build(quote(), read={})
    assert answer.quotes == ()
    assert answer.unsupported == 1


def test_quote_is_not_matched_against_another_hits_cues() -> None:
    # The quote names h1, whose subtitles were not read; h2's cues hold the text at that time.
    other = HIT.model_copy(update={"id": "h2"})
    answer = build_answer(
        "q", quote(), {"h1": HIT, "h2": other}, {"h2": CUES}, complete=True, stop_reason=None
    )
    assert answer.quotes == ()
    assert answer.unsupported == 1


def test_quote_of_a_hit_no_search_returned_is_dropped() -> None:
    answer = build(quote(hit_id="h2"), read={"h2": CUES})
    assert answer.quotes == ()
    assert answer.unsupported == 1


def test_quote_takes_title_and_url_from_the_hit() -> None:
    d = draft(
        quotes=[
            {
                "hit_id": "h1",
                "start_s": 30,
                "text": "Ganz anderer Satz",
                "title": "FAKE",
                "url": "https://evil.example/q",
            }
        ]
    )
    quote_ = build(d).quotes[0]
    assert (quote_.title, quote_.url) == ("Echte Hitze", "https://www.zdf.de/real")
    assert "evil" not in quote_.model_dump_json()


def test_quote_text_is_trimmed_but_otherwise_as_written() -> None:
    assert build(quote("  GANZ   anderer" + chr(10) + "satz ")).quotes[0].text == (
        "GANZ   anderer" + chr(10) + "satz"
    )


@pytest.mark.parametrize("start", [29.0, 31.0])
def test_start_exactly_one_second_off_is_kept(start: float) -> None:
    assert len(build(quote(start_s=start)).quotes) == 1


def test_open_questions_trimmed_and_capped_at_five() -> None:
    d = draft(open_questions=[" a ", "", "b", "c", "d", "e", "f"])
    answer = build(d)
    assert answer.open_questions == ("a", "b", "c", "d", "e")
    assert build(draft(open_questions=list("abcde"))).open_questions == tuple("abcde")


def test_completeness_is_passed_through() -> None:
    answer = build_answer("q", draft(), SEEN, READ, complete=False, stop_reason="step limit")
    assert (answer.complete, answer.stop_reason, answer.question) == (False, "step limit", "q")


@pytest.mark.parametrize("start", [1e309, -1, float("nan"), "soon", None])
def test_bad_start_is_rejected(start: Any) -> None:
    with pytest.raises(ValidationError):
        draft(quotes=[{"hit_id": "h1", "start_s": start, "text": "x"}])


def test_json_overflow_start_is_rejected() -> None:
    with pytest.raises(ValidationError):
        Draft.model_validate_json('{"quotes": [{"hit_id": "h1", "start_s": 1e309, "text": "x"}]}')


@pytest.mark.parametrize(
    "bad",
    [
        {"groups": [{"label": "x" * 81, "items": []}]},
        {"groups": [{"label": "x", "items": [{"hit_id": "h", "summary": "x" * 601}]}]},
        {"quotes": [{"hit_id": "h", "start_s": 0, "text": "x" * 401}]},
        {"open_questions": ["x" * 301]},
        {"open_questions": ["x"] * 51},
        {"groups": [{"label": "x", "items": [{"hit_id": 5, "summary": "s"}]}]},
        {"groups": [{"label": "x"}]},
        {"groups": "none"},
    ],
)
def test_draft_limits_and_types(bad: dict[str, Any]) -> None:
    with pytest.raises(ValidationError):
        draft(**bad)


def test_draft_at_the_limits_is_valid() -> None:
    draft(
        groups=[{"label": "x" * 80, "items": [{"hit_id": "h", "summary": "x" * 600}]}],
        open_questions=["x" * 300] * 50,
    )


def free_text_draft(**fields: Any) -> Draft:
    group = {
        "label": fields.get("label", "Doku"),
        "items": [{"hit_id": "h1", "summary": fields.get("summary", "s")}],
    }
    return draft(groups=[group], open_questions=fields.get("questions", []))


@pytest.mark.parametrize(
    ("text", "kept", "removed"),
    [
        ("siehe https://evil.example/x jetzt", "siehe jetzt", 1),
        ("a HTTP://EVIL.example b", "a b", 1),
        ("a http://evil.example/p?q=1&r=2 b", "a b", 1),
        ("a www.evil.example b", "a b", 1),
        ("a (https://evil.example) b", "a ( b", 1),
        ("a https://x.example b https://y.example", "a b", 2),
        ("kein Link: ARD.de ok", "kein Link: ARD.de ok", 0),
    ],
)
def test_links_in_a_summary_are_removed_and_counted(text: str, kept: str, removed: int) -> None:
    answer = build(free_text_draft(summary=text))
    assert answer.groups[0].items[0].summary == kept
    assert answer.unsupported == removed


def test_each_removed_link_is_counted() -> None:
    answer = build(free_text_draft(summary="a https://x.example b www.y.example c"))
    assert answer.groups[0].items[0].summary == "a b c"
    assert answer.unsupported == 2


def test_a_summary_that_was_only_a_link_stays_as_an_empty_item() -> None:
    answer = build(free_text_draft(summary="https://x.example"))
    assert answer.groups[0].items[0].summary == ""
    assert answer.unsupported == 1


def test_links_in_a_label_are_removed_and_counted() -> None:
    answer = build(free_text_draft(label="Doku https://x.example"))
    assert answer.groups[0].label == "Doku"
    assert answer.unsupported == 1


@pytest.mark.parametrize(("label", "removed"), [("www.x.example", 1), ("   ", 0), ("", 0)])
def test_a_blank_label_keeps_the_group_with_an_empty_label(label: str, removed: int) -> None:
    answer = build(free_text_draft(label=label))
    assert len(answer.groups) == 1
    assert answer.groups[0].label == ""
    assert [i.hit_id for i in answer.groups[0].items] == ["h1"]
    assert answer.unsupported == removed


def test_links_in_open_questions_are_removed_and_a_blank_one_is_dropped() -> None:
    answer = build(
        free_text_draft(questions=["Mehr? https://x.example", "http://only.example", "ok"])
    )
    assert answer.open_questions == ("Mehr?", "ok")
    assert answer.unsupported == 2


def test_no_link_survives_anywhere_but_the_hits_own() -> None:
    d = draft(
        groups=[
            {
                "label": "L https://a.example",
                "items": [{"hit_id": "h1", "summary": "S www.b.example"}],
            }
        ],
        quotes=[{"hit_id": "h1", "start_s": 30, "text": "Ganz anderer Satz"}],
        open_questions=["Q http://c.example"],
    )
    text = build(d).model_dump_json().replace("https://www.zdf.de/real", "")
    assert "http" not in text
    assert "www." not in text


def test_the_list_caps_apply_to_items_and_quotes() -> None:
    item = {"hit_id": "h1", "summary": "s"}
    with pytest.raises(ValidationError):
        draft(groups=[{"label": "x", "items": [item] * 51}])
    draft(groups=[{"label": "x", "items": [item] * 50}])
    one = {"hit_id": "h1", "start_s": 0, "text": "x"}
    with pytest.raises(ValidationError):
        draft(quotes=[one] * 51)
    draft(quotes=[one] * 50)
    with pytest.raises(ValidationError):
        draft(groups=[{"label": "x", "items": []}] * 51)


# -- the brief, the plan, the tally and the graph state (§8: AC1-AC3) ---------------------

CHANNELS = ("ARD", "ZDF", "ZDF-tivi", "ARTE.DE")


def brief_data(**parts: Any) -> dict[str, Any]:
    data: dict[str, Any] = {
        "goal": "Find documentaries about heat waves",
        "terms_de": "Hitzewelle Dokumentation",
        "terms_en": "heat wave documentary",
        "channel": None,
        "since": None,
        "expected": "A list of programmes with dates",
    }
    return {**data, **parts}


def plan_data(*briefs: dict[str, Any]) -> dict[str, Any]:
    return {"briefs": list(briefs)}


def distinct_briefs(count: int) -> list[dict[str, Any]]:
    return [brief_data(terms_de=f"Begriff {n}", terms_en=f"term {n}") for n in range(count)]


@pytest.mark.parametrize("field", ["terms_de", "terms_en"])
@pytest.mark.parametrize(("length", "valid"), [(0, False), (1, True), (200, True), (201, False)])
def test_brief_term_limits(field: str, length: int, valid: bool) -> None:
    data = brief_data(**{field: "a" * length})
    if valid:
        assert Brief.model_validate(data)
    else:
        with pytest.raises(ValidationError):
            Brief.model_validate(data)


@pytest.mark.parametrize("field", ["goal", "expected"])
@pytest.mark.parametrize(("length", "valid"), [(0, False), (1, True), (300, True), (301, False)])
def test_brief_text_limits(field: str, length: int, valid: bool) -> None:
    data = brief_data(**{field: "a" * length})
    if valid:
        assert Brief.model_validate(data)
    else:
        with pytest.raises(ValidationError):
            Brief.model_validate(data)


def test_brief_terms_are_trimmed_and_blank_terms_rejected() -> None:
    assert Brief.model_validate(brief_data(terms_de="  Hitze  ")).terms_de == "Hitze"
    with pytest.raises(ValidationError):
        Brief.model_validate(brief_data(terms_en="   "))


def test_a_brief_becomes_two_queries() -> None:
    brief = Brief.model_validate(brief_data(channel="ZDF", since="2020-01-01"))
    de, en = brief.queries()
    assert (de.terms, en.terms) == ("Hitzewelle Dokumentation", "heat wave documentary")
    assert (de.channel, en.channel) == ("ZDF", "ZDF")
    assert (de.since, en.since) == (date(2020, 1, 1), date(2020, 1, 1))


def test_a_brief_becomes_one_query_when_the_terms_match() -> None:
    brief = Brief.model_validate(brief_data(terms_de="Tatort", terms_en="  tatort "))
    assert [q.terms for q in brief.queries()] == ["Tatort"]


def test_plan_size() -> None:
    for count in (1, 3):
        result = validate_plan(plan_data(*distinct_briefs(count)), max_briefs=3, channels=CHANNELS)
        assert isinstance(result, Plan)
        assert len(result.briefs) == count
    for count in (0, 4):
        result = validate_plan(plan_data(*distinct_briefs(count)), max_briefs=3, channels=CHANNELS)
        assert isinstance(result, list)
        assert result[0].startswith("briefs: ")


def test_a_plan_keeps_the_models_order() -> None:
    result = validate_plan(plan_data(*distinct_briefs(3)), max_briefs=5, channels=CHANNELS)
    assert isinstance(result, Plan)
    assert [b.terms_de for b in result.briefs] == ["Begriff 0", "Begriff 1", "Begriff 2"]


def test_duplicate_briefs_are_invalid() -> None:
    same = brief_data()
    other_goal = brief_data(goal="another goal", terms_de="  Hitzewelle Dokumentation ")
    result = validate_plan(plan_data(same, other_goal), max_briefs=5, channels=CHANNELS)
    assert result == ["briefs.1: searches the same as briefs.0"]
    differing = brief_data(channel="ZDF")
    assert isinstance(
        validate_plan(plan_data(same, differing), max_briefs=5, channels=CHANNELS), Plan
    )


@pytest.mark.parametrize("channel", ["zdf", "ARTE", "ZDF-Tivi", "Das Erste", ""])
def test_a_channel_outside_the_list_is_named(channel: str) -> None:
    result = validate_plan(plan_data(brief_data(channel=channel)), max_briefs=5, channels=CHANNELS)
    assert isinstance(result, list)
    assert len(result) == 1
    assert result[0].startswith("briefs.0.channel: ")
    assert f'"{channel}"' in result[0]
    assert "ARD, ZDF, ZDF-tivi, ARTE.DE" in result[0]


def test_a_listed_channel_is_exact() -> None:
    result = validate_plan(
        plan_data(brief_data(channel="ZDF-tivi")), max_briefs=5, channels=CHANNELS
    )
    assert isinstance(result, Plan)
    narrower = validate_plan(
        plan_data(brief_data(channel="ZDF-tivi")), max_briefs=5, channels=("ZDF",)
    )
    assert isinstance(narrower, list)


@pytest.mark.parametrize(
    "raw",
    [
        None,
        "x",
        [],
        42,
        {},
        {"briefs": "x"},
        {"briefs": None},
        {"briefs": [None]},
        {"briefs": ["x", 3, [1]]},
        {"briefs": [{"goal": {"a": [1, {"b": None}]}, "channel": [1], "since": {}}]},
        {"briefs": [brief_data(since="not a date")]},
        {"briefs": [{"goal": "g"}]},
        {"briefs": [brief_data(), None]},
    ],
)
def test_validate_plan_never_raises(raw: Any) -> None:
    result = validate_plan(raw, max_briefs=5, channels=CHANNELS)
    assert isinstance(result, list)
    assert result
    assert all(isinstance(line, str) and ": " in line for line in result)


def test_problems_name_their_path() -> None:
    data = plan_data(brief_data(), brief_data(terms_de="x", goal=""), brief_data(since="soon"))
    del data["briefs"][0]["expected"]
    problems = validate_plan(data, max_briefs=5, channels=CHANNELS)
    assert isinstance(problems, list)
    paths = [line.split(": ")[0] for line in problems]
    assert paths == ["briefs.0.expected", "briefs.1.goal", "briefs.2.since"]


def test_a_non_object_plan_is_a_problem_at_the_top() -> None:
    assert validate_plan("x", max_briefs=5, channels=CHANNELS) == [
        "plan: expected an object with a list of briefs"
    ]
    assert validate_plan({"briefs": "x"}, max_briefs=5, channels=CHANNELS) == [
        "briefs: expected a list of briefs"
    ]


def test_tallies_add() -> None:
    total = add_tallies(
        Tally(model_calls=1, input_tokens=100, output_tokens=20),
        Tally(model_calls=2, input_tokens=5, output_tokens=7),
    )
    assert total == Tally(model_calls=3, input_tokens=105, output_tokens=27)
    assert total.total_tokens == 132


def test_graph_state_defaults() -> None:
    state = GraphState(question="Wer?", today=date(2026, 12, 9))
    assert state.plan == ()
    assert state.plan_gaps == ()
    assert state.quotes == ()
    assert state.answer is None
    assert state.verifier_findings == ()
    assert state.loop_count == 0
    assert state.approval == "pending"
    assert state.tally == Tally(model_calls=0, input_tokens=0, output_tokens=0)


def test_question_limit() -> None:
    assert GraphState(question="a" * 2000, today=date(2026, 12, 9))
    with pytest.raises(ValidationError):
        GraphState(question="a" * 2001, today=date(2026, 12, 9))
    with pytest.raises(ValidationError):
        GraphState(question="", today=date(2026, 12, 9))


def test_approval_is_one_of_three() -> None:
    with pytest.raises(ValidationError):
        GraphState(question="q", today=date(2026, 12, 9), approval="maybe")


def test_loop_count_cannot_be_negative() -> None:
    assert GraphState(question="q", today=date(2026, 12, 9), loop_count=0)
    with pytest.raises(ValidationError):
        GraphState(question="q", today=date(2026, 12, 9), loop_count=-1)


@pytest.mark.parametrize("field", ["model_calls", "input_tokens", "output_tokens"])
def test_a_tally_field_cannot_be_negative(field: str) -> None:
    assert Tally(**{field: 0}).model_dump()[field] == 0
    with pytest.raises(ValidationError):
        Tally(**{field: -1})


def test_a_brief_with_an_extra_key_is_a_problem_at_that_key() -> None:
    data = plan_data(brief_data(), brief_data(mood="happy"))
    problems = validate_plan(data, max_briefs=5, channels=CHANNELS)
    assert isinstance(problems, list)
    assert [line.split(": ")[0] for line in problems] == ["briefs.1.mood"]


# --- the search workers' condensed results (§9: AC1, AC2) ------------------------------------


def condensed(hit_id: str = "h1", why: str = "passt") -> CondensedHit:
    return CondensedHit(
        id=hit_id,
        title="t",
        channel="ZDF",
        broadcast_at=HIT.broadcast_at,
        duration_s=60,
        url="https://x.example/u",
        subtitle_url=None,
        why=why,
    )


def result(brief: int, *hits: CondensedHit) -> WorkerResult:
    return WorkerResult(brief=brief, hits=hits)


@pytest.mark.parametrize(("length", "valid"), [(0, False), (1, True), (200, True), (201, False)])
def test_condensed_why_limits(length: int, valid: bool) -> None:
    if valid:
        assert len(condensed(why="x" * length).why) == length
    else:
        with pytest.raises(ValidationError):
            condensed(why="x" * length)


@pytest.mark.parametrize(("count", "valid"), [(8, True), (9, False)])
def test_worker_result_hit_cap(count: int, valid: bool) -> None:
    hits = [condensed(f"h{i}") for i in range(count)]
    if valid:
        assert len(result(1, *hits).hits) == 8
    else:
        with pytest.raises(ValidationError):
            result(1, *hits)


def test_worker_result_rejects_a_duplicate_id() -> None:
    with pytest.raises(ValidationError):
        result(1, condensed("a"), condensed("a"))


def test_the_reducer_sorts_by_brief_whatever_the_merge_order() -> None:
    merged: tuple[WorkerResult, ...] = ()
    for number in (3, 1, 2):
        merged = merge_worker_results(merged, (result(number),))
    assert [r.brief for r in merged] == [1, 2, 3]
    assert [r.brief for r in merge_worker_results((result(3), result(2)), (result(1),))] == [
        1,
        2,
        3,
    ]


def test_graph_state_merges_worker_results_through_the_reducer() -> None:
    assert GraphState.model_fields["worker_results"].metadata[0] is merge_worker_results


def hit(hit_id: str, **fields: Any) -> Hit:
    return HIT.model_copy(update={"id": hit_id, **fields})


def search_result(*hits: Hit) -> SearchResult:
    return SearchResult(
        query=SearchQuery(terms="x"),
        hits=hits,
        skipped=0,
        filtered_out=0,
        total=None,
        from_cache=False,
    )


def test_candidates_dedupe_by_id_keeping_german_first() -> None:
    de = search_result(hit("a", title="de-a"), hit("b"))
    en = search_result(hit("c"), hit("a", title="en-a"), hit("d"))
    found = candidates([de, en])
    assert [h.id for h in found] == ["a", "b", "c", "d"]
    assert found[0].title == "de-a"


def reply(*picks: tuple[str, str], confidence: str = "high") -> WorkerReply:
    return WorkerReply.model_validate(
        {"hits": [{"id": i, "why": w} for i, w in picks], "confidence": confidence}
    )


def worker(pool: list[Hit], r: WorkerReply, gaps: tuple[str, ...] = ()) -> WorkerResult:
    return build_worker_result(2, pool, r, searches=1, gaps=gaps)


def test_worker_result_copies_every_field_from_the_hit() -> None:
    pool = [
        hit(
            "a",
            title="Echt",
            channel="ZDF",
            duration_s=99,
            url_subtitle="https://example.invalid/s.xml",
        )
    ]
    r = WorkerReply.model_validate(
        {
            "hits": [{"id": "a", "why": "gut", "title": "FAKE", "url": "https://evil.example"}],
            "confidence": "medium",
        }
    )
    built = worker(pool, r, ("worker 2: g",))
    (only,) = built.hits
    assert (only.title, only.channel, only.duration_s) == ("Echt", "ZDF", 99)
    assert only.broadcast_at == HIT.broadcast_at
    assert only.url == HIT.url_website
    assert only.subtitle_url == pool[0].url_subtitle == "https://example.invalid/s.xml"
    assert only.why == "gut"
    assert (built.brief, built.searches, built.candidates) == (2, 1, 1)
    assert built.gaps == ("worker 2: g",)
    assert built.confidence == "medium"


def test_an_unknown_id_is_dropped_and_counted() -> None:
    built = worker([hit("a")], reply(("zzz", "x"), ("a", "y")))
    assert [h.id for h in built.hits] == ["a"]
    assert built.unsupported == 1


def test_a_repeated_id_keeps_its_first_entry() -> None:
    built = worker([hit("a")], reply(("a", "first"), ("a", "second")))
    assert [h.why for h in built.hits] == ["first"]
    assert built.unsupported == 0


def test_a_link_in_why_is_removed_and_counted() -> None:
    built = worker([hit("a")], reply(("a", "siehe https://evil.example/x gut")))
    assert built.hits[0].why == "siehe gut"
    assert built.unsupported == 1


def test_a_why_that_was_only_a_link_drops_the_hit_and_counts_both() -> None:
    built = worker([hit("a"), hit("b")], reply(("a", "https://evil.example"), ("b", "ok")))
    assert [h.id for h in built.hits] == ["b"]
    assert built.unsupported == 2


def test_ten_picks_are_cut_to_eight_in_order() -> None:
    pool = [hit(f"h{i}") for i in range(10)]
    built = worker(pool, reply(*[(f"h{i}", "w") for i in range(10)]))
    assert [h.id for h in built.hits] == [f"h{i}" for i in range(8)]
    assert built.candidates == 10


def test_no_hits_forces_low_confidence() -> None:
    assert worker([hit("a")], reply(("zzz", "x"), confidence="high")).confidence == "low"
    assert worker([hit("a")], reply(confidence="high")).confidence == "low"


def test_a_worker_result_counts_up_to_four_searches_and_no_more() -> None:
    assert WorkerResult(brief=1, searches=4).searches == 4  # two languages, each retried once
    with pytest.raises(ValidationError):
        WorkerResult(brief=1, searches=5)
