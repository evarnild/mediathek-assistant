<!-- generated-by: mediathek-assistant/konmari@0.1.0 -->
# §15 KonMari record

outcome: kept
base: 9f01c128462ba70b78421ec23b53fa17a13f8fad

## Tidied
- 9b57520 — src/mediathek/answering.py — `single_verified` spelled out `state._normal` twice; it now imports `_normal` beside `_matching_cue` (principle 5). Re-ran R02 (containment to equality) and R09 (verified whitespace not normalised) on the moved line: both killed.
- 82b7242 — src/mediathek/synthesis.py — removed the verbatim copy of `baseline._line`; synthesis imports it from `baseline`, which it already imported from (principle 5).
- a68d44d — src/mediathek/synthesis.py — `_reply_problems` and `_draft_problems` differed only in schema and tool name; one `_checker(schema, tool)` builds the `check` for `ask_checked`, once per node. The problem texts are unchanged (principle 5).
- 3ecb8b2 — src/mediathek/prompts/synthesiser.md — line 7 no longer says the worker blocks carry "gaps"; they come in the separate `Gaps:` block, as the next item says. Wording only, and no test pins that line.

## Looked at and left
- `synthesis._prompt` beside `nodes.load_planner_prompt`, `nodes.load_worker_prompt` and `baseline.load_prompt`: these share a pattern but read different files. Folding them all into one loader means changing the planner's and worker's loaders, and the worker's area belongs to §16. Proposed below.
- `nodes._reply_problems` (the worker's validator) has the same shape as the new `_checker`. It is worker code (§16), and moving the planner and worker onto `ask_checked` is §18's job, so it stays.
- `answering.cue_line` and `shown_cues` compute the same lines and cut as the loop in `baseline._subtitles`. The baseline is the measured comparator, outside this change's lines, and the plan keeps it untouched. Proposed below.
- `answering.cue_line` repeats `" ".join(text.split())` (that is `baseline._line`). `answering` is core and must not import `baseline`, an agents module (principles 1, 2), so it stays.
- `[text for _, text in state.reader_gaps]` appears three times (cli.py twice, synthesis.py once). A `GraphState` property would be its home, but state.py is at the 500-line limit. Left.
- The private cross-module imports (`state._matching_cue`, `state._normal`, `baseline._line`): they follow the precedent the change already set. Making them public would rename existing helpers across their modules, which is too big for this step.
- No size ceiling moves: no budgeted file (over 500 lines) shrank, and `scripts/size-baseline.json` is `{}`.

## Proposed refactor intents
- refactor: one prompt loader (`prompt(name)`) for the baseline, planner, worker, reader and synthesiser, after §16 and §18 land.
- refactor: `baseline._subtitles` builds its lines with `answering.shown_cues` and `cue_line`, so the reader and the baseline share one rule for "the start of the subtitles" (spec I7). Needs a re-run of the baseline's tests and its eval comparison.
