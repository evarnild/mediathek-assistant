<!-- generated-by: mediathek-assistant/build-plan@0.3.0 -->
# §11 plan — The baseline's forced final answer is refused on claude-sonnet-5-5

Intent: [intent.md](intent.md)

Approved before any code exists. If the plan turns out wrong mid-execution,
stop, fix the plan, and re-approve — don't push through.

## Goal

The baseline's last call — the one §4 B8 forces when the budget or the step
limit is reached — sends a request the provider accepts on every model. On a
model the library says can be forced, nothing changes: all tools bound,
`tool_choice="answer"`. On a model that can't be forced (`claude-sonnet-5-5`,
the default), the last call binds **only the `answer` tool, unforced**, so the
one tool the model can call is the answer; a reply that doesn't call it ends in
§4's existing partial outcome. The binding is built in one function that both
the loop and the offline payload test use.

## Risks

- **The payload test builds its own binding** today
  (`tests/test_baseline.py:551`), not the loop's: a test that passes whatever
  `call_model` does (§7's open L2). The new test must go through the same
  function `call_model` uses.
- **Two homes for the model list.** The rule comes from langchain-anthropic's
  `_supports_forced_tool_choice` (`chat_models.py:1189`), imported once, in
  one helper. It is private: if a library upgrade removes or renames it, the
  import fails loudly at import time (tests and `verify` go red), which is the
  wanted failure. No copied model list.
- **Fake model name.** `tests/fakes.py:50` names the fake `fake-model`, which
  the library rule treats as forceable, so every existing loop test keeps its
  forced `"answer"` assertions (`test_baseline.py:446,457,641,666`). The new
  loop tests give the fake a non-forceable name (`claude-sonnet-5-5`) per test.
- **A text reply on the last call** is already handled: `run` returns
  `self.partial(reason)` when the forced call gives no usable answer
  (`baseline.py:430-431`). No new path, but a test proves it for the unforced
  variant.
- **Not proven offline: that the provider rejects the old request.** The live
  check's first step reproduces on `main`.
- **Stale line citations:** re-read before building.

## Verified against the codebase

Re-read on `main` at `831a732`.

- `src/mediathek/baseline.py:348-363` — `forced_reason()`: "token budget" at
  80 % or when two more calls would not fit; "step limit" at
  `baseline_max_steps - 1` calls.
- `src/mediathek/baseline.py:365-370` — `call_model` binds
  `list(self.tools.values())` with `tool_choice="answer" if forced else None`.
- `src/mediathek/baseline.py:402-431` — `run`: a forced reply whose `answer`
  call validates becomes `build_answer(..., complete=False,
  stop_reason=reason)`; otherwise `return self.partial(reason)`.
- `.venv/Lib/site-packages/langchain_anthropic/chat_models.py:1189-1199` —
  `_supports_forced_tool_choice(model: str) -> bool`: False for names starting
  `claude-fable-5-1`, `claude-fable-5-2`, `claude-mythos-5-2`,
  `claude-opus-5-5`, `claude-sonnet-5-5`.
- `tests/fakes.py:50` — `model: str = "fake-model"`; `:57-60` — `bind_tools`
  records the tool names and `tool_choice`; `:24` — the recorded call's
  `tool_choice`.
- `tests/test_baseline.py:541-556` — the payload test, parametrised over
  strong/cheap and forced, binding all tools with `tool_choice="answer"` itself.
- `tests/test_baseline.py:461-469` — a forced call that doesn't answer gives no
  groups, `stop_reason` "step limit".

## Where this goes

- **Modules touched:** `src/mediathek/baseline.py` (agents),
  `tests/test_baseline.py`.
- **New modules:** none.
- **Why there:** the defect is the agents-layer binding; the library import is
  allowed there (agents may import `langchain_*`). One helper owns "can this
  model be forced" (principle 5).
- **Budget lines:** none (`baseline.py` is 470 lines; the change adds about
  20).

## Subtasks

1. **Failing tests first** in `tests/test_baseline.py`:
   - the payload test is rewritten to go through the loop's own binding
     function (subtask 2's name), parametrised over strong/cheap × forced: for
     `claude-sonnet-5-5` forced, the payload carries no `tool_choice` of type
     `tool` or `any` and its `tools` are exactly `["answer"]`; for a forceable
     model (`claude-haiku-5-5`, the cheap default) forced, `tool_choice ==
     {"type": "tool", "name": "answer"}` and all tools are bound; unforced, all
     tools and no `tool_choice`. The sampling assertions stay.
   - a loop test with the fake named `claude-sonnet-5-5`, `baseline_max_steps=2`:
     the second call records tools `["answer"]` and `tool_choice is None`; when
     the scripted reply calls `answer` with a valid draft, the result is that
     answer with `complete=False`, `stop_reason="step limit"`; a second variant
     where the reply is text only gives the partial (no groups, same
     `stop_reason`).
   Commit them failing (the binding function doesn't exist yet: an import or
   attribute error counts), stating it in the message.
2. **The fix** in `baseline.py`:
   - `from langchain_anthropic.chat_models import _supports_forced_tool_choice`
     with a one-line comment why (the library's own rule; private, so an
     upgrade that drops it fails loudly);
   - a module function `bind_for_call(model, tools, *, forced)` returning the
     bound runnable: unforced → all tools, no `tool_choice`; forced and
     forceable → all tools, `tool_choice="answer"`; forced and not forceable →
     only the `answer` tool, no `tool_choice`. The model's name is
     `getattr(model, "model", "")` (both `ChatAnthropic` and the fake have it).
   - `call_model` uses it. Interpretation comment at the site: "§11: on a
     model that can't be forced, the last call offers only `answer`".
   `npm run verify` green.
3. **Bookkeeping:** Progress entry, `status: in-review`.

## Tests

| Behaviour | Test | Mutant it kills |
| --- | --- | --- |
| sonnet's forced call is accepted | payload test `[strong-forced]` | `tool_choice="answer"` always (the bug) |
| only `answer` offered when not forceable | payload `tools == ["answer"]`; loop test's recorded tools | all tools bound on the last call |
| forceable models unchanged | payload `[cheap-forced]`; existing loop tests' `"answer"` assertions | forcing dropped for every model |
| unforced calls unchanged | payload `[*-unforced]`; existing loop tests | only `answer` bound on every call |
| a text last reply is partial | the text-only loop variant | a retry or exception on that path |
| the rule is the library's | the helper calls `_supports_forced_tool_choice` with the model's name | name not passed (e.g. `""`), or the result negated |
| no sampling params | the existing assertions, now through the real binding | `temperature` added in the helper |

## Validation

- `npm run verify` green; `npm run check:intent` PASS.
- Live check (owed: `baseline.py` is a runtime path, and the provider's
  acceptance is only visible live):
  1. On `main` before merging (reproduction):
     `MEDIATHEK_BASELINE_MAX_STEPS=2 uv run mediathek ask "Was wurde in den
     letzten Jahren über Wölfe in Deutschland gesendet?"` — expected: `ask
     failed: model call failed: …` mentioning `tool_choice` (if it answers
     instead, tell the coordinator: the intent's premise is wrong).
  2. The same in the §11 worktree — expected: an answer, or the partial
     outcome with `stop_reason` step limit; no `ask failed`.
  3. A normal question in the worktree, default settings: answers as before.

## Assumptions I made

- The fix chosen is the intent's "likely fix" (only `answer`, unforced). The
  intent left it to the plan; the alternatives (`json_schema`, a closing
  message) change more and need a prompt change.
- The function's name is the implementer's to adjust; it stays public in
  `baseline.py` so the test can call it.
- No prompt text changes, so the tier stays the path table's.

## Progress

<!-- The implementer appends here, one entry per phase: date, commits, what
shipped, test counts, anything that diverged from the plan. Nothing above
this line is the implementer's to edit. -->

### 2026-12-09 - build

- Commits: failing tests (ImportError: no `bind_for_call`), then the fix. Both listed in the final report with hashes.
- Shipped: `bind_for_call(model, tools, *, forced)` in `baseline.py`, used by `call_model`; the library's `_supports_forced_tool_choice` imported once. Non-forceable model plus forced: only `answer` bound, no `tool_choice`. Forceable and unforced calls unchanged. The payload test now builds its binding through `bind_for_call`; two new loop tests (valid answer, text-only reply) with the fake named `claude-sonnet-5-5`.
- Tests: pytest 651 passed (verify exit 0).
- Mutants (all killed): always forced -> `test_happy_path` and the payload test; all tools on last call -> payload `[True-strong]`; forcing dropped -> `test_step_limit_forces_the_answer_on_the_last_call`; only `answer` always -> `test_happy_path`; name passed as `""` -> payload `[True-strong]`; rule negated -> `test_step_limit_forces_the_answer_on_the_last_call`; `temperature` bound on the result of `bind_tools` -> the library refuses it on sonnet (ValueError in the loop and payload tests). A first temperature mutant, `model.bind(temperature=0)` before `bind_tools`, survived: it was a no-op (`bind_tools` on a binding discards it), so it was equivalent, not a test gap.
- Divergences: none from the plan. Note: the first commit's tests held a mangled section sign (Windows default encoding in my edit script); the fix commit repairs it.
