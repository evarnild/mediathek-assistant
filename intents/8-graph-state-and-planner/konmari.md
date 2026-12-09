<!-- generated-by: mediathek-assistant/konmari@0.1.0 -->
# §8 KonMari record

outcome: kept
base: fe9c2c1

## Tidied
- 921d872 — src/mediathek/cli.py — `_describe_all(error)` replaces four copies of `"; ".join(_describe(i) for i in error.errors())` (`_search`, `_ask`, and the two in `_plan`); principle 5.
- 1c7c33f — src/mediathek/search.py, src/mediathek/state.py — `BRIEF_TERMS_MAX = 200` restated `SearchQuery.terms`' literal 200; the number now lives once as `search.TERMS_MAX` and `Brief.terms_de`/`terms_en` read it (principle 4). Mutant S-terms-max re-applied at its new home (`TERMS_MAX = 201`): still killed by `test_brief_term_limits`.

## Looked at and left
- `_plan_failed` / `_ask_failed` and `_plan_stats_line` / `_stats_line` in cli.py: alike in shape, but one formats a baseline `RunStats` (with tool calls), the other the graph's tally dict; different reasons to change.
- `state._path` beside `cli._describe`: the same dotted-path join, but the core may not import the entry layer (principle 2), and two one-liners are not worth a shared home.
- `nodes._cut`, `nodes._bound`: one-line helpers, each named and documented for a spec reason (B9 cut, the 1a unforced binding); kept.
- `make_model(..., max_tokens=None)` in baseline.py: already the shared builder; nothing duplicated.
- The planner's three partial-return dicts in `make_planner`: one shape, but each carries a different gap and tally; a helper would save little and move lines the mutant table pins.
- `prompts/planner.md`: wording pinned by tests and the review; not touched.

## Proposed refactor intents
- none
