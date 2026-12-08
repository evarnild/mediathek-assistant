"""The answer schema and the citation check (spec B1, B2, AC1). Pure: no I/O."""

from datetime import UTC, datetime
from typing import Any

import pytest
from pydantic import ValidationError

from mediathek.search import Hit
from mediathek.state import Draft, build_answer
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
