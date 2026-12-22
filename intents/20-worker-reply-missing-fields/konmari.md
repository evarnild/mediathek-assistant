<!-- generated-by: mediathek-assistant/konmari@0.1.1 -->
# §20 KonMari record

outcome: nothing to tidy
base: 78e46dd7289a2042f6f86cfef7dd1f2342b17d37

## Tidied
- none

## Looked at and left
- `_cut_off` beside `_refusal` in nodes.py: both read `response_metadata["stop_reason"]` behind an `isinstance` check, but they answer different questions (a yes/no, and the refusal's text) and share only that lookup. A shared `stop_reason` helper would touch `_refusal`, which the planner and `ask_checked` also use, and the lines of mutants M9 to M13, to save about one line (principle 5: not the same computation).
- `WORKER_THINKING` and `THINKING_OFF` in `experiments/tagger/label.py`: the same value for the same model, but the tagger's is a per-model table for an experiment outside the package. They change for different reasons.
- `WORKER_THINKING` and `CUT_OFF`, each used once: each has one home (principle 4), beside `worker_model` and `NO_REPLY`, and the first carries the reason for the setting.
- The three cut-off lines in the worker's loop: folding them into `_reply_problems` would pass it the whole message and the settings, for no gain.
- `make_model`'s `thinking` keyword and docstring sentence in baseline.py: minimal, and the file stays at 499 lines.
- The uneven line wrap in the `WORKER_THINKING` comment: cosmetic, not worth a commit after the review.
- `test_a_cut_off_reply_from_the_real_model_class` builds its own `Message` instead of using `_message`, which only makes text replies and names the planner's model. Sharing it would edit a test file that no moved or renamed symbol forces.

## Proposed refactor intents
- none new. When §18 moves the worker onto `ask_checked`, the cut-off check has to move with it (`review.md`, "Not checked").
