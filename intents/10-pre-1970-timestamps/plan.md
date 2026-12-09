<!-- generated-by: mediathek-assistant/build-plan@0.3.0 -->
# §10 plan — A pre-1970 broadcast date crashes the search on Windows

Intent: [intent.md](intent.md)

Approved before any code exists. If the plan turns out wrong mid-execution,
stop, fix the plan, and re-approve — don't push through.

## Goal

`search._parse_hit` computes `broadcast_at` without the platform's
`fromtimestamp` limit, so a valid pre-1970 timestamp parses to the right UTC
date on every platform and the hit is kept. A timestamp that can't be a
`datetime` (NaN, infinite, out of range) makes the hit skipped and counted,
like a missing one, instead of failing the whole response.

## Risks

- **A test that passes whatever the code does on Linux CI.** The 1950 case
  only fails on Windows with the old code. The out-of-range cases (NaN, inf,
  `1e20`) fail on every platform, so the suite proves the skip path
  everywhere; the 1950 case pins the exact date (a wrong epoch offset or
  sign fails it everywhere).
- **Float precision.** Today's code accepts floats (`float-timestamp-accepted`,
  `1790000000.5`). `timedelta(seconds=x)` keeps microseconds; the existing
  case must still pass, and its `broadcast_at` must equal what
  `fromtimestamp` gave (same UTC instant).
- **Catching too much.** Only `OverflowError` and `ValueError` from the
  conversion are caught, around the conversion only, not the whole
  `_parse_hit`.
- **Stale line citations:** re-read before building (`main` moves).

## Verified against the codebase

Re-read on `main` at `8b86313`.

- `src/mediathek/search.py:8` — `from datetime import UTC, date, datetime`.
- `src/mediathek/search.py:120-124` — `_number`: an int or float, not a bool,
  else None. It lets NaN, inf and `1e20` through.
- `src/mediathek/search.py:127-148` — `_parse_hit`; `:144` —
  `broadcast_at=datetime.fromtimestamp(timestamp, tz=UTC)`; the docstring
  says None "when it lacks id, title, timestamp or url_website".
- `src/mediathek/search.py:151-185` — `parse_response` counts a None hit in
  `skipped`; `since` filtering compares `hit.broadcast_at.date()`.
- `tests/test_search.py:178-205` — `_one_hit(**overrides)` and the
  parametrised `test_type_guards` (`bool-timestamp-skipped`,
  `float-timestamp-accepted`, …), asserting `(len(hits), skipped)`.
- Reproduced on this machine (Windows): `datetime.fromtimestamp(-630720000,
  tz=UTC)` raises `OSError: [Errno 22]`; `-1` works; `datetime(1970, 1, 1,
  tzinfo=UTC) + timedelta(seconds=-630720000)` is `1950-01-06 00:00:00+00:00`;
  with `1e20`, `inf` and NaN the `timedelta` route raises `OverflowError`,
  `OverflowError` and `ValueError`.

## Where this goes

- **Modules touched:** `src/mediathek/search.py` (core), `tests/test_search.py`.
- **New modules:** none.
- **Why there:** the defect is in the pure parser; the fix stays in it
  (principle 1: core, tested without I/O). No caller changes: `Hit` is
  unchanged.
- **Budget lines:** none.

## Subtasks

1. **Failing tests first** in `tests/test_search.py`:
   - `pre-1970-timestamp-accepted` in `test_type_guards`'s cases (kept), plus
     a direct assertion (a small new test, or an extra check) that
     `broadcast_at == datetime(1950, 1, 6, tzinfo=UTC)` for `-630720000`;
   - `nan-timestamp-skipped`, `inf-timestamp-skipped`,
     `huge-timestamp-skipped` (`1e20`) as skipped cases;
   - one test that a response with one unusable-timestamp hit and one good hit
     keeps the good hit and counts `skipped == 1`.
   - Also assert the existing float case's `broadcast_at` equals
     `datetime.fromtimestamp(1790000000.5, tz=UTC)` (unchanged behaviour for
     post-1970 values).
   Commit them failing (on Windows the 1950 case and on every platform the
   three skip cases fail), noting the failures in the commit message.
2. **The fix** in `search.py`: a small pure helper next to `_number`, e.g.
   `_utc_from_timestamp(seconds) -> datetime | None`, returning `EPOCH +
   timedelta(seconds=seconds)` and None on `OverflowError` or `ValueError`; a
   module constant `EPOCH = datetime(1970, 1, 1, tzinfo=UTC)` (or private).
   `_parse_hit` returns None when the helper does; the docstring says an
   unusable timestamp counts as missing. `npm run verify` green.
3. **Bookkeeping:** Progress entry, `status: in-review`.

## Tests

| Behaviour | Test | Mutant it kills |
| --- | --- | --- |
| pre-1970 kept with the right date | `pre-1970-timestamp-accepted` + the date assertion | going back to `fromtimestamp` (Windows); a wrong epoch (e.g. 1970-01-02) or `-timedelta` (everywhere) |
| unusable skipped, not fatal | `nan-/inf-/huge-timestamp-skipped` | the `except` removed; the helper's None ignored |
| one bad hit doesn't sink the response | the mixed-response test | catching around the whole loop instead of per hit |
| post-1970 unchanged | the float case's exact `broadcast_at` | `int(seconds)` truncation |

## Validation

- `npm run verify` green; `npm run check:intent` PASS.
- Practical proof (the owner's, not a gate unless the review says owed):
  rerun `uv run python -m experiments.tagger.pull --max-requests 80`; it
  gets past BR/"Dokumentation".

## Assumptions I made

- The helper's name and whether `EPOCH` is public are the implementer's
  choice; it stays in `search.py`.
- No live check by path: `search.py` is core, not a runtime adapter path.

## Progress

<!-- The implementer appends here, one entry per phase: date, commits, what
shipped, test counts, anything that diverged from the plan. Nothing above
this line is the implementer's to edit. -->

### 2026-12-09 — build (subtasks 1-3)

- Commits: failing tests, then the fix (see `git log fix/10-pre-1970-timestamps`).
- Shipped: `_utc_from_timestamp` (epoch + timedelta, None on
  OverflowError/ValueError) and private `_EPOCH` in `search.py`; `_parse_hit`
  returns None for an unusable timestamp; docstring updated; `Hit` unchanged.
  Tests: four new `test_type_guards` cases (pre-1970, nan, inf, 1e20), the
  1950 date test, the float-equals-`fromtimestamp` test, and the mixed-response
  test. Failing-first: 6 failed before the fix (1950 cases only on Windows).
- Counts: `npm run verify` green, 649 pytest passed (53 in test_search.py).
- Mutants: all six killed (fromtimestamp: 1950 cases; epoch +1 day and negated
  delta: recorded-hits, since and date tests; except removed: nan/inf/huge and
  mixed; `int()` truncation: float-equals test; whole-loop catch: the mixed test
  only).
- Divergences: none.
