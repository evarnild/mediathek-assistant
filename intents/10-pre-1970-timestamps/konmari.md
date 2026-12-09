<!-- generated-by: mediathek-assistant/konmari@0.1.0 -->
# §10 KonMari record

outcome: nothing to tidy
base: e3f3094

## Tidied
- none

## Looked at and left
- `_utc_from_timestamp` (`src/mediathek/search.py`): the only Unix-seconds-to-datetime conversion in `src/`, `tests/` and `experiments/` (grep for `fromtimestamp` and `timedelta(seconds`), so nothing duplicates it. It sits next to `_text` and `_number` and follows their shape: private, typed, returns None for an unusable value.
- `_EPOCH`: a private module constant placed beside its one user. The file's other module-level names (`SearchField`, `ALL_FIELDS`) are public types at the top; moving `_EPOCH` up would only separate it from the helper it explains.
- The `_parse_hit` None check after the helper: needed (review mutant M7); folding it into the earlier `timestamp is None` check would move a killed-mutant line for no gain in clarity.
- `tests/test_search.py` `_parse_one`: a new helper, but no existing test computes "parse one hit and return it" (the other call sites assert on `skipped`, `total` or several hits), so it duplicates nothing. Test structure is held anyway.
- `test_float_timestamp_equals_fromtimestamp` uses `datetime.fromtimestamp` as its oracle on purpose (post-1970, works on every platform); not dead or duplicate.

## Proposed refactor intents
- none
