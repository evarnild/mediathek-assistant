<!-- generated-by: mediathek-assistant/intent@0.3.0 -->
# §7 — Guard the model settings against the provider library's per-model rules

**Type:** adjustment
**Originator:** a review finding (§4 round 6), raised by the owner: "address
the 3 concerns you reported after the round 6 of the review of 4"
**Source:** `intents/4-single-agent-baseline/review.md`, round 6, findings
L6 and L7, and its cross-intent note on §6

## Problem

§4's first live check failed at the first model call. langchain-anthropic
1.9.0 refuses a non-default `temperature` for `claude-sonnet-5-5`
(`chat_models.py:2102-2121`), and `make_model` set `temperature=0`. The suite
could not see it: the test checks the `ChatAnthropic` attribute, never the
request the library builds. §4 fixed the setting (spec B7 amended), but the
gap stays:

- **L6:** the same rule also refuses `top_p != 1`, any `top_k` and
  `thinking={"type": "disabled"}` for that model. A probe mutant adding
  `model_kwargs={"top_p": 0.5}` to `make_model` passes all 484 tests. The
  next such setting would again surface only in a paid live check.
- **Nothing tells a reviewer to look.** `REVIEW-POLICY.md` pass 9
  (repository-specific footguns) is still empty, and this class of bug has
  now happened once in §4 and is waiting in §6.
- **L7:** with no temperature, both models sample at the API default (1.0),
  so baseline and graph answers vary from run to run. `OUTLINE.md` step 3.4
  ("Run each twice to see variance") doesn't say why the variance is there or
  how the comparison should report it.

## Outcome

- A suite test builds `make_model`'s request offline, for `strong` and
  `cheap`, plain and through `bind_tools(..., tool_choice="answer")`, and
  fails if the library refuses it for the configured model or if it carries a
  sampling parameter. The X-topp mutant from §4 round 6 is killed.
- `REVIEW-POLICY.md` pass 9 names the footgun: provider libraries restrict
  sampling parameters per model, so a change to model settings needs a test
  that builds the request payload offline.
- `OUTLINE.md` step 3.4 says that both models run at the API's default
  temperature, and that `notes/comparison.md` reports the mean and spread over
  the runs per question, not a single run.

## Constraints

- No network and no model call in the suite. The test uses a dummy key and
  the library's offline payload building (`_get_request_payload` or an
  equivalent public path).
- No change to `src/`: `make_model` is already right after §4's amendment.
  If the test needs a code change, it is no longer an adjustment and goes back
  to the owner.
- No new dependency. `langchain-core`'s `HumanMessage` is already installed.
- `REVIEW-POLICY.md` is Reviewed by path: the owner reads that diff.
- Out of scope: §6's teacher call (`experiments/tagger/label.py:136`,
  `temperature=0`). The owner decided it is fixed on §6's own branch, before
  §6's live check.
- Out of scope: changing the number of runs in step 3.4 or building
  `run_eval.py`.

## Type-specific questions

### Adjustment
- **Exactly what changes:**
  - `tests/test_baseline.py`: one offline payload test, parametrised over
    the two models;
  - `REVIEW-POLICY.md`: one entry under pass 9;
  - `OUTLINE.md`: a note in Session 3, step 4.
- **Blast radius:** 3 files, about 40 lines. No core code: tests and docs
  only.

## Assumptions I made

- `_get_request_payload` stays importable in the pinned langchain-anthropic.
  It is private. If it moves, the test calls the closest public path that
  still runs the per-model check, and says so in a comment.
- The test reads the model names from `Settings()` defaults, so a later
  change of `model_strong` is checked against the library's rules too.
- The type is adjustment, not fix: nothing is broken on `main` or on §4 today.
  This only closes a test gap and adds two pieces of guidance.
