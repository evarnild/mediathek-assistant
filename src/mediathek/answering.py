"""From the workers' results to the answer's inputs (§15): the reading list, the check of a
reader's quotes and the model-free answers. Pure: no I/O, no model library.

The reader and synthesiser nodes (`synthesis.py`) call these; the checks live here so they are
tested without a model and so the synthesiser can only cite what a worker returned and a
reader verified.
"""

from collections.abc import Mapping, Sequence
from typing import Annotated

from pydantic import BaseModel, ConfigDict, Field, StringConstraints

from mediathek.search import Hit
from mediathek.state import (
    OPEN_QUESTIONS_MAX,
    QUOTE_START_TOLERANCE_S,
    Answer,
    CondensedHit,
    Draft,
    DraftQuote,
    Group,
    Item,
    Quote,
    Tally,
    WorkerResult,
    _matching_cue,
)
from mediathek.subtitles import Cue, format_timestamp

QUOTES_PER_HIT = 3
GAP_MAX = 300
BUDGET_MARK = "token budget of"  # the wording of every budget gap (§8 B10, §9 B9, §15 B7)
_CONFIDENCE_RANK = {"high": 0, "medium": 1, "low": 2}


class _Frozen(BaseModel):
    model_config = ConfigDict(frozen=True)


class ReadEntry(_Frozen):
    """One programme to read: its 1-based place in the reading list, the brief that found it."""

    position: int
    brief: int
    hit: CondensedHit


class ReadTask(_Frozen):
    """What `Send` carries to one reader (B2)."""

    entry: ReadEntry
    goal: str
    question: str
    tally: Tally = Tally()


# Interpretation (spec I1): nothing ranks hits across briefs, so read round by round: the
# k-th hit of each worker, workers by confidence and then brief, to spread over the briefs.
def reading_list(results: Sequence[WorkerResult], limit: int) -> tuple[ReadEntry, ...]:
    """Up to `limit` hits to read: subtitles only, an id once, round-robin (B1)."""
    workers = sorted(results, key=lambda r: (_CONFIDENCE_RANK[r.confidence], r.brief))
    entries: list[ReadEntry] = []
    taken: set[str] = set()
    rounds = max((len(r.hits) for r in workers), default=0)
    for k in range(rounds):
        for result in workers:
            if k >= len(result.hits):
                continue
            hit = result.hits[k]
            if hit.subtitle_url is None or hit.id in taken or len(entries) >= limit:
                continue
            taken.add(hit.id)
            entries.append(ReadEntry(position=len(entries) + 1, brief=result.brief, hit=hit))
    return tuple(entries)


# The docstrings below are sent to the model as the tool's description, so they address it.
class ReaderQuote(_Frozen):
    """One quote: the start of the subtitle line and its words, exactly as shown."""

    start_s: Annotated[float, Field(ge=0, allow_inf_nan=False)]
    text: Annotated[str, StringConstraints(max_length=400)]


class ReaderReply(_Frozen):
    """The quotes that best serve the question, at most 3; none is a valid answer."""

    model_config = ConfigDict(frozen=True, extra="ignore")

    quotes: Annotated[tuple[ReaderQuote, ...], Field(max_length=20)]


def cue_line(cue: Cue) -> str:
    return f"[{format_timestamp(cue.start_s)}] {' '.join(cue.text.split())}"


def shown_cues(cues: Sequence[Cue], max_chars: int) -> tuple[Cue, ...]:
    """The leading cues whose `[hh:mm:ss] text` lines fit in `max_chars` (the baseline's rule),
    which are the only cues a quote may be checked against (B5)."""
    used = 0
    shown: list[Cue] = []
    for cue in cues:
        used += len(cue_line(cue)) + 1
        if used > max_chars:
            break
        shown.append(cue)
    return tuple(shown)


def check_quotes(
    hit: CondensedHit, position: int, shown: tuple[Cue, ...], reply: ReaderReply
) -> tuple[tuple[Quote, ...], int]:
    """The reply's quotes that match a shown cue (start within 1 s, text in the cue or the cue
    plus the next: `build_answer`'s rule), and how many did not. A repeated cue keeps its
    first quote; at most 3 are kept, in time order (B5)."""
    kept: dict[float, Quote] = {}
    unsupported = 0
    for quote in reply.quotes:
        draft = DraftQuote(hit_id=hit.id, start_s=quote.start_s, text=quote.text)
        cue = _matching_cue(draft, shown)
        if cue is None:
            unsupported += 1
        elif cue.start_s not in kept and len(kept) < QUOTES_PER_HIT:
            kept[cue.start_s] = Quote(
                hit_id=hit.id,
                start_s=cue.start_s,
                text=quote.text.strip(),
                title=hit.title,
                url=hit.url,
                position=position,
            )
    return tuple(sorted(kept.values(), key=lambda q: q.start_s)), unsupported


def as_sources(results: Sequence[WorkerResult]) -> dict[str, Hit]:
    """Every condensed hit as a `Hit`, so `build_answer` takes it unchanged (B11). The film-list
    fields the handoff left out stay empty."""
    sources: dict[str, Hit] = {}
    for result in results:
        for hit in result.hits:
            sources.setdefault(
                hit.id,
                Hit(
                    id=hit.id,
                    channel=hit.channel,
                    topic="",
                    title=hit.title,
                    description=None,
                    broadcast_at=hit.broadcast_at,
                    duration_s=hit.duration_s,
                    url_website=hit.url,
                    url_subtitle=hit.subtitle_url,
                ),
            )
    return sources


def quote_evidence(quotes: Sequence[Quote]) -> dict[str, tuple[Cue, ...]]:
    """Each verified quote as a cue of its own: a draft quote must repeat one (B11)."""
    evidence: dict[str, list[Cue]] = {}
    for quote in quotes:
        cue = Cue(start_s=quote.start_s, end_s=quote.start_s, text=quote.text)
        evidence.setdefault(quote.hit_id, []).append(cue)
    return {hit_id: tuple(cues) for hit_id, cues in evidence.items()}


def single_verified(draft: Draft, quotes: Sequence[Quote]) -> tuple[Draft, int]:
    """The draft without quotes that are not inside one verified quote of their hit (start
    within 1 s, case and whitespace ignored), and how many were dropped. `build_answer` alone
    lets a quote span two adjacent evidence cues, which would splice two verified quotes."""

    def inside(quote: DraftQuote) -> bool:
        wanted = " ".join(quote.text.split()).casefold()
        return bool(wanted) and any(
            q.hit_id == quote.hit_id
            and abs(q.start_s - quote.start_s) <= QUOTE_START_TOLERANCE_S
            and wanted in " ".join(q.text.split()).casefold()
            for q in quotes
        )

    kept = tuple(q for q in draft.quotes if inside(q))
    return draft.model_copy(update={"quotes": kept}), len(draft.quotes) - len(kept)


def all_gaps(
    plan_gaps: Sequence[str], results: Sequence[WorkerResult], reader_gaps: Sequence[str]
) -> tuple[str, ...]:
    """The plan's, then each worker's, then the readers' gaps, in that order."""
    return (*plan_gaps, *(g for r in results for g in r.gaps), *reader_gaps)


def budget_gap(gaps: Sequence[str]) -> str | None:
    """The first gap that records a spent token budget, if any."""
    return next((gap for gap in gaps if BUDGET_MARK in gap), None)


def subtitle_reads(results: Sequence[WorkerResult], reader_gaps: Sequence[str], limit: int) -> int:
    """Readers that fetched: those dispatched less those stopped by the budget before a fetch."""
    stopped = sum(BUDGET_MARK in gap for gap in reader_gaps)
    return len(reading_list(results, limit)) - stopped


def _questions(gaps: Sequence[str]) -> tuple[str, ...]:
    return tuple(gap[:GAP_MAX] for gap in gaps[:OPEN_QUESTIONS_MAX])


def fallback_answer(
    question: str,
    results: Sequence[WorkerResult],
    goals: Mapping[int, str],
    quotes: Sequence[Quote],
    gaps: Sequence[str],
    *,
    stop_reason: str,
    unsupported: int,
) -> Answer:
    """The answer without a model (B12): one group per worker result with hits, labelled
    `Brief <n>: <goal>`, each item's summary its `why`, the verified quotes, the first 5 gaps
    as open questions, and always partial (Interpretation I6: the workers' ranked hits are
    still the editor's result)."""
    groups = tuple(
        Group(
            label=f"Brief {result.brief}: {goals.get(result.brief, '')}",
            items=tuple(
                Item(
                    hit_id=hit.id,
                    title=hit.title,
                    channel=hit.channel,
                    broadcast_at=hit.broadcast_at,
                    duration_s=hit.duration_s,
                    url=hit.url,
                    summary=hit.why,
                )
                for hit in result.hits
            ),
        )
        for result in results
        if result.hits
    )
    return Answer(
        question=question,
        groups=groups,
        quotes=tuple(quotes),
        open_questions=_questions(gaps),
        complete=False,
        stop_reason=stop_reason,
        unsupported=unsupported,
    )


def no_hits_answer(question: str, gaps: Sequence[str], *, unsupported: int = 0) -> Answer:
    """No condensed hit anywhere: no groups, the gaps as open questions (B13)."""
    return fallback_answer(
        question, (), {}, (), gaps, stop_reason="no hits", unsupported=unsupported
    )
