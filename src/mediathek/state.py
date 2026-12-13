"""The answer schema both the single-agent baseline and the multi-agent graph produce, and
the citation check that builds it from a model's draft; also the graph's state (the search
brief, the plan, the tally) and the pure check of a planner's reply.

Pure: no I/O, no model library. Interpretation (spec): the outline says the baseline has "the
same output schema as the multi-agent graph"; no graph exists yet, so this module defines
the schema (B1) and session 2 adopts it.
"""

import operator
import re
from collections.abc import Mapping, Sequence
from datetime import date, datetime
from typing import Annotated, Any, Literal

from pydantic import (
    BaseModel,
    ConfigDict,
    Field,
    StringConstraints,
    ValidationError,
    model_validator,
)

from mediathek.search import TERMS_MAX, Hit, SearchQuery, SearchResult
from mediathek.subtitles import Cue

OPEN_QUESTIONS_MAX = 5
QUOTE_START_TOLERANCE_S = 1.0

# Plan-level guards against runaway model output; a draft over them is "no structured answer".
_LABEL_MAX, _SUMMARY_MAX, _QUOTE_MAX, _QUESTION_MAX, _LIST_MAX = 80, 600, 400, 300, 50


class _Frozen(BaseModel):
    model_config = ConfigDict(frozen=True)


class Item(_Frozen):
    """One programme. Everything but `summary` is copied from the recorded hit."""

    hit_id: str
    title: str
    channel: str
    broadcast_at: datetime
    duration_s: int | None
    url: str
    summary: str


class Group(_Frozen):
    """Programmes of one format or topic, such as "Dokumentation"."""

    label: str
    items: tuple[Item, ...]


class Quote(_Frozen):
    """A quote checked against a subtitle cue of the hit; `start_s` is that cue's start."""

    hit_id: str
    start_s: float
    text: str
    # Copied from the recorded hit (`url_website`), never from the model, so a quote shown
    # outside its item still names its source.
    title: str
    url: str
    position: int = Field(default=0, ge=0, exclude=True)  # reading-list rank (§15 B8), not shown


class Answer(_Frozen):
    question: str
    groups: tuple[Group, ...]
    quotes: tuple[Quote, ...]
    open_questions: tuple[str, ...]
    complete: bool
    stop_reason: str | None  # None when complete
    unsupported: int  # claims dropped because the tools did not return them


class _Draft(BaseModel):
    # Extra keys (a link or title the model made up) are ignored, never read.
    model_config = ConfigDict(frozen=True, extra="ignore")


class DraftItem(_Draft):
    hit_id: str
    summary: Annotated[str, StringConstraints(max_length=_SUMMARY_MAX)]


class DraftGroup(_Draft):
    label: Annotated[str, StringConstraints(max_length=_LABEL_MAX)]
    items: Annotated[tuple[DraftItem, ...], Field(max_length=_LIST_MAX)]


class DraftQuote(_Draft):
    hit_id: str
    start_s: Annotated[float, Field(ge=0, allow_inf_nan=False)]
    text: Annotated[str, StringConstraints(max_length=_QUOTE_MAX)]


class Draft(_Draft):
    """What the model hands over through the `answer` tool. Untrusted until built."""

    groups: Annotated[tuple[DraftGroup, ...], Field(max_length=_LIST_MAX)] = ()
    quotes: Annotated[tuple[DraftQuote, ...], Field(max_length=_LIST_MAX)] = ()
    open_questions: Annotated[
        tuple[Annotated[str, StringConstraints(max_length=_QUESTION_MAX)], ...],
        Field(max_length=_LIST_MAX),
    ] = ()


_LINK = re.compile(r"(?:https?://|www\.)\S*", re.IGNORECASE)


def _without_links(text: str) -> tuple[str, int]:
    """The text with every URL removed and whitespace collapsed, and how many were removed.

    Interpretation (spec): a URL runs from its `http://`, `https://` or `www.` to the next
    whitespace, wherever it starts, so `(https://x.example)` does not slip through.
    """
    cleaned, removed = _LINK.subn("", text)
    return " ".join(cleaned.split()), removed


def _normal(text: str) -> str:
    return " ".join(text.split()).casefold()


def _matching_cue(quote: DraftQuote, cues: tuple[Cue, ...]) -> Cue | None:
    wanted = _normal(quote.text)
    if not wanted:
        return None
    for index, cue in enumerate(cues):
        if abs(cue.start_s - quote.start_s) > QUOTE_START_TOLERANCE_S:
            continue
        following = cues[index + 1].text if index + 1 < len(cues) else ""
        if wanted in _normal(cue.text) or wanted in _normal(f"{cue.text} {following}"):
            return cue
    return None


def build_answer(
    question: str,
    draft: Draft,
    seen: Mapping[str, Hit],
    read: Mapping[str, tuple[Cue, ...]],
    *,
    complete: bool,
    stop_reason: str | None,
) -> Answer:
    """Turn the model's draft into an `Answer`, keeping only what the tools returned.

    Interpretation (spec): "every claim tied to a hit id or quote" is enforced here, not left
    to the prompt. An item needs a hit id seen in a search; its title, channel, date,
    duration and link come from that hit, never from the model. A quote needs the hit's
    subtitles read in this run and a cue starting within 1 s whose text (whitespace and case
    ignored), alone or joined with the next cue, contains it. Anything else is dropped and
    counted in `unsupported`. Links in the free text (summary, label, open questions) are
    removed and counted too, so the only links in an `Answer` are the hits' own.
    """
    unsupported = 0

    def free_text(text: str) -> str:
        nonlocal unsupported
        cleaned, removed = _without_links(text)
        unsupported += removed
        return cleaned

    groups: list[Group] = []
    for draft_group in draft.groups:
        items: list[Item] = []
        for entry in draft_group.items:
            hit = seen.get(entry.hit_id)
            if hit is None:
                unsupported += 1
                continue
            items.append(
                Item(
                    hit_id=hit.id,
                    title=hit.title,
                    channel=hit.channel,
                    broadcast_at=hit.broadcast_at,
                    duration_s=hit.duration_s,
                    url=hit.url_website,
                    summary=free_text(entry.summary),
                )
            )
        label = free_text(draft_group.label)
        if items:
            groups.append(Group(label=label, items=tuple(items)))
    quotes: list[Quote] = []
    for draft_quote in draft.quotes:
        hit = seen.get(draft_quote.hit_id)
        cue = None if hit is None else _matching_cue(draft_quote, read.get(hit.id, ()))
        if hit is None or cue is None:
            unsupported += 1
            continue
        quotes.append(
            Quote(
                hit_id=hit.id,
                start_s=cue.start_s,
                text=draft_quote.text.strip(),
                title=hit.title,
                url=hit.url_website,
            )
        )
    questions = tuple(q for q in (free_text(text) for text in draft.open_questions) if q)
    return Answer(
        question=question,
        groups=tuple(groups),
        quotes=tuple(quotes),
        open_questions=questions[:OPEN_QUESTIONS_MAX],
        complete=complete,
        stop_reason=stop_reason,
        unsupported=unsupported,
    )


# --- the graph's state (§8) ---------------------------------------------------------------

BRIEF_TEXT_MAX = 300
QUESTION_MAX = 2_000

_Text = Annotated[str, StringConstraints(strip_whitespace=True, min_length=1)]


# Interpretations (spec): I2, the German and the English terms are one query string each, not
# lists, because MediathekViewWeb takes one `terms` string per request and the worker makes at
# most two requests per brief. I4, "channel or time filters" is one channel (exact, from the
# configured list) or none, and a `since` date or none; either, both or neither.
# The docstrings below are sent to the model as the tool's description, so they address it.
class Brief(BaseModel):
    """One search task for one worker."""

    model_config = ConfigDict(frozen=True, extra="forbid")

    goal: Annotated[_Text, Field(max_length=BRIEF_TEXT_MAX, description="what this search is for")]
    terms_de: Annotated[
        _Text, Field(max_length=TERMS_MAX, description="German query terms, one string")
    ]
    terms_en: Annotated[
        _Text, Field(max_length=TERMS_MAX, description="English query terms, one string")
    ]
    channel: str | None = Field(
        default=None, description="one channel from the allowed list, or null for any"
    )
    since: date | None = Field(
        default=None, description="earliest broadcast date, YYYY-MM-DD, or null for any"
    )
    expected: Annotated[
        _Text, Field(max_length=BRIEF_TEXT_MAX, description="what a good result looks like")
    ]

    def queries(self) -> tuple[SearchQuery, ...]:
        """The requests step 2.2 runs: one per language, or one when the terms match."""
        de = SearchQuery(terms=self.terms_de, channel=self.channel, since=self.since)
        en = SearchQuery(terms=self.terms_en, channel=self.channel, since=self.since)
        if _normal(self.terms_de) == _normal(self.terms_en):
            return (de,)
        return (de, en)


class Plan(BaseModel):
    """The plan: the search briefs, in the order they matter."""

    model_config = ConfigDict(frozen=True, extra="forbid")

    briefs: tuple[Brief, ...]


def _path(location: Sequence[object]) -> str:
    return ".".join(str(part) for part in location)


def _brief_problems(index: int, raw: object, channels: Sequence[str]) -> Brief | list[str]:
    try:
        brief = Brief.model_validate(raw)
    except ValidationError as error:
        return [
            f"{_path(('briefs', index, *item['loc']))}: {item['msg']}" for item in error.errors()
        ]
    if brief.channel is not None and brief.channel not in channels:
        return [f'briefs.{index}.channel: "{brief.channel}" is not one of {", ".join(channels)}']
    return brief


def validate_plan(raw: object, *, max_briefs: int, channels: Sequence[str]) -> Plan | list[str]:
    """Check a model's structured reply (plain data). Returns the plan or its problems,
    each `<path>: <message>`. Never raises on bad input and calls nothing.

    Interpretation (spec I1): "3-5 tasks" and "simple questions get 1" are read together as
    1 to `max_briefs` briefs; whether a question is simple is the prompt's judgement, not
    checked here. Two briefs with identical queries are invalid: a duplicate wastes a worker.
    The channel match is exact and case-sensitive (B4).
    """
    if not isinstance(raw, Mapping):
        return ["plan: expected an object with a list of briefs"]
    briefs_raw = raw.get("briefs")
    if not isinstance(briefs_raw, list | tuple):
        return ["briefs: expected a list of briefs"]
    if not briefs_raw:
        return ["briefs: at least 1 brief is required"]
    if len(briefs_raw) > max_briefs:
        return [f"briefs: at most {max_briefs} briefs are allowed, got {len(briefs_raw)}"]
    problems: list[str] = []
    briefs: list[Brief] = []
    for index, item in enumerate(briefs_raw):
        checked = _brief_problems(index, item, channels)
        if isinstance(checked, Brief):
            briefs.append(checked)
        else:
            problems.extend(checked)
    if problems:
        return problems
    for index, brief in enumerate(briefs):
        for earlier in range(index):
            if brief.queries() == briefs[earlier].queries():
                problems.append(f"briefs.{index}: searches the same as briefs.{earlier}")
                break
    return problems or Plan(briefs=tuple(briefs))


class Tally(_Frozen):
    """What the run has spent: model calls and tokens (spec B10).

    Interpretation (spec I6): several nodes spend, so each returns only its own increment
    and the graph adds it (`add_tallies` is the reducer); no node overwrites another's
    spend. Cost in money is computed from tokens at report time, not stored.
    """

    model_calls: int = Field(default=0, ge=0)
    input_tokens: int = Field(default=0, ge=0)
    output_tokens: int = Field(default=0, ge=0)

    @property
    def total_tokens(self) -> int:
        return self.input_tokens + self.output_tokens


def add_tallies(left: Tally, right: Tally) -> Tally:
    return Tally(
        model_calls=left.model_calls + right.model_calls,
        input_tokens=left.input_tokens + right.input_tokens,
        output_tokens=left.output_tokens + right.output_tokens,
    )


# --- the search workers' condensed results (§9) -------------------------------------------

WORKER_HITS_MAX = 8
WHY_MAX = 200
Confidence = Literal["high", "medium", "low"]


# Interpretation (spec I3): `subtitle_url` rides along for step 2.3's reader (the hit's own).
class CondensedHit(_Frozen):
    """One hit a worker hands over. Everything but `why` is copied from the recorded hit."""

    id: str
    title: str
    channel: str
    broadcast_at: datetime
    duration_s: int | None
    url: str
    subtitle_url: str | None
    why: Annotated[str, Field(min_length=1, max_length=WHY_MAX)]


# Interpretation (spec I4): confidence is a label (the model's judgement against `expected`).
class WorkerResult(_Frozen):
    """What one search worker returns for its brief."""

    brief: Annotated[int, Field(ge=1)]  # 1-based position in the plan
    hits: Annotated[tuple[CondensedHit, ...], Field(max_length=WORKER_HITS_MAX)] = ()
    confidence: Confidence = "low"
    gaps: tuple[str, ...] = ()  # each starts `worker <brief>: `
    searches: Annotated[int, Field(ge=0, le=4)] = 0  # queries sent: 2 languages, 1 fallback each
    candidates: Annotated[int, Field(ge=0)] = 0  # distinct hits returned
    unsupported: Annotated[int, Field(ge=0)] = 0  # unknown ids, links, emptied why

    @model_validator(mode="after")
    def _no_id_twice(self) -> "WorkerResult":
        if len({hit.id for hit in self.hits}) != len(self.hits):
            raise ValueError("hits: an id appears twice")
        return self


# Interpretation (spec I5): duplicates across workers stay; the reducer only orders.
def merge_worker_results(
    left: tuple[WorkerResult, ...], right: tuple[WorkerResult, ...]
) -> tuple[WorkerResult, ...]:
    return tuple(sorted((*left, *right), key=lambda r: r.brief))


class WorkerTask(_Frozen):
    """What `Send` carries: the brief, its 1-based position, the tally at dispatch (B9, B11)."""

    brief: Brief
    position: Annotated[int, Field(ge=1)]
    tally: Tally = Tally()


class WorkerPick(_Frozen):
    """One hit you chose for the brief, with one line on why it serves the brief."""

    id: str = Field(description="the id of a candidate hit, exactly as listed")
    why: Annotated[str, StringConstraints(strip_whitespace=True, max_length=WHY_MAX)] = Field(
        description="one line on why it serves the brief, from the hit's fields only"
    )


class WorkerReply(_Frozen):
    """The result for your brief: the hits that serve it, best first, and your confidence."""

    hits: Annotated[tuple[WorkerPick, ...], Field(max_length=50)] = Field(
        description="up to 8 candidates that serve the brief, best first; fewer is fine"
    )
    confidence: Confidence = Field(
        description="high: hits meet what is expected; medium: in part; low: hardly"
    )


# Interpretation (spec I7): the exact channel is §13's filter in `parse_response`; no second one.
def candidates(results: Sequence[SearchResult]) -> tuple[Hit, ...]:
    """Hits deduplicated by id, the first kept: German first, each list in service order."""
    seen: dict[str, Hit] = {}
    for result in results:
        for hit in result.hits:
            seen.setdefault(hit.id, hit)
    return tuple(seen.values())


# Interpretation (spec I2): 8 is a hard cap after ranking; no hits is a valid result.
def build_worker_result(
    position: int, pool: Sequence[Hit], reply: WorkerReply, *, searches: int, gaps: Sequence[str]
) -> WorkerResult:
    """Hit fields come from the candidate, never the model. Unknown ids and links in `why` are
    counted, a repeated id keeps its first entry, an emptied `why` drops its hit (counted),
    the list is cut to 8, and no hits means confidence `low`."""
    known = {hit.id: hit for hit in pool}
    hits: dict[str, CondensedHit] = {}
    unsupported = 0
    for pick in reply.hits:
        hit = known.get(pick.id)
        if hit is None:
            unsupported += 1
        if hit is None or pick.id in hits:
            continue
        why, removed = _without_links(pick.why)
        unsupported += removed + (not why)
        if why:
            copied = hit.model_dump(
                include={"id", "title", "channel", "broadcast_at", "duration_s"}
            )
            hits[pick.id] = CondensedHit(
                **copied, url=hit.url_website, subtitle_url=hit.url_subtitle, why=why
            )
    kept = tuple(hits.values())[:WORKER_HITS_MAX]
    confidence = reply.confidence if kept else "low"
    return WorkerResult(
        brief=position,
        hits=kept,
        confidence=confidence,
        gaps=tuple(gaps),
        searches=searches,
        candidates=len(pool),
        unsupported=unsupported,
    )


# §15 B8: readers finish in any order; sort by reading-list position (stable, so a reader's
# own order stays). An element is a `Quote` (its `position`) or a `(position, text)` gap.
def merge_ordered(left: tuple[Any, ...], right: tuple[Any, ...]) -> tuple[Any, ...]:
    return tuple(
        sorted((*left, *right), key=lambda x: x[0] if isinstance(x, tuple) else x.position)
    )


class GraphState(BaseModel):
    """The state the graph runs on (spec B3). Each field has one owner, the only node that
    writes it; the owner is named beside the field.

    Interpretations (spec): I3, `worker_results` is `search_worker`'s (§9), merged by
    `merge_worker_results`. I5, "write each decision once, by its owner" is a convention plus
    a test, not the type system: each node returns only its own fields as its update.
    """

    question: Annotated[str, Field(min_length=1, max_length=QUESTION_MAX)]  # the caller
    today: date  # the caller
    plan: tuple[Brief, ...] = ()  # planner
    plan_gaps: tuple[str, ...] = ()  # planner: why a plan is missing or cut
    worker_results: Annotated[tuple[WorkerResult, ...], merge_worker_results] = ()  # search_worker
    quotes: Annotated[tuple[Quote, ...], merge_ordered] = ()  # subtitle_reader (§15)
    reader_gaps: Annotated[tuple[tuple[int, str], ...], merge_ordered] = ()  # subtitle_reader
    quotes_unsupported: Annotated[int, operator.add] = 0  # subtitle_reader: quotes dropped
    answer: Answer | None = None  # synthesiser (§15)
    verifier_findings: tuple[str, ...] = ()  # verifier (session 3)
    loop_count: int = Field(default=0, ge=0)  # verifier (session 3)
    approval: Literal["pending", "approved", "revise"] = "pending"  # editor_review (session 3)
    tally: Annotated[Tally, add_tallies] = Tally()  # every model-calling node, by adding
