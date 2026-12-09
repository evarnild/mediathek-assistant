<!-- generated-by: mediathek-assistant/review@0.3.0 -->
# §7 review — Guard the model settings against the provider library's per-model rules

verdict: escalate
tier: reviewed
reviewed-commit: 0163502fff0d30e0a9e835442a8c11d1950a7432
round: 1
sampled: no
run: auto
live-check: not-needed

**Why this tier.** The path table sets it: the diff edits `REVIEW-POLICY.md`,
which is Reviewed by path. `metadata.yml` also says `review_tier: reviewed`.
No CRITICAL or HIGH finding.

**Why this verdict.** No finding needs rework or a decision. `verify` is green,
`check:intent` passes, and every mutant on what the test guards
(`make_model`'s settings) is killed. The tier is Reviewed, so the verdict is
`escalate`: the owner reads the 30-line diff. An adjustment gets no KonMari.

**Sampling.** `npm run sdlc:scan -- --sample-due auto --exclude 7` printed
`nth attested auto change = 1, every 3, sampled: no`.

**Main.** `git merge-tree --write-tree main HEAD` is clean; main (6791296) is
an ancestor of HEAD.

## Passes

| # | Pass | Result |
| --- | --- | --- |
| 1 | Intent and plan match | pass. Exactly the three files the intent names (test, pass-9 entry, OUTLINE step 3.4 note), plus status and auto bookkeeping. No `src/` change, no new dependency. The pass-9 intro rewording ("This list starts empty and grows…" → "This list grows…") follows from adding the first entry, so it is in scope. |
| 2 | Type check | pass. PASS, adjustment, 3 files, 31 lines (≤5 files, ≤60 lines, no core code). |
| 3 | Behaviour against the intent's outcome | pass. The forced case builds the same payload the baseline loop sends (verified with a recording patch of `_get_request_payload`). X-topp is killed. |
| 4 | Tests prove the behaviour | pass, with L1 on a line outside the diff. 8 of 9 mutants killed; M8 survives and targets `call_model`, which the intent does not cover. |
| 5 | Conventions | pass. Dummy key, offline `_get_request_payload`; `tests/conftest.py` deletes `MEDIATHEK_`/`ANTHROPIC_` variables and changes into `tmp_path`, so no `.env` is read. |
| 6 | Numbers in prose | pass. The SDK claim reproduces offline; the library check is at `chat_models.py:2082-2124` in 1.9.0 and contains the cited 2102-2121. |
| 7 | Documentation | pass. Nothing else says pass 9 "starts empty". |
| 8 | Guardrails and hygiene | pass. No dependency, no secret (`sk-sentinel-0123456789`), lint and mypy green. |
| 9 | Repository-specific footguns | pass. The new entry is accurate, and this change complies with it. |
| 10 | Architecture | pass. Tests and docs only. |

## Type check

```
> mediathek-assistant@0.0.0 check:intent
> node scripts/check-intent.mjs

type-check: PASS (intent 7, adjustment)
  note:  3 file(s), 31 line(s) changed outside intents/.
exit: 0
```

## Findings

- **LOW L1** `src/mediathek/baseline.py:368-370` (with `tests/test_baseline.py:540-555`).
  The test re-implements the loop's `bind_tools` call instead of going through
  `_Loop.call_model`. A sampling setting added at bind time in the loop (M8:
  `temperature=0` in `call_model`'s `bind_tools`) survives with 488 passed and
  would fail live exactly as §4 did. Outside the intent's outcome ("build
  `make_model`'s request … plain and through `bind_tools(...,
  tool_choice="answer")`"), so not a defect of this change. Worth a look: a
  later intent could route the payload test through `_Loop.call_model` with
  `_create` stubbed to capture the payload. The new pass-9 entry already tells
  reviewers to look for this.
- **LOW L2** `tests/test_baseline.py:549-552`. The "plain" case sends no
  tools, while the loop's non-forced request binds them with
  `tool_choice=None`, so its payload carries `tools`. The forced payload is
  identical to the loop's. Today the library's per-model check reads only
  sampling and thinking kwargs, so this doesn't matter; binding with
  `tool_choice=None` in the plain case would mirror the loop exactly.
- **Nit:** the policy entry could also say the SDK has no `top_p`/`top_k`
  parameters (verified: `Messages.create` has none of the three).

## Mutants

Each was inserted in `src/mediathek/baseline.py` `make_model` after
`api_key=...` unless noted, after a backup copy (diff asserted non-empty), run
against the full suite, and restored by copy.

| Name | Mutation | Result | Killing test |
| --- | --- | --- | --- |
| M1 | `model_kwargs={"top_p": 0.5},` (§4's X-topp) | KILLED (4 failed) | `test_the_request_payload_is_accepted_and_carries_no_sampling_parameter[*]` |
| M2 | `temperature=0,` | KILLED (6 failed) | payload test, `test_make_model_builds_the_configured_chat_model` |
| M3 | `top_k=5,` | KILLED (4 failed) | payload test |
| M4 | `model_kwargs={"extra_body": {"temperature": 0}},` | KILLED (4 failed) | payload test (`extra_body` assertion) |
| M5 | `model_kwargs={"temperature": 0.5},` | KILLED (6 failed) | payload test, make_model test |
| M6 | `temperature=1,` | KILLED (6 failed) | payload test (`extra_body`), make_model test |
| M7 | `thinking={"type": "disabled"},` | KILLED (2 failed) | payload test `[False-strong]`, `[True-strong]` |
| M8 | `call_model` (`:369`): `temperature=0` added to `bind_tools(...)` | SURVIVED (488 passed) | none; L1 |
| M9 | `top_p=0.5 if which == "cheap" else None,` | KILLED (2 failed) | payload test `[False-cheap]`, `[True-cheap]` |

## Not checked

- Whether the Anthropic API itself (not langchain-anthropic 1.9.0) refuses
  temperature 0 for `claude-sonnet-5-5`; the OUTLINE note takes the library's
  rule as the API's. No model was called.
- Rule drift in future library versions: the test relies on the private
  `_get_request_payload` running `_assert_valid_model_configuration` (true in
  1.9.0). The test's comment names the method for whoever bumps the library.
- A `Settings` default model-name change was reasoned about, not mutated.
- The `thinking={"type": "enabled"}` branch for Sonnet 5.5.

## Live check

Not needed. No runtime path from "Live checks" rule 1 is touched (no `src/`
change), rule 2's paths are untouched, and no Not-checked item is runtime
behaviour that only a live run shows.

## Verified myself vs. taken on trust

**Coordinator, re-run** (in the worktree at 0163502):
- `npm run verify` exited 0 with pytest 488 passed. This matches.
- `npm run check:intent`: PASS, 3 files, 31 lines. This matches.
- M1 KILLED by all four `test_the_request_payload_is_accepted_and_carries_no_sampling_parameter`
  cases (`[False-strong]`, `[False-cheap]`, `[True-strong]`, `[True-cheap]`).
  This matches.
- M8 SURVIVED (488 passed). This matches.
- Both restored by copy; `git status --short` clean afterwards.

**Reviewer, ran itself (at 0163502):** `verify`, `check:intent`, `git
merge-tree` (exit 0), `git diff --stat main...HEAD -- src` (empty),
`sdlc:scan`, the offline SDK signature check (`anthropic` 2.18.0 has no
`temperature`, `top_p` or `top_k`; langchain-anthropic routes them into
`extra_body`), a read of `chat_models.py` (`_get_request_payload` calls
`_assert_valid_model_configuration` first, as `_generate`/`_stream` do), a
throwaway recording patch showing the forced payload equals the loop's, and
the nine mutants.

**Taken on trust:** that langchain-anthropic's per-model rule reflects the
live API; the §4 live-check history behind "found in §4's live check".
