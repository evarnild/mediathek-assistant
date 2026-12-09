<!-- generated-by: mediathek-assistant/review@0.3.0 -->
# §12 review: The tagger's teacher spends its output cap on something other than text

verdict: escalate
tier: reviewed
reviewed-commit: 399bc41b27a03c24e00791462e22234148e11ac1
round: 2
sampled: no
run: auto
live-check: owed

**Tier.** The path table gives attested (`experiments/**` is unlisted code,
plus a tests change); `review_tier` is empty. Round 1's two HIGH findings
raised it to **reviewed** (policy input 3), and nothing lowers a tier. No
finding needs rework, so the verdict is `escalate`: the owner reads the diff.

**Since round 1:** `git diff --stat dbe33a4 HEAD` changes only
`tests/test_tagger_experiment.py` (+27), `plan.md` (Progress, below the
marker), `metadata.yml` and `review.md`. `label.py`, README and HANDOVER are
byte-for-byte as reviewed in round 1.

## Passes
| # | Pass | Result |
| --- | --- | --- |
| 1 | Intent and plan match | pass. Subtasks 1–4; the new commit adds only the two tests round 1 asked for and a Progress entry. |
| 2 | Type check | pass. The only error is the owed live check, the owner's to clear. |
| 3 | Behaviour against the intent's reproduction | pass |
| 4 | Tests prove the behaviour | pass. 23 mutants, 22 killed; S18 survives, equivalent on every reachable call. M14 and M20 now killed. |
| 5 | Conventions | pass. Every model call faked; no network. |
| 6 | Numbers in prose | pass. Progress says 660 tests; 660 passed. The owner's probe numbers taken on trust. |
| 7 | Documentation | pass. README step 3 and open point 2 and the HANDOVER line match the code. |
| 8 | Guardrails and hygiene | pass. No new dependency, no secret (`test-key-not-real` only), no model text to a shell, SQL or HTML, no lint cap changed. |
| 9 | Repository footguns | pass. `test_request_sends_thinking_and_no_sampling_params` asserts `thinking`, `max_tokens=120` and no `temperature`/`top_p`/`top_k` for both models. |
| 10 | Architecture | pass. Contained in `experiments/tagger/`. Round 1's nit (duplicated `append_jsonl`) stands. |

## Type check
```
type-check: FAIL (intent 12, fix)
  error: A live check is owed and not recorded. Do the steps in intents/12-tagger-teacher-truncation/review.md → ## Live check, then set live_checked: <date> in intents/12-tagger-teacher-truncation/metadata.yml.
  note:  4 file(s), 294 line(s) changed outside intents/.
exit: 1
```
The only error is the owed live check, not a rework finding.

## Findings
- **HIGH (round 1) `label.py:144`, M14: RESOLVED.**
  `test_a_valid_label_at_max_tokens_is_labelled_not_cut_off` asserts
  `labelled == 1`, `cut_off == 0`, `cut_off is False` on the record and an
  empty dropped file; M14 killed (1 failed, exactly that test).
- **HIGH (round 1) `label.py:84`, M20: RESOLVED.**
  `test_a_legacy_line_with_text_at_the_cap_is_not_retried` (legacy line,
  `output_tokens` 120, `raw` `{"topics": [`, teacher raises if called) asserts
  `skipped_already_done == 1`; M20 killed (1 failed, exactly that test).
- **LOW (round 1) `label.py:63-71`:** `main` raises ValueError for an
  unknown model; unchanged, acceptable, pinned by
  `test_run_refuses_a_model_without_a_thinking_switch_before_any_call`.
- **LOW (round 1) `label.py:83`, M21 equivalent:** unchanged, no action.
- **LOW (new) `label.py:126`:** S18 (`is_cut_off(r, MAX_OUTPUT_TOKENS)`
  instead of the `max_output_tokens` argument) survives, equivalent on every
  reachable call: the parameter predates §12, its only caller (`main`,
  `:297`) never passes it, and no test passes a non-default value. Worth a
  look; no rework.

## Mutants
One exact byte replacement each (asserted once, `git diff --quiet` non-zero),
full suite (660), restored by copy and asserted byte-identical.

| Mutant | Line | Result | Killing tests |
| --- | --- | --- | --- |
| **M14** cut_off ignores parse | :144 | **killed** | test_a_valid_label_at_max_tokens_is_labelled_not_cut_off |
| **M20** legacy empty-raw condition removed | :84 | **killed** | test_a_legacy_line_with_text_at_the_cap_is_not_retried |
| S1 explicit cut_off read as False | :81 | killed | test_repeated_cut_offs_all_count_and_the_latest_line_decides, test_rerun_retries_cut_off_and_legacy_but_not_schema_failures |
| S2 `>=` to `>` on the cap | :85 | killed | test_rerun_retries… |
| S3 first dropped line decides | :125 | killed | test_repeated_cut_offs… |
| S4 no retry | :127 | killed | test_repeated_cut_offs…, test_rerun_retries… |
| S5 `used` sums labels only | :128 | killed | test_budget_is_cumulative_across_reruns, … |
| S6 was_cut always False | :144 | killed | test_cut_off_reply_is_told_apart_from_a_schema_failure, … |
| S7 stop_reason not written | :151 | killed | test_labelled_records_carry_stop_reason_and_blocks, … |
| S8 blocks not written | :152 | killed | test_labelled_records_carry_stop_reason_and_blocks, … |
| S9 cut_off counter not incremented | :156 | killed | test_cut_off_reply…, … |
| S10 cut-off line without raw | :157 | killed | test_cut_off_reply… |
| S11 report cut_off always 0 | :171 | killed | test_cut_off_reply…, … |
| S12 thinking not sent | :195 | killed | test_request_sends_thinking_and_no_sampling_params[haiku, sonnet] |
| S13 Haiku gets between_tools | :58 | killed | test_thinking_off_per_model, … |
| S21 Sonnet gets disabled | :59 | killed | test_thinking_off_per_model, … |
| S14 unknown-model guard off | :65 | killed | test_run_refuses_a_model_without_a_thinking_switch_before_any_call |
| S15 silent default (`THINKING_OFF.get`) | :185 | killed | test_run_refuses_a_model_without_a_thinking_switch_before_any_call |
| S16 block types empty | :199 | killed | test_request_sends_thinking… |
| S17 stop_reason not read | :205 | killed | test_request_sends_thinking… |
| S19 cut-off branch skipped | :155 | killed | test_cut_off_reply…, … |
| S20 cut_off field always False | :153 | killed | test_cut_off_reply…, … |
| S18 retry cap a constant | :126 | survived, equivalent | none (LOW above) |

**For a rework to kill:** none.

## Not checked
- Whether the API accepts `{"type": "disabled"}` on claude-haiku-5-5 and
  `{"type": "between_tools"}` on claude-sonnet-5-5, and whether replies then
  arrive as text within 120 tokens. Live only.
- The owner's probe numbers; the real `dropped.jsonl` lines (judged from the
  code that wrote them in round 1).
- Main's `label.py` against the branch tests not re-run (round 1: 12 failed).
- The branch is behind `main` by §11 (`efc7ab3`), which touched only
  `baseline.py`, `tests/test_baseline.py` and `intents/11-*`; no overlap,
  verify not run on the merged result.

## Live check
- **Why it is owed:** rule 3, real model and API behaviour: whether each
  model accepts its thinking switch and replies then arrive as text within
  the cap.
- **CLI:** `run` takes `--input`, `--labels`, `--dropped`, `--token-budget`
  and `--model`; `label_report.json` is written next to `--labels`; the
  worktree has no `.env`, so the steps source the main checkout's.
- **Before you start:** read `tokens_used` in
  `C:/Users/eric/src/mediathek-assistant/data/tagger/label_report.json`
  (about 19,179). Call it T.
- **Step 1 (Haiku, on the probe's own files):**
  ```
  cd /c/Users/eric/src/mediathek-assistant-wt/12-tagger-teacher-truncation && set -a && . /c/Users/eric/src/mediathek-assistant/.env && set +a && uv run --with anthropic python -m experiments.tagger.label run --input C:/Users/eric/src/mediathek-assistant/data/tagger/descriptions.jsonl --labels C:/Users/eric/src/mediathek-assistant/data/tagger/labels.jsonl --dropped C:/Users/eric/src/mediathek-assistant/data/tagger/dropped.jsonl --token-budget <T+20000> --model claude-haiku-5-5
  ```
  Expect: no 400; `cut_off` 0 or near it and `labelled` well above 38 % of
  the calls made; new lines with `stop_reason` "end_turn" and `blocks`
  ["text"] (no "thinking" block, or one with text after it); the probe's old
  dropped lines still present; each of the 8 old cut-off ids labelled or
  dropped again with a new line. Overwrites the main checkout's
  `data/tagger/label_report.json`.
- **Step 2 (Sonnet, scratch output files):**
  ```
  cd /c/Users/eric/src/mediathek-assistant-wt/12-tagger-teacher-truncation && set -a && . /c/Users/eric/src/mediathek-assistant/.env && set +a && uv run --with anthropic python -m experiments.tagger.label run --input C:/Users/eric/src/mediathek-assistant/data/tagger/descriptions.jsonl --labels C:/Users/eric/src/mediathek-assistant/data/tagger/check12/labels.jsonl --dropped C:/Users/eric/src/mediathek-assistant/data/tagger/check12/dropped.jsonl --token-budget 5000 --model claude-sonnet-5-5
  ```
  About 3 calls. Expect no 400 for `between_tools`, text replies with
  `stop_reason` "end_turn".
- **Step 3 (unknown model, free):** step 1's command with `--model
  claude-opus-5-5`. Expect exit code 1, last line `ValueError: no known way
  to turn thinking off for claude-opus-5-5; teachers that work:
  claude-haiku-5-5, claude-sonnet-5-5 (…)`, and no new lines in either file.
- **If step 1 or 2 returns a 400,** the THINKING_OFF table is wrong: stop
  and re-plan.

## Verified myself vs. taken on trust
- **Verified myself (reviewer, round 2), at 399bc41:** `npm run verify` exit
  0, 660 passed; `npm run check:intent` exit 1, only the owed live check;
  `sdlc:scan --sample-due auto --exclude 12` → `sampled: no`; `git diff
  --stat dbe33a4 HEAD`; the 23-mutant harness; the callers of
  `max_output_tokens` and `is_cut_off`; `main`'s CLI arguments and
  `append_jsonl`'s `mkdir(parents=True)`; nothing pushed; `git status
  --short` empty at the end.
- **Coordinator, re-run:** `npm run verify` exit 0 at 399bc41: ruff all
  checks passed, mypy no issues in 35 source files, 660 passed. Matches.
- **Coordinator, re-run:** `npm run check:intent`: only the owed live check
  (4 files, 294 lines). Matches.
- **Coordinator, re-run mutants** (full suite, restored by copy, asserted
  byte-identical, `git status --short` clean after): M14 KILLED (1 failed)
  by test_a_valid_label_at_max_tokens_is_labelled_not_cut_off; M20 KILLED
  (1 failed) by test_a_legacy_line_with_text_at_the_cap_is_not_retried; S18
  SURVIVED (660 passed). Matches.
- **Taken on trust:** the claude-api reference's per-model thinking facts;
  the owner's probe numbers; round 1's pre-fix run.

Nit, carried: `label.py:157` and `:160` repeat `append_jsonl(dropped_path,
{**meta, "raw": reply.text})`.

## KonMari check

KonMari base `5ab18bb`; record `fcd199b`, `outcome: kept`. Tidied: `f13ea99`
(the cut-off and schema-failure branches share one `if label is None:` with
one dropped-line write).

- **Coordinator, re-run:** `npm run verify` exit 0 at `fcd199b`: ruff all
  checks passed, mypy no issues in 35 source files, 660 passed (same as the
  review).
- **Coordinator, re-run:** `npm run check:intent`: only the owed live check.
- **Coordinator, re-run mutants on the moved lines** (full suite each,
  restored by copy, `git status --short` clean after): M24 (dropped line
  without `raw`) KILLED by test_label_run_drops_failures_and_counts and
  test_cut_off_reply_is_told_apart_from_a_schema_failure; S9 (`cut_off` not
  raised) KILLED (3 failed); S19 (`if False:` for the cut-off branch) KILLED
  (3 failed); M25 (cut-off also counted as dropped) KILLED (2 failed). All
  still killed.
- **Coordinator, re-run:** `git merge-tree --write-tree main HEAD` exit 0:
  merges cleanly with `main` (`efc7ab3`).
- **Reviewer's read** of `5ab18bb..HEAD`: keep. Within reach (label_run's
  branch only); no behaviour change (`was_cut` implies `label is None`, so
  counters, the single write and its contents are unchanged, and a
  max_tokens reply that parses is still labelled); no test, dependency or
  suppression change; serves principle 5; `konmari.md` lists exactly
  `f13ea99`.

# Round 1 (history)

- verdict: rework
- tier: reviewed
- reviewed-commit: dbe33a4a578ac29020a066384f14836a8410b03b
- round: 1
- sampled: no
- run: auto
- live-check: owed

**Tier.** The path table gives attested (`experiments/**` is not listed:
unlisted code plus a tests change); `review_tier` is empty. The two HIGH
findings raise it to **reviewed** (policy input 3).

## Passes
| # | Pass | Result |
| --- | --- | --- |
| 1 | Intent and plan match | pass. The diff covers exactly subtasks 1–4; the two divergences are judged under Findings. |
| 2 | Type check | pass (PASS) |
| 3 | Behaviour against the intent's reproduction | pass |
| 4 | Tests prove the behaviour | findings (2). 27 mutants: 24 killed, 2 real survivors, 1 equivalent. |
| 5 | Conventions | pass. Every model call in the tests is faked; no network. |
| 6 | Numbers in prose | pass, two taken on trust (below) |
| 7 | Documentation | pass |
| 8 | Guardrails and hygiene | pass. No new dependency, no secret; no model text reaches a shell, SQL or HTML. |
| 9 | Repository footguns | pass. An offline payload test checks the request: no temperature, top_p or top_k, and `thinking` per model. |
| 10 | Architecture | pass. Contained in `experiments/tagger/`. One duplicated line (nit, end). |

## Type check
```
type-check: PASS (intent 12, fix)
  note:  4 file(s), 267 line(s) changed outside intents/.
exit: 0
```

## Findings
- **HIGH** `experiments/tagger/label.py:144`: no test proves the parse
  condition in `was_cut = label is None and reply.stop_reason ==
  "max_tokens"`. Mutant M14 (`was_cut = reply.stop_reason == "max_tokens"`)
  survives the full suite; under it a reply that hits max_tokens but still
  parses is dropped and re-paid instead of labelled. The divergence itself is
  right: a reply that parses is the teacher's complete answer, and the
  intent retries cut-offs because they "say nothing about the item"; the
  plan's "cut off when `stop_reason == max_tokens`" was written about replies
  with no text.
  Needs rework: add a test in `tests/test_tagger_experiment.py` where
  `fake_teacher([GOOD], stop_reason="max_tokens")` yields a labelled record
  with `cut_off` False, the report shows `cut_off == 0` and `labelled == 1`,
  and the dropped file stays empty. It must kill M14.
- **HIGH** `experiments/tagger/label.py:84`: no test proves the legacy rule's
  empty-`raw` condition. Mutant M20 (`and not line.get("raw")` deleted)
  survives. Without it, a legacy schema failure whose text reached 120 tokens
  would be retried: the "sampling until it passes" the intent's Decision
  forbids; the intent defines the legacy rule as empty `raw` and
  `output_tokens` at the cap.
  Needs rework: add a test with a legacy dropped line `{"id": "id1",
  "model": "m", "input_tokens": 100, "output_tokens": 120, "raw":
  "{\"topics\": ["}`, no `stop_reason`, and a teacher that raises if called;
  expect `skipped_already_done == 1`. It must kill M20.
- **LOW** `experiments/tagger/label.py:63-71`, `:299`: acceptable divergence,
  no action. With `--model claude-opus-5-5`, `main` raises ValueError instead
  of returning non-zero. Run offline with scratch files: exit code 1 before
  any client is built or call made, last line `ValueError: no known way to
  turn thinking off for claude-opus-5-5; teachers that work:
  claude-haiku-5-5, claude-sonnet-5-5 (add the model to THINKING_OFF once its
  API reference says how)`. Clear enough for an experiment script.
- **LOW** `experiments/tagger/label.py:83`: mutant M21 (`"stop_reason" not in
  line` removed) is equivalent, no action. Every line the new code writes
  carries `cut_off` and returns at `:80`; every line written on main carries
  neither `cut_off` nor `stop_reason`.

**The legacy rule matches the probe's real lines**, reasoned from `git show
main:experiments/tagger/label.py` without reading `data/`: a dropped line on
main is `{**meta, "raw": reply.text}`, meta holding id, model, input_tokens,
output_tokens and latency_s; a reply with no text block wrote `raw: ""` and
`output_tokens: 120`. `is_cut_off` is True for exactly that combination.

**THINKING_OFF sends exactly the plan's forms.** Haiku `{"type":
"disabled"}`, Sonnet `{"type": "between_tools"}`, each a fresh dict copy; no
effort, display or other field; the offline payload test asserts the full
dict for both. The comment at `label.py:52-56` cites the claude-api
reference's "Thinking & Effort" table. The installed SDK (anthropic 2.18.0)
defines `ThinkingConfigBetweenToolsParam` with only `type`, in the non-beta
union: it agrees with the shape but does not prove the API accepts it per
model.

## Mutants
Full pytest suite each; each guarded by `git diff --quiet` non-zero.

| Mutant | Line | Result | Killing tests |
| --- | --- | --- | --- |
| M1 cut_off always false | :144 | killed | test_cut_off_reply_is_told_apart_from_a_schema_failure, … |
| M2 done keeps every dropped id | :127 | killed | test_rerun_retries_cut_off_and_legacy_but_not_schema_failures, … |
| M3 done excludes every dropped id | :127 | killed | test_a_legacy_line_below_the_cap_is_not_retried, … |
| M4 legacy rule removed | :82 | killed | test_rerun_retries… |
| M5 `>=` to `>` on the cap | :85 | killed | test_rerun_retries… |
| M6 used sums only the latest line per id | :128 | killed | test_repeated_cut_offs_all_count_and_the_latest_line_decides |
| M7 Haiku gets between_tools | :58 | killed | test_thinking_off_per_model, test_request_sends_thinking_and_no_sampling_params[haiku] |
| M8 thinking not sent | :195 | killed | test_request_sends_thinking…[haiku, sonnet] |
| M9 unknown model not refused | :65,:71 | killed | test_thinking_off_per_model, test_run_refuses_a_model_without_a_thinking_switch_before_any_call |
| M10a stop_reason not written | :151 | killed | test_cut_off_reply…, test_labelled_records_carry_stop_reason_and_blocks |
| M10b blocks not written | :152 | killed | same |
| M11 temperature=0 added | :195 | killed | test_anthropic_teacher_reads_key_through_settings, test_request_sends_thinking… |
| M12 Sonnet gets disabled | :59 | killed | test_thinking_off_per_model, test_request_sends_thinking…[sonnet] |
| M13 first dropped line decides | :125 | killed | test_repeated_cut_offs… |
| **M14 cut_off ignores parse** | **:144** | **SURVIVED** | none (finding 1) |
| M15 block types not extracted | :199 | killed | test_request_sends_thinking… |
| M16 stop_reason not read | :205 | killed | test_request_sends_thinking… |
| M17 report cut_off always 0 | :171 | killed | test_cut_off_reply…, … |
| M18 cut_off not written | :153 | killed | same three |
| M19 explicit cut_off key ignored | :80 | killed | test_rerun_retries…, test_repeated_cut_offs… |
| **M20 legacy empty-raw condition removed** | **:84** | **SURVIVED** | none (finding 2) |
| M21 legacy no-stop_reason condition removed | :83 | survived, equivalent | finding 4 |
| M22 thinking_off resolved lazily | :185 | killed | test_run_refuses_a_model_without_a_thinking_switch_before_any_call |
| M23 cut_off counter not incremented | :156 | killed | test_cut_off_reply…, … |
| M24 cut-off line without raw | :157 | killed | test_cut_off_reply… |
| M25 cut-off also counted as schema failure | :156 | killed | test_cut_off_reply…, test_rerun_retries… |
| M26 legacy cap a constant, not the argument | :85 | killed | test_rerun_retries… |

The rework is expected to kill **M14** and **M20**.

**The fix carries a test that failed before it:** main's `label.py` against
HEAD's tests gives 12 of 73 tagger tests failing, every new §12 test among
them (restored by copy).

## Not checked
- Whether the API accepts the off switches (`disabled` on claude-haiku-5-5,
  `between_tools` on claude-sonnet-5-5) and whether replies then arrive as
  text within 120 tokens. Live only; the facts are the plan's citation of the
  claude-api reference, taken on trust.
- The owner's numbers (8 of 13, 19,179 tokens); `data/` not read.
- The real `dropped.jsonl` lines; the legacy rule was judged from the code
  that wrote them.

## Live check
- **Why it is owed:** rule 3, real model and API behaviour: whether each
  model accepts its thinking switch and replies then arrive as text.
- **Before you start:** read `tokens_used` in
  `C:/Users/eric/src/mediathek-assistant/data/tagger/label_report.json` (the
  probe's spend, about 19,179). Call it T.
- **Step 1 (Haiku, on the probe's own files, so the 8 cut-off items are retried):**
  ```
  cd /c/Users/eric/src/mediathek-assistant-wt/12-tagger-teacher-truncation && set -a && . /c/Users/eric/src/mediathek-assistant/.env && set +a && uv run --with anthropic python -m experiments.tagger.label run --input C:/Users/eric/src/mediathek-assistant/data/tagger/descriptions.jsonl --labels C:/Users/eric/src/mediathek-assistant/data/tagger/labels.jsonl --dropped C:/Users/eric/src/mediathek-assistant/data/tagger/dropped.jsonl --token-budget <T+20000> --model claude-haiku-5-5
  ```
  Expect: no 400; in the printed report `cut_off` 0 or near it and
  `labelled` well above 38 % of the calls made; new lines with
  `stop_reason` "end_turn" and `blocks` ["text"] (no "thinking" block, or one
  with text after it); the probe's old dropped lines still present, and the 8
  old cut-off ids now in labels.jsonl or dropped again with a new line.
- **Step 2 (Sonnet, on scratch output files):**
  ```
  cd /c/Users/eric/src/mediathek-assistant-wt/12-tagger-teacher-truncation && set -a && . /c/Users/eric/src/mediathek-assistant/.env && set +a && uv run --with anthropic python -m experiments.tagger.label run --input C:/Users/eric/src/mediathek-assistant/data/tagger/descriptions.jsonl --labels C:/Users/eric/src/mediathek-assistant/data/tagger/check12/labels.jsonl --dropped C:/Users/eric/src/mediathek-assistant/data/tagger/check12/dropped.jsonl --token-budget 5000 --model claude-sonnet-5-5
  ```
  About 3 calls. Expect no 400 for `between_tools`, and text replies with
  `stop_reason` "end_turn".
- **Step 3 (unknown model, free):** step 1's command with `--model
  claude-opus-5-5`. Expect exit code 1 with the ValueError message of
  finding 3 as the last line, and no new lines in either file.
- **If step 1 or 2 returns a 400**, the plan's THINKING_OFF table is wrong:
  stop and re-plan, as the plan's Assumptions say.

## Verified myself vs. taken on trust
- **Verified myself (reviewer):**
  - `npm run verify` exit 0, 658 passed; `npm run check:intent` PASS.
  - `npm run sdlc:scan -- --sample-due auto --exclude 12`: nth attested
    auto change = 2, every 3, `sampled: no`.
  - The 27-mutant harness (outside the repo, backup and restore by copy,
    change asserted, full suite each).
  - Main's `label.py` against HEAD's tests: 12 failed.
  - The offline `run --model claude-opus-5-5` with scratch files: exit 1,
    message as quoted, nothing built or called.
  - The anthropic 2.18.0 `ThinkingConfig*` types in the venv.
  - `git status --short` empty at the end; nothing pushed.
- **Coordinator, re-run:** `npm run verify` exit 0 at dbe33a4: ruff all
  checks passed, mypy no issues in 35 source files, 658 passed. Matches.
- **Coordinator, re-run:** `npm run check:intent`: PASS (intent 12, fix),
  4 files, 267 lines outside intents/. Matches.
- **Coordinator, re-run mutants** (full suite each, restored by copy and
  asserted byte-identical, `git status --short` clean after): M14 SURVIVED
  (658 passed), M20 SURVIVED (658 passed), M21 SURVIVED (658 passed).
  Matches.
- **Taken on trust:** the claude-api reference's per-model thinking facts;
  the owner's probe numbers.

Nit: `label.py:157` and `:160` repeat `append_jsonl(dropped_path, {**meta,
"raw": reply.text})`; one append under `if label is None` would do.
