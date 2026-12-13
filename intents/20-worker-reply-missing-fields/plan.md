<!-- generated-by: mediathek-assistant/build-plan@0.3.0 -->
# §20 plan — A search worker's reply sometimes carries neither `hits` nor `confidence`

Intent: [intent.md](intent.md)

Approved before any code exists. If the plan turns out wrong mid-execution,
stop, fix the plan, and re-approve — don't push through.

## Goal

A worker whose `claude-haiku-5-5` reply is cut off at the output cap stops
losing its brief. There are three parts, all in the worker:

- **It sees the cut-off.** An invalid reply with `stop_reason == "max_tokens"`
  is named as cut off at the output cap, not as `hits: Field required;
  confidence: Field required`.
- **The retry can finish.** Its correction asks for fewer and shorter picks,
  with no text before the call. Today the correction echoes the empty args and
  asks for the same reply again, under the same cap.
- **The first try rarely hits the cap.** The default `worker_max_output_tokens`
  goes from 1_024 to 2_048.

A reply that still can't be used ends with the gap `worker <n>: no valid result
after 2 attempts: reply: cut off at the output cap of <cap> tokens`. That meets
the intent's outcome: "If a reply still cannot be used, the gap says why
truthfully (for example, cut off at the output cap), not 'Field required'."

This design is right if the traces show case (a). Subtask 0 confirms that
before approval, and names the adjustment for case (b).

## Risks

- **Pass 9, provider libraries.** A check on `response_metadata["stop_reason"]`
  that the fake satisfies but the real `ChatAnthropic` doesn't fill.
  - In langchain-anthropic 1.9.0, `_format_output` puts `stop_reason` into the
    message's own `response_metadata` only for a refusal
    (`chat_models.py:2888-2891`). Otherwise it reaches the message only because
    `langchain_core` merges `llm_output` into it
    (`langchain_core/language_models/chat_models.py:2180-2184`).
  - A test that uses only `tests/fakes.py:reply(stop_reason=...)` would pass
    either way. Subtask 2 adds an offline test through a real `ChatAnthropic`,
    as `test_a_refusal_from_the_real_model_class` does for the planner.
- **A test that passes whatever the code does.** The cap in the gap must come
  from `settings`, not a literal, so the test uses a non-default cap. The
  correction test must tell the cut-off correction apart from `_correction`'s.
- **Throwing away a usable reply.** A reply may stop at `max_tokens` and still
  validate. Validation comes first, so a valid reply is kept whatever the stop
  reason.
- **Defaults pinned by tests.** `tests/test_config.py:28`,
  `tests/test_cli.py:31` and `tests/test_nodes.py:824` assert 1_024. They
  change with the default and say so in the commit. No other assertion is
  edited to fit.
- **Stale line citations.** §15 is unmerged and appends `ask_checked` at the
  end of `nodes.py`. It doesn't touch the worker, so the lines below hold on
  `main`. Whichever branch merges second rebases, and that rebase should be
  trivial.
- **Scope creep.** The planner has the same blind spot: it checks only
  `refusal`, at `nodes.py:147`. It stays as it is (intent, Constraints). §18
  moves both nodes onto `ask_checked` and can share the check then.

## Verified against the codebase

Re-read on `main` at `edff8de`.

- `src/mediathek/nodes.py:38` — `ATTEMPTS = 2  # B7: the first request and one retry`.
- `src/mediathek/nodes.py:81-85` — `_refusal` reads
  `message.response_metadata.get("stop_reason") == "refusal"`. The new check
  sits beside it and has the same shape.
- `src/mediathek/nodes.py:97-104` — `_tool_args` returns `call["args"]` for
  the first call of `tool`, or `None`.
- `src/mediathek/nodes.py:111-121` — `_correction(args, problems, tool,
  noun)`: "Your previous reply was not a valid {noun}.", the args up to 2000
  characters, the problems, and "Call the `{tool}` tool again with a corrected
  {noun}." The planner uses it too, so it stays unchanged.
- `src/mediathek/nodes.py:169` — `NO_REPLY = "reply: the reply carried no
  `WorkerReply` tool call"`. The new problem string has the same `reply:`
  form.
- `src/mediathek/nodes.py:189-192` — `worker_model` passes
  `max_tokens=settings.worker_max_output_tokens`.
- `src/mediathek/nodes.py:209-215` — `_reply_problems` returns `[NO_REPLY]`
  for `None`, else a `WorkerReply` or the Pydantic messages. With `{}`, those
  are exactly `hits: Field required` and `confidence: Field required`.
- `src/mediathek/nodes.py:224-226` — the docstring: "its own spend is bounded
  by 2 calls of `worker_max_output_tokens`". This stays true.
- `src/mediathek/nodes.py:238-240` — the budget check against
  `task.tally.total_tokens`, made once at dispatch.
- `src/mediathek/nodes.py:282-305` — the reply loop: count the call, invoke,
  add usage, check for refusal, take `_tool_args`, run `_reply_problems`,
  append `_correction(args, problems, "WorkerReply", "result")` before the
  retry, and end with the gap `no valid result after {ATTEMPTS} attempts:` +
  `_cut("; ".join(problems))`.
- `src/mediathek/state.py:349-350` — `WORKER_HITS_MAX = 8`, `WHY_MAX = 200`.
- `src/mediathek/state.py:402-419` — `WorkerPick` (`id`, `why` up to
  `WHY_MAX`) and `WorkerReply` (`hits` up to 50 with "up to 8 … fewer is
  fine", and `confidence`). Both fields are required, with no defaults.
- `src/mediathek/state.py:432-457` — `build_worker_result` keeps at most 8
  after ranking (spec I2). A reply listing more than 8 is valid, and it costs
  output tokens.
- `src/mediathek/config.py:73-76` — `worker_max_output_tokens: int =
  Field(default=1_024, ge=256, le=4_096)`. `run_token_budget` defaults to
  200_000 (`:53`). No `max_model_calls` setting exists: the worker's calls
  are bounded by `ATTEMPTS`, and the baseline's by `baseline_max_steps`
  (`:63`).
- `.env.example:44-45` — `# Output tokens per search-worker call, 256 to
  4096.` / `# MEDIATHEK_WORKER_MAX_OUTPUT_TOKENS=1024`.
- `src/mediathek/prompts/search_worker.md:10` — "Name at most 8 hits." It is
  unchanged.
- `tests/fakes.py:28-47` — `reply(*calls, text, tokens, stop_reason)` puts
  `{"stop_reason": …}` in `response_metadata`.
- `tests/test_nodes.py:310-332` — `_Raw` and `_message`, an SDK `Message` with
  one `TextBlock`. `:335-345` — `_real_planner` patches `ChatAnthropic._create`.
  `anthropic.types.ToolUseBlock` takes `id`, `name`, `input` and `type`.
- `tests/test_nodes.py:605-622` — `worker_reply`, `task`, `work`.
- `tests/test_nodes.py:741-748` — `test_a_worker_with_two_invalid_replies_ends_partial`:
  prose, then `{"confidence": "high"}`, with no stop reason. Its gap prefix
  stays.
- `tests/test_nodes.py:802-826` — the worker payload guard, including `assert
  payload["max_tokens"] == 1024` (`:824`).
- `tests/test_config.py:28` (`== 1_024`), `:146-147` (the 256 and 4096
  bounds); `tests/test_cli.py:31` (`"worker_max_output_tokens: 1024"`).
- `.venv/.../langchain_anthropic` 1.9.0: `chat_models.py:2873-2891`,
  `_format_output`. `llm_output` holds `stop_reason`, and
  `langchain_core/language_models/chat_models.py:2180-2184` merges it into
  `response_metadata`.
- **Trace finding (subtask 0):** read by the coordinator on 2026-12-13 from the
  local Langfuse (v2 observations API, the four `research` traces of the day).
  - 27 `claude-haiku-5-5` worker calls; **13 stopped at `max_tokens`** (cap 1_024), and
    every one of the 5 failed workers had both its calls among them. The other 14
    ended `tool_use`.
  - **The cap is spent by thinking, not by picks.** Haiku 5.5 thinks by default
    (adaptive), and the reasoning tokens count toward `max_tokens`. In the cut-off
    calls, reasoning was 383 to 1_024 tokens (one call spent all 1_024 and wrote
    nothing); in the successful ones, 0 to 766, with 179 to 815 visible output tokens.
  - The Sonnet planner and synthesiser calls (7) all ended `tool_use`, far under
    their caps.
  - So case (a), with a cause the design above doesn't address: a correction asking
    for fewer picks does not shorten the thinking, and a 2_048 cap only moves the
    edge. **The design must bound the worker's thinking; the owner chooses how
    (see the coordinator's report). Not approvable until amended.**

## Where this goes

- **Modules touched:**
  - `src/mediathek/nodes.py`: `CUT_OFF`, `_cut_off`, `_cut_off_correction` and
    the worker's reply loop;
  - `src/mediathek/config.py`: the default;
  - `.env.example`: the documented default;
  - `tests/test_nodes.py`, `tests/test_config.py`, `tests/test_cli.py`.
- **New modules:** none.
- **Why there:**
  - Reading the stop reason is about the model reply, and `nodes.py` already
    reads it for refusals (`_refusal`). No core module learns about models
    (principle 1).
  - The cap is a limit, so it lives in `config.py` (principle 4). The retry's
    "at most 4 hits, `why` of at most 100 characters" is derived from
    `WORKER_HITS_MAX // 2` and `WHY_MAX // 2`, so no new value is introduced.
  - `_correction` stays as the planner uses it. The cut-off correction is a
    separate small function, so the planner's wording can't change.
- **Budget lines:** none. `nodes.py` is 307 lines and grows by about 25.

## Subtasks

0. **Read the traces (the owner or the coordinator, before `plan_approved`).**
   - **Where:** the local Langfuse (http://localhost:3000), the 2026-12-13
     `mediathek-graph` traces of:
     - the §16 lighthouse question, worker 3;
     - the §15 NDR heat-pump question, worker 1;
     - the §15 ARD/ZDF heatwave question, workers 1, 2 and 3.
   - **What to read:** both `claude-haiku-5-5` generations of each of those
     workers:
     - `stop_reason`;
     - output tokens;
     - the tool input;
     - any text before the tool call;
     - the candidate count in the input message.
   - **Record it** on the "Trace finding" line above, then:
     - **(a)** `stop_reason == "max_tokens"`, output tokens at 1_024, input
       empty or partial: the cap is the cause. Subtasks 1 to 4 apply as
       written.
     - **(b)** any other stop reason. Record what the reply held, then make the
       matching adjustment:
       - **(b1)** text plus an empty `WorkerReply` call: `_cut_off` stays as a
         guard. An empty dict gets its own problem, `reply: the WorkerReply
         call carried no arguments`, and the retry gets
         `_cut_off_correction`'s wording without the cut-off sentence.
         Subtask 3 (the cap) is dropped.
       - **(b2)** the fields under one other key, such as
         `{"result": {"hits": …, "confidence": …}}`: `_reply_problems`
         unwraps a single-key dict whose value validates, recorded as an
         interpretation in the code. Subtask 3 is dropped.
       - Anything else, or a mix across the five workers: stop and amend the
         plan.
1. **The failing-first test** (`tests/test_nodes.py`). Write it, run it and
   see it fail with today's `hits: Field required; confidence: Field
   required` gap. Commit it together with subtask 2, so `verify` stays green.
2. **Detect the cut-off and retry for less** (`nodes.py`):
   - `CUT_OFF = "reply: cut off at the output cap of {cap} tokens"`, beside
     `NO_REPLY`;
   - `_cut_off(message) -> bool`, beside `_refusal`: an `AIMessage` whose
     `response_metadata.get("stop_reason") == "max_tokens"`;
   - `_cut_off_correction() -> HumanMessage`: "Your previous reply was cut off
     at the output limit before the `WorkerReply` call was complete. Call the
     `WorkerReply` tool again at once, with no text before it, naming at most
     {WORKER_HITS_MAX // 2} hits, each with a `why` of at most {WHY_MAX // 2}
     characters." It carries no args echo, because there is nothing useful to
     show;
   - in the loop, after `_reply_problems` returns problems:
     - if `_cut_off(raw)`, the problems become
       `[CUT_OFF.format(cap=settings.worker_max_output_tokens)]`, and the retry
       appends `_cut_off_correction()`;
     - otherwise the code is unchanged.
     - A valid reply is used whatever its stop reason. The refusal check stays
       first.
   - Add the tests in Tests below and commit.
3. **The default cap** (`config.py`, `.env.example`, the three pinned tests):
   - `worker_max_output_tokens` default 1_024 → 2_048, range unchanged;
   - the `.env.example` line becomes `=2048`;
   - `tests/test_config.py:28`, `tests/test_cli.py:31` and
     `tests/test_nodes.py:824` move to 2_048 / `2048`.
   - Commit, saying in the message that these assertions pin the default.
4. **Close.** Append to `## Progress`, set `status: in-review`, run `npm run
   verify` and `npm run check:intent`, and commit.

## Tests

All in `tests/test_nodes.py`, with fakes only. Nothing touches the network or
a model.

- **The failing-first test**,
  `test_a_reply_cut_off_twice_says_so_and_the_retry_asks_for_less`:
  - **Setup:** `Settings(worker_max_output_tokens=512)`, and `scripted(reply(("WorkerReply",
    {}), stop_reason="max_tokens", tokens=(100, 512)))` twice.
  - **Asserts:**
    - two calls;
    - the second call's last message holds "cut off", "at most 4 hits" and
      "100 characters", and not "Your previous reply was not a valid";
    - the gap is exactly `worker 1: no valid result after 2 attempts: reply:
      cut off at the output cap of 512 tokens`;
    - `tally == Tally(model_calls=2, input_tokens=200, output_tokens=1024)`;
    - `hits == ()`, `confidence == "low"`.
  - **Today:** it fails on the gap text.
  - **Mutants it kills:**
    - the cap hard-coded instead of read from `settings`;
    - `_correction` used in place of the cut-off correction;
    - the `"max_tokens"` string changed;
    - `CUT_OFF` dropped.
- **Cut off, then a valid retry** (`test_a_cut_off_reply_then_a_short_reply_succeeds`):
  - cut off with `{}`, then `worker_reply((IDS[0], "x"))`;
  - one hit, no gap, two calls.
  - This is the intent's "a worker no longer loses its brief … in the faked
    case that reproduces it".
- **Parametrised cut-off shapes:**
  - `{}`;
  - a partial `{"hits": [{"id": IDS[0]}]}`;
  - no tool call at all (text only, `max_tokens`).
  - Each gives the `CUT_OFF` gap, so the cut-off is named before `NO_REPLY`
    and before the Pydantic messages. This kills a check placed only on the
    `args is None` path, or only on the validation path.
- **A valid reply at `max_tokens` is kept**
  (`test_a_valid_reply_that_stopped_at_max_tokens_is_used`):
  - one call, the hit kept, no gap.
  - This kills a mutant that tests the cut-off before validation.
- **No stop reason is unchanged:**
  - `test_a_worker_with_two_invalid_replies_ends_partial` and
    `test_a_worker_retries_an_invalid_reply_once_with_the_problems` (`:730-748`)
    stay green unedited;
  - one added assertion: `{}` with `stop_reason="end_turn"` still gives
    `hits: Field required; confidence: Field required`.
  - This kills a `_cut_off` that returns True for any stop reason.
- **Through a real `ChatAnthropic`, offline**
  (`test_a_cut_off_reply_from_the_real_model_class`):
  - patch `ChatAnthropic._create`, as `_real_planner` does, to return a
    `Message` with a `ToolUseBlock(name="WorkerReply", input={})` and
    `stop_reason="max_tokens"`, twice;
  - build the node from `worker_model(settings)`;
  - assert the `CUT_OFF` gap.
  - This is the pass 9 guard that the key really arrives in
    `response_metadata` from langchain-anthropic 1.9.0.
- **The cap:**
  - the payload guard at `:824` asserts `2048`, and `tests/test_config.py:28`
    asserts the new default;
  - a reverted default fails both.

## Validation

- `npm run verify` green.
- `npm run check:intent` PASS. A fix with a test that changed.
- **Review tier: Reviewed**:
  - `src/mediathek/config.py` and `.env.example` are Reviewed paths
    (credential handling);
  - `nodes.py` and the tests alone would be Attested;
  - the correction text is model-facing but sits in `nodes.py`, as
    `_correction` does, not in `prompts/**`.
- **Live check: owed.** Rule 1 applies, because the diff touches `nodes.py`.
  Rule 3 applies too: whether Haiku finishes under the new cap and obeys the
  retry is model output on real input. With the keys loaded and the local
  Langfuse running, in the worktree:
  1. `uv run mediathek research "Wie haben ARD und ZDF in den letzten zwei
     Jahren über Hitzewellen berichtet?"`
  2. `uv run mediathek research "Welche Dokumentationen über Wärmepumpen hat
     der NDR?"`
  3. `uv run mediathek research "Welche Dokumentationen und Reportagen gibt es
     über Leuchttürme an der Nord- und Ostsee?"`
  - **You should see:**
    - no gap containing `Field required`;
    - every worker with candidates showing hits, or a gap that names its cause;
    - a remaining reply failure saying `cut off at the output cap of 2048
      tokens`;
    - in Langfuse, each `search_worker`'s `claude-haiku-5-5` generations
      showing `stop_reason` other than `max_tokens` and output tokens below
      2_048;
    - a worker that needed the retry showing a second generation whose last
      message is the cut-off correction;
    - no traceback and no sampling-parameter error.
  - One run of the three questions can still miss a 1-in-3 failure. If you
    want more confidence, run the heatwave question, which failed in three of
    its workers, twice.

## Assumptions I made

- **Cap 2_048.** These are estimates, not measured; subtask 0 checks them
  against the real output tokens.
  - **Per pick:** a pick costs about 80 to 100 output tokens: a 44-character
    base64 id is about 30 tokens, a German `why` of up to 200 characters is
    about 50 to 60, plus the JSON.
  - **Eight picks:** about 700 to 800 tokens, so 1_024 leaves little room for
    text before the call, or for a reply that lists more than 8. The schema
    allows 50, and §16's pooled candidates make long lists likelier.
  - **2_048** leaves room for about 20 picks.
  - **Cost:** output is billed only as it is written, so a higher cap costs
    nothing on a reply that fits.
  - **If the trace shows something else:** subtask 0 shows the real output
    tokens. If case (a) shows Haiku writing far past 2_048 of intended
    content, the owner may choose 4_096, the range's top, before approval.
- **Worst-case extra tokens.**
  - **Per worker:** +2_048 output tokens, from two calls at +1_024 each, so
    4_096 in place of 2_048.
  - **Per run of 5 workers:** +10_240, 5.1% of the 200_000 budget.
  - **The retry:** no extra call. `ATTEMPTS` stays 2, so `model_calls` per
    worker stays at most 2. The cut-off correction is shorter than
    `_correction`, which echoes up to 2_000 characters of args, so the
    retry's input does not grow.
  - **The budget:** `run_token_budget` is still checked at dispatch (spec I6).
    Workers dispatched together can overshoot it by at most 5 × 4_096 output
    tokens, up from 5 × 2_048.
- **No third attempt.** It would change §9 B7, and add a call and a full
  candidate list of input tokens per failing worker. Rejected.
- **Rejected alternatives:**
  - **Only a larger cap:** the gap would still say `Field required` whenever
    the cap is hit, against the intent's outcome.
  - **Only detection and a truthful gap:** that is honest, but the brief is
    still lost twice in a row under the same cap.
  - **`WorkerReply.hits` max_length 50 → 8:** a long list becomes an invalid
    reply and costs a retry. Spec I2 makes 8 a cut after ranking.
  - **A prompt change** ("no text before the call"): it is Reviewed-tier prompt
    work, and it is unproven for case (a). It stays case (b1)'s option only if
    the correction alone is not enough.
- **"Fewer, shorter" is derived, not new.** Half of `WORKER_HITS_MAX` and
  `WHY_MAX` meets the intent's "Any new limit lives in `config.py`" without a
  setting. It is a request to the model, not enforced: a retry with 8 short
  picks is still accepted.
- **The planner is left alone,** although it has the same blind spot (Risks).
- **No `blocked_by`.** §15 is not needed (intent, Assumptions).
- **No README change.** The README doesn't describe the worker's cap or
  retry.

## Progress

<!-- The implementer appends here, one entry per phase: date, commits, what
shipped, test counts, anything that diverged from the plan. Nothing above
this line is the implementer's to edit. -->
