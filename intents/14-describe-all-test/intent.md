<!-- generated-by: mediathek-assistant/intent@0.3.0 -->
# §14 — Test how the CLI reports several invalid settings at once

**Type:** adjustment
**Originator:** a review finding (§8 round 4, LOW), confirmed by the owner's "create intents for the 2 fixes"
**Source:** intents/8-graph-state-and-planner/review.md, round 4, first finding

## Problem

When more than one setting or argument is invalid, the CLI joins every error
into one line with `; ` (`cli._describe_all`, used by `search`, `ask` and
`plan`). No test covers that join: two mutants survive in §8's round 4,
one with a different separator (C-describe-all-sep) and one that reports
only the first error (C-describe-all-first). A later change could drop all
but the first error and the suite would stay green. The behaviour today is
correct; only the test is missing.

## Outcome

- A test in `tests/test_cli.py` sets two invalid settings at once and asserts
  that both appear on one error line, joined by `; `.
- Both mutants (separator changed, first error only) are killed by it.
- No code under `src/` changes.

## Constraints

- Test only, no production code, no new dependency, no network or model.
- The environment stays isolated (`tests/conftest.py`).

## Type-specific questions

### Adjustment
- **Exactly what changes:** one new test function (and at most a small helper) in `tests/test_cli.py`.
- **Blast radius:** 1 file, about 15 lines, no core code.

## Assumptions I made

- Typed as an adjustment, not a fix: nothing is broken, so a fix's failing-first test does not exist. Say if you want it as a fix anyway.
- The two settings are `MEDIATHEK_MAX_WORKERS=9` and `MEDIATHEK_PLANNER_MAX_OUTPUT_TOKENS=1`, as the review suggested; any two independent invalid settings will do.
- One command is enough (`plan` or `ask`), since all three call the same helper.
- Left out, and still open from §8's round 4: the surviving planner-prompt mutants (P-since-rule, P-injection-tail), the pre-rebase commit hashes in §8's `konmari.md` and Progress notes, and the stale Risks section in §8's `plan.md` (yours to edit). Each touches a merged intent's record or a prompt, and fits a separate intent if you want them.
