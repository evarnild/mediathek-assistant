<!-- generated-by: mediathek-assistant/review@0.3.0 -->
# §10 review: A pre-1970 broadcast date crashes the search on Windows

verdict: attest
tier: attested
reviewed-commit: dfa9e7c8280b93e92ac6b5f9826c01cb53d174ed
round: 1
sampled: no
run: auto
live-check: owed

**Summary:** The fix is correct and the tests prove it: every mutant that
changes behaviour was killed. Nothing needs rework. A live check is still owed,
because one of the intent's outcomes can only be seen by running the real
tagger pull.

## Passes

| # | Pass | Result |
| --- | --- | --- |
| 1 | Intent and plan match | pass |
| 2 | Type check | pass (PASS) |
| 3 | Behaviour against the intent's reproduction | pass |
| 4 | Tests prove the behaviour | findings (1, LOW) |
| 5 | Conventions | pass |
| 6 | Numbers in prose | pass |
| 7 | Documentation | pass |
| 8 | Guardrails and hygiene | pass |
| 9 | Repository footguns | pass (the sampling-parameter footgun does not apply) |
| 10 | Architecture | pass |

**Tier:** the path table sets it. Only `src/mediathek/search.py` (core, not a
Reviewed path), `tests/` and `intents/**` changed. `review_tier` is empty. No
CRITICAL or HIGH finding raised it.

## Type check

```
> node scripts/check-intent.mjs
type-check: PASS (intent 10, fix)
  note:  2 file(s), 54 line(s) changed outside intents/.
exit: 0
```

## Pass notes

- **1. Intent and plan match.** The diff is exactly the plan:
  - private `_EPOCH` and `_utc_from_timestamp` next to `_number`
    (`src/mediathek/search.py:127-139`);
  - `_parse_hit` returns None when the helper does (`:155-157`), with its
    docstring updated;
  - `Hit` is unchanged;
  - the tests are the ones the plan lists.

  Nothing outside the plan's scope changed.
- **The catch is narrow.** The `try` wraps only `_EPOCH +
  timedelta(seconds=seconds)` and catches only `(OverflowError, ValueError)`.
  It doesn't wrap `_parse_hit` or the loop in `parse_response`.
- **Tests first.** bcc01b8 touches only `tests/test_search.py`. Against main's
  `search.py`, 6 tests fail on Windows: pre-1970-accepted, nan, inf, huge, the
  1950 date test and the mixed-response test.
- **3. Behaviour.** The real helper, run on Windows:
  - `-630720000` gives `1950-01-06 00:00:00+00:00`;
  - `-1` gives `1969-12-31 23:59:59`;
  - `-62135596800` gives `0001-01-01`, and one second earlier gives None;
  - `253402300799` gives `9999-12-31 23:59:59`, and one second later gives
    None;
  - `10**30`, `-1e20`, NaN and `-inf` give None;
  - `1790000000.5` matches `fromtimestamp` to the microsecond.

  On main, `datetime.fromtimestamp(-630720000, tz=UTC)` raises `OSError
  [Errno 22]`, which is the reproduction.
- **Downstream callers are unaffected:**
  - `Hit.broadcast_at` is still a required, timezone-aware UTC `datetime`, and
    `Item.broadcast_at` (`state.py:34,177`) copies it unchanged.
  - These all work back to year 1 on Windows: the `strftime("%Y-%m-%d")` calls
    (`baseline.py:145`, `cli.py:77`, `cli.py:154`), the tagger pull's
    `isoformat()` (`experiments/tagger/pull.py:73`) and `since` filtering
    (`search.py:197`).
- **5, 8, 10.** The core stays pure: stdlib `timedelta` only, no new
  dependency, no I/O. The fixtures hold no secrets and no real user data.
  ruff, ruff format and mypy are green.
- **6. Numbers in prose.** Each figure reproduced: `-630720000` is
  1950-01-06; 649 passed, 53 of them in `test_search.py`; 6 failed before the
  fix.

## Mutants

Each mutant ran the full suite on Windows, with the file backed up by copy and
restored by copy.

| # | Mutant (target line) | Result | Killing test(s) |
| --- | --- | --- | --- |
| M0 | whole fix reverted (main's `search.py`) | killed (6) | pre-1970/nan/inf/huge `test_type_guards`, `test_pre_1970_timestamp_is_the_right_utc_date`, `test_unusable_timestamp_skips_only_that_hit` |
| M1 | `:137` helper back to `datetime.fromtimestamp(seconds, tz=UTC)` | killed **on Windows only** | `test_type_guards[pre-1970-timestamp-accepted]`, `test_pre_1970_timestamp_is_the_right_utc_date` |
| M2 | `:127` `_EPOCH` set to 1970-01-02 | killed (12) | `test_pre_1970_…`, `test_float_timestamp_equals_fromtimestamp`, `test_parse_recorded_hits`, `test_since_filters_and_counts`, cli/baseline output tests |
| M3 | `:137` `_EPOCH - timedelta` | killed (16) | as M2, plus `test_api` and the baseline `since` tests |
| M4 | `:138-139` except removed | killed (4) | nan/inf/huge cases, mixed test |
| M5 | `:137` `timedelta(seconds=int(seconds))` | killed (1) | `test_float_timestamp_equals_fromtimestamp` |
| M6 | except moved from the helper to around the whole loop | killed (1) | `test_unusable_timestamp_skips_only_that_hit` |
| M7 | `:156-157` None check removed | killed (4) | nan/inf/huge cases, mixed test |
| M8 | `:138` catch `OverflowError` only | killed (2) | nan case, mixed test |
| M9 | `:138` catch `ValueError` only | killed (3) | inf/huge cases, mixed test |
| M10 | `:136` `if seconds < 0: return None` | killed (2) | pre-1970-accepted, 1950 date test |
| M11 | `:138` catch broadened to `Exception` | survived (equivalent) | none |

**M11 is equivalent.** `_number` passes only an int or a float, so the
conversion can raise nothing but `OverflowError` and `ValueError`.

## Findings

- **LOW** `tests/test_search.py:188,216`: M1 (going back to `fromtimestamp`)
  is killed only on Windows.
  - On Linux, `fromtimestamp(-630720000, tz=UTC)` returns the same 1950 date,
    so the old call would pass there.
  - It stays LOW for three reasons:
    - the approved plan accepts this (Risks; Tests table);
    - the intent concedes the 1950 values fail only on Windows;
    - the repository has no CI, and `npm run verify` runs on the owner's
      Windows machine, where the mutant dies.
  - It would matter if a Linux CI became the only gate. A platform-independent
    pin would monkeypatch `fromtimestamp` to raise, which tests the
    implementation rather than the behaviour.
  - Worth a look; no rework.
- Nit: the Progress entry's "Commits:" line names no hashes (bcc01b8, f60f9eb,
  7d230bf).

## Not checked

- **The real MediathekViewWeb response for BR / "Dokumentation".** No recorded
  fixture of it exists. Only a live run shows that this response now parses
  and the pull carries on past it, which is the intent's third outcome.
- **Linux or macOS behaviour.** Everything ran on Windows. That M1 survives on
  Linux is reasoned, not run.
- **`mediathek ask` end to end with an old hit.** It needs a live model. That
  the baseline handler can no longer see an `OSError` is reasoned from the
  code.

## Live check

- **Why it is owed:** rule 3. The intent's third outcome is third-party API
  behaviour that only a live run shows. Rule 1 doesn't apply, because
  `search.py` is core, not a runtime path.
- **Steps:**
  1. In `C:/Users/eric/src/mediathek-assistant-wt/10-pre-1970-timestamps`, run
     `uv run python -m experiments.tagger.pull --dry-run --max-requests 80`.
     Check that the plan includes BR/"Dokumentation".
  2. Run `uv run python -m experiments.tagger.pull --max-requests 80`. It is
     networked, at about one request per second, and pages already fetched
     come from the disk cache.
- **You should see:**
  - the pull goes past BR/"Dokumentation" with no `OSError` traceback and
    prints its report;
  - the output file gains entries;
  - any pre-1970 programme it kept has a `broadcast_at` like `1950-…+00:00`.

## Verified myself vs. taken on trust

- **Verified myself (reviewer):**
  - `npm run verify` exit 0 (649 passed) and `npm run check:intent` PASS;
  - `git diff main...HEAD` and each commit's file list;
  - the 12 mutants above, restored by copy;
  - the edge values against the real helper, and the `OSError` reproduction
    on main;
  - the downstream uses, by grep and reading;
  - `npm run sdlc:scan -- --sample-due auto --exclude 10`, which gives
    `sampled: no`;
  - final `git status --short` clean, and nothing pushed.
- **Coordinator, re-run:**
  - `npm run verify` in the worktree: exit 0. Kit tests, ruff, format and mypy
    green ("no issues found in 35 source files"), `649 passed`. This matches.
  - `npm run check:intent`: `type-check: PASS (intent 10, fix)`, 2 files and
    54 lines outside `intents/`. This matches.
- **Coordinator, re-run mutants:**
  - M11 (catch broadened to `Exception`): `649 passed`, so it survives. This
    matches the equivalent-mutant reading.
  - M1 (back to `fromtimestamp`): `2 failed, 647 passed` on Windows. This
    matches.
  - Both were restored by copy, and `git status --short` is clean.
- **Taken on trust:** that `fromtimestamp` works for this value on Linux
  (general knowledge, not run).

## KonMari check

- **Outcome:** `nothing to tidy` (`konmari.md`, 544046b, base e3f3094). No
  tidy-up commits, so there are no mutants to re-apply, no size ceilings to
  check and no KonMari commits for the reviewer to read.
- **Coordinator, re-run:** `npm run verify` exit 0, `649 passed` (same as the
  review), mypy "no issues found in 35 source files", ruff clean.
- **Coordinator, re-run:** `npm run check:intent` reports one error, the live
  check owed and not recorded, as expected at this stop; nothing else.
