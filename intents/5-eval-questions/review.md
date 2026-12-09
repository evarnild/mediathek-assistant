<!-- generated-by: mediathek-assistant/review@0.3.0 -->
# §5 review — The eval question set: 20 research questions with what a good answer must contain

verdict: escalate
tier: reviewed
reviewed-commit: c3edccc7cc6edf769b3109b488d226755302a7d7
round: 4
sampled: no
run: manual
live-check: owed

**Why this tier.** Reviewed, carried: round 1's HIGH findings raised it and
nothing lowers a tier (the path table alone would say Attested;
`review_tier` is empty).

**Why this verdict.** Both round-3 findings that needed rework are fixed, and
nothing new needs rework or a decision. The tier is Reviewed, so the verdict is
`escalate`; the owner read the code diff before the live check, and this
round's diff is documentation and record only (below).

**Scope (3ab8940..c3edccc).**
- dc34bfa: `CLAUDE.md`'s dependency sentence gains `pyyaml` and
  `types-pyyaml`; a Progress entry at the end of `plan.md` ("after the rebase
  onto 6791296").
- c3edccc: `konmari.md`'s five hashes updated to their rebased equivalents,
  with a note naming the old ones.
- 201eb82: `review.md` (round 3).
- No change under `src/`, `tests/`, `evals/`, `pyproject.toml` or `uv.lock`
  (`git diff 3ab8940 HEAD --stat` on those paths is empty).

**Main has moved** since round 3: §6 (737ccd1) and §7 (1cf0371) merged.
`git merge-tree --write-tree main HEAD` exits 0 (tree d00e969).

**Sampling.** `npm run sdlc:scan -- --sample-due manual --exclude 5` printed
`sample-due manual: nth attested manual change = 1, every 5, sampled: no`.

## Passes

| # | Pass | Result |
| --- | --- | --- |
| 1 | Intent and plan match | pass. The fixes are exactly round 3's two "Needs rework:" items and its "worth a look" Progress note; Progress is appended below the marker only. |
| 2 | Type check | pass. PASS (pasted below). |
| 3 | Behaviour against the spec | pass. No behaviour changed this round; round 3's load of the committed set (20 questions, 7/7/6, holdout 2/2/1, 4 English, approved 2026-12-09) stands on identical blobs. |
| 4 | Tests prove the behaviour | not run: no behavioural line changed (docs and record only). Round 3's 20 killed mutants stand on the identical `evalset.py`. |
| 5 | Conventions | pass. |
| 6 | Numbers in prose | pass. The Progress note's "574 passed, 90 in `tests/test_evalset.py`" matches verify; "f559d1a is now 777589d" checks out (`777589d §5: pyyaml and types-pyyaml dependencies`). |
| 7 | Documentation | pass. In the would-be merge tree, `CLAUDE.md` lists pyyaml/types-pyyaml and has `evalset` in "Today only"; `docs/specs/README.md` rows 1.3 and 1.4 link §4 and §5. One main-side note below. |
| 8 | Guardrails and hygiene | pass. No secret, no dependency change. |
| 9 | Repository-specific footguns | pass. Main's new pass-9 entry (model settings) doesn't apply: §5 sets no model parameters. |
| 10 | Architecture | pass. `konmari.md` now names commits on the branch (6d4bd24, aae3792, 3a3f01f, a405895, 4647211, with matching subjects), and keeps one anchored `outcome: discarded` line. |

## Type check

```
> mediathek-assistant@0.0.0 check:intent
> node scripts/check-intent.mjs

type-check: PASS (intent 5, feature)
  note:  12 file(s), 1142 line(s) changed outside intents/.
exit: 0
```

## Findings

There are no findings that need rework or a decision.

- **Round 3 LOW 1 (`CLAUDE.md` dependency sentence): resolved** in dc34bfa.
- **Round 3 LOW 2 (`konmari.md` hashes): resolved** in c3edccc.
- **Round 3 LOW 3 (Progress numbers): resolved** by the appended entry.
- **Worth a look, main-side, not §5's:** `PROGRESS.md:24` (in the merge tree)
  still says "later: docs/backlog.md (distil a tagger; after session 1)",
  though §6 has shipped the tagger experiment. §6's merge left it; a one-line
  owner edit on main, or the next intent that touches `PROGRESS.md`.

Nit: N11 from round 2 (`except Exception` is equivalent) still stands.

## Not checked

- Mutants: none run this round, since no behavioural line changed; round 3's
  sample and round 2's full set stand on the identical `evalset.py`.
- `npm run verify` on the merged result with §6 and §7: `deliver` runs it on
  main after the merge. The merge tree is clean, and neither §6 nor §7 touches
  `evalset`, `evals/` or `test_evalset.py`.
- The quality of the questions and criteria: the owner's judgement, given in
  the live check.

## Live check

- **Owed** under rule 3 and AC10, and **already done**: `live_checked:
  2026-12-09 by-agent` (owner: "5 live checked") with `approved: "2026-12-09"`.
- **No rerun needed:** `evals/` is byte-identical to what the owner approved,
  and the loader is unchanged.

## Verified myself vs. taken on trust

**Ran myself** (in the worktree at c3edccc unless noted):
- `npm run verify` exited 0 with pytest 574 passed (run right after c3edccc).
- `npm run check:intent`: PASS, 12 files, 1142 lines.
- `git log --oneline 3ab8940..HEAD`, `git diff 3ab8940 HEAD` read in full,
  and the empty `--stat` on `src tests evals pyproject.toml uv.lock`.
- From the main checkout: `git merge-tree --write-tree main
  feat/5-eval-questions` (exit 0, tree d00e969), and `git show` of
  `CLAUDE.md`, `PROGRESS.md` and `docs/specs/README.md` in that tree.
- `git log -1` on 777589d; `grep -c "^outcome:"` on `konmari.md` (1).
- `npm run sdlc:scan -- --sample-due manual --exclude 5`: `sampled: no`.

**Taken on trust:** round 3's verification of everything this round did not
touch (identical blobs), and the owner's words recorded in `metadata.yml`.

# Round 3 (history)

- verdict: rework
- tier: reviewed
- reviewed-commit: 3ab89400a59d6369db661b685f6d09df25f95332
- round: 3
- sampled: no
- run: manual
- live-check: owed

**Why this tier.** Reviewed. By the path table alone it would be Attested
(`src/mediathek/evalset.py` is not a Reviewed path, and `evals/questions.yaml`
is not the judge's rubric), but round 1's HIGH findings raised it, and nothing
lowers a tier. `review_tier` is empty.

**Why this verdict.** Rework, for two LOW findings with mechanical fixes.
Without them the verdict would be `escalate` (Reviewed tier).
- **Why a round was needed.** §4 merged (f9e6c0e), and the owner asked for the
  rebase of §5 onto main and a review round. The rebase rewrote every hash, so
  round 2's `reviewed-commit` 3fe7580 is no longer an ancestor, and the ship
  dry-run had also blocked on the post-review `approved:` line.
- **The rebase is correct.** `git range-diff 3ceb222..287e882 main..828bde0`
  shows 20 of 21 commits as `=`; only `1c0059e` (was `63cf031`) differs, in
  the two conflict hunks:
  - `PROGRESS.md`: main's `next: 1.4 …` dropped, §5's `eval set:` line kept,
    `next: 2.1 state.py and planner`;
  - `docs/specs/README.md`: row 1.3 links §4, row 1.4 links §5.
- **Nothing of §4's lost or duplicated.** Against main, the shared files
  (`CLAUDE.md`, `docs/architecture.md`, `tests/test_architecture.py`,
  `pyproject.toml`, `uv.lock`) gain only §5's lines. `uv lock --check` exits 0.
- **§5's content is unchanged.** `evalset.py`, `test_evalset.py`, `evals/*`,
  `docs/architecture.md`, `test_architecture.py` and the intent folder have
  the same blobs as the pre-rebase tip 287e882. Against round 2's reviewed
  commit, the only content change in `evals/`, `evalset.py` and
  `test_evalset.py` is `approved:` → `approved: "2026-12-09"`.
- **3ab8940** adds `evalset` to `CLAUDE.md`'s "Today only" sentence and marks
  the set approved in `PROGRESS.md`.
- **Interaction with §4.** Nothing imports `evalset` or `yaml` besides
  `evalset.py`; `evalset` reads no `Settings`; the architecture test passes.

**Sampling.** `npm run sdlc:scan -- --sample-due manual --exclude 5` printed
`nth attested manual change = 1, every 5, sampled: no`.

**Main.** `git merge-tree --write-tree main HEAD` exited 0.

## Passes

| # | Pass | Result |
| --- | --- | --- |
| 1 | Intent and plan match | pass. The rebase added no scope; 3ab8940 is the `CLAUDE.md` follow-through the plan asked of "whichever merges second". |
| 2 | Type check | pass. PASS, with the live check recorded. |
| 3 | Behaviour against the spec | pass. The committed file loads: 20 questions, 7/7/6, holdout 2/2/1 (`q01 q02 q08 q09 q15`), 4 English; 10 candidates load non-strict; AC10's `approved: "2026-12-09"` is set and `live_checked` recorded. |
| 4 | Tests prove the behaviour | pass. 20 of 20 sampled mutants killed. |
| 5 | Conventions | pass. No network or model call. |
| 6 | Numbers in prose | findings (LOW, worth a look). Progress cites pre-rebase hashes and suite totals. |
| 7 | Documentation | findings (1 LOW). The `CLAUDE.md` dependency sentence is stale. |
| 8 | Guardrails and hygiene | pass. `plan.md:102-104` justifies pyyaml and types-PyYAML; no secrets in `evals/`; `safe_load` is proven (S8). |
| 9 | Repository-specific footguns | pass. The list is empty on this branch. |
| 10 | Architecture | findings (1 LOW). `konmari.md` hashes. The layer tables agree in `CLAUDE.md`, `docs/architecture.md` and `tests/test_architecture.py`. |

## Type check

```
> mediathek-assistant@0.0.0 check:intent
> node scripts/check-intent.mjs

type-check: PASS (intent 5, feature)
  note:  12 file(s), 1140 line(s) changed outside intents/.
exit: 0
```

## Findings

- **LOW 1** `CLAUDE.md:14-15`: "`pyproject.toml` installs only what the code
  already imports (today pydantic, pydantic-settings, langfuse,
  langchain-core, httpx, langchain-anthropic; dev: ruff, mypy, pytest)" leaves
  out `pyyaml` (imported by `evalset.py:14`) and `types-pyyaml`, which this
  branch adds. Round 2's carried LOW 10.
  - **Needs rework:** append `pyyaml` to the runtime list and `types-pyyaml`
    to the dev list. It must be a commit before the next review: a
    post-review `CLAUDE.md` commit blocks `deliver`.
- **LOW 2** `intents/5-eval-questions/konmari.md`: `base: 69e7f76` and the four
  listed commits name pre-rebase hashes no longer on the branch. Equivalents
  from the range-diff: `69e7f76` → `6d4bd24`, `8e7cad9` → `aae3792`,
  `de7a430` → `3a3f01f`, `afc8f20` → `a405895`, `a1e587f` → `4647211`. It
  doesn't block delivery: a simulation of `deliver-lib.mjs`'s
  `checkPreconditions` with reviewed-commit = HEAD returns `ok`, because the
  KonMari commits sit before the reviewed commit.
  - **Needs rework:** replace the five hashes, with a note that they were
    updated after the rebase onto 6791296.
- **LOW 3, worth a look** `plan.md:240,247,248`: Progress cites `f559d1a` (now
  `777589d`) and suite totals of 369 and 384, true on the pre-§4 base. Progress
  is append-only: add a one-line "after the rebase" entry (commits renamed,
  suite 574 passed, 90 in `test_evalset.py`).

Nit: N11 from round 2 (`except Exception` is equivalent) still stands.

## Mutants this round

A sample of round 2's set plus 8 new, on `src/mediathek/evalset.py`, each
applied after a backup copy (pattern count asserted 1, diff asserted
non-empty), run against all 574 tests, restored by byte copy.

| Mutant | Line | Change | Result | Killing test(s) |
| --- | --- | --- | --- | --- |
| S1 | `:37` | drop `^` in `ID_PATTERN` | KILLED | `test_each_schema_rule_is_rejected[id-xq05]` |
| S2 | `:37` | drop `$` | KILLED | `test_each_schema_rule_is_rejected[id-q050]` |
| S3 | `:39` | `_ISO_DATE` unanchored | KILLED | `test_bad_header_dates_in_raw_yaml[…T00:00:00"]` |
| S5 | `:53-54` | datetime guard in `_iso_date` removed | KILLED | `test_bad_header_dates_in_raw_yaml[…]` |
| S6 | `:59` | `raise` → `return value` | KILLED | `test_bad_header_dates_in_raw_yaml[…]`, `test_bad_since_in_raw_yaml[86400]` |
| S7 | `:76-77` | datetime guard in `_approved` removed | KILLED | `test_bad_header_dates_in_raw_yaml[approved: 2026-12-10 10:00:00]` |
| S8 | `:167` | `safe_load` → `full_load` | KILLED | `test_a_python_tuple_tag_is_rejected` |
| S9 | `:210` | "expected a list" append removed | KILLED | `test_questions_must_be_a_list` |
| N1 | `:168` | `ValueError` dropped from catch | KILLED | `test_bad_header_dates_in_raw_yaml[…2026-02-30]` (4 failed) |
| N2 | `:168` | `RecursionError` dropped | KILLED | `test_deeply_nested_input_is_an_eval_set_error` |
| N3 | `:64` | `bool \| float` → `float` | KILLED | `test_a_bad_version_or_as_of_is_rejected` |
| N6 | `:135` | version before-validator dropped | KILLED | `test_a_bad_version_or_as_of_is_rejected` |
| R1 | `:40` | ` by-agent` suffix disallowed | KILLED | `test_unquoted_yaml_dates_load` |
| R2 | `:84` | real-date check in `_approved` removed | KILLED | `test_a_bad_approved_is_rejected[2026-13-01]` |
| R3 | `:142` | `holdout()` filter inverted | KILLED | `test_holdout_and_tuning_views`, `test_the_committed_set_is_valid` |
| R4 | `:236` | `strict` ignored | KILLED | `test_a_broken_mix_fails_strictly_and_passes_loosely[…]` (10 failed) |
| R5 | `:31` | `ENGLISH_MIN` 4 → 3 | KILLED | `test_a_broken_mix_fails_strictly_and_passes_loosely[3 english]` |
| R6 | `:226` | duplicate-id check removed | KILLED | `test_a_duplicate_id_is_named` |
| R7 | `:234` | header problems dropped | KILLED | `test_an_unknown_header_key_is_rejected`, … (7 failed) |
| R8 | `:74` | empty-string `approved` no longer None | KILLED | `test_an_empty_approved_is_none` |

**Survivors:** none. **Mutants a rework must kill:** none; the rework is docs
and record only.

## Not checked

- Round 2's mutants S4, N4, N5, N7–N10 and round 1's count-constant mutants
  were not re-run: the code blobs are identical to the reviewed state.
- The quality of the questions and criteria: the owner's judgement, given in
  the live check.
- `deliver`'s real run and its `verify` on main.
- The top-level `README.md` was not re-read for an eval-set mention.

## Live check

- **Owed** under rule 3 and AC10 (the owner's content check), and **already
  done**: `live_checked: 2026-12-09 by-agent` (owner: "5 live checked") and
  `approved: "2026-12-09"`.
- **No rerun needed.** The rebase left `evals/questions.yaml` and
  `evals/candidates.yaml` byte-identical to what the owner approved; the
  loader and its tests are unchanged. `live_checked` stays valid through the
  rework as long as `evals/` is not touched.

## Verified myself vs. taken on trust

**Coordinator, re-run** (in the worktree at 3ab8940):
- `npm run verify` exited 0 with pytest 574 passed. This matches.
- `npm run check:intent`: PASS, 12 files, 1140 lines. This matches.
- S8 (`safe_load` → `full_load`) KILLED by
  `test_a_python_tuple_tag_is_rejected`; R3 (`holdout()` inverted) KILLED by
  `test_holdout_and_tuning_views` and `test_the_committed_set_is_valid`. Both
  restored by copy. This matches.
- `git diff 3fe7580 HEAD -- evals src/mediathek/evalset.py
  tests/test_evalset.py`: one file, `evals/questions.yaml`, 1 line. This
  matches.
- `CLAUDE.md:14-15` lacks pyyaml and types-pyyaml; `konmari.md` names
  69e7f76, 8e7cad9, de7a430, afc8f20, a1e587f; `git log -1` on 6d4bd24,
  aae3792, 3a3f01f, a405895 and 4647211 shows the matching subjects
  (round 2 review, the two tidy-ups, their two reverts). This matches.
- `git status --short` was clean afterwards.

**Reviewer, ran itself (at 3ab8940):** `verify` (574 passed, kit 375/375,
mypy no issues in 26 files), `check:intent`, `uv lock --check`, `git
merge-tree`, the range-diff and blob comparisons, both data files loaded,
`npm run deliver -- 5 --dry-run` from the main checkout (stops on the old
`reviewed-commit` not being an ancestor, as expected; main's `git status`
clean before and after), a `checkPreconditions` simulation in a throwaway
script, `sdlc:scan`, and the 20 mutants, each restore checked with `cmp`.

**Taken on trust:** the owner's words recorded in `metadata.yml` comments
("5 live checked", "set approved 2026-12-09, no other edit"); the second is
consistent with the diff.

# Round 2 (history)

- verdict: escalate
- tier: reviewed
- reviewed-commit: 3fe7580582094202d79ede077606370f60d53600
- round: 2
- sampled: no
- run: auto
- live-check: owed

**Why this tier.** By the path table alone this would be Attested. Round 1's
HIGH findings raised it to Reviewed, and nothing lowers a tier, so the owner
reads the diff.

**Why this verdict.** Escalate.
- All eight of round 1's "Needs rework:" findings are resolved.
- All nine round-1 survivors (S1–S9) are killed.
- The rework's new code is killed except one equivalent mutant (N11).
- No finding needs rework or a decision. The tier is Reviewed, so the
  verdict is `escalate`.

**Sampling.** `npm run sdlc:scan -- --sample-due auto --exclude 5` printed
`nth attested auto change = 1, every 3, sampled: no`.

## Passes

| # | Pass | Result |
| --- | --- | --- |
| 1 | Intent and plan match | pass. The rework touches only `evalset.py`, `test_evalset.py`, Progress and `metadata.yml` (`auto_round`). |
| 2 | Type check | pass. It fails only on the owed live check (AC10), which is the owner's. |
| 3 | Behaviour against the spec | pass. B7's "never a raw traceback type" holds for impossible unquoted dates and deep nesting; B1's `version: 1` rejects `true` and `1.0`. |
| 4 | Tests prove the behaviour | pass. S1–S9 and N1–N10 killed; N11 equivalent. |
| 5 | Conventions | pass |
| 6 | Numbers in prose | one LOW finding |
| 7 | Documentation | pass. Round 1's LOW 10 (`CLAUDE.md`) is open by design. |
| 8 | Guardrails and hygiene | pass. `safe_load` is now proven. |
| 9 | Repository-specific footguns | pass (the list is empty) |
| 10 | Architecture | pass. The `ID_PATTERN` comment is at `evalset.py:35-36`. |

## Type check

```
> mediathek-assistant@0.0.0 check:intent
> node scripts/check-intent.mjs

type-check: FAIL (intent 5, feature)
  error: A live check is owed and not recorded. Do the steps in intents/5-eval-questions/review.md → ## Live check, then set live_checked: <date> in intents/5-eval-questions/metadata.yml.
  note:  12 file(s), 1136 line(s) changed outside intents/.
exit: 1
```

The only error is the owed live check (AC10), which is the owner's to clear.

## Round 1 findings: resolution (875bf10, 55bd693)

| # | Round 1 finding | Resolution | Checked by |
| --- | --- | --- | --- |
| 1 | HIGH: raw `ValueError`/`RecursionError` | `evalset.py:168` catches `(yaml.YAMLError, ValueError, RecursionError)`; raw-text tests for unquoted impossible `as_of`, `approved`, `since`, and 2000 nested `[` (`tests/test_evalset.py:446`, `:457`, `:467`) | N1, N2 killed; `as_of: 2026-02-30` gives a clean `EvalSetError`. **Resolved.** |
| 2 | HIGH: `safe_load` unproven | `test_a_python_tuple_tag_is_rejected` (`:474`) | S8 and N10 killed (below). **Resolved.** |
| 3 | HIGH: id anchors | `xq05`, `q050` added (`:107-108`) | S1, S2 killed. **Resolved.** |
| 4 | MEDIUM: date guards | `test_bad_header_dates_in_raw_yaml` (8 cases), `test_bad_since_in_raw_yaml[86400]` | S3–S7 killed. **Resolved.** |
| 5 | MEDIUM: list check | `test_questions_must_be_a_list` loads with `strict=False`, asserts `"expected a list"` | S9 killed. **Resolved.** |
| 6 | MEDIUM: "5 English" | A Progress correction: 4 (q06, q11, q17, q19) | **Resolved.** |
| 7 | LOW: `version: true`/`1.0` | `_not_bool_or_float` before-validator (`evalset.py:62-66`, `:135`); test covers `2`, `True`, `1.0` | N3–N8 killed. **Resolved.** |
| 8 | LOW: `ID_PATTERN` comment | `evalset.py:35-36` | Read. **Resolved.** |
| 9 | LOW: diff larger than estimated | informational | Now 12 files and 1136 lines. Open. |
| 10 | LOW: `CLAUDE.md` partly stale | whoever merges second | Open, by design. |

**The S8 test deviates from round 1's suggestion, correctly.** A plain
`x: !!python/tuple [1, 2]` raises `EvalSetError` under `full_load` too
(`extra="forbid"` rejects the unknown header key), so it would not have
killed S8. The new test puts `!!python/tuple [first one, second one]` as
q01's `must_contain` in an otherwise valid set: under `full_load` the set
loads, under `safe_load` it raises. S8 and N10 are each killed by this test
alone.

## Findings

- **LOW** `intents/5-eval-questions/plan.md:249`: Progress says "89 in
  `tests/test_evalset.py`"; the next line corrects it to 90 (measured).
  Append-only, so the record is already fixed. Worth a look.
- **LOW** (carried, round 1's #10) `CLAUDE.md`: the "Today only …" and
  "installs only what the code already imports …" sentences leave out
  `evalset` and pyyaml/types-pyyaml. For whichever of §4 and §5 merges
  second. Worth a look.

Nit: N11 shows the catch could be `Exception`; explicit is fine. Round 1's
nits still apply.

## Mutation results (`src/mediathek/evalset.py`, full suite per mutant)

**Round 1 survivors, re-applied at their current lines: all killed.**

| Mutant | Line | Old → new | Killing test |
| --- | --- | --- | --- |
| S1 | `:37` | `r"^[qc]…` → `r"[qc]…` | `test_each_schema_rule_is_rejected[id-xq05]` |
| S2 | `:37` | `…\|20)$"` → `…\|20)"` | `test_each_schema_rule_is_rejected[id-q050]` |
| S3 | `:39` | `_ISO_DATE` without anchors | `test_bad_header_dates_in_raw_yaml[as_of: "2025-01-31T00:00:00"]` |
| S4 | `:57` | without the `_ISO_DATE` match | `test_bad_header_dates_in_raw_yaml[as_of: "2025-01-31T00:00:00"]`, `[as_of: "1735603200"]` |
| S5 | `:53-54` | the `datetime` guard in `_iso_date` removed | `test_bad_header_dates_in_raw_yaml[as_of: 2025-01-31T00:00:00]` |
| S6 | `:59` | `raise ValueError(...)` → `return value` | `test_bad_header_dates_in_raw_yaml[...]`, `test_bad_since_in_raw_yaml[86400]` |
| S7 | `:76-77` | the `datetime` guard in `_approved` removed | `test_bad_header_dates_in_raw_yaml[approved: 2026-12-10 10:00:00]` |
| S8 | `:167` | `yaml.safe_load` → `yaml.full_load` | `test_a_python_tuple_tag_is_rejected` |
| S9 | `:210` | `"questions: expected a list"` append removed | `test_questions_must_be_a_list` |

**New code.**

| Mutant | Line | Old → new | Result |
| --- | --- | --- | --- |
| N1 | `:168` | `ValueError` dropped from the catch | KILLED by the raw impossible-date tests |
| N2 | `:168` | `RecursionError` dropped | KILLED by `test_deeply_nested_input_is_an_eval_set_error` |
| N3 | `:64` | `bool \| float` → `float` | KILLED by `test_a_bad_version_or_as_of_is_rejected` (`True`) |
| N4 | `:64` | `bool \| float` → `bool` | KILLED by the same test (`1.0`) |
| N5 | `:65` | `raise ValueError("expected the integer 1")` → `return value` | KILLED by the same test |
| N6 | `:135` | the before-validator dropped | KILLED by the same test |
| N7 | `:64` | `bool \| float \| int` (rejects 1) | KILLED by `test_a_valid_set_loads` and 30 others |
| N8 | `:135` | `Literal[1]` → `int` | KILLED by the same version test (`2`) |
| N9 | `:167` | `UnsafeLoader` | KILLED by `test_yaml_tags_are_never_run`, `test_a_python_tuple_tag_is_rejected` |
| N10 | `:167` | `FullLoader` | KILLED by `test_a_python_tuple_tag_is_rejected` |
| N11 | `:168` | the catch → `except Exception` | SURVIVED, equivalent (still an `EvalSetError`); no action |

**Survivors a rework must kill:** none.

**The version validator, by probe:** `1`, `0x1`, `+1` and `01` load as 1;
`1.0` and `true` are rejected ("expected the integer 1"); `2` and `"1"`
are rejected ("Input should be 1").

## Regressions (`git diff f0043e2..HEAD`)

- Changed: `evalset.py` (+13/−2), `tests/test_evalset.py` (+65/−3),
  Progress, `metadata.yml` (`auto_round: 2`). No data, doc, dependency or
  architecture-table change, so the AC10 content is not re-reviewed.
- One `except` widened, one before-validator added (the int-1 path is
  unchanged, as N7 shows), one test sharpened, one extended. Nothing
  loosened.
- The suite went from 369 to 384 passed; all earlier tests pass.
- `git diff main...HEAD --stat` shows the same 12 non-intent files as
  round 1.

## Merge overlap

- `git merge-tree --write-tree main HEAD` (main at 0ae79c6): exit 0.
- Against `feat/4-single-agent-baseline` (now 1730a69): exit 1, conflicts
  in `PROGRESS.md` and `docs/specs/README.md`, as in round 1. Keep §4's row
  1.3 and §5's row 1.4, merge the PROGRESS lines, then `uv lock --check`
  and `npm run verify`.

## Not checked

- **Coverage on the live film list** (q16, q20 thin? q04, q07
  depublished?): the owner's AC10 check (rule 3).
- **Whether the criteria are ones the owner would judge by:** the owner's
  content (AC10); not re-read, as the rework didn't change it.
- **Scope channel spellings** against live data.
- **How the 3.3 judge will read German criteria:** not assessable yet.
- **Not mutated:** test files, YAML data, and round 1's killed mutants
  other than S1–S9 (the rest of `evalset.py` is unchanged since round 1's
  117-mutant run).
- **`RecursionError` depends on the recursion limit:** the 2000-deep test
  relies on the default 1000. A much higher limit would make the test fail,
  not pass vacuously.
- **The merged §4+§5 tree** was computed with merge-tree, not built.

## Live check

- **Owed** under AC10 and B10: the owner's approval of the set is this
  intent's live check. Rule 3 also applies (coverage on the real film list).
- **When:** after the diff read, on the KonMari head (or 3fe7580 if
  KonMari changes nothing).
- **Steps**, in `C:/Users/eric/src/mediathek-assistant-wt/5-eval-questions`:
  1. Read `evals/questions.yaml` and `evals/candidates.yaml` in full.
  2. Optionally check coverage with `uv run mediathek search "<terms>"`,
     for example `"Zampern"`, `"WM 2014"`, `"Ahrtal"`, `"Terra X Ägypten"`,
     `"Mauer"`, `"Jaguar"`. Look especially at:
     - q04 and q07 (possibly depublished);
     - q16 and q20 (meant to be thin);
     - q20's "welcher Bundeskanzler" (1990: Kohl or Vranitzky, since ORF is
       in the film list);
     - q01 and q06 (scope `ZDF` against "sister channels").
  3. Edit, rewrite or swap until every question is one you would ask and
     every criterion one you would judge by. To swap, copy a candidate into
     `questions.yaml` under the replaced id, keeping 7/7/6, the holdout at
     2/2/1 and 4–6 English. The set has **4** English (q06, q11, q17, q19),
     the lower bound; your decision 3a said about 5, and none is in the
     holdout.
  4. Decide whether `c02`'s "heute-journal" criterion is acceptable under
     B4.
  5. Set `approved: <YYYY-MM-DD>` (or `<YYYY-MM-DD> by-agent` if an agent
     writes it on your request). An impossible unquoted date is now a clean
     `EvalSetError`.
  6. Run `npm run verify`.
- **You should see:** `npm run verify` exits 0, and
  `uv run python -c "from mediathek.evalset import load_eval_set; s=load_eval_set('evals/questions.yaml'); print(s.approved, len(s.holdout()), len(s.tuning()))"`
  prints your date, then `5 15`.
- **Then** record `live_checked: <date>` with the approval, and commit both
  on the branch.
- **Note:** an edit to `evals/*.yaml` beyond the `approved:` line, after
  the reviewed commit, is outside what the merge precondition allows
  (`review.md`, `metadata.yml`, the KonMari commits), so a content edit
  needs another review round before `/deliver`.

## Verified myself vs. taken on trust

**Coordinator, re-run** (in the worktree at 3fe7580):
- `npm run verify` exited 0: kit tests 375/375, ruff "All checks passed!",
  "74 files already formatted", mypy "no issues found in 21 source files",
  pytest 384 passed. This matches.
- `uv run pytest tests/test_evalset.py -q`: 90 passed. This matches.
- `npm run check:intent`: FAIL only on the owed live check, with 12 files
  and 1136 lines. This matches.
- **S1–S9** re-applied by byte replacement, run against the full
  `uv run pytest -q -x`, restored by copy: **all KILLED**, by the tests
  named above. This matches.
- **N11** (`except Exception`): SURVIVED, equivalent. This matches.
- `git status --short` was clean afterwards.

**Reviewer, ran itself:** `verify`, `test:kit`, `check:intent`, 20 mutants
(S1–S9, N1–N11) against the full suite with `git diff --quiet` asserted
first and restore by copy; probes of the version forms and of the tuple tag
under both loaders; `git diff f0043e2..HEAD` read in full; both
merge-trees; `sdlc:scan` (`sampled: no`); `git remote -v` empty; final
`git status --short` empty.

**Taken on trust:** the content's accuracy against the live film list, the
channel spellings, and round 1's results for mutants not re-run (unchanged
code).

## KonMari check

**The record:** `konmari.md` says `outcome: discarded`, with `base: 69e7f76`.
- **The tidy-ups:**
  - 8e7cad9 added one `_not_a_datetime` guard for `_iso_date` and
    `_approved`;
  - de7a430 folded `_header_problems` into `_format(error, label=None)`.
- **Reverted:**
  - afc8f20 reverts de7a430;
  - a1e587f reverts 8e7cad9.
  - `git diff 69e7f76 HEAD -- src` is empty: the code is back to the
    reviewed commit.
- **Proposed refactor intent** (not done): one core home for the
  `<loc>: <msg>` pydantic-error formatter, shared by `cli._describe` and
  `evalset._format`. This matches §4's KonMari proposal.

**Coordinator, re-run** (at a4ce040, before the discard):
- **`npm run verify`** exited 0: kit tests 375/375, ruff clean,
  "75 files already formatted", mypy "no issues found in 21 source files",
  pytest 384 passed. The count is unchanged.
- **`npm run check:intent`** failed only on the owed live check (12 files,
  1138 lines). **`size:baseline`** printed `{}`.
- **Every killed mutant on a moved or changed line** was re-applied by byte
  replacement against the full `uv run pytest -q -x` and restored by copy.
  All were KILLED:
  - S5k and S7k (the `_not_a_datetime(value)` call removed in each caller);
  - DTk (the guard's `raise` → `pass`);
  - FLk (label dropped);
  - FFk (field dropped);
  - FL0k (`loc[0]` only);
  - FHk (header problems → `pass`);
  - FQk (question label dropped);
  - S1–S4, S6, S8 and S9.
  - N11 SURVIVED, equivalent, as in round 2.

**The reviewer's read of the KonMari commits only** (69e7f76..a4ce040):
**fail**.
- de7a430 changes the output for a question with `id: ""`. `_format`'s
  `if label` (`evalset.py:159`) is a truthiness test, so
  `": id: String should match pattern …"` became
  `"id: String should match pattern …"`. The question prefix is lost, and
  the line reads like a header error. Old and new were both run through
  probes.
- `konmari.md`'s "only output difference" sentence missed this case.
- Otherwise the tidy-ups were within reach. The datetime-guard order was
  preserved, no test, dependency, gate or suppression was touched, and the
  record's format was correct.

**Discarded per KonMari step 6.** Both tidy-up commits were reverted, the
record was updated (`§5: konmari discarded`), and `npm run verify` was
re-run after the discard: exit 0, 384 passed. The run goes on as if no
tidy-up had been made. `reviewed-commit` stays at 3fe7580.

# Round 1 (history)

- verdict: rework
- tier: reviewed
- reviewed-commit: 57b1774f03a276c079abfeae8c57d8fca9bebe2f
- round: 1
- sampled: no
- run: auto
- live-check: owed

**Why this tier.** By the path table alone this would be Attested:
`src/mediathek/evalset.py`, tests, data and docs, and `metadata.yml` leaves
`review_tier` empty. The HIGH findings below raise it to Reviewed.

**Why this verdict.** Rework. Every finding that needs rework is mechanical
("Needs rework:"): the spec or a test settles the fix. None needs a decision.

**Sampling.** `npm run sdlc:scan -- --sample-due auto --exclude 5` printed
`nth attested auto change = 1, every 3, sampled: no`.

## Passes

| # | Pass | Result |
| --- | --- | --- |
| 1 | Intent and plan match | pass (the diff is bigger than the plan estimated; finding 9) |
| 2 | Type check | pass |
| 3 | Behaviour against the spec | findings (1, 7) |
| 4 | Tests prove the behaviour | findings (2, 3, 4, 5): 9 real surviving mutants |
| 5 | Conventions (`CLAUDE.md`) | pass |
| 6 | Numbers in prose | findings (6, 9) |
| 7 | Documentation | pass, with one planned staleness (finding 10) |
| 8 | Guardrails and hygiene | pass |
| 9 | Repository-specific footguns | pass (the list is empty) |
| 10 | Architecture | finding 8 |

## Type check

```
> mediathek-assistant@0.0.0 check:intent
> node scripts/check-intent.mjs

type-check: PASS (intent 5, feature)
  note:  12 file(s), 1068 line(s) changed outside intents/.
exit: 0
```

## Findings

### HIGH

1. **An unquoted date that doesn't exist crashes with a raw `ValueError`**
   (`src/mediathek/evalset.py:157-161`). This breaks B7 ("never raises a raw
   traceback type") and AC3 ("a bad `since`" is rejected with
   `EvalSetError`).
   - **Cause:** `_read` catches only `yaml.YAMLError`. PyYAML's `SafeLoader`
     turns an unquoted `YYYY-MM-DD` into a date while parsing, and raises a
     plain `ValueError` when the date doesn't exist.
   - **Seen:** `as_of: 2026-02-30`, `since: 2021-13-01` and
     `approved: 2026-02-30` each give `RAW ValueError`. 2000 nested `[`
     give a raw `RecursionError`.
   - **Why it matters:** the plan's AC3 example is `since: 2025-13-01`; the
     test passes only because `yaml.safe_dump` quotes it. `approved:` is
     unquoted in the file, so the owner will likely type an unquoted date at
     AC10.
   - **Needs rework:**
     - in `_read`, also catch `ValueError` and `RecursionError` around
       `yaml.safe_load`, and raise
       `EvalSetError([f"{path.name}: not valid YAML ({reason})"])`;
     - add tests that write unquoted `since: 2025-13-01` and unquoted
       `approved: 2026-02-30` as raw text (not through `safe_dump`) and
       expect `EvalSetError`.

2. **The tests don't prove `safe_load` (AC8)** (`evalset.py:158`).
   - S8, `yaml.safe_load(text)` → `yaml.full_load(text)`, **survives**:
     `test_yaml_tags_are_never_run` uses `!!python/object/apply:os.mkdir`,
     which PyYAML 6's `FullLoader` refuses too.
     `yaml.full_load('a: !!python/tuple [1,2]')` returns `{'a': (1, 2)}`,
     while `safe_load` raises.
   - Progress (`plan.md:619`) says the `safe_load` mutant was killed. That
     holds only against `UnsafeLoader`.
   - **Needs rework:** add a test where a file containing
     `x: !!python/tuple [1, 2]` raises `EvalSetError`.

3. **The tests don't prove the id pattern's anchors (B2)** (`evalset.py:35`).
   Pydantic's `pattern` searches, so each anchor matters.
   - S1, without `^`, **survives** and accepts `xq05`.
   - S2, without `$`, **survives** and accepts `q050` and `q05x`.
   - **Needs rework:** add `("id", "xq05")` and `("id", "q050")` to
     `test_each_schema_rule_is_rejected`.

### MEDIUM

4. **The date guards are unproven.** Each mutant **survives**:
   - S3, `:37` `_ISO_DATE` without anchors: accepts
     `as_of: "2025-01-31T00:00:00"`;
   - S4, `:55` without the `_ISO_DATE` match: accepts `"1735603200"` as
     2024-12-31 (pydantic reads a Unix timestamp);
   - S5, `:51-52` without the `datetime` guard in `_iso_date`: accepts an
     unquoted `as_of: 2026-12-09 00:00:00`;
   - S6, `:57` `raise` → `return value`: accepts `since: 86400` as
     1970-01-02;
   - S7, `:67-68` without the `datetime` guard in `_approved`: accepts
     `approved: 2026-12-10 10:00:00`, stored as `"2026-12-10T10:00:00"`.

   **Needs rework:** add negative fixtures: `as_of: "2025-01-31T00:00:00"`,
   `as_of: "1735603200"`, `since: 86400`, an unquoted midnight datetime for
   `as_of`, and an unquoted `approved: 2026-12-10 10:00:00`.

5. **"`questions` must be a list" passes for the wrong reason**
   (`evalset.py:200-201`). S9, deleting
   `problems.append("questions: expected a list")`, **survives**:
   `test_questions_must_be_a_list` loads strictly, so the count error
   `questions: expected 20, found 0` also matches `startswith("questions:")`.
   With the mutant, `questions: "none"` under `strict=False` loads as an
   empty set. **Needs rework:** load with `strict=False` in that test, or
   assert on `"expected a list"`.

6. **Progress gives the wrong English count.** `plan.md:618` says "5
   English"; the set has **4** (`q06`, `q11`, `q17`, `q19`). 4 is B3's lower
   bound, so swapping out any English question for a German candidate fails
   the strict check. **Needs rework:** correct the Progress line to 4.
   Adding a fifth is the owner's call at AC10 (see Live check).

### LOW

7. **`version: true` and `version: 1.0` load as version 1**
   (`evalset.py:126`): pydantic's lax `Literal[1]`. B1 says `version: 1`.
   **Needs rework:** reject `bool` and `float` before the literal check (a
   `mode="before"` validator or a strict field), and add `True` and `1.0` to
   the bad-version test.

8. **The id-rule reading has no comment** (`evalset.py:35`; principle 11).
   `[qc]` covers both files, so strict mode doesn't require `q`. This
   matches the spec: B2 says `q01`–`q20`, B5 says candidates use B2's schema
   with `c` ids, and `test_the_committed_set_is_valid`
   (`tests/test_evalset.py:397`) pins the committed file to `q01..q20`.
   **Needs rework:** add a one-line comment at `ID_PATTERN` saying that `c`
   ids are for `candidates.yaml` (B5), and that the set's `q01`–`q20` order
   is pinned by that test.

9. **The diff is bigger than the plan estimated:** "about 8 files and under
   about 700 lines" against 12 files and 1068 lines outside `intents/`. The
   test file alone is 426 lines. It is an estimate, not a gate. Worth a look.

10. **`CLAUDE.md` is now partly stale, as the plan intended.** "Today only
    `config`, `tracing`, … exist" leaves out `evalset`, and "`pyproject.toml`
    installs only what the code already imports (today pydantic, …)" leaves
    out pyyaml and types-pyyaml. §4 edits both lines, so whoever merges
    second updates both sentences. Worth a look.

Nit: `_mix_problems`'s `HOLDOUT_TOTAL` check (`:174`) is redundant with the
split check. A whitespace-only criterion (`"   "`) and a question containing
U+2028 both pass.

## Judgement calls the implementer reported

- **`^[qc](01..20)$` against B2's "q01 to q20":** matches the spec read with
  B5; only the comment is missing (finding 8).
- **`holdout` as a strict bool:** matches B2 and the plan's `holdout: "yes"`
  fixture. An unquoted `yes` becomes a real bool under YAML 1.1 and is
  accepted, which is correct.
- **The error format `<id>: <field>: <msg>`:** matches B7 and AC3 (for
  example `q05: must_contain: Input should be a valid tuple`). Header errors
  name only the field. Mix errors are suppressed while any schema error
  exists (`:227`); the mutant `strict and not problems` → `strict` survives,
  so this is not pinned. A defensible reading of "every problem listed".
  Worth a look.
- **The tricky-question criterion left to the owner:** matches AC5. All six
  tricky questions (q15–q20) and the tricky candidates (c08–c10) have a
  criterion on their difficulty.

## Mutation results (`src/mediathek/evalset.py`, full suite per mutant, 117 mutants)

**Real survivors** (a rework is expected to kill each):

| Mutant | Line | Old → new | Accepts |
| --- | --- | --- | --- |
| S1 | `:35` | `r"^[qc](0[1-9]\|1[0-9]\|20)$"` → `r"[qc](0[1-9]\|1[0-9]\|20)$"` | `xq05` |
| S2 | `:35` | `r"^[qc](0[1-9]\|1[0-9]\|20)$"` → `r"^[qc](0[1-9]\|1[0-9]\|20)"` | `q050` |
| S3 | `:37` | `r"^\d{4}-\d{2}-\d{2}$"` → `r"\d{4}-\d{2}-\d{2}"` | `"2025-01-31T00:00:00"` |
| S4 | `:55` | `if isinstance(value, str) and _ISO_DATE.match(value.strip()):` → `if isinstance(value, str):` | `"1735603200"` |
| S5 | `:51-52` | the `datetime` guard in `_iso_date` → removed | a midnight datetime for `as_of` |
| S6 | `:57` | `raise ValueError("expected an ISO date (YYYY-MM-DD)")` → `return value` | `since: 86400` |
| S7 | `:67-68` | the `datetime` guard in `_approved` → removed | `approved: 2026-12-10 10:00:00` |
| S8 | `:158` | `return yaml.safe_load(text)` → `return yaml.full_load(text)` | `!!python/tuple` |
| S9 | `:201` | `problems.append("questions: expected a list")` → removed | `questions: "none"` under `strict=False` |

The new tests for finding 1 (raw `ValueError`, `RecursionError`) and finding
7 (`version: true`) should fail before the fix and pass after it.

**Equivalent or redundant survivors** (no action):
- `:37` `\d{2}` → `\d{1,2}`: pydantic rejects `2025-1-31` anyway.
- `:38` `_APPROVED` without `^`: `re.match` anchors at the start.
- `:56` `value.strip()` → `value`: pydantic rejects a padded date.
- `:71` `_APPROVED.match(str(value).strip())`: `str(5)` and `str(True)`
  don't match either.
- `:174` `HOLDOUT_TOTAL` check → `if False:`: the split check covers it.
- `:209-211` the non-mapping check removed: pydantic gives the same
  `question 1:` error.
- `:227` `strict and not problems` → `strict`: not pinned (judgement calls).

**Killed** (the first failing test for each, in brief):
- **Count constants:** `QUESTION_COUNT`, every `KIND_COUNTS` and
  `HOLDOUT_COUNTS` ±1 and `HOLDOUT_TOTAL`: `test_a_valid_set_loads`;
  `ENGLISH_MIN` and `ENGLISH_MAX` ±1: the English boundary tests.
- **Limits:** `QUESTION_MIN`/`MAX`, `CRITERIA_MIN`/`MAX` and `CRITERION_MAX`
  ±1: the reject and boundary cases of `test_each_schema_rule_is_rejected`
  and `test_the_boundaries_pass`.
- **Id pattern:** `[qc]`→`[a-z]`, `[qc]`→`q`, `0[1-9]`→`0[0-9]`,
  `20`→`2[0-9]`, `\d\d`, `id: str`.
- **`_APPROVED`:** without ` by-agent`, `by-\w+`, without `$`.
- **`_iso_date` and `_approved`:** the date branch, empty-string handling,
  `isoformat`, the `fromisoformat` check, `group(1)`.
- **Models:** every `extra=ignore`, `frozen` removed, loosened field types,
  criterion `min_length` 0, the one-line `\r`/`\n` checks.
- **Views:** `holdout()` and `tuning()` inverted, unfiltered or reordered.
- **Error wrapping:** `_format`'s label and field, `loc[0]` only, the
  `OSError`, `UnicodeDecodeError` and `YAMLError` wraps, latin-1,
  `UnsafeLoader`, the top-level mapping check, the duplicate check, the
  header problems, `if problems or result is None`.
- **Strict branch and mix checks:** each check turned off; English counted
  as `de`; every question counted as holdout.

## Data files against B1–B5, AC1, AC2, AC5

- **The set:** 20 questions, 7 simple (q01–q07), 7 breadth (q08–q14), 6
  tricky (q15–q20). Holdout q01, q02, q08, q09, q15 (2/2/1). 4 English
  (the lower bound; Progress says 5). `as_of` 2026-12-09, `approved` empty.
- **The candidates:** 10 (c01–c10), 3/4/3, 3 English: 30 proposals with the
  set, as B9 asks. All B9 subjects covered.
- **Criteria:** none names a hit id or URL (tested, and read). The longest
  question and criterion are each 124 characters. `c02`'s "Alle genannten
  Ausgaben stammen aus dem heute-journal" names a series the question
  itself restricts, not a hit's title: the owner's call.
- **No near-duplicate content,** nothing ZDF-internal, no personal data;
  public figures appear only as roles.
- **For the owner** (not findings):
  - q20's "welcher Bundeskanzler" is ambiguous: in 1990, Kohl (Germany) or
    Vranitzky (Austria), and ORF is in the film list.
  - q04 (WM 2014) and q07 (Ahrtal 2021) may be depublished.
  - q01 and q06 scope `channel: ZDF`, while the criterion allows "sister
    channels".
  - No English question is in the holdout.

## Dependencies

`pyproject.toml`: `pyyaml>=6.0.4` (runtime) and `types-pyyaml>=6.0` (dev),
both justified in the plan. `uv.lock`: the only new package is
`types-pyyaml` 6.0.12.20261206; `pyyaml` was already locked through
`langchain-core`.

## Docs

`evals/README.md` covers B11: the purpose, the holdout rule, that criteria
judge the answer, and how to swap a candidate. The adapters rows in
`CLAUDE.md` and `docs/architecture.md` add `evalset` and `yaml`.
`docs/specs/README.md` row 1.4 links §5. `PROGRESS.md` has one line.

## Merge overlap

- `git merge-tree --write-tree main HEAD`: exit 0, no conflict with main at
  0ae79c6.
- `git merge-tree --write-tree feat/4-single-agent-baseline HEAD` (§4 at
  f2af152): exit 1, **conflicts in `PROGRESS.md` and
  `docs/specs/README.md`**.
  - `docs/specs/README.md`: keep §4's row 1.3 and §5's row 1.4.
  - `PROGRESS.md`: keep §5's `eval set:` line and §4's `next:` line, or
    update it.
  - `CLAUDE.md`, `pyproject.toml` and `uv.lock` merge cleanly as text; run
    `uv lock --check` and `npm run verify` after the second merge.
  - The plan predicted this overlap. The owner decides the order.

## Not checked

- **Coverage on the live film list** (q16, q20 thin? q04, q07 depublished?):
  needs live MediathekViewWeb, the owner's AC10 check (rule 3).
- **Whether criteria are ones the owner would judge by,** and each tricky
  question's difficulty criterion: the owner's content (AC10).
- **Scope channel spellings** (`ZDF`, `ARTE.DE`) against live data.
- **How the 3.3 judge will read German criteria:** not assessable yet.
- **Test files and YAML data were not mutated,** only `evalset.py`.
- **The merged §4+§5 tree** was computed with merge-tree, not built.

## Live check

- **Owed** under AC10 and B10: the owner's approval of the set is this
  intent's live check. Rule 3 also applies (coverage on the real film list).
- **When:** after the rework of this round's findings, on the final reviewed
  commit.
- **Steps**, in `C:/Users/eric/src/mediathek-assistant-wt/5-eval-questions`:
  1. Read `evals/questions.yaml` and `evals/candidates.yaml` in full.
  2. Optionally check coverage with `uv run mediathek search "<terms>"`, for
     example `"Zampern"`, `"WM 2014"`, `"Ahrtal"`, `"Terra X Ägypten"`,
     `"Mauer"`, `"Jaguar"`. Look especially at q04 and q07 (possibly
     depublished), q16 and q20 (meant to be thin), q01 and q06 (scope `ZDF`
     against "sister channels").
  3. Edit, rewrite or swap until every question is one you would ask and
     every criterion one you would judge by. To swap, copy a candidate into
     `questions.yaml` with the replaced question's id, keeping 7/7/6, the
     holdout at 2/2/1 and 4–6 English. The set has **4** English today:
     replacing one with a German candidate fails the check, your decision 3a
     said about 5, and you may want one English question in the holdout.
  4. Decide whether `c02`'s "heute-journal" criterion is acceptable under B4.
  5. Set `approved: <YYYY-MM-DD>` (or `<YYYY-MM-DD> by-agent` if an agent
     writes it on your request).
  6. Run `npm run verify`.
- **You should see:** `npm run verify` exits 0, and
  `uv run python -c "from mediathek.evalset import load_eval_set; s=load_eval_set('evals/questions.yaml'); print(s.approved, len(s.holdout()), len(s.tuning()))"`
  prints your date, then `5 15`.
- **Then** record `live_checked: <date>` with the approval, and commit both
  on the branch.

## Verified myself vs. taken on trust

**Coordinator, re-run** (in the worktree at 57b1774):
- `npm run verify` exited 0: kit tests 375/375, ruff "All checks passed!",
  "73 files already formatted", mypy "no issues found in 21 source files",
  pytest 369 passed. This matches.
- `npm run check:intent`: PASS (intent 5, feature), 12 files and 1068 lines.
  This matches.
- **S1–S9** each re-applied by byte replacement, run against the full
  `uv run pytest -q -x`, and restored by copy: **all nine SURVIVED**, as
  reported.
- **Finding 1:** unquoted `as_of: 2026-02-30` and `approved: 2026-02-30`
  give `RAW ValueError day is out of range for month`. This matches.
- **Finding 7:** `version: true` and `version: 1.0` both load. This matches.
- **Finding 6:** the loader lists English as `q06`, `q11`, `q17`, `q19`
  (4). This matches.
- `git status --short` was clean afterwards.

**Reviewer, ran itself:**
- `npm run verify` (369 passed), `check:intent` (PASS),
  `uv run pytest tests/test_evalset.py` (75 passed);
- 117 mutants of `evalset.py`, each against the full suite with
  `git diff --quiet` asserted non-zero, restored by copy (CRLF matched);
- throwaway probes for the edge cases above (`RecursionError`,
  `full_load` against `safe_load`, pydantic date leniency);
- the loader on the committed files; `git diff 3ceb222...HEAD`; both
  merge-trees; `sdlc:scan` (`sampled: no`); final `git status --short`
  empty.

**Taken on trust:** that `uv lock` downloaded only types-pyyaml (the lock
diff agrees); the channel spellings; the content's accuracy against the
live film list.
