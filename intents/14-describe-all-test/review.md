<!-- generated-by: mediathek-assistant/review@0.3.0 -->
# §14 review — Test how the CLI reports several invalid settings at once

verdict: attest
tier: attested
reviewed-commit: 94fd48f86ef1332f1191bbcc6bb4c1c9cad6ecba
round: 1
sampled: yes
run: auto
live-check: not-needed

## Passes
| # | Pass | Result |
| --- | --- | --- |
| 1 | Intent and plan match | pass |
| 2 | Type check | pass |
| 3 | Behaviour against the spec | pass |
| 4 | Tests prove the behaviour, not only pass | pass |
| 5 | Conventions | pass |
| 6 | Numbers in prose | pass |
| 7 | Documentation | pass |
| 8 | Guardrails and hygiene | pass |
| 9 | Repository-specific footguns | pass |
| 10 | Architecture | pass |

How the tier was set: the path table alone. The diff touches only `tests/test_cli.py` (tests-only, so Attested) and `intents/14-describe-all-test/metadata.yml` (Automated). `review_tier:` is empty, and this run found nothing that raises the tier.

Pass notes:
1. `git diff main...HEAD` touches two files. `tests/test_cli.py` gains one function, `test_plan_reports_every_invalid_setting_on_one_line` (lines 991–1002, +13 lines). In `metadata.yml`, only `status: in-review` and `auto_round: 1` change. Nothing changes under `src/` and no dependency is added. This matches the intent's "Exactly what changes" (one test function, 1 file, about 15 lines). An adjustment has no plan.
3. The intent's outcome is met. The test sets `MEDIATHEK_MAX_WORKERS=9` and `MEDIATHEK_PLANNER_MAX_OUTPUT_TOKENS=1` and runs `main(["plan","q"])`. It asserts exit code 1, exactly one stderr line, and that the line, after the prefix `plan failed: invalid setting `, splits on `"; "` into exactly two parts, starting with `max_workers: ` and `planner_max_output_tokens: `, in that order. The order is deterministic: pydantic reports errors in field declaration order (`config.py:51` before `config.py:70`).
4. 7 mutants, each against the full suite, all killed; the new test is the only killer of every mutant on `_describe_all` (list below).
5. `tests/conftest.py` keeps the environment isolated, and `monkeypatch.setenv` is undone after the test. No network or model call: the test fails in settings validation, before any client is built.
6. The intent quotes no measurements. 772 tests before and 773 after is consistent: 773 pass on the branch, 772 with the new test deselected.
7. The change adds no behaviour, so `README.md` and `CLAUDE.md` need no update.
8. ruff check, ruff format --check and mypy are green; no lint cap changed. No secrets or user data; the setting values are synthetic.
9. Nothing on the footgun list applies: no model settings or model names are touched.
10. No production module changes and no layer or module is added. KonMari does not run for an adjustment.

## Type check
```
> mediathek-assistant@0.0.0 check:intent
> node scripts/check-intent.mjs

type-check: PASS (intent 14, adjustment)
  note:  1 file(s), 13 line(s) changed outside intents/.
exit: 0
```

## Findings
None.

## Not checked
- The `ask` path (`cli.py:223`) and the `search`/argparse path (`cli.py:113`) have no multi-error test of their own. They call the same `_describe_all`, so any mutant of the helper is caught through `plan`; a mutant at a call site (for example the `ask` prefix) is not covered by this test. The intent says one command is enough.
- The plan-arguments path (`cli.py:303`, an invalid `PlanRequest`) was not mutated: outside this change's scope.
- The other §8 round-4 leftovers (P-since-rule, P-injection-tail, the stale §8 records) are excluded by the intent itself.
- No flakiness study beyond 3 isolated runs and the full runs; the test depends only on pydantic's field-order error reporting.

## Live check
not needed: the diff touches no runtime path (only `tests/test_cli.py` and the intent's `metadata.yml`), and no Not-checked item is runtime behaviour that only a live run can show.

## Verified myself vs. taken on trust
- **Reviewer:**
  - HEAD `94fd48f` on `adjust/14-describe-all-test`, in its own worktree; merge-base `158f824`; nothing pushed.
  - `npm run verify` exit 0: kit tests 375/375, `All checks passed!`, `127 files already formatted`, `Success: no issues found in 39 source files`, `773 passed`.
  - `npm run check:intent`: `type-check: PASS (intent 14, adjustment)`, exit 0.
  - `npm run sdlc:scan -- --sample-due auto --exclude 14`: `sample-due auto: nth attested auto change = 3, every 3, sampled: yes`. The verdict is attest, so `sampled: yes` is set: **a post-merge full read of the diff is due**.
  - `metadata.yml` has `status: in-review`, set by the implementer.
  - Mutants on `src/mediathek/cli.py`, backed up and restored by copy, each with the full suite and again with the new test deselected; `git status --short` empty afterwards:
    - M1-sep-pipe (`:45` `" | ".join`): killed by `test_plan_reports_every_invalid_setting_on_one_line`; survives without it (§8's C-describe-all-sep).
    - M2-first-only (`:45` `_describe(error.errors()[0])`): killed by the new test; survives without it (§8's C-describe-all-first).
    - M3-reversed (`:45` `reversed(error.errors())`): killed by the new test; survives without it.
    - M4-no-prefix-plan (`:293` `"invalid setting " +` dropped): killed by the new test and `test_plan_invalid_settings_exit_1`.
    - M5-sep-newline (`:45` `"\n".join`): killed by the new test (`_clean` folds the newline into a space).
    - M6-sep-nospace (`:45` `";".join`): killed by the new test.
    - M7-last-only (`:45` `_describe(error.errors()[-1])`): killed by the new test.
- **Coordinator, re-run** (in the worktree at `94fd48f`):
  - `npm run verify`: `All checks passed!`, `773 passed`. Matches.
  - `npm run check:intent`: `type-check: PASS (intent 14, adjustment)`, 1 file, 13 lines. Matches.
  - M1-sep-pipe: KILLED by `test_plan_reports_every_invalid_setting_on_one_line` (1 failed, 772 passed). Matches.
  - M2-first-only: KILLED by the same test (1 failed, 772 passed). Matches.
  - M3-reversed: KILLED by the same test (1 failed, 772 passed). Matches.
  - `git status --short` clean afterwards.
- **Taken on trust:** nothing from the implementer's report; the reviewer re-derived both claimed kills and the coordinator re-ran them.
