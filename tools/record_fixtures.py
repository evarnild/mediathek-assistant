"""Record the live MediathekViewWeb fixtures. Only a person runs this: never a test.

    uv run python tools/record_fixtures.py
    uv run python tools/record_fixtures.py --subtitles <https url>

It makes at most one live request per fixture (2 in all), through `MediathekClient` itself so
the configured User-Agent and the one-request-per-second spacing apply. Each response is
trimmed (at most 3 hits, descriptions cut to 300 characters, every `url_video*` field
removed) and written as `{"request": <body sent>, "response": <trimmed JSON>}` into
`tests/fixtures/mediathekviewweb/`. A trimmed handful of records is a test fixture, not the
dataset (see that folder's README).

`--subtitles <url>` records one subtitle file (1 live request, through
`MediathekClient.subtitles` so the same limiter and headers apply) as TTML trimmed to its
first 20 `<p>` cues, into `tests/fixtures/subtitles/` (see that folder's README).
"""

import argparse
import hashlib
import json
import re
import sys
from pathlib import Path
from typing import Any
from xml.etree import ElementTree as ET

from mediathek.api import MediathekClient
from mediathek.config import load_settings
from mediathek.search import SearchQuery, build_request

OUTPUT = Path(__file__).resolve().parent.parent / "tests" / "fixtures" / "mediathekviewweb"
SUBTITLES_OUTPUT = Path(__file__).resolve().parent.parent / "tests" / "fixtures" / "subtitles"
MAX_CUES = 20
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


def trim_ttml(raw: bytes) -> bytes:
    """Keep the first MAX_CUES `<p>` cues of the body and everything else, as it was.

    Parsing here is safe: the bytes come from `parse_ttml`'s own checks, which refuse a
    DOCTYPE or ENTITY before this runs (the caller parses first).
    """
    for prefix, uri in re.findall(rb'xmlns:?(\w*)="([^"]+)"', raw):
        ET.register_namespace(prefix.decode(), uri.decode())
    root = ET.fromstring(raw)
    kept = 0
    for parent in root.iter():
        for child in list(parent):
            if child.tag.rpartition("}")[2] != "p":
                continue
            kept += 1
            if kept > MAX_CUES:
                parent.remove(child)
    trimmed: bytes = ET.tostring(root, encoding="utf-8", xml_declaration=True)
    return trimmed


def record_subtitles(url: str) -> int:
    settings = load_settings()
    with MediathekClient(settings) as client:
        client.subtitles(url, refresh=True)  # raises unless the file is safe TTML
    name = hashlib.sha256(url.encode("utf-8")).hexdigest()
    cached = settings.cache_dir / "subtitles" / f"{name}.xml"
    if not cached.is_file():
        print("nothing was cached; not recording", file=sys.stderr)
        return 1
    SUBTITLES_OUTPUT.mkdir(parents=True, exist_ok=True)
    target = SUBTITLES_OUTPUT / "zdf_ebu_tt_d.xml"
    target.write_bytes(trim_ttml(cached.read_bytes()))
    print(f"wrote {target} ({MAX_CUES} cues at most)")
    return 0


def main() -> int:
    parser = argparse.ArgumentParser(description="Record the live fixtures (a person runs this).")
    parser.add_argument("--subtitles", metavar="URL", help="record one subtitle file instead")
    args = parser.parse_args()
    if args.subtitles:
        return record_subtitles(args.subtitles)
    return record_search_fixtures()


def record_search_fixtures() -> int:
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
