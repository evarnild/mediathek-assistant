<!-- generated-by: mediathek-assistant/intent@0.3.0 -->
# §11 — The baseline's forced final answer is refused on claude-sonnet-5-5

**Type:** fix
**Originator:** the reviewer of §8, round 1 (an "outside this change" finding);
the owner: "/intent fix for the open problem you just referred"
**Source:** `intents/8-graph-state-and-planner/review.md` → Findings, "Outside
this change, HIGH, for a fix intent (`follows_up: 4`)"

## Problem

When the single-agent baseline (`mediathek ask`) reaches its token budget (80 %
used, or a next call that wouldn't fit) or its step limit, it makes one last
call forced to answer: `baseline.py:368-370` binds the tools with
`tool_choice="answer"` (spec §4 B8). The default model is `claude-sonnet-5-5`.

langchain-anthropic 1.9.0 says that model does not accept a forced
`tool_choice` (`_supports_forced_tool_choice`, `chat_models.py:1189-1199`:
false for `claude-sonnet-5-5`, `claude-opus-5-5`, `claude-fable-5-1`/`5-2` and
`claude-mythos-5-2`; docstring "Return whether the model accepts `tool_choice`
types `any` and `tool`"). `with_structured_output` consults that rule;
`bind_tools` doesn't. So the baseline still sends `tool_choice={"type":"tool",
"name":"answer"}`; the §8 reviewer built that payload offline.

The likely result: the provider rejects the forced call (HTTP 400), the
baseline's handler turns it into `ask failed: model call failed: …`, and a run
that had already gathered sources ends with **no answer at all** instead of
the partial answer §4 B8 promises. It hits exactly the long, broad questions
that reach the budget, and the eval runner (step 3.4) will compare the graph
against a baseline that fails on them.

§4's live check passed, but probably never reached a forced call: its
questions finished within the limits. §6 and §7 removed the sampling
parameters, but not this.

## Outcome

- On a model that refuses a forced tool choice, the baseline's last call is
  accepted by the provider and still ends in an answer, or in the partial
  outcome §4 already defines when the model doesn't answer (`stop_reason`
  "token budget" or "step limit", no groups).
- On a model that accepts forcing, the behaviour is unchanged.
- An offline test proves that no request the baseline builds for
  `claude-sonnet-5-5` carries a forced `tool_choice`, and the owner's live
  check reaches the forced path on purpose and sees an answer.

## Constraints

- **No change to what the baseline answers in the normal path:** only the
  last, budget- or step-forced call changes.
- **Model capability is one rule, in one place.** Use or mirror the library's
  `_supports_forced_tool_choice` rule (one home per value); don't hard-code a
  second model list in several modules. §8's planner already relies on the
  library's rule.
- **No sampling parameters** (`REVIEW-POLICY.md` pass 9); the offline payload
  test pattern (§7) covers the forced path for each model kind.
- **Cost:** the live check makes a few real calls with a deliberately small
  token budget (a few cents).
- No new dependency. If the final-call prompt text changes, it lives in
  `src/mediathek/prompts/` (which raises the tier to Reviewed).

## Type-specific questions

### Fix
- **What broke:** `_Loop.call_model` (`baseline.py:365-370`) sends
  `tool_choice="answer"` on a model whose provider rule refuses forced tool
  choice. Expected: an accepted request that steers the model to `answer`.
- **Since when:** §4, commit ce9e98f ("§4: baseline prompt, tools and loop"),
  which introduced the forced call with `claude-sonnet-5-5` as the default
  model.
- **Impact:** `mediathek ask` on any question that hits the budget or the step
  limit likely ends with `ask failed: model call failed: BadRequestError: …`
  and no answer, after spending most of the budget. No wrong data is shown and
  nothing leaks. Not yet seen live: the evidence is the library's rule and the
  offline payload.
- **Reproduction:**
  - Offline: build the baseline's forced binding for `claude-sonnet-5-5` with
    §7's payload pattern (`tests/test_baseline.py:541-560`); the payload
    carries `tool_choice={"type":"tool","name":"answer"}`.
  - Live (the confirmation): `MEDIATHEK_BASELINE_MAX_STEPS=2 uv run mediathek
    ask "<a broad research question>"`, so the second call is forced. Expected
    today: `ask failed: model call failed: …`.
- **The test that will fail first:** in `tests/test_baseline.py`, next to
  `test_the_request_payload_is_accepted_and_carries_no_sampling_parameter`, a
  test that the forced call's payload for `claude-sonnet-5-5` carries no
  `tool_choice` of type `tool` or `any`, while for a model that accepts forcing
  (e.g. `claude-haiku-5-5`) it still carries `{"type":"tool","name":"answer"}`.

## Assumptions I made

- `follows_up: 4`: the forced call arrived with §4's loop.
- **The likely fix, for the plan to confirm:** on a model that refuses forcing,
  the last call binds **only** the `answer` tool, unforced, so the model's one
  available tool is the answer; the loop's existing handling of a forced call
  that doesn't answer (`test_a_forced_call_that_does_not_answer_gives_no_groups`)
  covers a text reply. Alternatives the plan may weigh: `method="json_schema"`
  structured output for the last call, or a closing user message asking for the
  answer.
- The provider really rejects the forced call: inferred from the library's
  rule and docstring, not seen. The live check's first step confirms it on
  `main` before the fix; if it turns out to be accepted, the intent shrinks to
  aligning with the library rule (or is abandoned, the owner's call).
- Review tier from the path table: `baseline.py` is a runtime path (live check
  by rule 1); Reviewed only if the prompt text changes.
- The fake model in `tests/fakes.py` records `tool_choice`, so the loop tests
  can assert what each call binds.
