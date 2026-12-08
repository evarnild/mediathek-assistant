"""The answer schema both the single-agent baseline and the multi-agent graph produce, and
the citation check that builds it from a model's draft.

Pure: no I/O, no model library. Interpretation (spec): the outline says the baseline has "the
same output schema as the multi-agent graph"; no graph exists yet, so this module defines
the schema (B1) and session 2 adopts it.
"""

import re
from collections.abc import Mapping
from datetime import datetime
from typing import Annotated

from pydantic import BaseModel, ConfigDict, Field, StringConstraints

from mediathek.search import Hit
from mediathek.subtitles import Cue

OPEN_QUESTIONS_MAX = 5
QUOTE_START_TOLERANCE_S = 1.0

# Plan-level guards against runaway model output; a draft over them is "no structured answer".
_LABEL_MAX, _SUMMARY_MAX, _QUOTE_MAX, _QUESTION_MAX, _LIST_MAX = 80, 600, 400, 300, 50


class Item(BaseModel):
    """One programme. Everything but `summary` is copied from the recorded hit."""

    model_config = ConfigDict(frozen=True)

    hit_id: str
    title: str
    channel: str
    broadcast_at: datetime
    duration_s: int | None
    url: str
    summary: str


class Group(BaseModel):
    """Programmes of one format or topic, such as "Dokumentation"."""

    model_config = ConfigDict(frozen=True)

    label: str
    items: tuple[Item, ...]


class Quote(BaseModel):
    """A quote checked against a subtitle cue of the hit; `start_s` is that cue's start."""

    model_config = ConfigDict(frozen=True)

    hit_id: str
    start_s: float
    text: str
    # Copied from the recorded hit (`url_website`), never from the model, so a quote shown
    # outside its item still names its source.
    title: str
    url: str


class Answer(BaseModel):
    model_config = ConfigDict(frozen=True)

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
        if items and label:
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
