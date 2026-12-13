<!-- generated-by: mediathek-assistant/intent@0.3.0 -->
# §20 — A search worker's reply sometimes carries neither `hits` nor `confidence`

**Type:** fix
**Originator:** the owner, after the live checks of §16 and §15 on 2026-12-13
("yes draft the fix intent")
**Source:** the §16 live check, step 2 (the lighthouse question, worker 3);
the §15 live check, step 2 (the NDR heat-pump question, worker 1)

## Problem

A search worker sometimes ends with the gap `worker <n>: no valid result after
2 attempts: hits: Field required; confidence: Field required`. That brief's
results are then lost.

- **Seen twice in about ten workers** over two live runs on 2026-12-13:
  - §16, step 2: worker 3 of `Welche Dokumentationen und Reportagen gibt es
    über Leuchttürme an der Nord- und Ostsee?`, terms `Leuchtturmwärter`;
  - §15, step 2: worker 1 of `Welche Dokumentationen über Wärmepumpen hat der
    NDR?`, terms `Wärmepumpe`, the most direct brief of the question.
- **The searches had run.** The failure is in the cheap model's reply, which
  arrived twice, the first try and the one corrective retry, as a
  `WorkerReply` tool call whose arguments hold **neither** required field.
- **The impact:** the editor gets fewer programmes, without knowing which.
  The answer still says `complete`, because an ordinary gap doesn't make it
  partial (§15 B14). The §15 run's open questions did name the failed search.
  No wrong data was shown, and nothing leaked.
- **Since:** the worker's reply check arrived with §9. §16's fallback pools a
  second search's hits into the same candidate list, so a worker may now see
  more candidates than before.

**The likely cause, to be confirmed first.** Both fields missing at once
looks like an empty or cut-off tool input, not a model that misread the
schema.
- The worker's output cap is `worker_max_output_tokens = 1_024`
  (`config.py:76`).
- A reply of up to 8 picks, each with an id and a `why` of up to 200
  characters (`WHY_MAX`, `state.py:350`), plus any text before the tool call,
  can reach that cap.
- A reply stopped at `max_tokens` mid tool call can reach `_tool_args`
  (`nodes.py:97`) as an empty or partial dict.
- The retry runs under the same cap, so it fails the same way.
- Nothing in the worker looks at `stop_reason == "max_tokens"`. The planner
  path checks only `refusal`.

**The reproduction:**
1. In the local Langfuse, open the two runs' `mediathek-graph` traces (both
   on 2026-12-13, with keys loaded).
2. Read the failed worker's two `claude-haiku-5-5` generations: their
   `stop_reason`, output tokens and tool input.
3. Offline: a fake cheap model whose `WorkerReply` call has empty args and
   `stop_reason: max_tokens`, twice. Today that reproduces the exact gap text.

**The failing-first test** (`tests/test_nodes.py`): a worker whose fake model
replies twice with an empty `WorkerReply` and `stop_reason: max_tokens`. It
asserts the behaviour the plan chooses, which fails today. The plan settles
whether that is a clear `cut off at the output cap` gap, a retry that can
finish, or a larger cap.

## Outcome

- **The cause is confirmed** from the two traces and recorded in the plan,
  or the plan names the actual cause if it is not the output cap.
- **A worker no longer loses its brief to this failure** in the faked case
  that reproduces it. If a reply still cannot be used, the gap says why
  truthfully (for example, cut off at the output cap), not "Field required".
- **The cost is accounted:** any change to the cap or the retry keeps
  `max_model_calls` and the token budget honoured, and the plan states the
  worst-case extra tokens per worker.

## Constraints

- **Agents layer:** the change stays in `nodes.py` (the worker) and
  `config.py` (a setting), with tests. No core module learns about models.
- **The worker's settings:** they stay the cheap model with no sampling
  parameters (§7's guard). Any new limit lives in `config.py` with a
  `MEDIATHEK_*` variable.
- **No change to the planner, reader or synthesiser** beyond what a shared
  helper needs. §18 moves the planner and worker onto `ask_checked` later;
  this fix doesn't do that refactor.
- **Tests:** the suite stays offline, with fake models. Langfuse is read by
  the owner or the coordinator, never by the suite.
- **No new dependency.**

## Type-specific questions

### Fix
- **What broke:** a worker's reply sometimes has a `WorkerReply` tool call
  with neither `hits` nor `confidence`, twice in a row, so the brief's results
  are dropped.
- **Since when:** the worker's reply check came with §9. It was first seen
  in a live run on 2026-12-13, during §16's live check, and again in §15's.
- **Impact:** fewer programmes in the answer, about 1 brief in 5 in these two
  runs. The answer stays `complete`. No wrong data and no leak.
- **Reproduction:** the two live runs above (questions and briefs named),
  their Langfuse traces, and offline a fake model replying with empty args
  and `stop_reason: max_tokens`.
- **Failing-first test:** `tests/test_nodes.py`, the worker with a fake model
  that is cut off twice, asserting the planned behaviour.

## Assumptions I made

- **`follows_up: 9`.** The worker and its reply check came with §9. §16 may
  have made it likelier through more candidates per worker, but didn't cause
  it.
- **The output cap is the leading hypothesis, not a fact.** The plan's first
  step is to read the two traces.
- **No `blocked_by`.** §15 isn't needed to fix the worker. Whichever of §15
  and §20 merges second rebases. §15 doesn't touch the worker.
- **Review tier:** left to the path table (`nodes.py`, `config.py`).
