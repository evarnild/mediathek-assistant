"""MediathekViewWeb queries and results: building requests, parsing responses, cache keys.

Pure: no I/O. The HTTP, cache and rate limit live in `api.py`.
"""

import hashlib
import json
from datetime import UTC, date, datetime, timedelta
from typing import Annotated, Any, Literal

from pydantic import BaseModel, ConfigDict, Field, StringConstraints

SearchField = Literal["title", "topic", "description"]
ALL_FIELDS: tuple[SearchField, ...] = ("title", "topic", "description")
TERMS_MAX = 200

# Words that name a format, not a subject. MediathekViewWeb matches a film only when every
# query word is in its title, topic or description, and films rarely name their format.
FORMAT_WORDS = frozenset(
    {
        "dokumentation", "dokumentationen", "doku", "dokus", "dokumentarfilm",
        "reportage", "reportagen", "magazin", "magazine", "sendung", "sendungen",
        "beitrag", "beiträge", "bericht", "berichte", "film", "filme", "serie", "serien",
        "documentary", "documentaries", "report", "reports", "programme", "programmes",
        "program", "programs", "show", "shows", "series",
    }
)  # fmt: skip
_PUNCTUATION = ".,;:!?\"'"


def broader_terms(terms: str) -> str | None:
    """A shorter form of `terms` that can match more films, or None when none exists.

    Drops the format words and keeps the first two remaining words (the planner puts the
    subject first). When that drops nothing, keeps only the first word.
    """
    words = terms.split()
    kept = [w for w in words if w.casefold().strip(_PUNCTUATION) not in FORMAT_WORDS]
    broader = kept[:2]
    if broader == words and len(words) == 2:
        broader = words[:1]
    if not broader or broader == words:
        return None
    return " ".join(broader)


class MediathekError(Exception):
    """Base of every error the MediathekViewWeb client raises."""


class ServiceError(MediathekError):
    """The service answered with a non-empty `err`."""

    def __init__(self, messages: list[str]) -> None:
        self.messages = messages
        super().__init__("; ".join(messages))


class MalformedResponse(MediathekError):
    """The response is not in the documented shape (no `result.results` list)."""


class SearchQuery(BaseModel):
    """What to look for. Invalid values raise a validation error naming the field."""

    model_config = ConfigDict(frozen=True, extra="forbid")

    terms: Annotated[
        str, StringConstraints(strip_whitespace=True, min_length=1, max_length=TERMS_MAX)
    ]
    fields: Annotated[tuple[SearchField, ...], Field(min_length=1)] = ALL_FIELDS
    channel: str | None = None
    # Earliest broadcast date, inclusive. Filtered on the client side: see parse_response.
    since: date | None = None
    size: int = Field(default=25, ge=1, le=50)
    offset: int = Field(default=0, ge=0)


class Hit(BaseModel):
    """One film-list entry. Free text here is untrusted: data, never instructions."""

    model_config = ConfigDict(frozen=True)

    id: str
    channel: str
    topic: str
    title: str
    description: str | None
    broadcast_at: datetime
    duration_s: int | None
    url_website: str
    url_subtitle: str | None
    # Deliberately no video URL: the client never downloads videos (outline, "Be a good
    # citizen"), so the `url_video*` fields are not even carried.


class SearchResult(BaseModel):
    model_config = ConfigDict(frozen=True)

    query: SearchQuery
    hits: tuple[Hit, ...]
    skipped: int
    filtered_out: int
    total: int | None
    from_cache: bool
    other_channel: int = 0


def format_duration(seconds: int | None) -> str:
    """`mm:ss` (minutes may pass 99), or `--:--` when the duration is unknown."""
    if seconds is None:
        return "--:--"
    minutes, rest = divmod(max(seconds, 0), 60)
    return f"{minutes:02d}:{rest:02d}"


def build_request(query: SearchQuery) -> dict[str, Any]:
    """The JSON body for the service, in the outline's shape. `since` is not sent."""
    queries: list[dict[str, Any]] = [{"fields": list(query.fields), "query": query.terms}]
    if query.channel is not None:
        queries.append({"fields": ["channel"], "query": query.channel})
    return {
        "queries": queries,
        "sortBy": "timestamp",
        "sortOrder": "desc",
        "future": False,
        "offset": query.offset,
        "size": query.size,
    }


def cache_key(body: dict[str, Any]) -> str:
    """SHA-256 of the body's canonical JSON.

    Interpretation (spec): the key is the request body actually sent, not the user's raw
    terms. So `since`, which is never sent, shares an entry with the same query without it.
    """
    canonical = json.dumps(body, sort_keys=True, separators=(",", ":"), ensure_ascii=False)
    return hashlib.sha256(canonical.encode("utf-8")).hexdigest()


def _messages(err: Any) -> list[str]:
    if isinstance(err, list):
        return [str(item) for item in err]
    return [str(err)]


def _text(value: Any) -> str | None:
    """A non-empty string, else None."""
    return value if isinstance(value, str) and value != "" else None


def _number(value: Any) -> int | float | None:
    """A number (a JSON bool is not one), else None."""
    if isinstance(value, bool) or not isinstance(value, int | float):
        return None
    return value


_EPOCH = datetime(1970, 1, 1, tzinfo=UTC)


def _utc_from_timestamp(seconds: int | float) -> datetime | None:
    """The UTC datetime for Unix seconds, or None when it can't be one.

    Epoch plus a timedelta, not `fromtimestamp`, which fails before 1970 on
    Windows. NaN, infinite and out-of-range values give None.
    """
    try:
        return _EPOCH + timedelta(seconds=seconds)
    except (OverflowError, ValueError):
        return None


def _parse_hit(raw: Any) -> Hit | None:
    """One hit, or None when it lacks id, title, timestamp or url_website.

    A timestamp that can't be a datetime counts as missing.
    """
    if not isinstance(raw, dict):
        return None
    hit_id = _text(raw.get("id"))
    title = _text(raw.get("title"))
    url_website = _text(raw.get("url_website"))
    timestamp = _number(raw.get("timestamp"))
    if hit_id is None or title is None or url_website is None or timestamp is None:
        return None
    broadcast_at = _utc_from_timestamp(timestamp)
    if broadcast_at is None:
        return None
    duration = _number(raw.get("duration"))
    return Hit(
        id=hit_id,
        channel=_text(raw.get("channel")) or "",
        topic=_text(raw.get("topic")) or "",
        title=title,
        description=_text(raw.get("description")),
        broadcast_at=broadcast_at,
        duration_s=None if duration is None else int(duration),
        url_website=url_website,
        url_subtitle=_text(raw.get("url_subtitle")),
    )


def parse_response(raw: Any, query: SearchQuery, *, from_cache: bool) -> SearchResult:
    """Read a service response into a SearchResult.

    Raises ServiceError when `err` is non-empty, MalformedResponse when `result.results`
    is missing or not a list. Unknown keys are ignored.

    Interpretation (spec): the service has no date field, so `since` is a client-side
    filter. Dropped hits are counted in `filtered_out`; no further page is fetched.
    The service matches the channel as a substring ("ZDF" also finds "ZDF-tivi"), so the
    exact match (equal after casefold) is a client-side filter too, checked before `since`
    and counted in `other_channel`; no further page is fetched either.
    """
    if not isinstance(raw, dict):
        raise MalformedResponse("response is not a JSON object")
    err = raw.get("err")
    if err:
        raise ServiceError(_messages(err))
    result = raw.get("result")
    results = result.get("results") if isinstance(result, dict) else None
    if not isinstance(results, list):
        raise MalformedResponse("response has no result.results list")
    hits: list[Hit] = []
    skipped = 0
    filtered_out = 0
    other_channel = 0
    for item in results:
        hit = _parse_hit(item)
        if hit is None:
            skipped += 1
        elif query.channel is not None and hit.channel.casefold() != query.channel.casefold():
            other_channel += 1
        elif query.since is not None and hit.broadcast_at.date() < query.since:
            filtered_out += 1
        else:
            hits.append(hit)
    info = result.get("queryInfo") if isinstance(result, dict) else None
    total = info.get("totalResults") if isinstance(info, dict) else None
    return SearchResult(
        query=query,
        hits=tuple(hits),
        skipped=skipped,
        filtered_out=filtered_out,
        total=total if isinstance(total, int) and not isinstance(total, bool) else None,
        from_cache=from_cache,
        other_channel=other_channel,
    )
