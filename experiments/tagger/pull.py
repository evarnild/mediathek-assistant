"""Collect programme descriptions through the cached MediathekViewWeb client.

Networked when run for real (about 80 requests at one per second); use --dry-run first.
Run from the repo root: `uv run python -m experiments.tagger.pull --dry-run`.
"""

import argparse
import re
import sys
from collections import Counter
from collections.abc import Iterable
from pathlib import Path
from typing import Any, Protocol

from mediathek.search import Hit, SearchQuery, SearchResult

from .taxonomy import DATA_DIR, MAX_DESCRIPTION_CHARS, append_jsonl, read_jsonl

CHANNELS = ("ARD", "ZDF", "ARTE.DE", "3Sat", "BR", "NDR", "WDR", "SWR")
TERMS = (
    "Dokumentation",
    "Reportage",
    "Magazin",
    "Krimi",
    "Kinder",
    "Geschichte",
    "Wissenschaft",
    "Natur",
    "Politik",
    "Kultur",
)
PAGE_SIZE = 50
MIN_DESCRIPTION_CHARS = 80


class Searcher(Protocol):
    def search(self, query: SearchQuery) -> SearchResult: ...


def plan_queries(
    terms: Iterable[str] = TERMS,
    channels: Iterable[str] = CHANNELS,
    pages: int = 1,
    size: int = PAGE_SIZE,
) -> list[SearchQuery]:
    """The queries to run, page by page across every (term, channel) pair.

    Page-major order, so a run cut short by --max-requests still spans every channel and term.
    """
    pairs = [(t, c) for t in terms for c in channels]
    return [
        SearchQuery(terms=t, channel=c, size=size, offset=page * size)
        for page in range(pages)
        for t, c in pairs
    ]


def _norm(text: str) -> str:
    return re.sub(r"\W+", " ", text.casefold()).strip()


def to_record(hit: Hit) -> dict[str, Any] | None:
    """The stored row for a hit, or None when it has no usable description."""
    description = (hit.description or "").strip()
    if len(description) < MIN_DESCRIPTION_CHARS:
        return None
    return {
        "id": hit.id,
        "channel": hit.channel,
        "series": hit.topic,
        "title": hit.title,
        "description": description[:MAX_DESCRIPTION_CHARS],
        "broadcast_at": hit.broadcast_at.isoformat(),
        "duration_s": hit.duration_s,
    }


class Collector:
    """Accepts records until the target; dedupes by id and by normalised description.

    The per-series cap keeps one long-running series from filling the set.
    """

    def __init__(self, existing: Iterable[dict[str, Any]] = (), max_per_series: int = 8) -> None:
        self.ids: set[str] = set()
        self.descriptions: set[str] = set()
        self.series: Counter[str] = Counter()
        self.max_per_series = max_per_series
        self.rejected: Counter[str] = Counter()
        self.count = 0
        for row in existing:
            self._remember(row)

    def _remember(self, row: dict[str, Any]) -> None:
        self.ids.add(row["id"])
        self.descriptions.add(_norm(row["description"]))
        self.series[_norm(row["series"])] += 1
        self.count += 1

    def offer(self, row: dict[str, Any] | None) -> bool:
        if row is None:
            self.rejected["no_description"] += 1
            return False
        if row["id"] in self.ids:
            self.rejected["duplicate_id"] += 1
            return False
        if _norm(row["description"]) in self.descriptions:
            self.rejected["duplicate_description"] += 1
            return False
        if self.series[_norm(row["series"])] >= self.max_per_series:
            self.rejected["series_cap"] += 1
            return False
        self._remember(row)
        return True


def run(
    client: Searcher,
    queries: list[SearchQuery],
    out: Path,
    *,
    target: int,
    max_requests: int,
    max_per_series: int = 8,
) -> dict[str, Any]:
    """Run at most `max_requests` queries, appending new records to `out`; return a report."""
    collector = Collector(read_jsonl(out), max_per_series)
    start = collector.count
    requests = 0
    for query in queries[:max_requests]:
        if collector.count >= target:
            break
        requests += 1
        for hit in client.search(query).hits:
            row = to_record(hit)
            if collector.offer(row):
                assert row is not None
                append_jsonl(out, row)
                if collector.count >= target:
                    break
    return {
        "requests": requests,
        "added": collector.count - start,
        "total": collector.count,
        "rejected": dict(collector.rejected),
    }


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--out", type=Path, default=DATA_DIR / "descriptions.jsonl")
    parser.add_argument("--target", type=int, default=2000)
    parser.add_argument("--pages", type=int, default=1, help="pages per (term, channel) pair")
    parser.add_argument("--max-requests", type=int, required=True, help="hard cap on requests")
    parser.add_argument("--max-per-series", type=int, default=8)
    parser.add_argument("--dry-run", action="store_true", help="print the plan; call nothing")
    args = parser.parse_args(argv)
    if args.max_requests < 0:
        parser.error("--max-requests must not be negative")

    queries = plan_queries(pages=args.pages)[: args.max_requests]
    if args.dry_run:
        for q in queries:
            print(f"channel={q.channel} terms={q.terms!r} size={q.size} offset={q.offset}")
        print(f"planned requests: {len(queries)} (about {len(queries)} s at 1 request/s)")
        return 0

    from mediathek.api import MediathekClient
    from mediathek.config import Settings

    with MediathekClient(Settings()) as client:
        report = run(
            client,
            queries,
            args.out,
            target=args.target,
            max_requests=args.max_requests,
            max_per_series=args.max_per_series,
        )
    print(report)
    return 0


if __name__ == "__main__":
    sys.exit(main())
