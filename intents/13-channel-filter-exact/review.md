<!-- generated-by: mediathek-assistant/review@0.3.0 -->
# §13 review — The channel filter also returns other channels whose name contains it

verdict: escalate
tier: reviewed
reviewed-commit: 976775f45430d9117162f0089cc5973a7ebb4c91
round: 5
sampled: no
run: manual
live-check: owed

**Summary.** Another re-review after a rebase, nothing else. The coordinator rebased the branch onto `main` at `198d4a2` (the owner's "Rebase 13") after round 4. That took round 4's `reviewed-commit` (`7f00a4c`) off the branch, and `deliver` stopped at `reviewed-commit`. `git range-diff e896c94..7f00a4c 198d4a2..HEAD` shows all 24 earlier commits unchanged (`=`), plus round 4's review commit on top. The branch's `src`/`tests`/`docs` diff against its merge-base is byte-identical to round 4's. `main` gained only §9's intent artefacts and `docs/specs/README.md`, with no `src/` or `tests/` change. `verify` is green (782 passed) and the whole mutant table gives the same result as round 4. There is no new finding, and round 3's three LOWs carry over. The tier is Reviewed, so the verdict is **escalate**: the owner reads the diff and runs the live check, records `live_checked:`, then `/deliver 13`.

## Passes
| # | Pass | Result |
| --- | --- | --- |
| 1 | Intent and plan match | pass (no change since round 3 apart from the rebases) |
| 2 | Type check | pass (FAIL only on the owed live check, the owner's to clear) |
| 3 | Behaviour against the spec (fix reproduction) | pass (M4 re-run: 11 tests fail without the filter) |
| 4 | Tests prove the behaviour, not only pass | pass (9 mutants re-run, same results) |
| 5 | Conventions | pass (unchanged code) |
| 6 | Numbers in prose | pass |
| 7 | Documentation | pass |
| 8 | Guardrails and hygiene | pass (round 3's Worth a look carried) |
| 9 | Repository-specific footguns | pass (no model settings touched) |
| 10 | Architecture | pass (round 3's Worth a look carried) |

**Tier: reviewed.** The path table (`src/mediathek/prompts/baseline_tools.md`, `src/mediathek/config.py`) and `review_tier: reviewed` in `metadata.yml`. Nothing lowers it.

**Pass 1, the rebase.** Old merge-base `e896c94`, new `198d4a2`. Commits 1–24 are `=` in `git range-diff`, and the 25th is round 4's review record (`976775f`, `review.md` only). Comparing `git diff <merge-base> <tip> -- src tests docs` before and after the rebase shows no difference at all. `main` since `e896c94`: six §9 commits touching `docs/specs/README.md` and `intents/9-search-workers/**` only.

## Type check
```
type-check: FAIL (intent 13, fix)
  error: A live check is owed and not recorded. Do the steps in intents/13-channel-filter-exact/review.md → ## Live check, then set live_checked: <date> in intents/13-channel-filter-exact/metadata.yml.
  note:  9 file(s), 155 line(s) changed outside intents/.
```
The only error is the owed live check (the review skill, step 1), which is the owner's to clear. It is not rework. 9 files and 155 lines, as in rounds 3 and 4.

## Findings
- No new finding.
- Round 3's three LOWs carry over unchanged, each Worth a look: the vacuous `startswith("error")` assertion (`tests/test_baseline.py`, the null-channel test); the red intermediate commit (now `a03a235`, fixed by `14679b6`); and the raw `{channels}` template with the repeated join (`baseline.py`, `nodes.py`).

## Not checked
- Everything in round 3's Not-checked list still holds: the real model's channel choice (B10 survives by design), the service's real channel spellings, an empty-channel hit under a filter, the planner path end to end, and `verify` at intermediate commits.
- The suite was run on the branch tip, not on the merged tree. `git merge-tree --write-tree main HEAD` exits 0, and since the branch now sits on `main` the merge adds nothing from `main`; `deliver` runs `verify` there.

## Live check
Unchanged from round 3: the steps in `# Round 3 (history)` → `## Live check`. They are owed under rule 1 (`baseline.py`, `cli.py`) and rule 3 (model behaviour on real input, and the service's channel spellings). Neither rebase changed behaviour, so a live check the owner ran on the round-3 code covers this round.

## Verified myself vs. taken on trust
- **Coordinator, run** (in the worktree at `976775f`):
  - `npm run verify` exit 0: kit 375/375; `All checks passed!`; `133 files already formatted`; `Success: no issues found in 39 source files`; `782 passed`.
  - `npm run check:intent`: FAIL with only the owed-live-check error; 9 files, 155 lines.
  - `git range-diff e896c94..7f00a4c 198d4a2..HEAD`: commits 1–24 `=`, 1 new (round 4's review).
  - The `src`/`tests`/`docs` diff before and after the rebase: identical.
  - `git merge-tree --write-tree main HEAD`: exit 0.
  - `npm run sdlc:scan -- --sample-due manual --exclude 13`: `sampled: no` (nth attested manual change = 1, every 5).
  - Mutants, via a script outside the repo: pattern count exactly 1, asserted that the file changed, full `uv run pytest -q`, byte-exact restore, `git status --short` clean before and after. M20's first attempt aborted before writing (the harness did not expect CRLF in `cli.py`). The tree was confirmed clean, and the harness was fixed and re-run:

    | Mutant | Result | Killed by | Round 4 |
    | --- | --- | --- | --- |
    | B8 `str` instead of `str \| None` | killed (1 failed) | `test_search_accepts_a_null_channel_and_sends_no_channel_query` | same |
    | B10 "For example one of these:" | survived (782 passed) | accepted: prompt wording | same |
    | M14 `lower()` | survived (782 passed) | accepted equivalent | same |
    | B1 placeholder unfilled | killed (2) | both channel-list tests | same |
    | B2 `Settings()` | killed (1) | `test_search_tool_lists_exactly_the_overridden_channels` | same |
    | B4 plain `SearchArgs` | killed (2) | both channel-list tests | same |
    | M4 channel check removed | killed (11) | `test_fetch_then_cache` and 10 others | same |
    | M18 `other_channel + skipped` | killed (1) | `test_search_summary_names_every_kind_of_drop_in_order` | same |
    | M20 clause order | killed (1) | same test | same |
- **Taken on trust:** round 3's passes 5–10 on the unchanged code; the owner's decision "b" and the plan amendments, as recorded.

# Round 4 (history)

- verdict: escalate
- tier: reviewed
- reviewed-commit: 7f00a4c965eee089fafc63d8ca8a2dae08f06116
- round: 4
- sampled: no
- run: manual
- live-check: owed

**Summary.** A re-review after a rebase, nothing else. The coordinator rebased the branch onto `main` at `e896c94` after round 3, which took round 3's `reviewed-commit` (`1d17d67`) off the branch, so `deliver` asked for a new round. `git range-diff` shows commits 1–20 unchanged (`=`). The branch's diff in `src/`, `tests/` and `docs/` is identical to round 3's, except for hunk offsets in `tests/test_cli.py` (§14's tests on `main`). `verify` is green (782 passed: round 3's 781 plus §14's test). The whole round-3 mutant table was re-run on the rebased HEAD, with the same result for every mutant. There is no new finding, and round 3's three LOWs carry over. The tier is Reviewed, so the verdict is **escalate**. The owner reads the diff and runs the live check, records `live_checked:`, then `/deliver 13`.

## Passes
| # | Pass | Result |
| --- | --- | --- |
| 1 | Intent and plan match | pass (no change since round 3 apart from the rebase) |
| 2 | Type check | pass (FAIL only on the owed live check, the owner's to clear) |
| 3 | Behaviour against the spec (fix reproduction) | pass (M4 re-run: 11 tests fail without the filter) |
| 4 | Tests prove the behaviour, not only pass | pass (9 mutants re-run, same results) |
| 5 | Conventions | pass (unchanged code) |
| 6 | Numbers in prose | pass |
| 7 | Documentation | pass |
| 8 | Guardrails and hygiene | pass (round 3's Worth a look carried) |
| 9 | Repository-specific footguns | pass (no model settings touched) |
| 10 | Architecture | pass (round 3's Worth a look carried) |

**Tier: reviewed.** The path table (`src/mediathek/prompts/baseline_tools.md`, `src/mediathek/config.py`) and `review_tier: reviewed` in `metadata.yml`. Nothing lowers it.

**Pass 1, the rebase.** Old merge-base `cbac44a`, new `e896c94`. Of the 24 commits, the first 20 are identical in `git range-diff`. The last four are round 3's bookkeeping: `ec6e791` review round 3, `8d5aee6` the KonMari record, `06c4219` the KonMari check, `7f00a4c` the auto stop. KonMari tidied nothing (`outcome: nothing to tidy`), so no code commit follows the review. Comparing `git diff <merge-base> <tip> -- src tests docs` before and after the rebase: the only difference is two hunk headers in `tests/test_cli.py`.

## Type check
```
> mediathek-assistant@0.0.0 check:intent
> node scripts/check-intent.mjs

type-check: FAIL (intent 13, fix)
  error: A live check is owed and not recorded. Do the steps in intents/13-channel-filter-exact/review.md → ## Live check, then set live_checked: <date> in intents/13-channel-filter-exact/metadata.yml.
  note:  9 file(s), 155 line(s) changed outside intents/.
```
The only error is the owed live check (the review skill, step 1), which is the owner's to clear. It is not rework. 9 files and 155 lines, as in round 3.

## Findings
- No new finding.
- Round 3's three LOWs carry over unchanged, each Worth a look: the vacuous `startswith("error")` assertion (`tests/test_baseline.py`, the null-channel test); the red intermediate commit (now `65772fa`, fixed by `bdd9a67`); and the raw `{channels}` template with the repeated join (`baseline.py`, `nodes.py`).

## Not checked
- Everything in round 3's Not-checked list still holds: the real model's channel choice (B10 survives by design), the service's real channel spellings, an empty-channel hit under a filter, the planner path end to end, and `verify` at intermediate commits.
- `main` is 6 commits ahead of the branch: §9's intent artefacts, `intents/` and `docs/specs/README.md` only, with no `src/` change. `git merge-tree --write-tree main HEAD` exits 0. The suite was not run on the merged tree; `deliver` runs `verify` there.

## Live check
Unchanged from round 3: the steps in `# Round 3 (history)` → `## Live check`. They are owed under rule 1 (`baseline.py`, `cli.py`) and rule 3 (model behaviour on real input, and the service's channel spellings). The rebase changed no behaviour, so a live check the owner ran on the round-3 code covers this round.

## Verified myself vs. taken on trust
- **Coordinator, re-run** (in the worktree at `7f00a4c`):
  - `npm run verify` exit 0: kit 375/375; `All checks passed!`; `131 files already formatted`; `Success: no issues found in 39 source files`; `782 passed`.
  - `npm run check:intent`: FAIL with only the owed-live-check error; 9 files, 155 lines.
  - `git range-diff cbac44a..1d17d67 e896c94..HEAD`: 20 commits `=`, and 4 new bookkeeping commits.
  - The `src`/`tests`/`docs` diff before and after the rebase: identical except two hunk headers in `tests/test_cli.py`.
  - `git merge-tree --write-tree main HEAD`: exit 0.
  - `npm run sdlc:scan -- --sample-due manual --exclude 13`: `sampled: no` (the 1st attested manual change).
  - Mutants: backup by copy to a temp file, pattern count exactly 1, full `uv run pytest`, restore by copy, `git status --short` clean before and after:

    | Mutant | Result | Killed by | Round 3 |
    | --- | --- | --- | --- |
    | B8 `str` instead of `str \| None` | killed (1 failed) | `test_search_accepts_a_null_channel_and_sends_no_channel_query` | same |
    | B10 "For example one of these:" | survived (782 passed) | accepted: prompt wording | same |
    | M14 `lower()` | survived (782 passed) | accepted equivalent | same |
    | B1 placeholder unfilled | killed (2) | both channel-list tests | same |
    | B2 `Settings()` | killed (1) | `test_search_tool_lists_exactly_the_overridden_channels` | same |
    | B4 plain `SearchArgs` | killed (2) | both channel-list tests | same |
    | M4 channel check removed | killed (11) | `test_fetch_then_cache` and 10 others | same |
    | M18 `other_channel + skipped` | killed (1) | `test_search_summary_names_every_kind_of_drop_in_order` | same |
    | M20 clause order | killed (1) | same test | same |
- **Taken on trust:** round 3's passes 5–10 on the unchanged code; the owner's decision "b" and the plan amendments, as recorded.

# Round 3 (history)

- verdict: escalate
- tier: reviewed
- reviewed-commit: 1d17d67a417eafae827f0e893e1f690805ae74ef
- round: 3
- sampled: no
- run: auto
- live-check: owed

**Summary.** Round 2's only finding is resolved: mutant B8 is now killed, and only by the new test `test_search_accepts_a_null_channel_and_sends_no_channel_query`. No finding needs rework or a decision; no CRITICAL or HIGH finding. The tier is Reviewed, so the verdict is **escalate**: the owner reads the diff, does the live check, records `live_checked:`, then `/deliver 13`. `verify` is green (781 passed); `check:intent` fails only on the owed live check, the owner's to clear. Every mutant on a changed behavioural line is killed except two accepted survivors: B10 (prompt wording) and M14 (`lower()`, equivalent).

## Passes
| # | Pass | Result |
| --- | --- | --- |
| 1 | Intent and plan match | pass |
| 2 | Type check | pass (FAIL only on the owed live check, the owner's to clear) |
| 3 | Behaviour against the spec (fix reproduction) | pass |
| 4 | Tests prove the behaviour, not only pass | pass (one Worth a look) |
| 5 | Conventions | pass |
| 6 | Numbers in prose | pass |
| 7 | Documentation | pass |
| 8 | Guardrails and hygiene | pass (one Worth a look) |
| 9 | Repository-specific footguns | pass (no model settings touched) |
| 10 | Architecture | pass (round 2's Worth a look carried) |

**Tier: reviewed.** The path table (`src/mediathek/prompts/baseline_tools.md`, a prompt; `src/mediathek/config.py`) and `review_tier: reviewed` in `metadata.yml`, raised for decision "b". Nothing lowers it.

**Pass 1.** Since round 2 (`72adacf..1d17d67`): `56539e9` (`review.md` round 2), `a912834` (the new test in `tests/test_baseline.py` and a Progress entry), `6175eba` (removes the test's unused `# type: ignore[union-attr]`), `1d17d67` (`auto_round: 3`). No change to `src/`. The `plan.md` change is below the Progress marker. The new test is exactly round 2's "Needs rework" fix. Status is `in-review`.

**Pass 3.** `src/` is unchanged since round 2, which verified the reproduction and the outcome on every path. Regression re-runs here: M4 (channel check removed), M18 and M20 (CLI summary) are still killed.

**Pass 4, the new test.** It sends `{"terms": "hitze", "channel": None}` through the bound search tool and asserts: (1) the output does not start with `"error"`; (2) exactly one request was made; (3) no query in that request has `fields == ["channel"]`; (4) the bound schema's `channel.anyOf` contains `{"type": "null"}`. Under B8, `StructuredTool.invoke` raises a pydantic `ValidationError` (`channel: Input should be a valid string`), so the test fails at the invoke line; assertions 2 and 4 would also fail on their own. Assertion 1 is vacuous (finding below); the test still proves what its name says through 2–4.

## Type check
```
> mediathek-assistant@0.0.0 check:intent
> node scripts/check-intent.mjs

type-check: FAIL (intent 13, fix)
  error: A live check is owed and not recorded. Do the steps in intents/13-channel-filter-exact/review.md → ## Live check, then set live_checked: <date> in intents/13-channel-filter-exact/metadata.yml.
  note:  9 file(s), 155 line(s) changed outside intents/.
exit: 1
```
The only error is the owed live check (review skill, step 1): the owner clears it; not rework. The line count rose from 136 to 155 with the new test's 19 lines.

## Findings
- **LOW** `tests/test_baseline.py:1183`: `assert not str(out).startswith("error")` can never fail: every tool result is wrapped by `wrap_result` (`baseline.py:135`) and starts with `<tool_result tool="search">` (a throwaway probe: `invoke({"terms": ""})` returns `'<tool_result tool="search">error: invalid arguments (terms: …'`). The test still kills B8 through the raised `ValidationError`, `len(seen) == 1` and the schema assertion. Worth a look: assert `not str(out).startswith('<tool_result tool="search">error')`, or that a hit line is present, as `test_the_search_tool_names_the_bad_field_in_an_invalid_arguments_error` (`:1124`) does for the error case.
- **LOW** history `a912834`: a second commit with `verify` red (mypy: unused `type: ignore`), fixed one commit later by `6175eba`. Like round 1's `d3fefe6`, `git bisect` can land on it after the `--no-ff` merge. Worth a look.
- **LOW** carried from round 2, unchanged: `baseline.py:116` keeps the raw `{channels}` template in `SearchArgs.channel`; `baseline.py:232` and `nodes.py:47` repeat the same `{channels}` join; the payload test does not pin the channel list. Each Worth a look.

## Round-2 findings, resolution
| # | Round-2 finding | Resolution | Evidence (round 3) |
| --- | --- | --- | --- |
| 1 | MEDIUM: mutant B8 (`baseline.py:233`, `str \| None` → `str`) survives (Needs rework) | **Resolved** by `a912834` and `6175eba`: `test_search_accepts_a_null_channel_and_sends_no_channel_query` | B8 re-run: killed, 1 failed, only by that test |
| 2 | LOW: `SearchArgs.channel` keeps the raw template (Worth a look) | Unchanged, accepted | `src/` unchanged since `72adacf` |
| 3 | LOW: the `{channels}` join repeated (Worth a look) | Unchanged, accepted (the plan prescribes it) | — |
| 4 | LOW: the payload test does not assert the channel list (Worth a look) | Unchanged | — |
| — | Accepted survivors B10 and M14 | Still accepted | Both re-run: survive, 781 passed |

## Not checked
- **Rule 3, model output on real input:** how the real baseline model picks a channel, e.g. whether it passes `ARTE.DE` for "bei ARTE". B10 survives by design: the prompt's meaning cannot be proven by tests. No model call was made.
- **Rule 3, third-party API:** whether the service spells the listed channels this way (`config.py:11-12`: "confirmed live for `ZDF` and `ZDF-tivi` only"), and what the real service returns for a channel-scoped query, including its case handling.
- No test has an empty-channel hit under a channel filter; read from the code only.
- The planner path end to end: nothing searches briefs yet.
- `verify` at the intermediate commits was not run; `a912834` is red by the implementer's own account.
- `main` has moved (`e896c94`). `git merge-tree --write-tree main HEAD` exits 0; the suite was not run on the merged tree (`deliver` runs verify on it).
- The mutation re-run is targeted (B8, B10, M14 and a regression sample); rounds 1–2 cover the rest of the `src/` diff, which is unchanged since round 2.

## Live check
- **Owed under** rule 1 (`src/mediathek/baseline.py` and `src/mediathek/cli.py` are runtime paths) and rule 3 (model behaviour on real input; the service's real channel spellings and matching).
- **Setup:** in `C:/Users/eric/src/mediathek-assistant-wt/13-channel-filter-exact`, network on. Steps 1–5 need no key. Step 6 loads the main checkout's keys without copying them.
- **Steps:**
  1. `uv run mediathek search Wärmepumpe --channel ZDF --refresh`
  2. `uv run mediathek search Wärmepumpe --channel ZDF`
  3. `uv run mediathek search Wärmepumpe --channel zdf`
  4. `uv run mediathek search Wärmepumpe`
  5. `uv run mediathek search "van Gogh" --channel ARTE`, then `uv run mediathek search "van Gogh" --channel ARTE.DE --refresh`
  6. `set -a && . /c/Users/eric/src/mediathek-assistant/.env && set +a && uv run mediathek ask "Gibt es bei ARTE eine Dokumentation über Vincent van Gogh?"` (eval question q03; expected scope channel `ARTE.DE`)
- **You should see:**
  1. Every hit shows channel `ZDF` (no `ZDF-tivi` or `ZDFneo`); the summary reads `N hits (fetched)`, plus `, K on other channels` if the service returned any.
  2. The same hits and summary, now `(cached)`.
  3. The same ZDF-only hits, but `(fetched)`: a different spelling is a different cache entry.
  4. Hits from several channels, and no "on other channels" note.
  5. `--channel ARTE` gives `0 hits (fetched), K on other channels` with K > 0; `--channel ARTE.DE` lists hits whose channel column reads `ARTE.DE`. If the service spells it differently, the prompt's list is wrong: stop and report it.
  6. The answer lists at least one van Gogh programme, each with channel `ARTE.DE`, then `complete` and the stats line; not an empty overview or "nothing found on ARTE". With `--json`, every item's `channel` is `ARTE.DE`. With Langfuse on, the trace's `search` calls show `channel` as `"ARTE.DE"` or null, never `"ARTE"`. A `no hits` reply to a channel-scoped search in the trace is the defect this change meant to fix.

## Verified myself vs. taken on trust
- **Reviewer:**
  - HEAD `1d17d67a…` on `fix/13-channel-filter-exact` in its own worktree; merge-base with `main` `cbac44a`; `main` at `e896c94`, untouched; `git ls-remote --heads` shows only `refs/heads/main`, so not pushed; `git status --short` empty at start and end.
  - `npm run verify` exit 0: kit 375/375; `All checks passed!`; `129 files already formatted`; `Success: no issues found in 39 source files`; `781 passed`.
  - `npm run check:intent` exit 1: only the owed-live-check error (pasted above).
  - Progress: "780 before, 781 after" holds.
  - `npm run sdlc:scan -- --sample-due auto --exclude 13`: `sampled: yes`; left `no`, because the verdict is `escalate` (the owner reads the full diff under Reviewed anyway).
  - `git merge-tree --write-tree main HEAD`: exit 0.
  - Probe (throwaway, no network): the search tool's invalid-arguments output starts with `<tool_result tool="search">error`.
  - Mutants (fresh `mkstemp` backup per mutant; clean tree asserted before; pattern count exactly 1; `git diff --quiet` non-zero; full `uv run pytest`; restore by copy; byte compare; clean tree after):

    | Mutant | Target | Result | Killed by |
    | --- | --- | --- | --- |
    | B8 `str` instead of `str \| None` | `baseline.py:233` | **killed** (1 failed) | `test_search_accepts_a_null_channel_and_sends_no_channel_query` only |
    | B10 "For example one of these:" | `baseline_tools.md:15` | survived | accepted: prompt meaning, the owner's diff read |
    | M14 `lower()` | `search.py:205` | survived | accepted equivalent |
    | B1 placeholder left unfilled | `baseline.py:232` | killed (2) | both channel-list tests |
    | B2 `Settings()` | `baseline.py:232` | killed (1) | `test_search_tool_lists_exactly_the_overridden_channels` |
    | B4 plain `SearchArgs` as args_schema | `baseline.py` | killed (2) | both channel-list tests |
    | M4 channel check removed | `search.py:205` | killed (11) | `test_fetch_then_cache` and others |
    | M18 CLI `other_channel + skipped` | `cli.py:96` | killed (1) | `test_search_summary_names_every_kind_of_drop_in_order` |
    | M20 CLI clause after the `before` note | `cli.py:95-98` | killed (1) | same |

- **Coordinator, re-run** (in the worktree at `1d17d67`):
  - `npm run verify`: `All checks passed!`, `781 passed`. Matches.
  - `npm run check:intent`: FAIL with only the owed-live-check error; 9 files, 155 lines. Matches.
  - B8-str-only: KILLED by `test_search_accepts_a_null_channel_and_sends_no_channel_query` (1 failed, 780 passed). Matches.
  - B10-for-example: SURVIVED (781 passed). Matches.
  - M14-lower: SURVIVED (781 passed). Matches.
  - Each restored by copy and asserted identical; `git status --short` clean afterwards.
- **Taken on trust:** the owner's decision "b" and the plan amendments (`221f782`, `4d8047d`), as recorded in the commits and in `plan.md`; that `a912834` was red only because of the unused type-ignore.

**Mutants a rework is expected to kill:** none. **Accepted survivors:** B10 (prompt wording) and M14 (equivalent).

## KonMari check
- **Outcome:** `nothing to tidy` (`konmari.md`, base `2b46de2`). The only commit after `base` is the record itself (`3bb6249`, `intents/13-channel-filter-exact/konmari.md` only, +19 lines). No code, test or size-budget change, so no killed mutant's target moved and there are no KonMari commits for the reviewer's read to cover.
- **Looked at and left** (reasons in `konmari.md`): the repeated `{channels}` join (`baseline.py:232`, `nodes.py:47`), left as the plan prescribes; the raw template in `SearchArgs.channel` (`baseline.py:116`), pinned by a test assertion KonMari may not change; the `field: Any` / `str | None` override, which kills B8.
- **Coordinator, re-run** (at `3bb6249`): `git diff --stat 2b46de2..HEAD` shows only `konmari.md`; `npm run verify`: `All checks passed!`, `781 passed` (unchanged from the review); `npm run check:intent`: FAIL with only the owed-live-check error, as in the review. Lint warnings unchanged (no code changed).

# Round 2 (history)

- verdict: rework
- tier: reviewed
- reviewed-commit: 72adacf1d3fe65cdc3eda273f2b9eb158a4ec1a8
- round: 2
- sampled: no
- run: auto
- live-check: owed

**Summary.** Round 1's decision (the owner's "b") and both mechanical items are resolved: the baseline's search tool now lists the channel spellings from `settings.planner_channels`, and the CLI summary test kills M18 and M20. One mechanical finding remains: mutant B8 (the override's `channel` type without `None`) survives. No decision, CRITICAL or HIGH finding. `verify` is green (780 passed); `check:intent` fails only on the owed live check, which is the owner's.

## Passes
| # | Pass | Result |
| --- | --- | --- |
| 1 | Intent and plan match | pass |
| 2 | Type check | pass (FAIL only on the owed live check, the owner's to clear) |
| 3 | Behaviour against the spec (fix reproduction) | pass |
| 4 | Tests prove the behaviour, not only pass | findings (1) |
| 5 | Conventions | pass |
| 6 | Numbers in prose | pass |
| 7 | Documentation | pass |
| 8 | Guardrails and hygiene | pass |
| 9 | Repository-specific footguns | pass |
| 10 | Architecture | pass (one Worth a look) |

**Tier: reviewed.** Set by the path table (`src/mediathek/prompts/baseline_tools.md`, a prompt; `src/mediathek/config.py`) and by `review_tier: reviewed` in metadata.yml, raised for decision "b". Round 1's `attested` is superseded; the tier was raised, never lowered.

**Pass 1.** Since round 1 (`cb947ac..72adacf`): `1170e75` (subtask 7), `5ecd2bf` (subtask 8), `2a19e5a` (Progress), `a81d19e` (a reflow of `1170e75`'s own three statements), `72adacf` (metadata). Subtask 7 matches the amended plan: the `## search.channel` text is word for word; the header comment lists `{channels}`; `make_tools` builds a `create_model` subclass of `SearchArgs` from `settings.planner_channels`, joined with `", "`; `SearchArgs` still validates in `search()`; the `config.py:67-69` comment is updated; two tests in `tests/test_baseline.py`. `a81d19e` changes no behaviour: the same `create_model` arguments (type, default, description, base, model name), on lines the branch itself added, keeping `baseline.py` at 494 lines, under the size budget.

**Pass 3.** `search.py` is unchanged since round 1; the exact, casefolded filter at `search.py:205` still covers the CLI and the baseline tool (M4 re-run: killed). The model-facing schema carries the list: the real `ChatAnthropic` payload built offline with `_get_request_payload` (strong/cheap × forced/unforced, through `bind_for_call`) has, wherever `search` is offered, `input_schema.properties.channel.description` = "Restrict the search to one channel. Spell it exactly as one of these: ARD, ZDF, 3Sat, ARTE.DE, BR, HR, MDR, NDR, RBB, SR, SWR, WDR, PHOENIX, KiKA, ZDF-tivi, DW, Funk.net, ORF, SRF." `required: ["terms"]`, `size` 1–25 and `since` are unchanged. Through the bound schema, `size` 0 and 26, a missing `terms` and `channel: 5` are rejected; `channel: None` reaches the client as `None`, `"ARTE.DE"` verbatim.

## Type check
```
> mediathek-assistant@0.0.0 check:intent
> node scripts/check-intent.mjs

type-check: FAIL (intent 13, fix)
  error: A live check is owed and not recorded. Do the steps in intents/13-channel-filter-exact/review.md → ## Live check, then set live_checked: <date> in intents/13-channel-filter-exact/metadata.yml.
  note:  9 file(s), 136 line(s) changed outside intents/.
exit: 1
```
The only error is the owed live check, set by round 1: the owner's to clear (review skill, step 1), not rework.

## Findings
- **MEDIUM** `src/mediathek/baseline.py:233`: the override restates `channel`'s type (`(str | None, Field(...))`) instead of taking it from `SearchArgs`. Mutant B8 (`(str | None,` → `(str,`) survives the full suite (780 passed). Under B8 the model-facing schema drops `null` for `channel`, and a model that sends `"channel": null` gets "error: invalid arguments (channel: …)" instead of an unscoped search. Today that call works (`invoke({"terms": "van Gogh", "channel": None})` reaches the client with `channel=None`), but no test sends `channel: None` through the bound tool. Needs rework: add a test in `tests/test_baseline.py` that `make_tools(...)["search"].invoke({"terms": …, "channel": None})` succeeds and reaches the client with `query.channel is None`; optionally also assert the bound schema's `channel` allows `null`. That kills B8. Deriving the annotation from `SearchArgs.model_fields["channel"].annotation` is optional.
- **LOW** `src/mediathek/baseline.py:116`: `SearchArgs.channel`'s own description is still the raw template "…one of these: {channels}." Harmless today (only the subclass reaches the model, verified in the payload); a future use of `SearchArgs` as a tool schema would show a literal placeholder. `tests/test_baseline.py:925` pins the raw text. Worth a look.
- **LOW** `src/mediathek/baseline.py:232` with `src/mediathek/nodes.py:47` (principle 4): both repeat `.replace("{channels}", ", ".join(settings.planner_channels))`. The value has one home (`Settings.planner_channels`) and the approved plan prescribes "the same setting and join the planner uses", so not rework. Worth a look if a third user appears.
- **LOW** `tests/test_baseline.py:543-565`: the payload test passes but does not assert the channel list is in the payload; the new tests check `args_schema.model_json_schema()`. Worth a look: one assertion on `payload["tools"][0]["input_schema"]["properties"]["channel"]["description"]` would pin the library conversion too.

## Round-1 findings, resolution
| # | Round-1 finding | Resolution | Evidence (round 2) |
| --- | --- | --- | --- |
| 1 | MEDIUM: the baseline has no channel spellings, so `ARTE` is dropped entirely (Needs decision) | **Resolved** by the owner's decision "b": plan subtask 7, `1170e75`, `a81d19e` | Offline payload carries all 19 spellings; B1–B5 and B9 killed. The effect on model behaviour is owed to the live check (step 6) |
| 2 | MEDIUM: M18 and M20 survive (Needs rework) | **Resolved** by `5ecd2bf`, `test_search_summary_names_every_kind_of_drop_in_order` | M18 and M20 re-run: both killed by that test |
| 3 | LOW: Progress test counts wrong (Needs rework) | **Resolved**: 772 before, 777 after | 777 at `cb947ac`; 780 now = 777 + 2 + 1 |
| 4 | LOW: plan Validation step 2 says `(cached)` for another spelling (Worth a look) | Unchanged (above the Progress marker); the live check below stays corrected | `plan.md` Validation step 2 |
| 5 | LOW: M14 `lower()` equivalent (Worth a look) | Accepted equivalent | Re-run: survives |
| 6 | LOW: red WIP commit `d3fefe6` in history (Worth a look) | Accepted, unchanged | — |
| 7 | LOW: whitespace around the channel not stripped (Worth a look) | Open as Worth a look; decision "b" chose to list spellings, not to loosen the match | `search.py:205` |

## Not checked
- **Rule 3 (model output on real input):** how the real baseline model now picks a channel, e.g. whether it passes `ARTE.DE` for "bei ARTE". The prompt's meaning is not provable by tests: B10 ("Spell it exactly as one of these:" → "For example one of these:") survives by design. No model call was made.
- **Rule 3 (third-party API):** whether the service spells the listed channels this way. `config.py:11-12` says the list is "confirmed live for `ZDF` and `ZDF-tivi` only". The prompt now says "Spell it exactly as one of these", so a wrong spelling in the list would steer the baseline into `no hits` under the exact filter, where the substring match used to rescue it.
- What the real service returns for a channel-scoped query, including its case handling (carried from round 1).
- No test has an empty-channel hit under a channel filter; read from the code only.
- The planner path end to end: nothing searches briefs yet.
- `verify` at the intermediate commits `1170e75`, `5ecd2bf`, `2a19e5a` was not run; only at HEAD.
- `main` has moved (`e896c94`, §14 appended to `tests/test_cli.py`). `git merge-tree --write-tree main HEAD` is clean; the suite was not run on the merged tree (`deliver` runs verify on it).

## Live check
- **Owed under** rule 1 (`src/mediathek/baseline.py`, `src/mediathek/cli.py`) and rule 3 (model behaviour on real input; the service's real channel spellings and matching).
- **Setup:** in `C:/Users/eric/src/mediathek-assistant-wt/13-channel-filter-exact`, network on. Steps 1–5 need no key. Step 6 needs the main checkout's keys, loaded without copying them: prefix it with `set -a && . /c/Users/eric/src/mediathek-assistant/.env && set +a && `.
- **Steps:**
  1. `uv run mediathek search Wärmepumpe --channel ZDF --refresh`
  2. `uv run mediathek search Wärmepumpe --channel ZDF`
  3. `uv run mediathek search Wärmepumpe --channel zdf`
  4. `uv run mediathek search Wärmepumpe`
  5. `uv run mediathek search "van Gogh" --channel ARTE`, then `uv run mediathek search "van Gogh" --channel ARTE.DE --refresh`
  6. `uv run mediathek ask "Gibt es bei ARTE eine Dokumentation über Vincent van Gogh?"` (eval question q03; expected scope channel `ARTE.DE`)
- **You should see:**
  1. Every hit shows channel `ZDF` (no `ZDF-tivi` or `ZDFneo`); the summary reads `N hits (fetched)`, plus `, K on other channels` if the service returned any.
  2. The same hits and summary, now `(cached)`.
  3. The same ZDF-only hits, but `(fetched)`: a different spelling is a different cache entry.
  4. Hits from several channels, and no "on other channels" note.
  5. `--channel ARTE` gives `0 hits (fetched), K on other channels` with K > 0; `--channel ARTE.DE` lists hits whose channel column reads `ARTE.DE`. If the service spells it differently, the prompt's list is wrong: stop and report it.
  6. The answer lists at least one van Gogh programme, each item's channel `ARTE.DE`, then `complete` and the stats line, not an empty overview or "nothing found on ARTE". With `--json`, every item's `channel` is `ARTE.DE`. With Langfuse on, the trace's `search` calls show `channel` as `"ARTE.DE"` or null, never `"ARTE"`. A `no hits` reply to a channel-scoped search in the trace is the defect this change meant to fix.

## Verified myself vs. taken on trust
- **Reviewer:**
  - HEAD `72adacf…` on `fix/13-channel-filter-exact` in its own worktree; merge-base with `main` `cbac44a`; `main` at `e896c94`, untouched; not pushed; `git status --short` empty at start and end.
  - `npm run verify` exit 0: kit 375/375, `All checks passed!`, `129 files already formatted`, `Success: no issues found in 39 source files`, `780 passed`.
  - `npm run check:intent` exit 1: the single owed-live-check error (pasted above).
  - `npm run sdlc:scan -- --sample-due auto --exclude 13`: `sampled: yes`; not set, because the verdict is not `attest`. If a later round attests, a post-merge full read is due.
  - Offline payload (throwaway script outside the repo, fake key, no network): as in pass 3.
  - Bound-tool validation with a stub client: as in pass 3.
  - `a81d19e`: diff read; same `create_model` arguments.
  - `git merge-tree --write-tree main HEAD`: exit 0.
  - Mutants (per-mutant byte backup, clean tree asserted before, `git diff --quiet` non-zero, full `uv run pytest`, restore by copy, `cmp`, clean tree after):

    | Mutant | Target | Result | Killed by |
    | --- | --- | --- | --- |
    | B1 placeholder left unfilled | `baseline.py:232` | killed (2) | `test_search_tool_lists_every_configured_channel`, `test_search_tool_lists_exactly_the_overridden_channels` |
    | B2 `Settings()` instead of `settings` | `baseline.py:232` | killed (1) | `test_search_tool_lists_exactly_the_overridden_channels` |
    | B3 first name only | `baseline.py:232` | killed (2) | both new tests |
    | B4 plain `SearchArgs` as args_schema | `baseline.py:250` | killed (2) | both new tests |
    | B5 separator `","` | `baseline.py:232` | killed (2) | both new tests |
    | B6 `create_model` without `__base__` | `baseline.py:234` | killed (53) | `test_baseline` suite |
    | B7 channel default `"ZDF"` | `baseline.py:233` | killed (32) | `test_search_lines_have_the_fields_and_no_url` and others |
    | **B8 type `str` instead of `str \| None`** | `baseline.py:233` | **survived** | to be killed by the rework |
    | B9 prompt `{channels}` replaced by a literal | `baseline_tools.md:15` | killed (2) | both new tests |
    | **B10 prompt reworded ("for example")** | `baseline_tools.md:15` | **survived** | accepted: prompt meaning, the owner's diff read |
    | M18 CLI `other_channel + skipped` | `cli.py:96` | killed (1) | `test_search_summary_names_every_kind_of_drop_in_order` |
    | M20 CLI clause after the `before` note | `cli.py:95-98` | killed (1) | same |
    | M4 channel check removed | `search.py:205` | killed (11) | `test_fetch_then_cache` and others |
    | **M14 `lower()`** | `search.py:205` | **survived** | accepted equivalent |

  - **Harness incident (reviewer):** its first mutant batch used a backup path that was an existing directory, so `cp` failed and mutants B1, B4 and B6 stacked up in `baseline.py`. It restored the file byte-exactly from `HEAD` (the tree was clean before), discarded those results and re-ran every mutant with a hardened harness. The coordinator confirmed afterwards: `git status --short` and `git diff --stat HEAD` empty at `72adacf`.
- **Coordinator, re-run** (in the worktree at `72adacf`):
  - `npm run verify`: `All checks passed!`, `780 passed`. Matches.
  - `npm run check:intent`: FAIL with only the owed-live-check error; 9 files, 136 lines. Matches.
  - B8-str-only: SURVIVED (780 passed). Matches.
  - B10-for-example: SURVIVED (780 passed). Matches.
  - M14-lower: SURVIVED (780 passed). Matches.
  - B2-Settings: KILLED by `test_search_tool_lists_exactly_the_overridden_channels` only. Matches.
  - M18-plus-skipped: KILLED by `test_search_summary_names_every_kind_of_drop_in_order`. Matches.
  - M20-after-before: KILLED by the same test. Matches.
  - Each restored by copy and asserted identical; `git status --short` clean afterwards.
- **Taken on trust:** the owner's decision "b" and the plan amendments (`221f782`, `4d8047d`), as recorded in the commits and in `plan.md`.

**Mutants a rework is expected to kill:** B8 (`src/mediathek/baseline.py:233`). **Accepted survivors:** B10 (prompt wording) and M14 (equivalent).

# Round 1 (history)

- verdict: rework
- tier: attested
- reviewed-commit: cb947ac306d39c66f69254af282b9b5135c6ae96
- round: 1
- sampled: no
- run: auto
- live-check: owed

## Passes
| # | Pass | Result |
| --- | --- | --- |
| 1 | Intent and plan match | pass |
| 2 | Type check | pass |
| 3 | Behaviour against the spec (fix reproduction) | findings (1) |
| 4 | Tests prove the behaviour, not only pass | findings (1) |
| 5 | Conventions | pass |
| 6 | Numbers in prose | findings (2) |
| 7 | Documentation | pass |
| 8 | Guardrails and hygiene | pass |
| 9 | Repository-specific footguns | pass (no model settings touched) |
| 10 | Architecture | pass |

**Tier:** set by the path table. `src/mediathek/search.py` and `src/mediathek/cli.py` are `src/**` and not on the Reviewed list; the rest is tests and intent artefacts. `review_tier` is empty, nothing touches a prompt, and no finding is HIGH or CRITICAL.

**Pass 1.** The diff is subtasks 2 to 4 and 6, the three tests added for surviving mutants (recorded in Progress as a divergence), and the owner-approved amendment. Nothing outside that.

**Changed assertions.** Every changed assertion in an existing test is one the plan names:
- `test_api.py`, the five amended tests: only the hit count changes, 3 to 2.
- `test_cached_result_applies_since_without_a_request`: the tuple becomes `(1, True, 0, 2)` and `other_channel == 1` is added.
- `test_search_prints_hits_and_summary`: the first line is now the ZDF line, the summary is `"2 hits (fetched), 1 on other channels"`, there are 3 lines, and the request-body assertions are unchanged.
- `test_parse_recorded_hits`: the query has no channel now, and `result.query` is compared with that query.

The other test changes are additions: five new tests in `test_search.py` (53 → 58 collected). No test was removed.

**Pass 3.** `search.py:205-206` drops a hit when `query.channel is not None and hit.channel.casefold() != query.channel.casefold()`, inside `parse_response`, which `api.py:182` (fetched) and `api.py:244` (cached) both call with the caller's query. So the filter covers the CLI (`cli.py:113,118`) and the baseline tool (`baseline.py:162,169`). The planner's briefs build `SearchQuery(channel=...)` at `state.py:252-253`, but nothing searches them yet (no `client.search` in `nodes`/`graph`); they get the filter when they are searched, as the intent's "once they are searched" says.

Reproduction: `test_channel_filter_keeps_only_that_channel` fails on main's `search.py`+`cli.py` (M21) and passes on the branch. Without a channel the result is unchanged (`test_without_a_channel_every_channel_stays`, and the unchanged no-channel CLI and baseline tests).

A hit with an empty channel is dropped and counted as other channel when a filter is set (`"" != "zdf"`), as the plan's Risks say. No test has such a hit; it is the same comparison line.

The CLI clause `", N on other channels"` (`cli.py:95-96`) is word for word subtask 4, placed after `skipped` and before the `before` note.

## Type check
```
> mediathek-assistant@0.0.0 check:intent
> node scripts/check-intent.mjs

type-check: PASS (intent 13, fix)
  note:  5 file(s), 84 line(s) changed outside intents/.
exit: 0
```

## Findings
- **MEDIUM** `src/mediathek/search.py:205` with `src/mediathek/prompts/baseline_tools.md:14` and `src/mediathek/baseline.py:169-174`: the exact match changes what the single-agent baseline gets for channel spellings it cannot know. The baseline's tool description gives only "for example ZDF"; unlike the planner (`planner.md:11`), the baseline model has no list of spellings, and the service spells ARTE as `ARTE.DE` (`config.py:16`).
  - Before this fix, `channel: "ARTE"` or `"arte"` found ARTE.DE hits through the service's substring match.
  - Now every hit is dropped. The tool returns `no hits`, and the dropped count is never shown to the model (the plan keeps `other_channel` CLI-only).
  - The eval set has exactly this case: `evals/questions.yaml:36,44`, "Gibt es bei ARTE eine Dokumentation über Vincent van Gogh?" with expected channel `ARTE.DE`.
  - The plan's Risks considered spelling only for the planner, not that the baseline model has no list to choose from.
  - Needs decision: (a) accept it and open a follow-up intent; (b) put the service's channel spellings into `baseline_tools.md`'s `search.channel` text (a prompt change: Reviewed tier, and a plan amendment); (c) have the baseline tool's empty result say that N hits were on other channels (a plan change).
- **MEDIUM** `src/mediathek/cli.py:96`: the mutant `{result.other_channel + result.skipped}` survives (M18), because no test has both a skipped hit and an other-channel hit. The clause's position relative to the `before` note is not pinned either (M20 survives). Needs rework: add a CLI test with one malformed hit plus the fixture's ZDF-tivi hit, `--channel zdf --since <date that drops one ZDF hit>`, asserting the exact summary, e.g. `"N hits (fetched), 1 skipped, 1 on other channels, M before <date>"`. That kills M18 and M20 and fixes the order subtask 4 gives ("after skipped") and the code's current order (before the `before` note).
- **LOW** `intents/13-channel-filter-exact/plan.md:129-131` (Progress): "774 before … 777 after (774 + the two failing-first tests + three below)" is wrong both ways: 774 + 2 + 3 = 779, and main has 772 tests. Needs rework: correct the Progress entry to "772 before, 777 after (772 + 2 failing-first + 3)". The entry is below the Progress marker.
- **LOW** `intents/13-channel-filter-exact/plan.md:103` (Validation, live-check step 2): "`--channel zdf` — same hits (any case), now `(cached)`" is wrong. `build_request` sends the channel verbatim (`search.py:91-92`) and `cache_key` hashes the body (`search.py:103-110`), so `ZDF` and `zdf` are different cache entries and step 2 prints `(fetched)`. The live-check steps below are corrected. Worth a look: the line is above the Progress marker, so the plan stays as is.
- **LOW** `src/mediathek/search.py:205`: `casefold()` → `lower()` survives (M14). Equivalent for every spelling in `DEFAULT_CHANNELS`, which is all ASCII. Worth a look; no test needed.
- **LOW** history `d3fefe6`: a commit with verify red ("WIP (verify RED, stopped)") lands in main's history with the `--no-ff` merge, against subtask 1's "every commit has `verify` green". It is how the stop-and-amend rule was followed and it is documented in Progress; acceptable. The only cost is that `git bisect` can land on it. Worth a look.
- **LOW** `src/mediathek/search.py:205`: whitespace around the channel is not stripped (`SearchQuery.channel` has no `strip_whitespace`). `--channel " ZDF"`, or a model passing `"ZDF "`, now drops every hit. The plan chose "nothing looser", so the code follows it. Worth a look, and part of the decision in the first finding.

## Not checked
- What the real service returns for a channel-scoped query today, including whether its channel match is case-insensitive. The recorded fixture (query `zdf`, hits `ZDF`) suggests it is. This needs the live check (rule 3).
- How the baseline model actually spells channels (e.g. "ARTE" vs "ARTE.DE") on the eval questions, and so the real effect of the first finding. No model call was made.
- No test or fixture has an empty-channel hit under a channel filter; the behaviour was read from the code only.
- The planner path end to end: nothing searches briefs yet, so the "planner briefs" outcome is satisfied only by construction (`state.py:252-253` → `SearchQuery` → `parse_response`).
- Whether the full verify passed at the intermediate commits `1cbc347` and `8e93ac4`; only HEAD was run.

## Live check
- owed: rule 1 (`src/mediathek/cli.py` is a runtime entry point) and rule 3 (what the real MediathekViewWeb service returns for a channel-scoped query).
- steps (in the worktree `C:/Users/eric/src/mediathek-assistant-wt/13-channel-filter-exact`, network on, no API key needed):
  1. `uv run mediathek search Wärmepumpe --channel ZDF --refresh`
  2. `uv run mediathek search Wärmepumpe --channel ZDF` (the same spelling again)
  3. `uv run mediathek search Wärmepumpe --channel zdf`
  4. `uv run mediathek search Wärmepumpe`
  5. (for the first finding) `uv run mediathek search "van Gogh" --channel ARTE`, then `uv run mediathek search "van Gogh" --channel ARTE.DE`
- you should see:
  1. Every printed hit shows channel `ZDF` (no `ZDF-tivi` or `ZDFneo`). The last line reads `N hits (fetched)`, followed by `, K on other channels` if the service returned any.
  2. The same hits and summary, now `(cached)`.
  3. The same ZDF-only hits, but `(fetched)`: a different spelling is a different cache entry. This corrects plan step 2.
  4. Hits from several channels, and no "on other channels" note.
  5. `--channel ARTE` gives `0 hits (fetched), K on other channels` with K > 0, while `--channel ARTE.DE` gives ARTE.DE hits.

## Verified myself vs. taken on trust
- **Reviewer:**
  - HEAD `cb947ac…` on `fix/13-channel-filter-exact` in its own worktree; merge-base with main = `cbac44a`; nothing pushed.
  - `npm run verify` exit 0: kit 375/375, `All checks passed!`, `128 files already formatted`, `Success: no issues found in 39 source files`, `777 passed`.
  - `npm run check:intent`: `type-check: PASS (intent 13, fix)`, exit 0.
  - `npm run sdlc:scan -- --sample-due auto --exclude 13` → `sampled: yes`; not set, because the verdict is not `attest`. If a later round attests, a post-merge full read is due.
  - Test counts: main's `tests/test_search.py` collects 53, the branch's 58, the full branch suite 777; no `def test_` removed.
  - Mutants (byte backup, `git diff --quiet` asserted non-zero, full `uv run pytest`, restore, `cmp`; `git status --short` empty afterwards):

    | Mutant | Result | Killed by |
    | --- | --- | --- |
    | M1 `search.py:205` casefold dropped on the hit side | killed (21 failed) | `test_fetch_then_cache` and others |
    | M2 casefold dropped on the query side | killed | `test_channel_match_ignores_case_of_the_query` |
    | M3 `!=` → `==` | killed (21) | `test_api` suite |
    | M4 channel check removed | killed (10) | `test_fetch_then_cache`, failing-first test |
    | M5 `is not None` guard removed | killed (45) | `test_baseline` |
    | M6 guard inverted | killed (80) | |
    | M7 `other_channel += 1` removed | killed (5) | |
    | M8 `+= 2` | killed (5) | |
    | M9 field default `0` → `1` | killed | `test_other_channel_defaults_to_zero` |
    | M10 local init `other_channel = 1` | killed (11) | |
    | M11 `other_channel` not passed to `SearchResult` | killed (5) | |
    | M12 substring match (the original defect) | killed (10) | |
    | M13 prefix match | killed (10) | |
    | M14 `lower()` instead of `casefold()` | **survived** | equivalent for ASCII spellings |
    | M15 CLI clause removed | killed | `test_search_prints_hits_and_summary` |
    | M16 CLI reworded | killed | `test_search_prints_hits_and_summary` |
    | M17 CLI clause always shown | killed (5) | `test_search_second_run_is_cached_and_refresh_refetches` and others |
    | M18 CLI shows `other_channel + skipped` | **survived** | to be killed by the rework |
    | M19 channel check moved after `since` | killed | `test_hit_failing_channel_and_since_counts_once_as_other_channel` only |
    | M20 CLI clause moved after the `before` note | **survived** | to be killed by the rework |
    | M21 whole fix reverted (main's `search.py`+`cli.py`) | killed (12) | incl. `test_channel_filter_keeps_only_that_channel` |

  - The implementer's mutation claims hold: M2, M9 and M19 survive the plan's originally named tests and are each killed only by one of the three added tests (the plan's contract named the wrong test for M19).
- **Coordinator, re-run** (in the worktree at `cb947ac`):
  - `npm run verify`: `All checks passed!`, `777 passed`. Matches.
  - `npm run check:intent`: `type-check: PASS (intent 13, fix)`, 5 files, 84 lines. Matches.
  - M14-lower: SURVIVED (777 passed). Matches.
  - M18-plus-skipped: SURVIVED (777 passed). Matches.
  - M20-after-before: SURVIVED (777 passed). Matches.
  - M2-query-side: KILLED by `test_channel_match_ignores_case_of_the_query` (1 failed). Matches.
  - M9-default-1: KILLED by `test_other_channel_defaults_to_zero` (1 failed). Matches.
  - M19-after-since: KILLED by `test_hit_failing_channel_and_since_counts_once_as_other_channel` (1 failed). Matches.
  - Each restored by copy and asserted identical; `git status --short` clean afterwards.
- **Taken on trust:** the owner's "yes" behind the plan amendment (`221f782`), as recorded in the commit message and the plan.

**Mutants a rework is expected to kill:** M18 and M20 (`src/mediathek/cli.py:95-98`). M14 is an accepted equivalent survivor.
