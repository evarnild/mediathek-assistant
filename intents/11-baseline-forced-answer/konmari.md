<!-- generated-by: mediathek-assistant/konmari@0.1.0 -->
# §11 KonMari record

outcome: nothing to tidy
base: 90d7509

## Tidied
- none

## Looked at and left
- `bind_for_call` (`src/mediathek/baseline.py`): the only place in `src/` that binds tools or sets `tool_choice` (grep for `bind_tools` and `tool_choice`), so it duplicates nothing; it replaced `call_model`'s inline binding rather than sitting beside it. Public rather than `_`-prefixed like its neighbours `_now` and `_usage`, but the payload test imports it, as with `make_tools` and `load_prompt`.
- The explicit `tool_choice=None` on the unforced branch: the original call's argument, and review mutant M2 targets that line; left as is.
- `getattr(model, "model", "")` in `bind_for_call` and `getattr(model, "model", None)` in `run`: both read the model's name, but `run` prefers an explicit `model_name` and falls back to `settings.model_strong` for the trace label. Passing that label to `bind_for_call` instead would change which rule applies when the two differ, so it is a behaviour change, not a tidy-up.
- `sonnet(...)` (`tests/test_baseline.py`) and `scripted(...)` (`tests/fakes.py`): both build a `FakeChatModel`, but `sonnet` names the non-forceable model once for the two §11 loop tests. Folding it into `scripted` with a `model=` keyword would repeat the model name at each call site and duplicate the fake's `"fake-model"` default, for no gain.
- The private `_supports_forced_tool_choice` import and its comment: the review accepted it (pass 10) as the library rule's one home; the parenthesised import form is what the comment needs.

## Proposed refactor intents
- none
