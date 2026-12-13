<!-- generated-by: mediathek-assistant/intent@0.3.0 -->
# §18 — One model-retry loop for every graph node

**Type:** refactor
**Originator:** the owner, deciding "1A" on §15's review round 1 (2026-12-13)
**Source:** intents/15-subtitle-reader-and-synthesiser/review.md, round 1, the MEDIUM finding on `nodes.ask_checked`

## Problem

The graph's nodes each call a model with the same pattern: one call, a
check of the reply, one corrective retry, and a gap on failure, counting
calls and tokens into the tally. §15's plan asked for that loop to be
shared ("one shared retry loop used by the planner and the worker"). §15
built `nodes.ask_checked` and moved only the reader and the synthesiser
onto it. That kept clear of the worker loop §16 was changing at the same
time. The planner's and the worker's own loops stay, so there are three
copies. §15's own plan Risks calls a further copy a breach of principle 5,
and the owner accepted it only on condition of this follow-up.

## Outcome

- The planner and the search worker use `nodes.ask_checked`, and no other
  model-retry loop is left in `src/mediathek/`. The baseline's agent loop
  is a different shape and is out of scope.
- Behaviour is unchanged: every existing test of the planner, the worker,
  the reader and the synthesiser passes untouched, and so does every gap
  wording and tally count.

## Constraints

- A refactor: no behaviour change and no test assertion edited. Any
  characterisation test is added first.
- The layers stay as they are (CLAUDE.md). The helper stays in `nodes.py`
  (agents).
- No new dependency. No prompt change.

## Type-specific questions

### Refactor
- **What is restructured:** the planner node and the search worker node in
  `src/mediathek/nodes.py`, onto `nodes.ask_checked`.
- **How behaviour is held constant:** `tests/test_nodes.py`,
  `tests/test_graph.py` and `tests/test_cli.py` stay green untouched. Add
  characterisation tests first for any wording the helper would change, such
  as the correction message or the final-gap text.
- **Why now:** it removes the duplication §15 accepted, and the verifier
  (outline 3.1) can then use the same helper from the start.

## Assumptions I made

- **`blocked_by` 15 and 16.** The helper arrives with §15, and §16 changes
  the worker's loop. Both must be merged first.
- **The tier is left to the path table.** `nodes.py` is core code, and no
  prompt or output changes.
