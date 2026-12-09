<!-- generated-by: mediathek-assistant/konmari@0.1.0 -->
# §5 KonMari record

outcome: discarded
reason: the KonMari read found a behaviour change in 3a3f01f — `_format`'s `if label` drops the prefix for a question with `id: ""` (`": id: …"` became `"id: …"`), which the record's "only output difference" sentence missed
base: 6d4bd24

## Tidied
- aae3792 — `src/mediathek/evalset.py` — the two copies of the `datetime` guard in `_iso_date` and `_approved` (same check, same message) become one helper, `_not_a_datetime`, called from both (principle 5). S5 and S7 now mean "remove the `_not_a_datetime(value)` call" in `_iso_date` (`:59`) and in `_approved` (`:81`); both re-applied, both killed.
- 3a3f01f — `src/mediathek/evalset.py` — `_header_problems` folded into `_format(error, label=None)`: both turned a `ValidationError` into `<field>: <msg>` lines, one with a label prefix. `_header_problems` (defined after its caller, unlike its neighbours) is gone. The only output difference is an empty `loc` without a label (`msg` instead of `: msg`), which the header cannot produce: `EvalSet` has no model validator and is validated from a dict. Round 1's killed `_format` mutants (label dropped, field dropped, `loc[0]` only, header problems dropped, question label dropped) re-applied in the new form: all killed.

## Reverted
- a405895 — revert of 3a3f01f
- 4647211 — revert of aae3792

## Looked at and left
- `_mix_problems`'s `HOLDOUT_TOTAL` check (round 1 nit): redundant for pass or fail, but removing it drops the `holdout: expected 5, found N` line from the problem list for a 4- or 6-holdout file, which B7's "every problem listed" output shows. It is also the target of round 1's killed `HOLDOUT_TOTAL` ±1 mutants. Not a behaviour-free tidy-up.
- `cli._describe` against `evalset._format`: the same `<loc>: <msg>` computation. `cli` (entry) could import from `evalset` (adapter), but an eval-set module is not the home for a settings-error formatter, and the core has no module for it yet. Proposed below.
- Test helpers in `tests/test_evalset.py`: about eight tests repeat `path = tmp_path / "x.yaml"; path.write_text(...)`. A `write_text` helper would fold them, but it touches many test bodies for little gain, and the KonMari brief keeps test edits to what a moved symbol forces.
- `_not_bool_or_float` sits between `_iso_date` and the `IsoDate` alias that uses it: an ordering quirk, left (churn without gain).
- The docs lines (`CLAUDE.md`, `docs/architecture.md`, `docs/specs/README.md`, `PROGRESS.md`, `evals/README.md`) and the `tests/test_architecture.py` table entry: each has one job and matches its neighbours.
- `evals/*.yaml`: the owner's content, out of reach.

## Proposed refactor intents
- refactor: one core home for formatting a pydantic error as `<loc>: <msg>` (for example a small pure `errors` module in the core layer of `tests/test_architecture.py`), used by `cli._describe` and `evalset._format`. Same proposal as §4's KonMari record; §5 adds a second caller.

Hashes updated 2026-12-09 after the rebase onto 6791296 (§4 merged); the old ones were 69e7f76, 8e7cad9, de7a430, afc8f20 and a1e587f (`git range-diff`).
