<!-- generated-by: mediathek-assistant/konmari@0.1.0 -->
# §2 KonMari record

outcome: kept
base: c92f230de106519af1ee4d87862421c81af2bc00

## Tidied
- 153356a — src/mediathek/cli.py — `_report_invalid_settings` rebuilt the `field: msg` text that `_describe` already computes; it now calls `_describe` (principle 5). The output is the same.
- 82b4d24 — src/mediathek/search.py — the "number, but not a JSON bool" guard was written out twice in `_parse_hit` (timestamp and duration). It is now one `_number` helper, next to `_text`. `total` stays separate because it accepts ints only. The re-applied bool-check mutant (S17/S22) on the helper is killed by `test_type_guards[bool-timestamp-skipped]` and `[bool-duration-unknown]`.
- 346da12 — tests/harness.py, tests/test_api.py, tests/test_cli.py, tests/test_search.py, tests/test_fixtures.py — there were four copies of the `FIXTURES` path and three fixture loaders (`fixture_response`, `recorded` (the same function under another name), and `load`). They are now one `FIXTURES`, `fixture_document` and `fixture_response` in `tests/harness.py`. Callers changed only in imports and names: `load(x)["response"]` became `fixture_response(x)`. No assertion or test case changed, and the count is still 168.

## Looked at and left
- L10, the `_NoCookies` overrides `return_ok`, `domain_return_ok` and `path_return_ok`: the owner left them open, and they are not duplication.
- L5–L8, C4, the 1 s real sleep in `test_context_manager_closes`, and the `Barrier` without a timeout: these are behaviour or test decisions the owner left open.
- `cli._config` and `cli._search` both load settings and report a `ValidationError`. After 153356a they share the reporting. The remaining three-line try/except gives each command its own exit path, and folding it would only move code around.
- `_messages` and `_text` in `search.py`, and `_retryable` in `api.py`: each has one job and no copy.
- `tools/record_fixtures.py`: it reuses `MediathekClient.fetch_raw` and `build_request`. There is no duplication with the client. `trim()` is untested (B16), but that is out of scope here.
- `scripts/size-baseline.json`: no budgeted file is touched (`npm run size:baseline` reports `{}`).

## Proposed refactor intents
- none
