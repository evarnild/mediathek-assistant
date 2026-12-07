<!-- generated-by: mediathek-assistant/review@0.3.0 -->
# §2 review: MediathekViewWeb client with on-disk cache, rate limit and recorded-response tests

verdict: escalate
tier: reviewed
reviewed-commit: 2c4a07314ebb8ec99347a8a56e48d4b0b21b52a7
round: 3
sampled: no
run: auto
live-check: owed

**Bottom line:** the L9 rework holds, and nothing in the change still needs
rework. The tier is Reviewed, so the verdict is `escalate`: the owner reads
the diff, then runs the AC13 live check.

- `test_uncreatable_cache_folder_is_not_fatal` kills N9.
- `verify` is green: 375 kit tests and 168 pytest tests.
- `check:intent` fails only on the owed live check, which is the owner's
  gate.
- A8, A22 and H2 are still killed.

**Tier, and what set it:** Reviewed, by the path table: `src/mediathek/api.py`,
`config.py`, `.env.example` and `scripts/intent-check-lib.mjs`.
`review_tier` is empty.

**What this round covered:** the diff since round 2
(`git diff --stat 7c435ab HEAD`):

- `tests/test_api.py` +9 (a45725c);
- the Progress entry (a45725c);
- the round-2 `review.md` (ff85da0);
- auto bookkeeping in `metadata.yml`.

`src/` is unchanged. A first attempt at this round stalled, made no
change, and was redone.

## Passes

| # | Pass | Result |
| --- | --- | --- |
| 1 | Intent and plan match | pass. a45725c is exactly the L9 rework (one test, plus the "Round-2 rework" Progress entry) |
| 2 | Type check | FAIL, but the only error is the owed live check (the owner's gate). Not rework. |
| 3 | Behaviour against the spec | unchanged since round 2 (pass). B9 now also covers creating the folder. |
| 4 | Tests prove the behaviour | pass. N9 is killed, and A8, A22 and H2 are still killed. |
| 5 | Conventions | pass. The new test uses `mock_client` (MockTransport, fake clock). No network. |
| 6 | Numbers in prose | pass. Progress says 168, and 168 were measured. |
| 7 | Documentation | unchanged since round 2 (pass). L10 stays open by the owner's choice. |
| 8 | Guardrails and hygiene | pass. No dependency, secret, real data or suppression. |
| 9 | Repository-specific footguns | unchanged since round 2 (pass) |
| 10 | Architecture | unchanged since round 2 (pass) |

## Type check

```
> mediathek-assistant@0.0.0 check:intent
> node scripts/check-intent.mjs

type-check: FAIL (intent 2, feature)
  error: A live check is owed and not recorded. Do the steps in intents/2-mediathek-api-client/review.md → ## Live check, then set live_checked: <date> in intents/2-mediathek-api-client/metadata.yml.
  note:  30 file(s), 1981 line(s) changed outside intents/.
exit: 1
```

This is the only error. It is the owner's gate (the live-check rule, set in
round 1), not rework.

## Findings

**L9, resolved.** `tests/test_api.py:143-149` writes a regular file at the
cache root (`tmp_path/"cache"`), so `mkdir(parents=True, exist_ok=True)` at
`api.py:163` raises. The test asserts:

- 1 request, `from_cache=False` and 3 hits;
- the cache root is still a file;
- no `*.tmp` anywhere.

**New findings:** none.

**Still open by the owner's decision, not rework:**

- from round 1: L5 (non-`MediathekError` escapes), L6 (UTC `since`), L7
  (the recorder's retries), L8 (3xx reported as malformed), and C4;
- from round 2: L10 (`_NoCookies` return-side overrides have no effect),
  the 1 s real sleep in `test_context_manager_closes`, and the `Barrier`
  with no timeout.

### Mutants

Each was run against the full suite without `-x`, and restored by byte copy
(sha256-identical).

| Mutant | Target | Result | Killed by |
| --- | --- | --- | --- |
| N9 | api.py:162-163, `mkdir` before the `try` | KILLED (1 failed, 167 passed) | test_uncreatable_cache_folder_is_not_fatal |
| A8 | api.py:92, lock → `nullcontext` | KILLED | test_threads_are_spaced |
| A22 | api.py:161, `temporary = target` | KILLED | test_write_failing_part_way_leaves_the_old_entry |
| H2 | api.py:96, `cookies=` line removed | KILLED | test_no_cookies_are_stored_or_sent |

- **Survivors:** none in this round's set.
- **Accepted survivors, from round 2:** N3, along with `domain_return_ok`
  and `path_return_ok` (L10); N10; and N11.
- **Open by the owner's decision:** A32 (L8) and C4.
- **Mutants a rework is expected to kill:** none.

## Not checked

- **The real service:** its cookies, its answers to 429, 3xx or gzip, and
  its latency. These are proven only against `MockTransport` (live-check
  rule 3).
- **A real concurrent Windows `os.replace` race.**
- **`tools/record_fixtures.py`:** not run, and `trim()` is untested (B16).
- **Survivors under ruff and mypy:** survivors were scored against pytest
  only.
- **Round-2 kills not in this round's set:** M5-narrowed, N8, A16, A17,
  A17b, A28b, and the C, S and G mutants. `src/` is unchanged since round
  2, so they weren't re-run.
- **A8 was run once,** not 20 times.
- **`main` has moved** (§3's intent files only). This branch isn't rebased.
  A rebase before delivery means a new round.

## Live check

- **Owed:** rule 1 (`src/mediathek/api.py` and `src/mediathek/cli.py`) and
  rule 3 (the real service's responses and cookies).
- **When and where:** now, before the merge, in
  `C:/Users/eric/src/mediathek-assistant-wt/2-mediathek-api-client`.
- **Steps (AC13):**
  1. Run `uv run mediathek search "Hitzewelle" --channel zdf`.
     - You should see up to 25 lines of `YYYY-MM-DD  CHANNEL  mm:ss  title  url`,
       newest first (ZDF or ZDF-tivi), ending `<n> hits (fetched)`.
  2. Run the same command again.
     - It should return at once, with the same lines and `(cached)`.
  3. Run it again with `--refresh`.
     - You should see `(fetched)` again, after about a second at most.
  4. Run `ls data/cache/mediathekviewweb/`.
     - You should see exactly one `<64-hex>.json` and no `*.tmp`.
     - `git status --short` should show nothing from `data/`.
  5. Run `uv run mediathek search "Hitzewelle" --channel zdf --since 2025-01-01`.
     - You should see `(cached)`.
     - No line should be dated before 2025-01-01.
     - The summary should end `, <f> before 2025-01-01` only when older hits
       were dropped.
  6. Run `uv run mediathek search "Hitzewelle" --size 3 --refresh`.
     - You should see exactly 3 lines and `3 hits (fetched)`.
- **At every step:** no traceback.

## Verified myself vs. taken on trust

Verified myself:

- **Reviewer:** `HEAD` is 2c4a073 on `feat/2-mediathek-api-client`, and
  there is no remote. The only code change since round 2 is the 9-line test
  (`git diff 7c435ab HEAD -- src/ tests/`).
- **Reviewer:** `npm run verify` exits 0: 375 of 375 kit tests, "All checks
  passed!", "54 files already formatted", mypy "no issues found in 17
  source files", and "168 passed".
- **Reviewer:** `npm run check:intent` exits 1, with only the live-check
  error. `sdlc:scan --sample-due auto --exclude 2` gives "sampled: no".
- **Reviewer:** read the new test and the `mock_client` fixture. N9, A8,
  A22 and H2 were each run as above, restored byte-identically, and git was
  clean afterwards.
- **Coordinator, re-run:** `npm run verify` exits 0: "pass 375 / fail 0",
  "All checks passed!", "54 files already formatted", "Success: no issues
  found in 17 source files", and "168 passed".
- **Coordinator, re-run:** `npm run check:intent` gives
  `type-check: FAIL (intent 2, feature)`. The only error is "A live check
  is owed and not recorded", exit 1.
- **Coordinator, re-run:** N9, H2, A8 and A22, one at a time against the
  full suite. Each was KILLED with "1 failed, 167 passed", by
  `test_uncreatable_cache_folder_is_not_fatal`,
  `test_no_cookies_are_stored_or_sent`, `test_threads_are_spaced` and
  `test_write_failing_part_way_leaves_the_old_entry` respectively. This
  matches the reviewer. Restores were byte-identical, and
  `git status --short` was clean.

Taken on trust:

- that the recorded fixtures are real 2026-12-07 responses. The coordinator
  recorded them (4c136fa).
- the spec's usage-terms finding.
- the round-2 kills that weren't re-run, since `src/` is unchanged.

## KonMari check

There are three tidy-ups: 153356a (`cli.py`, the settings errors reuse
`_describe`), 82b4d24 (`search.py`, one `_number` guard for the timestamp
and duration), and 346da12 (the tests, one fixture loader in
`tests/harness.py`). The record, 96d417f, says `outcome: kept`.
`reviewed-commit` stays at 2c4a073.

- **Coordinator, re-run:** `npm run verify` exits 0: "pass 375 / fail 0",
  "All checks passed!" with no lint warnings, "55 files already formatted",
  "Success: no issues found in 17 source files", and "168 passed".
  - The test count is unchanged, at 168.
  - The format count rose from 54 to 55 because of the new `konmari.md`.
    Ruff's format check also counts Markdown files.
- **Coordinator, re-run:** `npm run check:intent` gives
  `type-check: FAIL (intent 2, feature)`. The only error is the owed live
  check, as before.
- **Coordinator, re-run:** the killed mutants whose files the tidy-up
  changed, re-applied to the moved lines one at a time against the full
  suite. All were KILLED:
  - S17/S22 (the bool check removed from `_number`):
    `test_type_guards[bool-timestamp-skipped]` and
    `[bool-duration-unknown]`;
  - S18 (int only): `test_type_guards[float-timestamp-accepted]` and
    `[float-duration-truncated]`;
  - S20b (the timestamp guard dropped):
    `test_each_required_field_is_required[timestamp]`;
  - S21b (duration always None): `test_search_prints_hits_and_summary` and
    others;
  - S33: `test_type_guards[string-total-unknown]`;
  - K-desc (the settings error loses its detail): `test_config_invalid` and
    `test_search_invalid_settings_exits_1`;
  - C9: `test_search_since_with_nothing_dropped_has_no_before_note`;
  - C10: `test_make_client_passes_the_loaded_settings`.

  Each restore was byte-identical, and `git status --short` was clean.
- **Coordinator, re-run:** `npm run size:baseline` prints `{}`. No
  budgeted file was involved, and no ceiling changed.
- **Reviewer's read** (only the KonMari commits): **clean**.
  - Every touched line was added by this branch.
  - Behaviour is unchanged. The `_describe` text is identical. `_number`
    has the same semantics: bool is rejected, `int | float` is accepted,
    `int()` still truncates, and NaN/inf behave as before.
  - No test assertion, case or id changed. Each new loader returns what
    the old one did, and still reads the file afresh on every call.
  - No dependency, suppression or cap was added.
  - `konmari.md` was committed alone.
  - Principles 3–6 are respected.

# Round 2 (history)

# §2 review: MediathekViewWeb client with on-disk cache, rate limit and recorded-response tests

verdict: rework
tier: reviewed
reviewed-commit: 7c435ab6296d504fe19c6123a634ad43f3559da1
round: 2
sampled: no
run: auto
live-check: owed

**Bottom line:** the round-1 rework holds up. All eleven round-1 findings
that needed rework (H1, H2, M1–M5 and L1–L4) are resolved, each with a test
that kills its mutant.

- `verify` is green: 375 kit tests and 167 pytest tests.
- `check:intent` fails only on the owed live check, which is the owner's
  gate.
- No test reaches the network: 0 socket attempts with the socket functions
  blocked.

One new LOW finding needs a small mechanical fix: L9, a failure to create
the cache folder isn't proven non-fatal. It alone makes the verdict
`rework`.

**Tier, and what set it:** Reviewed, by the path table: `src/mediathek/api.py`,
`config.py`, `.env.example` and `scripts/intent-check-lib.mjs`.
`review_tier` is empty.

## Passes

| # | Pass | Result |
| --- | --- | --- |
| 1 | Intent and plan match | pass. The rework commits (5c4681f, 220a8cd and d5157a5) map one-to-one onto the round-1 findings. b01559b is the owner's B9 amendment. Nothing outside scope. |
| 2 | Type check | FAIL, but the only error is the owed live check (the owner's gate). Not rework. |
| 3 | Behaviour against the spec | pass. B7: no cookies, checked offline across a redirect, other paths and a subdomain. B9: a best-effort write, still atomic. B12: `--size` is passed only when given. AC12: the guard is extended. |
| 4 | Tests prove the behaviour | findings (1): L9 (N9 survives) |
| 5 | Conventions | pass. Every `MediathekClient(` in `tests/` has `transport=`. 0 socket attempts. |
| 6 | Numbers in prose | pass. The Progress counts (167; the 20/20 and 0/20 lock runs) match. |
| 7 | Documentation | pass. `README.md:21` is added. One comment issue is "Worth a look" (L10). |
| 8 | Guardrails and hygiene | pass. No new dependency (`http.cookiejar` is stdlib), no secrets, no new suppressions. |
| 9 | Repository-specific footguns | pass. The list is still empty. Adding "a concurrency test that passes with the lock removed" is the owner's call. |
| 10 | Architecture | pass. `_NoCookies` is in the adapter, and the core is untouched. L6 stays open by the owner's choice. |

## Type check

```
> mediathek-assistant@0.0.0 check:intent
> node scripts/check-intent.mjs

type-check: FAIL (intent 2, feature)
  error: A live check is owed and not recorded. Do the steps in intents/2-mediathek-api-client/review.md → ## Live check, then set live_checked: <date> in intents/2-mediathek-api-client/metadata.yml.
  note:  30 file(s), 1972 line(s) changed outside intents/.
exit: 1
```

This is the only error. It is the owner's gate (live-check rule, set in
round 1), not rework.

## Findings

### Round-1 findings: what happened to each

- **H1, resolved.** `ThreadedRig` (`tests/test_api.py:254-294`) makes the
  fake sleep also really sleep 10 ms, and records each start where the
  limiter reads the clock. A8 (no lock) is killed, passing 0 of 20 runs.
  Without A8 it passed 30 of 30, and 15 of 15 with
  `sys.setswitchinterval(1e-6)`.
- **H2, resolved.** `api.py:96` passes `cookies=CookieJar(policy=_NoCookies())`.
  The default-jar mutant is killed by `test_no_cookies_are_stored_or_sent`.
- **M1, resolved.** A22 is killed by
  `test_write_failing_part_way_leaves_the_old_entry`.
- **M2, resolved.** A16, A17 and A17b are each killed by a new
  `test_corrupt_cache_is_a_miss` case.
- **M3, resolved.** A28b is killed by
  `test_backoff_does_not_hold_up_other_threads`.
- **M4, resolved.**
  - C10 is killed by `test_make_client_passes_the_loaded_settings`.
  - G1b is killed by the extended guard.
  - The control run (the guard's attribute arm removed) lets G1b through,
    so that arm is what catches it.
- **M5, resolved** (amended B9). `api.py:162-168` wraps the mkdir, write and
  replace in `except OSError` and removes the temp file. A narrowed except
  and a missing cleanup are both killed. Errors that aren't an `OSError`
  still propagate.
- **L1–L4, resolved.**
  - C9, C17 and C19 are killed.
  - S17, S18, S22 and S33 are killed by `test_type_guards`.
  - `README.md:21` has the search line.
- **L5–L8 and C4:** left open by the owner's choice, and not re-raised.

### LOW

**L9.** `src/mediathek/api.py:163`: nothing proves that a failure to create
the cache folder is non-fatal.

- **What survives:** N9, which moves `self._cache_dir.mkdir(...)` out of the
  `try` (167 passed). The amended B9 says a failed write is not fatal, and
  creating the folder is part of the write.
- **Needs rework:** add a test where `cache_dir` is a regular file, so
  `mkdir` raises. Assert that `search` returns the fetched result
  (`from_cache=False`, 3 hits, 1 call) and doesn't raise. Expected to kill
  N9.

**L10.** `src/mediathek/api.py:49-66`: only `set_ok` in `_NoCookies` has any
effect. httpx copies the client's cookies into a fresh default-policy jar
for each request, so `return_ok`, `domain_return_ok` and `path_return_ok`
are never consulted.

- A cookie set directly into the jar is sent. N3 is an equivalent survivor.
- B7 holds today, because nothing can be stored, but the docstring
  overstates the defence.
- **Worth a look:** drop the three return-side overrides, or say in the
  docstring that only `set_ok` is effective.

**Worth a look:** `tests/test_api.py:460` (`test_context_manager_closes`)
uses the real `time.sleep` and spends 1.0 s of real time. Inject
`sleep=lambda s: None`.

**Nit:** the `threading.Barrier(4)` in `test_threads_are_spaced` has no
timeout. Every `Event.wait` and `join` has one.

### Mutants

Each was applied by byte replacement, run against the full suite, and
restored by byte copy. Git was clean afterwards.

| Mutant | Target | Result | Killed by |
| --- | --- | --- | --- |
| H2-default-jar | api.py:96 `cookies=` removed | KILLED | test_no_cookies_are_stored_or_sent |
| N2 | api.py:57 `set_ok` → True | KILLED | test_no_cookies_are_stored_or_sent |
| N3 | api.py:60 `return_ok` → True | SURVIVED (equivalent, L10) | — |
| N5 | api.py:56-66 whole policy → True | KILLED | test_no_cookies_are_stored_or_sent |
| M5-narrowed | api.py:166 `except FileNotFoundError` | KILLED | test_unreadable_cache_entry_is_a_miss, test_failed_rename_is_not_fatal |
| M5-removed | api.py:166 except never matches | KILLED | test_unreadable_cache_entry_is_a_miss |
| N8 | api.py:168 no temp unlink | KILLED | test_unreadable_cache_entry_is_a_miss, test_failed_rename_is_not_fatal |
| N9 | api.py:163 mkdir outside the `try` | **SURVIVED** (L9) | — |
| N10 | api.py:167 `suppress(FileNotFoundError)` | SURVIVED (near-equivalent) | — |
| N11 | api.py:168 `unlink()` without `missing_ok` | SURVIVED (equivalent) | — |
| A8 | api.py:92 lock → `nullcontext` | KILLED | test_threads_are_spaced |
| A16 | api.py:143 mismatch miss removed | KILLED | test_corrupt_cache_is_a_miss[valid-response-for-another-request] |
| A17 | api.py:146 `MediathekError` not caught | KILLED | …[matching-request-holding-a-service-error] |
| A17b | api.py:146 `KeyError` not caught | KILLED | …[empty-object] |
| A22 | api.py:161 `temporary = target` | KILLED | test_write_failing_part_way_leaves_the_old_entry |
| A28b | api.py:193 backoff under the lock | KILLED | test_backoff_does_not_hold_up_other_threads |
| C9 | cli.py:81 | KILLED | test_search_since_with_nothing_dropped_has_no_before_note |
| C10 | cli.py:88 | KILLED | test_make_client_passes_the_loaded_settings |
| C17 | cli.py:123 `--size` default 10 | KILLED | test_search_size_defaults_to_the_query_default |
| C18 | cli.py:97 `--size` ignored | KILLED | test_search_prints_hits_and_summary |
| C19 | cli.py:97 `if not args.size` | KILLED | test_search_invalid_query_is_usage_error[argv1-size] |
| S17 | search.py:124 | KILLED | test_type_guards[bool-timestamp-skipped] |
| S18 | search.py:125 | KILLED | test_type_guards[float-timestamp-accepted] |
| S22 | search.py:138 | KILLED | test_type_guards[bool-duration-unknown] |
| S33 | search.py:182 | KILLED | test_type_guards[string-total-unknown] |
| G1b | injected `api.MediathekClient(Settings())` | KILLED | test_every_test_client_has_a_mock_transport |
| G-control | guard's attribute arm removed, plus G1b | SURVIVED (expected) | — |

- **Mutants a rework is expected to kill:** N9 (L9).
- **Accepted survivors:** N3, along with `domain_return_ok` and
  `path_return_ok` by the same mechanism (L10); N10; and N11.
- **Still open by the owner's decision:** A32 (L8) and C4.

## Not checked

- **The real service:** its cookies, its answers to 429, 3xx or gzip, and
  its latency. B7 is proven against `MockTransport` only (live-check
  rule 3).
- **A real concurrent Windows `os.replace` race** through the client. M5 is
  proven with a patched `os.replace` and a directory in place of the entry.
- **`tools/record_fixtures.py`:** not run, and `trim()` is still untested
  (B16).
- **Survivors under ruff and mypy:** survivors were scored against pytest
  only.
- **Kit mutants:** none were re-run. The rework touched no `scripts/` file.
- **L5–L8 and C4:** not re-examined, by the owner's decision.

## Live check

- **Owed:** rule 1 (`src/mediathek/api.py` and `src/mediathek/cli.py`
  changed) and rule 3 (the real service's responses and cookies).
- **When and where:** after the rework passes review, before the merge, in
  `C:/Users/eric/src/mediathek-assistant-wt/2-mediathek-api-client`.
- **Steps (AC13):**
  1. Run `uv run mediathek search "Hitzewelle" --channel zdf`.
     - You should see up to 25 lines of `YYYY-MM-DD  CHANNEL  mm:ss  title  url`,
       newest first (ZDF or ZDF-tivi), ending `<n> hits (fetched)`.
  2. Run the same command again.
     - It should return at once, with the same lines and `(cached)`.
  3. Run it again with `--refresh`.
     - You should see `(fetched)` again, after about a second at most.
  4. Run `ls data/cache/mediathekviewweb/`.
     - You should see exactly one `<64-hex>.json` and no `*.tmp`.
     - `git status --short` should show nothing from `data/`.
  5. Run `uv run mediathek search "Hitzewelle" --channel zdf --since 2025-01-01`.
     - You should see `(cached)`.
     - No line should be dated before 2025-01-01.
     - The summary should end `, <f> before 2025-01-01` only when older hits
       were dropped.
  6. Run `uv run mediathek search "Hitzewelle" --size 3 --refresh`.
     - You should see exactly 3 lines and `3 hits (fetched)`.
- **At every step:** no traceback.

## Verified myself vs. taken on trust

Verified myself:

- **Reviewer:** `HEAD` is 7c435ab on `feat/2-mediathek-api-client`, and
  there is no remote. `main` (f918967) is ahead only by §3 intent commits;
  a rebase before delivery means a new round.
- **Reviewer:** `npm run verify` exits 0: 375 kit tests, ruff, 54 files
  formatted, mypy (17 files) and 167 pytest tests.
- **Reviewer:** `npm run check:intent` FAILs only on the live-check error,
  shown above.
- **Reviewer:** `sdlc:scan --sample-due auto --exclude 2` gives
  "sampled: no", and `size:baseline` prints `{}`.
- **Reviewer:** AC12. The suite ran under junk keys, dead proxies and
  blocked socket functions: 167 passed, 0 attempts.
- **Reviewer:** offline cookie probes. 6 requests went out with no
  `Cookie` header, and the jar stayed empty. L10's mechanism is shown.
- **Reviewer:** the mutants above. A8 failed 0 of 20 runs. The clean thread
  tests passed 30 of 30, and 15 of 15 with forced switching. Restores were
  by byte copy, and git was clean afterwards.
- **Coordinator, re-run:** `npm run verify` exits 0: "pass 375 / fail 0",
  "All checks passed!", "54 files already formatted", "Success: no issues
  found in 17 source files", and "167 passed".
- **Coordinator, re-run:** `npm run check:intent` gives
  `type-check: FAIL (intent 2, feature)`. The only error is "A live check
  is owed and not recorded", exit 1.
- **Coordinator, re-run:** the survivors N9, N3, N10 and N11, one at a time
  against the full suite. All four SURVIVED (167 passed), matching the
  reviewer.
- **Coordinator, re-run:** the claimed kills, one at a time against the full
  suite. All matched the reviewer, each killed by the test the reviewer
  named:
  - H2-default-jar and N2: `test_no_cookies_are_stored_or_sent`;
  - M5-narrowed and N8: `test_unreadable_cache_entry_is_a_miss` and
    `test_failed_rename_is_not_fatal`;
  - A8: `test_threads_are_spaced`;
  - A16, A17 and A17b: their `test_corrupt_cache_is_a_miss` cases;
  - A22: `test_write_failing_part_way_leaves_the_old_entry`;
  - A28b: `test_backoff_does_not_hold_up_other_threads`;
  - S17, S18, S22 and S33: their `test_type_guards` cases;
  - C9, C10, C17 and C19: their named CLI tests.

  Each restore was byte-identical, and `git status --short` was clean.
- **Coordinator, re-run:** G1b. An injected `tests/test_zz_inject.py`
  calling `api.MediathekClient(Settings())` failed
  `test_every_test_client_has_a_mock_transport`. The file was then removed,
  and git was clean.

Taken on trust:

- that the recorded fixtures are real 2026-12-07 responses. The coordinator
  recorded them (4c136fa).
- the spec's usage-terms finding.

# Round 1 (history)

# §2 review: MediathekViewWeb client with on-disk cache, rate limit and recorded-response tests

verdict: rework
tier: reviewed
reviewed-commit: cae9baa4fa988cd2a2835a28ce75176e7319842a
round: 1
sampled: no
run: auto
live-check: owed

**Bottom line:** `verify` and `check:intent` are green, and no test
reaches the network (checked with sockets and DNS blocked). But two HIGH
findings stand:

- **H1:** the thread-safety lock that AC7 is meant to prove isn't proven.
  The suite passes with the lock removed.
- **H2:** the client sends server-set cookies back to the service, against
  B7.

There are also five MEDIUM findings and eight LOW ones. M5 needs the
owner's decision, so the auto run stops.

**Tier, and what set it:** Reviewed, from the path table:
`src/mediathek/api.py`, `src/mediathek/config.py`, `.env.example` and
`scripts/intent-check-lib.mjs`. `review_tier` is empty. The HIGH findings
would raise the tier to Reviewed on their own.

## Passes

| # | Pass | Result |
| --- | --- | --- |
| 1 | Intent and plan match | pass. All 8 implementer divergences are acceptable: `harness.py`, mypy over `tools/`, `fetch_raw` bypassing the cache, the per-thread temp name, the request-mismatch miss (see M2), backoff before the limiter, a cache-write `OSError` propagating (see M5), and the docs following B17. The `OVERVIEW.md` half of B18 was done by the coordinator (7bfe4c6) |
| 2 | Type check | pass (PASS) |
| 3 | Behaviour against the spec | findings (3): H2 (B7 cookies), M4 (AC12), L7 (B16 request count) |
| 4 | Tests prove the behaviour | findings: 15 of 97 behavioural mutants survive (H1, M1–M3, L1–L3, L8), plus a blind spot in the AC12 guard (M4) |
| 5 | Conventions | pass. No model calls; no test reaches the network (sockets and DNS blocked: 0 attempts) |
| 6 | Numbers in prose | pass |
| 7 | Documentation | findings (1): L4 |
| 8 | Guardrails and hygiene | pass. ruff and mypy are clean; `httpx` is justified; no secrets; untrusted text is stripped of C0/C1 before the terminal |
| 9 | Repository-specific footguns | pass (the list is empty). Proposed addition: "a concurrency test that still passes with the lock removed" (H1) |
| 10 | Architecture | findings (1): L6 (principle 11). Principles 1–3 hold, and the layer test enforces them |

## Type check

```
> mediathek-assistant@0.0.0 check:intent
> node scripts/check-intent.mjs

type-check: PASS (intent 2, feature)
  note:  29 file(s), 1722 line(s) changed outside intents/.
exit: 0
```

## Findings

### HIGH

**H1. The AC7 thread test doesn't prove the lock.**

- **Where:** `src/mediathek/api.py:69` and `:146-151`, tested by
  `tests/test_api.py:194-215` (`test_threads_are_spaced`).
- **What survives:** replacing `threading.Lock()` with
  `contextlib.nullcontext()` leaves all 150 tests passing (mutant A8).
  Under the GIL, with an instant fake `sleep`, the threads run one after
  another anyway.
- **The test is also racy by design.** It records the start time in the
  transport handler (`tests/conftest.py:34-37`), after the lock is
  released, on a clock that other threads' sleeps advance.
  - With `sys.setswitchinterval(1e-6)`, the unmodified code failed it in
    300 of 300 runs.
  - A fake sleep that yields with a real `time.sleep(0.01)`, and records
    each start where the limiter sets `_last_start`, held 20 of 20 with
    the lock and 0 of 20 without it.
- **Needs rework:** make the threaded test yield inside the fake sleep and
  record starts in the limiter, so that A8 fails.

**H2. The client sends server-set cookies back, against B7 ("sends no
cookies").**

- **Where:** `src/mediathek/api.py:71-75`.
- **Why:** `httpx.Client` keeps a cookie jar by default. A `MockTransport`
  that answers with `Set-Cookie: lb=node7` gets `Cookie: lb=node7` on the
  next request. `test_headers_and_timeout` only looks at the first request.
- **Needs rework:** stop the client from storing cookies, for example with
  a cookie jar whose policy rejects everything. Add a test that returns
  `Set-Cookie` and asserts the next request carries no `Cookie` header.

### MEDIUM

**M1. The atomic cache write (B9) isn't proven.**

- **Where:** `src/mediathek/api.py:134-136`.
- **What survives:** A22, writing straight to the target
  (`temporary = target`).
- **Needs rework:** a test where the write fails part-way (patch the temp
  file's write to raise) on a `refresh=True` over an existing entry. Assert
  that the old entry is intact and still parses.

**M2. The defensive cache-read branches are untested.**

- **Where:** `src/mediathek/api.py:119-122`.
- **What survives:** A16 (the request-mismatch miss removed), A17
  (`MediathekError` not caught) and A17b (`KeyError` not caught).
- **Needs rework:** add cases to `test_corrupt_cache_is_a_miss`:
  - (a) a valid response stored under a different `request` → refetch;
  - (b) the matching request holding `service_error.json`'s response →
    refetch;
  - (c) `{}` → refetch.

**M3. Backing off outside the lock isn't proven.**

- **Where:** `src/mediathek/api.py:158-161`.
- **What survives:** A28b, the backoff sleep wrapped in `with self._lock:`.
- **Needs rework:** a threaded test, using H1's yielding fake sleep, where
  one thread is in a 2 s or 4 s backoff while another thread's request
  starts without waiting for that backoff.

**M4. AC12 ("every client in tests uses `MockTransport`") is broken, and
its guard has a blind spot.**

- **Where:** `tests/test_cli.py:106-111` and `tests/test_fixtures.py:79-94`.
- **The broken test:** `test_make_client_builds_a_real_client` builds a real
  client with no transport. It opened no socket, but it breaks the AC's
  letter. It also asserts only `isinstance`, so C10 (`_make_client` passing
  changed settings) survives.
- **The guard's blind spot:** it only matches a bare `MediathekClient(...)`.
  An `api.MediathekClient(Settings())` call slipped past it (G1b).
- **Needs rework:**
  - replace the test: monkeypatch `mediathek.cli.MediathekClient` with a
    recorder, and assert it received the loaded settings object;
  - extend the guard to attribute calls (`ast.Attribute`,
    `attr == "MediathekClient"`).

**M5. On Windows, a cache write can fail the whole search when another
thread is reading the same entry.**

- **Where:** `src/mediathek/api.py:125-136`. B10 says the client is "safe to
  share across threads".
- **The mechanism:** `os.replace` onto a file another handle has open
  raises `PermissionError [WinError 5]`. This was shown on this machine.
- **The effect:** `_store` raises `OSError` after a successful fetch. The
  search fails with a non-`MediathekError`, the CLI prints a traceback, and
  the `.tmp` file is left behind.
- The window is narrow today, but `search_worker` will fan out.
- **Needs decision:**
  - keep a cache-write failure fatal, as the implementer's Progress says;
    or
  - make the store best-effort: on failure, remove the temp file, skip the
    write, and return the fetched result (perhaps with one retry).

  The spec leaves this open.

### LOW

**L1.** `src/mediathek/cli.py:81`: C9 survives, so with `--since` and
nothing dropped the summary could print ", 0 before …". **Needs rework:**
a CLI test with `--since 2026-01-01` on the hits fixture, asserting the
summary is exactly `3 hits (fetched)`.

**L2.** `src/mediathek/cli.py:124`: the `--size` default of 25 is set a
second time, against principle 4. C17 (default 10) survives. **Needs
rework:** default `None`, and pass `size` only when it is given.

**L3.** `src/mediathek/search.py:124,125,138,182`: the type guards are
untested.

- What survives:
  - S17: a bool timestamp is accepted;
  - S18: a float timestamp is rejected;
  - S22: a bool duration is accepted;
  - S33: a non-int `totalResults` passes through.
- **Needs rework:** one parametrised test covering each case.

**L4.** `README.md:14-21` doesn't document the new command. **Needs
rework:** add a
`uv run mediathek search "<terms>" [--channel C] [--since YYYY-MM-DD] [--size N] [--refresh]`
line.

**L5.** `src/mediathek/search.py:135` and `api.py:165`: some bad responses
escape as exceptions that aren't `MediathekError`. This was probed offline.

- A `timestamp` of 1e20 raises `OverflowError`, and NaN raises
  `ValueError`.
- A corrupt gzip body raises `httpx.DecodingError`.

Each gives a CLI traceback and loses the whole page. Worth a look: treat an
unusable timestamp as missing (skip and count it), and map `DecodingError`
to `MalformedResponse`.

**L6.** `src/mediathek/search.py:171`: `since` is compared on the UTC date,
with no comment saying so (principle 11). A broadcast between midnight and
01:00 or 02:00 German time falls on the previous UTC date. Worth a look:
add a comment, or let the planner intent choose Europe/Berlin.

**L7.** `tools/record_fixtures.py:85`, via `api.py:109`: B16 says "at most
one request per fixture: at most 2 requests", but `fetch_raw` retries up to
3 times, so a run could make 6. Worth a look: turn off retries for the
recorder, or amend B16. Either is the owner's choice.

**L8.** `src/mediathek/api.py:171`: 3xx and 204 responses surface as
`MalformedResponse: response body is not JSON`, not `RequestFailed: HTTP
301`. A32 (the `< 200` arm) survives, but that arm is unreachable in
practice. Worth a look: treat every non-2xx as `RequestFailed`.

### Mutants

97 behavioural mutants were run one at a time against the full pytest suite
(150 tests). Each was applied by byte replacement, checked to change the
file, and restored from a byte backup, with git clean afterwards.

**Survivors (15):**

| Mutant | Line | Change | Finding |
| --- | --- | --- | --- |
| S17 | search.py:124 | bool-timestamp check removed | L3 |
| S18 | search.py:125 | `int \| float` → `int` | L3 |
| S22 | search.py:138 | bool-duration check removed | L3 |
| S33 | search.py:182 | `total=total` with no int check | L3 |
| A8 | api.py:69 | lock → `nullcontext` | H1 |
| A16 | api.py:119 | request-mismatch miss removed | M2 |
| A17 | api.py:122 | `MediathekError` not caught | M2 |
| A17b | api.py:122 | `KeyError` not caught | M2 |
| A22 | api.py:134 | non-atomic write | M1 |
| A28b | api.py:161 | backoff inside the lock | M3 |
| A32 | api.py:171 | `< 200` arm removed | L8 |
| C4 | cli.py:62 | `max(duration, 0)` clamp removed | Worth a look (negative durations) |
| C9 | cli.py:81 | ", 0 before" condition | L1 |
| C10 | cli.py:88 | `_make_client` changes settings | M4 |
| C17 | cli.py:124 | `--size` default 10 | L2 |

**Killed (82)**, as recorded by the reviewer:

- `search.py`: 32, including the query bounds, `build_request`'s exact
  shape, `sort_keys`, error messages, empty-string handling, UTC datetimes,
  the `since` inclusivity, filter and count, and `total` and `from_cache`.
- `api.py`: 31, including the endpoint, the attempt count, retryable
  statuses, the settings-driven interval, the headers, the timeout,
  `refresh`, parse-before-store, the cache exception catches (`OSError`,
  `ValueError`, `TypeError`), `mkdir`, `os.replace`, the limiter's
  spacing, start time and exact sleeps, the backoff values, transport-error
  retries, 4xx not retried, and causes.
- `cli.py`: 15, including the C0/C1/newline stripping of every field and
  the error, `--:--`, cached/fetched, the skipped count, the exit codes,
  `parser.error`, and `refresh`, `since` and `channel` being passed on.
- `config.py`: 2 (`ge=1.0`, the default 1.0).
- Kit: J1, `search` removed from `CORE_CODE`, killed by "knows which
  mediathek modules are core code".
- Guards (`test_fixtures.py`), by injected violation: G1, G2 and G3–G7 are
  killed. G1b (`api.MediathekClient(...)`) **survives** (M4).

**Mutants a rework is expected to kill:**

- A8 (H1);
- A22 (M1);
- A16, A17 and A17b (M2);
- A28b (M3);
- C10 and G1b (M4);
- C9 (L1);
- C17 (L2);
- S17, S18, S22 and S33 (L3).

New tests are also needed for H2 (no `Cookie` on the request after a
`Set-Cookie`), and for M5 if the store becomes best-effort.

## Not checked

- **The real service's behaviour:** whether it sets cookies (H2 is shown
  with a mock only), whether it ever answers 429, 3xx or gzip, and its real
  latency. No live requests were allowed (live-check rule 3).
- **`tools/record_fixtures.py`:** not run, as forbidden. `trim()` has no
  test, because tests may not import the recorder (B16).
- **Survivors under ruff and mypy:** survivors were run against pytest
  only. They are semantic mutants that static checks can't see.
- **Real-thread timing:** H1 and M3 rest on fake-clock experiments.
- **M5's full two-thread reproduction** through `MediathekClient`: only the
  `os.replace` mechanism was shown.
- **The usage terms:** the spec's "none published (2026-12-07)" is taken on
  trust.

## Live check

- **Owed:** rule 1 (`src/mediathek/api.py` and `src/mediathek/cli.py`)
  and rule 3 (the real service's responses and cookie behaviour).
- **When and where:** after the rework passes review, before the merge, in
  `C:/Users/eric/src/mediathek-assistant-wt/2-mediathek-api-client`.
- **Steps:**
  1. Run `uv run mediathek search "Hitzewelle" --channel zdf`.
     - You should see up to 25 lines of `YYYY-MM-DD  CHANNEL  mm:ss  title  url`,
       newest first (ZDF and ZDF-tivi), ending `<n> hits (fetched)`.
  2. Run the same command again.
     - It should return at once, with the same lines and `(cached)`.
  3. Add `--refresh`.
     - You should see `(fetched)` again, after at most about a second.
  4. Run `ls data/cache/mediathekviewweb/`.
     - You should see exactly one `<64-hex>.json`, and no `*.tmp`.
     - `git status --short` should show nothing from `data/`.
  5. Run `uv run mediathek search "Hitzewelle" --channel zdf --since 2025-01-01`.
     - You should see `(cached)`, because `since` shares the cache entry.
     - When older hits were dropped, the summary should end
       `, <f> before 2025-01-01`. No line should be dated before
       2025-01-01.

## Verified myself vs. taken on trust

Verified myself:

- **Reviewer:** `HEAD` is `cae9baa` on `feat/2-mediathek-api-client`, and
  `main` is an ancestor. There is no remote.
- **Reviewer:** `npm run verify` exits 0: 375 kit tests, ruff, 53 files
  formatted, mypy (17 files) and 150 pytest tests. The per-file counts
  match Progress.
- **Reviewer:** `npm run check:intent` gives PASS.
- **Reviewer:** AC12. The full suite passed (150) with junk keys,
  `HTTP(S)_PROXY=http://127.0.0.1:9`, and `socket.connect`,
  `create_connection` and `getaddrinfo` patched to raise. There were 0
  socket attempts.
- **Reviewer:** 97 Python mutants, 1 kit mutant and 8 guard injections.
  Restores were by byte copy, and git was clean at the end.
- **Reviewer:** offline probes: the thread race and yielding-sleep design
  (H1), cookie echo (H2), `os.replace` against an open reader (M5), and the
  301, 204, 1e20-timestamp and gzip outcomes (L5, L8).
- **Reviewer:** `npm run size:baseline` prints `{}`, and
  `sdlc:scan --sample-due auto --exclude 2` gives "sampled: no".
- **Coordinator, re-run:** `npm run verify` exits 0: "pass 375 / fail 0",
  "All checks passed!", "53 files already formatted", "Success: no issues
  found in 17 source files", and "150 passed".
- **Coordinator, re-run:** `npm run check:intent` gives
  `type-check: PASS (intent 2, feature)`, exit 0.
- **Coordinator, re-run:** all 15 survivors (S17, S18, S22, S33, A8, A16,
  A17, A17b, A22, A28b, A32, C4, C9, C10, C17), one at a time against the
  full pytest suite. Each SURVIVED with "150 passed", matching the
  reviewer. Each restore was byte-identical, and `git status --short` was
  clean.
- **Coordinator, re-run:** H2, offline. A `MockTransport` answering with
  `Set-Cookie: lb=node7` saw the `Cookie` headers `[None, 'lb=node7']` on
  two searches. This confirms the cookie echo.

Taken on trust:

- that the two recorded fixtures are real 2026-12-07 responses. The
  coordinator recorded them (commit 4c136fa), so this is first-hand for the
  coordinator, but the reviewer didn't see the run.
- the spec's usage-terms finding.
