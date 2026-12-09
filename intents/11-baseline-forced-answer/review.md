<!-- generated-by: mediathek-assistant/review@0.3.0 -->
# §11 review: the baseline's forced final answer is refused on claude-sonnet-5-5

verdict: attest
tier: attested
reviewed-commit: 896ef2702832b2be4dbe627e15cbd57a98277ab4
round: 1
sampled: no
run: auto
live-check: owed

**Summary:** The fix does what the intent and plan ask, and the tests prove
it: all 14 mutants on the changed lines are killed. Nothing needs rework.
Three LOW findings are left for the owner. The live check is owed: only a real
run shows that the provider rejects the old request and accepts the new one.

**Tier:** the path table sets it. `baseline.py` is a `src/**` path not on the
Reviewed list, and `tests/**` is Attested. `review_tier` is empty, nothing is
CRITICAL or HIGH, and no prompt changed.

## Passes

| # | Pass | Result |
| --- | --- | --- |
| 1 | Intent and plan match | pass |
| 2 | Type check | pass |
| 3 | Behaviour against the intent (fix reproduction) | pass |
| 4 | Tests prove the behaviour | pass (14/14 mutants killed) |
| 5 | Conventions | pass |
| 6 | Numbers in prose | pass |
| 7 | Documentation | findings (1, LOW) |
| 8 | Guardrails and hygiene | findings (1, LOW) |
| 9 | Repository-specific footguns | pass |
| 10 | Architecture | pass |

- **1. Intent and plan match.**
  - `bind_for_call` (`src/mediathek/baseline.py:300-313`) is the plan's
    three-way rule:
    - unforced: all tools, no `tool_choice`;
    - forced on a forceable model: all tools, `tool_choice="answer"`;
    - forced on any other model: only `answer`, no `tool_choice`.
  - `call_model` uses it (`:386`). The interpretation note is in the
    docstring rather than at the call site, a nit.
- **3. Behaviour.**
  - With the old behaviour restored (M3), the payload test `[True-strong]` and
    both new loop tests fail.
  - At HEAD, the forced Sonnet payload has `tools == ["answer"]` and no
    `tool_choice` of type `tool` or `any`. The forced Haiku payload still has
    `{"type":"tool","name":"answer"}` with all three tools.
- **The payload test goes through `call_model`'s function.**
  `tests/test_baseline.py:552` calls `bind_for_call(...)` and feeds its kwargs
  into `_get_request_payload`, which closes §7's open L2.
- **The existing forced assertions still hold.** The fake is still named
  `fake-model`, which the library treats as forceable. The `"answer"`
  assertions stay at `:447, 458, 681, 706, 719, 734, 952, 1007`. M4 and M7
  each fail 9 of them.
- **A text reply to the unforced last call is partial.**
  `test_a_text_reply_to_the_unforced_last_call_is_the_partial_outcome` asserts
  `groups == ()`, `complete is False`, `stop_reason == "step limit"` and
  exactly 2 calls.
- **10. The private import is acceptable.**
  - Taking the library's rule directly gives it one home.
  - No layer changes: the agents layer may import LangChain.
  - If an upgrade removes it, importing `mediathek.baseline` raises
    `ImportError`, so `verify` goes red. The version is pinned by `uv.lock`.
- **5, 6, 8, 9.**
  - Every test fakes the model, and the payload is built offline.
  - The prose's only number, 651 passed, reproduces.
  - No new dependency.
  - M14 (temperature on the non-forceable binding) is killed.

## Type check

```
> mediathek-assistant@0.0.0 check:intent
> node scripts/check-intent.mjs

type-check: PASS (intent 11, fix)
  note:  2 file(s), 78 line(s) changed outside intents/.
exit: 0
```

## Findings

- **LOW** history, `ae6a39a` and `e8d1059`: `ae6a39a` committed
  `src/mediathek/baseline.py.bak`, and `e8d1059` deleted it.
  - It is byte-identical to `baseline.py` at `dbddec5`, with no secret and no
    data.
  - A `--no-ff` merge keeps the add-then-remove pair in history. That's
    harmless; removing it means rewriting the branch, which is the owner's
    call.
  - Worth a look.
- **LOW** history, `35cddef`: that commit's `tests/test_baseline.py` isn't
  valid UTF-8 (a cp1252 `§`, byte `0xA7` at offset 21294).
  - `dbddec5` repairs it, and the commit is red by design anyway
    (`ImportError`).
  - Worth a look.
- **LOW** `.env.example:31`: still says "the last one is forced to answer". On
  the default Sonnet model, the last call now only offers `answer`.
  - `.env.example` is a Reviewed path, so editing it would raise this change's
    tier. Better left for a later docs touch.
  - Worth a look.

No finding needs rework.

## Mutants

All 14 target `src/mediathek/baseline.py`. Each was applied byte-level with
CRLF kept, guarded by "matches once" and a non-zero `git diff --quiet`, run
against the full suite, and restored by copy.

| # | Line | Mutation | Result | Killing tests (first few) |
| --- | --- | --- | --- | --- |
| M1 | 308 | `if not forced:` → `if False:` | killed (12) | `test_happy_path`, payload `[False-*]`, `test_step_limit_of_two` |
| M2 | 309 | unforced `tool_choice=None` → `"answer"` | killed (12) | `test_happy_path`, payload `[False-*]` |
| M3 | 310 | rule → `True` (the original bug) | killed (3) | payload `[True-strong]`, both new loop tests |
| M4 | 310 | rule → `False` | killed (9) | `test_step_limit_forces_the_answer_on_the_last_call`, payload `[True-cheap]` |
| M5 | 310 | rule negated | killed (12) | payload `[True-*]`, both new loop tests |
| M6 | 310 | model name `""` | killed (3) | payload `[True-strong]`, both new loop tests |
| M7 | 311 | forceable branch `tool_choice=None` | killed (9) | `test_step_limit_forces_the_answer_on_the_last_call`, payload `[True-cheap]` |
| M8 | 312 | non-forceable branch binds all tools | killed (3) | payload `[True-strong]`, both new loop tests |
| M9 | 312 | non-forceable adds `tool_choice="answer"` | killed (2) | payload `[True-strong]`, `test_a_model_that_cannot_be_forced_…` |
| M10 | 312 | filter `!= "answer"` | killed (3) | payload `[True-strong]`, both new loop tests |
| M11 | 386 | `call_model` passes `forced=False` | killed (10) | `test_step_limit_forces_…`, both new loop tests |
| M12 | 386 | `call_model` passes `forced=True` | killed (10) | `test_happy_path`, `test_step_limit_of_two` |
| M13 | 312 | non-forceable adds `tool_choice="any"` | killed (2) | payload `[True-strong]`, `test_a_model_that_cannot_be_forced_…` |
| M14 | 312 | `.bind(temperature=0)` on the non-forceable binding | killed (1) | payload `[True-strong]` |

No mutant survived. The implementer's equivalent "`bind(temperature=0)`
before `bind_tools`" mutant wasn't repeated: `bind_tools` discards it.

## Not checked

- Whether the provider actually rejects the old forced request on
  `claude-sonnet-5-5`. This is the intent's premise; live-check step 1.
- Whether the provider accepts the new last call, whose history holds
  `tool_use` blocks for `search` and `subtitles` while only `answer` is
  defined. Live-check rule 3.
- What Sonnet does on the unforced last call. Live only.
- The failing-test commit `35cddef` itself wasn't run. M3 is the "fails before
  the fix" proof.
- The token-budget trigger on Sonnet, which is covered only through the
  step-limit trigger. Both go through `forced_reason()` → `call_model`.

## Live check

The live check is owed under rule 1 (`baseline.py` is a runtime path) and
rule 3 (the provider's acceptance shows only live). It costs a few cents and
needs `ANTHROPIC_API_KEY` in `.env`.

1. **Reproduce on `main`,** in the main checkout
   `C:/Users/eric/src/mediathek-assistant`:
   `MEDIATHEK_BASELINE_MAX_STEPS=2 uv run mediathek ask "Was wurde in den
   letzten Jahren über Wölfe in Deutschland gesendet?"`
   - You should see `ask failed: model call failed: BadRequestError: …`
     mentioning `tool_choice`.
   - If it answers instead, stop and tell the coordinator: the intent's
     premise is wrong.
2. **The same command in the worktree**
   `C:/Users/eric/src/mediathek-assistant-wt/11-baseline-forced-answer`.
   - You should see no `ask failed`. Either a sourced answer marked
     incomplete, with `stop_reason` "step limit", or the partial outcome with
     no groups and the same `stop_reason`.
3. **A normal question in the worktree, default settings:**
   `uv run mediathek ask "Welche Dokumentationen über Wölfe gibt es in der
   ARD-Mediathek?"`
   - You should see a complete answer as before, and no `ask failed`.

## Verified myself vs. taken on trust

- **Verified myself (reviewer):**
  - `npm run verify` exit 0, 651 passed; `npm run check:intent` PASS.
  - `git diff main...HEAD` in full.
  - The `.bak` blob, identical to `dbddec5`'s `baseline.py`.
  - `35cddef`'s invalid UTF-8.
  - The library rule at `chat_models.py:1189-1199`.
  - The fake's name and the forced assertions.
  - The 14 mutants.
  - `sdlc:scan --sample-due auto --exclude 11`, which gives `sampled: no`.
  - `git status --short` clean afterwards, and nothing pushed.
- **Coordinator, re-run:**
  - `npm run verify` in the worktree: exit 0. mypy "no issues found in 35
    source files", `651 passed`. This matches.
  - `npm run check:intent`: `type-check: PASS (intent 11, fix)`, 2 files and
    78 lines outside `intents/`. This matches.
  - No mutant survived, and the rework claimed none, so there were none to
    re-run.
- **Taken on trust:**
  - that the provider returns HTTP 400 for a forced `tool_choice` on Sonnet
    (live-check step 1);
  - that `uv.lock` pins langchain-anthropic 1.9.x.

## KonMari check

KonMari base `90d7509`; record `b012c0e`, `outcome: nothing to tidy`. No tidy-up commit, so no code changed after this review.

- **Coordinator, re-run:** `npm run verify` exit 0 at `b012c0e`: ruff all checks passed, mypy no issues in 35 source files, 651 passed (same as the review). No lint warnings.
- **Coordinator, re-run:** `npm run check:intent`: the only error is the owed live check, as at the review.
- **Coordinator, re-run:** `git diff --stat 90d7509..HEAD` shows only `konmari.md` (18 lines). No killed mutant's target file changed, so none is re-applied; no size ceiling moved.
- **Reviewer's read:** not delegated; there are no KonMari tidy-up commits to read (the record commit holds only `konmari.md`).
