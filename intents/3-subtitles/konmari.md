<!-- generated-by: mediathek-assistant/konmari@0.1.0 -->
# §3 KonMari record

outcome: kept
base: 442dbd0

## Tidied
- 93bc4d2 — src/mediathek/api.py — the `_request` docstring now names the `httpx.DecodingError` retry that spec B6 (amended) and the code already have (L1-r3); doc only.
- 955fae1 — src/mediathek/cli.py — the load-settings-or-report block, copied a third time by `_subtitles` (after `_config` and `_search`), is one `_settings()` helper; each command returns 1 on `None` as before (principle 5).
- fe06a74 — src/mediathek/api.py, tools/record_fixtures.py — the subtitle cache file name (sha256 of the URL under `cache_dir/subtitles`) was computed both in `MediathekClient.subtitles` and in `record_subtitles`; it now lives once in `MediathekClient.subtitle_cache_file`, the marker is `xml_path.with_suffix(".missing")`, and the tool drops its `hashlib` import (principle 4). Mutants tried on the moved lines (md5 for sha256, search dir for subtitles dir, marker suffix) are killed by tests/test_api.py; restored by copy.

## Looked at and left
- `text.removeprefix("﻿")` before `ET.fromstring` in `subtitles.parse_ttml`: not dead. A body with two BOMs (UTF-8 BOM twice, or a UTF-16 BOM plus an encoded U+FEFF) decodes to text starting with U+FEFF; with the strip it parses, without it expat raises "not well-formed" and the result would become `SubtitleError`. Removing it changes behaviour, so it stays.
- `_store` and `_write_atomic` in api.py: already one; `_store` delegates to `_write_atomic`, whose `str` branch keeps `write_text`, which §2's partial-write test patches.
- `_fetch`'s status check (`>= 400 or < 200`) vs `subtitles`' (`not 200 <= status < 300`): different rules on purpose (search tolerates 3xx as before; subtitles refuse redirects), so not a duplicate.
- The CLI's `_summary` and the `_subtitles` summary line: similar shape, different fields and reasons to change; left apart.
- `trim_ttml`'s `tag.rpartition("}")[2]` repeats `subtitles._local`; reusing it would make a tool import a private core helper. Left.
- Test helpers (`SUBTITLE_URL` in test_api.py and test_cli.py, `digest` in test_api.py, the fake clients): a tidy-up there would edit test files beyond what a moved symbol forces; left.

## Proposed refactor intents
- none
