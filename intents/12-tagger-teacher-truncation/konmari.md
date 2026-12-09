<!-- generated-by: mediathek-assistant/konmari@0.1.0 -->
# §12 KonMari record

outcome: kept
base: 5ab18bb

## Tidied
- f13ea99 — experiments/tagger/label.py — the review's nit: the cut-off and schema-failure branches of `label_run` each wrote `append_jsonl(dropped_path, {**meta, "raw": reply.text})`; they now sit under one `if label is None:`, raise their own counter and share one write (principle 5). Killed mutants on the moved lines re-applied, full suite each, restored by copy: M24/S10 (cut-off line without raw, 1 failed), S9/M23 (cut_off counter not incremented, 3 failed), S19 (cut-off branch skipped, 3 failed), M25 (cut-off also counted as schema failure, 2 failed); all still killed. `npm run verify` exit 0, 660 passed, ruff clean.

## Looked at and left
- `is_cut_off` and `thinking_off`: one job each, no existing helper computes the same; left.
- `types_` and the positional `Reply(...)` in `anthropic_teacher`: read clearly and match the dataclass order; left.
- The three inline `boom` teachers in the new tests: the file already defines its never-called teacher inline (lines 131, 603), so the new ones match their neighbours; a shared fixture would touch older tests too.
- `run_kwargs` in the tests: the older tests build the same dict inline with other paths; folding them would edit tests outside this change.
- README.md and HANDOVER.md lines: no duplication beyond the README's table cell and open point 2 describing the same rule at two levels of detail, which each place needs.

## Proposed refactor intents
- none
