"""The pure side of §15: the reading list, the quote check, the reducers, the model-free
answers and `build_answer` over condensed hits (AC1, AC2)."""

from datetime import UTC, datetime
from typing import Any

from mediathek.answering import (
    ReaderReply,
    all_gaps,
    as_sources,
    budget_gap,
    check_quotes,
    fallback_answer,
    no_hits_answer,
    quote_evidence,
    reading_list,
    shown_cues,
    subtitle_reads,
)
from mediathek.state import (
    CondensedHit,
    Draft,
    GraphState,
    Quote,
    WorkerResult,
    build_answer,
    merge_ordered,
)
from mediathek.subtitles import Cue


def chit(hit_id: str, subtitles: bool = True, title: str | None = None) -> CondensedHit:
    return CondensedHit(
        id=hit_id,
        title=title or f"title {hit_id}",
        channel="NDR",
        broadcast_at=datetime(2025, 7, 1, 20, 15, tzinfo=UTC),
        duration_s=600,
        url=f"https://example.invalid/{hit_id}",
        subtitle_url=f"https://example.invalid/{hit_id}.xml" if subtitles else None,
        why=f"why {hit_id}",
    )


def result(brief: int, *ids: str, confidence: Any = "high", **kw: Any) -> WorkerResult:
    hits = tuple(chit(i, subtitles=not i.startswith("n")) for i in ids)
    return WorkerResult(brief=brief, hits=hits, confidence=confidence, **kw)


def ids(entries: Any) -> list[str]:
    return [e.hit.id for e in entries]


# --- AC1: the reading list ---------------------------------------------------------------


def test_the_list_goes_round_by_round_not_worker_by_worker() -> None:
    results = [result(1, "a1", "a2", "a3"), result(2, "b1", "b2")]
    assert ids(reading_list(results, 5)) == ["a1", "b1", "a2", "b2", "a3"]


def test_high_confidence_workers_come_first_then_the_brief() -> None:
    results = [
        result(1, "a1", confidence="low"),
        result(2, "b1", confidence="medium"),
        result(3, "c1", confidence="high"),
        result(4, "d1", confidence="high"),
    ]
    assert ids(reading_list(results, 5)) == ["c1", "d1", "b1", "a1"]


def test_a_hit_without_subtitles_is_skipped() -> None:
    entries = reading_list([result(1, "n1", "a1")], 5)
    assert ids(entries) == ["a1"]


def test_an_id_found_twice_is_read_once_and_keeps_the_first_brief() -> None:
    entries = reading_list([result(1, "x", "a2"), result(2, "x", "b2")], 5)
    assert ids(entries) == ["x", "a2", "b2"]
    assert entries[0].brief == 1


def test_the_list_stops_at_the_limit_and_numbers_from_one() -> None:
    entries = reading_list([result(1, "a1", "a2", "a3", "a4", "a5", "a6")], 4)
    assert ids(entries) == ["a1", "a2", "a3", "a4"]
    assert [e.position for e in entries] == [1, 2, 3, 4]


def test_empty_results_and_no_subtitles_give_an_empty_list() -> None:
    assert reading_list([], 4) == ()
    assert reading_list([result(1), result(2, "n1")], 4) == ()


# --- AC2: the check ----------------------------------------------------------------------

CUES = (
    Cue(start_s=10.0, end_s=12.0, text="Der Leuchtturm steht seit 1900"),
    Cue(start_s=12.0, end_s=14.0, text="direkt an der Küste."),
    Cue(start_s=60.0, end_s=62.0, text="Ein zweiter Satz."),
    Cue(start_s=90.0, end_s=92.0, text="Ein dritter Satz."),
    Cue(start_s=120.0, end_s=122.0, text="Ein vierter Satz."),
)


def reply(*quotes: tuple[float, str]) -> ReaderReply:
    return ReaderReply.model_validate({"quotes": [{"start_s": s, "text": t} for s, t in quotes]})


def check(
    *quotes: tuple[float, str], shown: tuple[Cue, ...] = CUES
) -> tuple[tuple[Quote, ...], int]:
    return check_quotes(chit("h1", title="Leuchttürme"), 2, shown, reply(*quotes))


def test_a_quote_within_a_second_is_kept_with_the_hits_title_and_url() -> None:
    kept, dropped = check((10.9, "Der Leuchtturm steht seit 1900"))
    assert dropped == 0
    (quote,) = kept
    assert (quote.hit_id, quote.start_s, quote.title) == ("h1", 10.0, "Leuchttürme")
    assert quote.url == "https://example.invalid/h1"
    assert quote.position == 2


def test_the_tolerance_is_one_second_inclusive() -> None:
    assert check((11.0, "Der Leuchtturm steht seit 1900"))[1] == 0
    assert check((11.01, "Der Leuchtturm steht seit 1900"))[1] == 1
    assert check((9.0, "Der Leuchtturm steht seit 1900"))[1] == 0


def test_a_quote_at_two_seconds_a_changed_word_or_empty_text_is_dropped_and_counted() -> None:
    kept, dropped = check(
        (12.0 + 1.5, "Ein zweiter Satz."), (60.0, "Ein anderer Satz."), (60.0, "")
    )
    assert kept == ()
    assert dropped == 3


def test_case_and_whitespace_are_ignored_and_the_next_cue_may_complete_the_quote() -> None:
    kept, _ = check((10.0, "  der LEUCHTTURM steht seit 1900 direkt an der Küste."))
    assert len(kept) == 1


def test_a_quote_from_a_cue_past_the_cut_is_dropped() -> None:
    shown = CUES[:3]
    kept, dropped = check((90.0, "Ein dritter Satz."), shown=shown)
    assert (kept, dropped) == ((), 1)
    assert len(check((90.0, "Ein dritter Satz."))[0]) == 1  # shown in full, it is kept


def test_a_repeated_cue_keeps_its_first_quote() -> None:
    kept, dropped = check((10.0, "Der Leuchtturm"), (10.5, "seit 1900"))
    assert [q.text for q in kept] == ["Der Leuchtturm"]
    assert dropped == 0


def test_four_quotes_are_cut_to_three_in_time_order() -> None:
    kept, _ = check(
        (120.0, "Ein vierter Satz."),
        (90.0, "Ein dritter Satz."),
        (60.0, "Ein zweiter Satz."),
        (10.0, "Der Leuchtturm"),
    )
    assert [q.start_s for q in kept] == [60.0, 90.0, 120.0]


def test_shown_cues_cut_at_the_character_limit() -> None:
    # "[00:00:10] Der Leuchtturm steht seit 1900" is 41 characters, 42 with its newline
    assert shown_cues(CUES, 41) == ()
    assert shown_cues(CUES, 42) == CUES[:1]
    assert shown_cues(CUES, 100_000) == CUES
    assert shown_cues([], 100) == ()


# --- the reducers (B8) -------------------------------------------------------------------


def q(position: int, start: float, hit_id: str = "h") -> Quote:
    return Quote(hit_id=hit_id, start_s=start, text="t", title="t", url="u", position=position)


def test_quotes_merge_by_reading_position_whichever_reader_finishes_first() -> None:
    late, early = (q(3, 5.0), q(3, 9.0)), (q(1, 7.0),)
    assert merge_ordered(late, early) == merge_ordered(early, late) == (*early, *late)
    assert merge_ordered((), ()) == ()


def test_gaps_merge_by_reading_position() -> None:
    assert merge_ordered(((2, "b"),), ((1, "a"),)) == ((1, "a"), (2, "b"))


def test_the_state_fields_use_the_reducers() -> None:
    state = GraphState(question="q", today=datetime(2026, 1, 1).date())
    assert state.reader_gaps == () and state.quotes == () and state.quotes_unsupported == 0


# --- the model-free answers (B12, B13) ---------------------------------------------------


def test_the_fallback_answer_field_by_field() -> None:
    results = [result(1, "a1", "a2"), result(2), result(3, "c1")]
    gaps = tuple(f"gap {i}" for i in range(7))
    answer = fallback_answer(
        "Frage?",
        results,
        {1: "g1", 2: "g2", 3: "g3"},
        [q(1, 3.0, "a1")],
        gaps,
        stop_reason="synthesiser failed: boom",
        unsupported=2,
    )
    assert answer.question == "Frage?"
    assert [g.label for g in answer.groups] == ["Brief 1: g1", "Brief 3: g3"]
    assert [i.hit_id for i in answer.groups[0].items] == ["a1", "a2"]
    first = answer.groups[0].items[0]
    assert (first.summary, first.url, first.title) == (
        "why a1",
        "https://example.invalid/a1",
        "title a1",
    )
    assert [x.hit_id for x in answer.quotes] == ["a1"]
    assert answer.open_questions == gaps[:5]
    assert (answer.complete, answer.stop_reason, answer.unsupported) == (
        False,
        "synthesiser failed: boom",
        2,
    )


def test_the_no_hits_answer() -> None:
    answer = no_hits_answer("Frage?", ["g" * 400, "b"], unsupported=1)
    assert answer.groups == () and answer.quotes == ()
    assert answer.open_questions == ("g" * 300, "b")
    assert (answer.complete, answer.stop_reason, answer.unsupported) == (False, "no hits", 1)


def test_gaps_are_ordered_plan_workers_readers_and_a_budget_gap_is_found() -> None:
    results = [result(1, gaps=("worker 1: x",)), result(2, gaps=("worker 2: y",))]
    gaps = all_gaps(("planner: p",), results, ["reader h: z"])
    assert gaps == ("planner: p", "worker 1: x", "worker 2: y", "reader h: z")
    assert budget_gap(gaps) is None
    assert budget_gap((*gaps, "reader h: token budget of 5 spent")) == (
        "reader h: token budget of 5 spent"
    )


# --- build_answer over condensed hits (B11) ----------------------------------------------


def test_build_answer_takes_condensed_sources_and_drops_an_unknown_id() -> None:
    sources = as_sources([result(1, "a1")])
    draft = Draft.model_validate(
        {
            "groups": [
                {
                    "label": "L",
                    "items": [{"hit_id": "a1", "summary": "s"}, {"hit_id": "zz", "summary": "s"}],
                }
            ]
        }
    )
    answer = build_answer("q", draft, sources, {}, complete=True, stop_reason=None)
    (item,) = answer.groups[0].items
    assert (item.title, item.channel, item.duration_s, item.url) == (
        "title a1",
        "NDR",
        600,
        "https://example.invalid/a1",
    )
    assert answer.unsupported == 1


def test_a_quote_the_reader_never_verified_is_dropped_by_build_answer() -> None:
    sources = as_sources([result(1, "a1")])
    verified = [q(1, 10.0, "a1")]
    verified = [verified[0].model_copy(update={"text": "Der Leuchtturm steht seit 1900"})]
    draft = Draft.model_validate(
        {
            "quotes": [
                {"hit_id": "a1", "start_s": 10.0, "text": "Der Leuchtturm steht seit 1900"},
                {"hit_id": "a1", "start_s": 60.0, "text": "Ein zweiter Satz."},
            ]
        }
    )
    answer = build_answer(
        "q", draft, sources, quote_evidence(verified), complete=True, stop_reason=None
    )
    assert [x.text for x in answer.quotes] == ["Der Leuchtturm steht seit 1900"]
    assert answer.unsupported == 1


def test_subtitle_reads_are_the_dispatched_readers_less_the_budget_stops() -> None:
    results = [result(1, "a1", "a2", "a3")]
    assert subtitle_reads(results, [], 2) == 2
    assert (
        subtitle_reads(results, ["reader a2: token budget of 5 spent", "reader a1: no cues"], 3)
        == 2
    )
    assert subtitle_reads([], [], 4) == 0
