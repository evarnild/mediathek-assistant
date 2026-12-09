<!-- generated-by: mediathek-assistant/konmari@0.1.0 -->
# §13 KonMari record

outcome: nothing to tidy
base: 2b46de2

## Tidied
- none

## Looked at and left
- `baseline.py:232` and `nodes.py:47` both fill `{channels}` with `", ".join(settings.planner_channels)` (principles 4 and 5). This is the same computation from the same input. But each is a single expression, the approved plan asks for "the same setting and join the planner uses", and the value already has one home (`Settings.planner_channels`). A shared helper would add more lines than it removes and would move the line that mutants B1 and B2 target. Left as it is; it is worth folding if a third user appears (review round 3, LOW).
- `baseline.py:116`: `SearchArgs.channel` keeps the raw `{channels}` template, and only the `create_model` subclass in `make_tools` fills it. Dropping or changing that description would break `tests/test_baseline.py:926`, which asserts `SearchArgs.model_fields[name].description == TEXTS["search.<name>"]` for `channel` too. Behaviour is held, so it was left.
- `baseline.py:233`, `field: Any`: this annotation lets mypy accept the `create_model` field tuple. Removing it is not a clean-up, and the `str | None` there is what kills mutant B8.
- `baseline.py:237`: `search()` validates with the base `SearchArgs`, not the subclass. The two validate the same way (only the description differs), so it was left.
- `search.py` (`other_channel`, the filter branch and its docstring), `cli.py:95-96` and the `config.py` comment: each is minimal and matches the names and patterns around it. Nothing is dead or duplicated.
- Test files: no test assertion may change, and there is nothing a moved symbol forces.

## Proposed refactor intents
- none
