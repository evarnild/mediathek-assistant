"""Record the live MediathekViewWeb fixtures. Only a person runs this: never a test.

    uv run python tools/record_fixtures.py

It makes at most one live request per fixture (2 in all), through `MediathekClient` itself so
the configured User-Agent and the one-request-per-second spacing apply. Each response is
trimmed (at most 3 hits, descriptions cut to 300 characters, every `url_video*` field
removed) and written as `{"request": <body sent>, "response": <trimmed JSON>}` into
`tests/fixtures/mediathekviewweb/`. A trimmed handful of records is a test fixture, not the
dataset (see that folder's README).
"""

import json
import sys
from pathlib import Path
from typing import Any

from mediathek.api import MediathekClient
from mediathek.config import load_settings
from mediathek.search import SearchQuery, build_request

OUTPUT = Path(__file__).resolve().parent.parent / "tests" / "fixtures" / "mediathekviewweb"
MAX_HITS = 3
MAX_DESCRIPTION = 300

FIXTURES: dict[str, SearchQuery] = {
    "hits_hitzewelle_zdf.json": SearchQuery(terms="hitzewelle", channel="zdf", size=MAX_HITS),
    "empty_no_match.json": SearchQuery(terms="xqzvnomatchzzq", size=MAX_HITS),
}


def trim(raw: dict[str, Any]) -> dict[str, Any]:
    """Cap the hits, cut the descriptions and drop the video URLs, keeping the rest."""
    result = raw["result"]
    hits: list[dict[str, Any]] = []
    for hit in result["results"][:MAX_HITS]:
        kept = {key: value for key, value in hit.items() if not key.startswith("url_video")}
        if isinstance(kept.get("description"), str):
            kept["description"] = kept["description"][:MAX_DESCRIPTION]
        hits.append(kept)
    return {**raw, "result": {**result, "results": hits}}


def main() -> int:
    settings = load_settings()
    OUTPUT.mkdir(parents=True, exist_ok=True)
    with MediathekClient(settings) as client:
        for name, query in FIXTURES.items():
            response = trim(client.fetch_raw(query))
            document = {"request": build_request(query), "response": response}
            (OUTPUT / name).write_text(
                json.dumps(document, indent=2, ensure_ascii=False) + "\n", encoding="utf-8"
            )
            print(f"wrote {OUTPUT / name} ({len(response['result']['results'])} hits)")
    return 0


if __name__ == "__main__":
    sys.exit(main())
