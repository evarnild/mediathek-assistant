<!-- generated-by: mediathek-assistant/build-plan@0.3.0 -->
# §20 plan — A search worker's reply sometimes carries neither `hits` nor `confidence`

Intent: [intent.md](intent.md)

Approved before any code exists. If the plan turns out wrong mid-execution,
stop, fix the plan, and re-approve — don't push through.

## Goal

The worker's `claude-haiku-5-5` calls stop spending their output cap on
thinking. That was the cause in the traces (subtask 0). There are two parts,
both in the worker:

- **Thinking is off for the worker.** `worker_model` builds its `ChatAnthropic`
  with `thinking={"type": "disabled"}`, and sets no effort. The planner, the
  baseline and (after §15 merges) the reader and synthesiser keep their current
  settings, with thinking left at the model's default.
- **A cut-off is still named truthfully (the safety net).** An invalid reply
  with `stop_reason == "max_tokens"` ends with the gap `worker <n>: no valid
  result after 2 attempts: reply: cut off at the output cap of <cap> tokens`,
  not `hits: Field required; confidence: Field required`.

The default `worker_max_output_tokens` stays 1_024. Successful replies used at
most 815 visible output tokens.

This is the owner's "option A". It meets the intent's outcomes:
- the cause is confirmed and recorded;
- in the faked case, a brief is no longer lost: the request no longer thinks,
  and a cut-off retry that comes back valid is used;
- a reply that still can't be used says why;
- the cost is accounted for (Assumptions).

## Risks

- **Pass 9, provider libraries.**
  - **A `thinking` value the library refuses for the model.** langchain-anthropic
    1.9.0 raises a `ValueError` when it builds the payload for `claude-sonnet-5-5`
    with `disabled`, and for `claude-opus-5` with `disabled` at effort `xhigh` or
    `max`. It has no check for `claude-haiku-5-5`, and the API accepts `disabled`
    on Haiku 5.5 at its default effort, `medium`.
    - Subtask 1's failing-first test builds the worker's real request payload
      offline, as the existing guard does.
    - If `MEDIATHEK_MODEL_CHEAP` names a model that refuses `disabled`, every
      worker ends with a truthful `model call failed: ValueError: …` gap
      (Assumptions).
  - **A check on `response_metadata["stop_reason"]` that the fake satisfies but
    the real `ChatAnthropic` doesn't fill.**
    - In langchain-anthropic 1.9.0, `_format_output` puts `stop_reason` into the
      message's own `response_metadata` only for a refusal. Otherwise it gets
      there only because `langchain_core` merges `llm_output` into it.
    - Subtask 2 therefore adds an offline test through a real `ChatAnthropic`.
- **A test that passes whatever the code does.**
  - **`thinking` set on every model.** If `make_model` set it by default, or for
    every `cheap` model, the worker test would still pass. The planner guard
    already bans `thinking` and is not edited. The baseline guard learns to ban it
    too, for both `strong` and `cheap`.
  - **The cap in the gap.** It must come from `settings`, not a literal, so the
    test uses a non-default cap.
- **An existing assertion that the design reverses.** The worker guard at
  `tests/test_nodes.py:819` bans `thinking`. Subtask 1 replaces that ban with an
  exact assertion, `== {"type": "disabled"}`, and the commit message says so. No
  other assertion is loosened.
- **Throwing away a usable reply.** A reply may stop at `max_tokens` and still
  validate. Validation comes first, so a valid reply is kept whatever its stop
  reason.
- **Pick quality without thinking.** The offline suite can't show it, so the
  owner judges it in the live check.
- **Stale line citations, and the §15 rebase.**
  - §15 is unmerged. It appends `ask_checked` to `nodes.py` and adds
    `synthesis.py`. That file builds the reader (`cheap`) and the synthesiser
    (`strong`) through `make_model(settings, …, max_tokens=…)` (at
    `feat/15-…:src/mediathek/synthesis.py:76,82`).
  - The new keyword is optional and defaults to today's behaviour, so neither
    call changes. Whichever branch merges second rebases, and that rebase should
    be trivial.
- **Scope creep.** These stay as they are, per the intent's Constraints:
  - the planner's own blind spot: it checks only `refusal`, at `nodes.py:147`;
  - the reader's thinking, which §15 introduces.

## Verified against the codebase

Re-read on `main` at `2e758a8`. That commit changed only this plan since
`edff8de`.

- `src/mediathek/baseline.py:271-286`, `make_model(settings, which, *,
  max_tokens=None)`: the one place that builds a `ChatAnthropic`, from `model`,
  `max_tokens`, `timeout`, `max_retries` and `api_key`. It passes no sampling
  parameter and no `thinking`.
- **What calls `make_model`:**
  - `src/mediathek/cli.py:227`, the baseline;
  - `src/mediathek/nodes.py:58`, the planner;
  - `src/mediathek/nodes.py:192`, the worker.
- `src/mediathek/nodes.py:189-192`, `worker_model`: "the cheap model,
  `worker_max_output_tokens`, and no sampling parameter (B7)".
- `src/mediathek/nodes.py:38` — `ATTEMPTS = 2`.
- `src/mediathek/nodes.py:81-85`, `_refusal`: it reads
  `response_metadata.get("stop_reason") == "refusal"`. `_cut_off` gets the same
  shape.
- `src/mediathek/nodes.py:97-104`, `_tool_args`: `call["args"]` or `None`.
- `src/mediathek/nodes.py:111-121`, `_correction(args, problems, tool, noun)`:
  it echoes the args, lists the problems, and asks for the tool again. It is
  unchanged.
- `src/mediathek/nodes.py:169` — `NO_REPLY = "reply: …"`.
- `src/mediathek/nodes.py:209-215`, `_reply_problems`: with `{}`, it gives
  exactly `hits: Field required` and `confidence: Field required`.
- `src/mediathek/nodes.py:224-226`: "its own spend is bounded by 2 calls of
  `worker_max_output_tokens`". This stays true.
- `src/mediathek/nodes.py:282-305`, the reply loop: count the call, invoke, add
  the usage, check for a refusal, take `_tool_args`, run `_reply_problems`, add
  `_correction` before the retry, and end with the gap.
- `src/mediathek/config.py:47,49`, `model_strong` / `model_cheap` =
  `claude-sonnet-5-5` / `claude-haiku-5-5`. `:73-76`,
  `worker_max_output_tokens` default 1_024, unchanged. `:53`, `run_token_budget`
  200_000.
- **`.venv/Lib/site-packages/langchain_anthropic/chat_models.py`**
  (langchain-anthropic 1.9.0, `uv.lock:330-331`):
  - `:1665`, `thinking: dict[str, Any] | None = Field(default=None)`, a
    constructor field. Its docstring at `:1666-1685` lists `{"type":
    "disabled"}`.
  - `:2248-2252`: when `self.thinking is not None`, it sets
    `payload["thinking"] = self.thinking`. At `None`, no key is sent.
  - `:2083-2152`, `_assert_valid_model_configuration`, called from
    `_get_request_payload` at `:2163`:
    - `:2104-2127`, for `claude-sonnet-5-5` and Fable: refuses a non-default
      `temperature`/`top_p`/`top_k`, and refuses `disabled` thinking;
    - `:2140-2152`, for `claude-opus-5`: refuses `disabled` at effort
      `xhigh`/`max`;
    - nothing for `claude-haiku-5-5`.
  - `:2262-2288`: `output_config` is added only when it is non-empty. With no
    effort set, the payload has no `output_config`.
  - `:3584-3585`, `_thinking_in_params`: true only for `enabled` or `adaptive`.
    With `disabled`, the streaming paths coerce content as they do with no
    thinking. The worker doesn't stream, so this changes nothing.
  - `:2873-2891`, `_format_output`: it puts `stop_reason` into
    `response_metadata` only for a refusal. `langchain_core/language_models/
    chat_models.py:2180-2184` merges `llm_output`, which holds `stop_reason`,
    into it.
- `experiments/tagger/label.py:51-59`, `THINKING_OFF`: `{"type": "disabled"}`
  for `claude-haiku-5-5`. It is prior art in this repo, for the same failure
  (replies that spent the whole cap thinking). `tests/test_tagger_experiment.py:799-818`
  asserts it at the request.
- **The model-level tests:**
  - `tests/test_baseline.py:528-539`, `test_make_model_builds_the_configured_chat_model`;
  - `tests/test_nodes.py:223-232`, `test_the_planner_model_is_the_strong_model_with_its_own_limit`.
- **The payload guards:**
  - `tests/test_baseline.py:542-556`, `test_the_request_payload_is_accepted_and_carries_no_sampling_parameter`,
    which bans only `temperature`/`top_p`/`top_k`;
  - `tests/test_nodes.py:378-404`, the planner guard, whose banned set at
    `:398` includes `thinking`;
  - `tests/test_nodes.py:802-826`, the worker guard: the banned set with
    `thinking` at `:819`, and `max_tokens == 1024` at `:824`.
- **Other test code relied on:**
  - `tests/test_nodes.py:310-345`: `_Raw`, `_message`, and `_real_planner`
    (which patches `ChatAnthropic._create`). `anthropic.types.ToolUseBlock`
    takes `id`, `name`, `input` and `type`.
  - `tests/test_nodes.py:605-622`: `worker_reply`, `task`, `work`.
  - `tests/test_nodes.py:730-748`: the two invalid-reply tests, with no stop
    reason.
  - `tests/fakes.py:28-47`, `reply(..., stop_reason=...)`.
- **Trace finding (subtask 0):** read by the coordinator on 2026-12-13 from the
  local Langfuse (v2 observations API, the four `research` traces of the day).
  - **The calls:** 23 `claude-haiku-5-5` worker calls (plus 4 reader calls, all `tool_use`).
    - **13 stopped at `max_tokens`** (cap 1_024), and every one of the 5 failed
      workers had both its calls among them.
    - The other 10 ended `tool_use`.
  - **The cap is spent by thinking, not by picks.** Haiku 5.5 thinks by default
    (adaptive), and the reasoning tokens count toward `max_tokens`.
    - In the cut-off calls, reasoning was 383 to 1_024 tokens. One call spent
      all 1_024 and wrote nothing.
    - In the successful calls, reasoning was 0 to 766 tokens, with 179 to 815
      visible output tokens.
  - **The other roles:** the Sonnet planner and synthesiser calls (7) all ended
    `tool_use`, far under their caps.
  - **So case (a), with the cause in thinking.** A correction asking for fewer
    picks doesn't shorten the thinking, and a larger cap only moves the edge.
    **The design is amended per the owner's "option A" (2026-12-13):** thinking
    off for the worker, and the truthful cut-off gap kept as the safety net.

## Where this goes

- **Modules touched:**
  - `src/mediathek/baseline.py`: `make_model` gains an optional keyword,
    `thinking: dict[str, str] | None = None`, passed through to
    `ChatAnthropic(thinking=…)`. `None` is the field's default, so every
    current caller builds the same model as today.
  - `src/mediathek/nodes.py`:
    - `WORKER_THINKING = {"type": "disabled"}`, and `worker_model` passing it;
    - `CUT_OFF` and `_cut_off`, and three lines in the worker's reply loop.
  - `tests/test_nodes.py`, `tests/test_baseline.py`.
- **New modules:** none. `config.py` and `.env.example` are untouched.
- **Why there:**
  - One function owns how a `ChatAnthropic` is built (`make_model`'s
    docstring). The worker's setting stays with the worker (`worker_model`), as
    its `max_tokens` does.
  - `WORKER_THINKING` is a fixed property of the worker's request, like "no
    sampling parameter". It is not a limit, so it is not a `MEDIATHEK_*`
    setting (principle 4, Assumptions).
  - Reading the stop reason is about the model's reply, and `nodes.py` already
    reads it for refusals. No core module learns about models (principle 1).
- **Budget lines:** none.
  - `nodes.py` is 307 lines and grows by about 12.
  - `baseline.py` is 494 lines and grows by about 3.

## Subtasks

0. **Read the traces.** Done by the coordinator on 2026-12-13, and recorded on
   the "Trace finding" line above.
1. **Turn the worker's thinking off. This is the failing-first test.**
   - **Test first** (`tests/test_nodes.py:802-826`). Rename the worker guard to
     `test_the_worker_request_turns_thinking_off_and_carries_no_sampling_parameter`.
     - `thinking` leaves the banned set.
     - Add `assert payload["thinking"] == {"type": "disabled"}` and `assert
       "output_config" not in payload` (no effort is set).
     - Run it and see it fail today, on the missing `thinking` key.
   - **The code:**
     - `make_model(..., *, max_tokens=None, thinking=None)`, passing
       `thinking=thinking` to `ChatAnthropic`, with one docstring sentence;
     - `WORKER_THINKING: dict[str, str] = {"type": "disabled"}` beside
       `worker_model`, with a comment citing this intent's trace finding;
     - `worker_model` passing `thinking=WORKER_THINKING`, and its docstring
       saying "and thinking off (§20)".
   - **The other roles' assertions** (see Tests).
   - Commit, saying in the message that the worker guard's `thinking` ban was
     turned into an exact assertion.
2. **Name a cut-off truthfully** (`nodes.py`). Write the tests first, then:
   - `CUT_OFF = "reply: cut off at the output cap of {cap} tokens"`, beside
     `NO_REPLY`;
   - `_cut_off(message) -> bool`, beside `_refusal`. It is true for an
     `AIMessage` whose `response_metadata.get("stop_reason") == "max_tokens"`;
   - in the loop, after `problems = checked`: if `_cut_off(raw)`, `problems =
     [CUT_OFF.format(cap=settings.worker_max_output_tokens)]`.
     - The retry's `_correction(args, problems, "WorkerReply", "result")` is
       unchanged. It now carries the cut-off line as its problem.
     - The refusal check stays first, and a valid reply is used whatever its
       stop reason.
   - Commit.
3. **Close.** Append to `## Progress`, set `status: in-review`, run `npm run
   verify` and `npm run check:intent`, and commit.

## Tests

All tests are offline. Nothing touches the network or a model.

- **The failing-first test**,
  `test_the_worker_request_turns_thinking_off_and_carries_no_sampling_parameter`
  (`tests/test_nodes.py`, subtask 1):
  - **Setup:** `ChatAnthropic._create` is patched to capture the payload, and
    the worker node is built from the real `worker_model(settings)`. This is the
    same request-level proof as the `ToolUseBlock` test below.
  - **Asserts:**
    - `payload["thinking"] == {"type": "disabled"}`;
    - no `output_config`;
    - no `temperature`, `top_p` or `top_k`, top level or in `extra_body`;
    - `model == "claude-haiku-5-5"`;
    - `max_tokens == 1024`;
    - `WorkerReply` is the only tool, unforced;
    - and, with `warnings` set to `error`, no library warning.
  - **Today:** it fails on `payload["thinking"]`.
  - **Mutants it kills:**
    - the keyword not passed through `make_model`;
    - `worker_model` not passing it;
    - `adaptive` in place of `disabled`;
    - an effort added.
- **The other roles don't carry it:**
  - **The planner:** the payload guard (`tests/test_nodes.py:398`) still bans
    `thinking`, unedited. `test_the_planner_model_is_the_strong_model_with_its_own_limit`
    gains `assert model.thinking is None`.
  - **The baseline:** `test_the_request_payload_is_accepted_and_carries_no_sampling_parameter`
    (`tests/test_baseline.py:555`) adds `"thinking"` to its banned set, for
    `strong` and `cheap`, forced and not. `test_make_model_builds_the_configured_chat_model`
    gains `assert model.thinking is None`.
  - **Mutants these kill:**
    - `thinking` defaulted to `disabled` in `make_model`;
    - `thinking` set for every `which == "cheap"`, which the planner test alone
      would miss.
  - **The reader and synthesiser:** they arrive with §15 and build through
    `make_model` without the keyword, so the default applies. Their own tests
    are §15's.
- **The cut-off gap, with fakes** (subtask 2):
  - **`test_a_reply_cut_off_twice_says_so`:**
    - **Setup:** `Settings(worker_max_output_tokens=512)`, and `reply(("WorkerReply",
      {}), stop_reason="max_tokens", tokens=(100, 512))` twice.
    - **Asserts:**
      - two calls;
      - the second call's last message holds `cut off at the output cap of 512
        tokens`;
      - the gap is exactly `worker 1: no valid result after 2 attempts: reply:
        cut off at the output cap of 512 tokens`;
      - `tally == Tally(model_calls=2, input_tokens=200, output_tokens=1024)`;
      - `hits == ()`, `confidence == "low"`.
    - **Mutants it kills:** a hard-coded cap, a changed `"max_tokens"` string, and
      `CUT_OFF` dropped.
  - **`test_a_cut_off_reply_then_a_valid_reply_succeeds`:**
    - cut off with `{}`, then `worker_reply((IDS[0], "x"))`;
    - one hit, no gap, two calls.
    - This is the intent's "a worker no longer loses its brief … in the faked
      case".
  - **The parametrised cut-off shapes:**
    - `{}`;
    - a partial `{"hits": [{"id": IDS[0]}]}`;
    - text only with no tool call.
    - Each, at `max_tokens`, gives the `CUT_OFF` gap. This kills a check placed
      only on the `args is None` path, or only on the validation path.
  - **`test_a_valid_reply_that_stopped_at_max_tokens_is_used`:**
    - one call, the hit kept, no gap.
    - This kills a check placed before validation.
  - **No stop reason, or another one, is unchanged:**
    - `tests/test_nodes.py:730-748` stays green unedited;
    - `{}` with `stop_reason="end_turn"` still gives `hits: Field required;
      confidence: Field required`.
    - This kills a `_cut_off` that is true for any stop reason.
- **Through a real `ChatAnthropic`, offline**
  (`test_a_cut_off_reply_from_the_real_model_class`):
  - **Setup:** patch `_create`, as `_real_planner` does. It returns, twice, a
    `Message` (`model="claude-haiku-5-5"`) with
    `ToolUseBlock(type="tool_use", id="toolu_test", name="WorkerReply", input={})`
    and `stop_reason="max_tokens"`. The node is built from
    `worker_model(Settings(..., worker_max_output_tokens=512))`.
  - **Asserts:**
    - the `CUT_OFF` gap with 512;
    - both captured payloads carry `thinking == {"type": "disabled"}`, so the
      retry turns it off too.
  - This is the pass 9 guard that `stop_reason` really reaches
    `response_metadata` from langchain-anthropic 1.9.0.

## Validation

- `npm run verify` green.
- `npm run check:intent` PASS. A fix with a test that changed.
- **Review tier: Attested.**
  - The paths are `src/mediathek/nodes.py`, `src/mediathek/baseline.py` and
    tests. None is a Reviewed path: there are no prompts, no `config.py` and no
    `.env.example`.
  - The cut-off problem line is model-facing text inside `_correction`, in
    `nodes.py`, not in `prompts/**`.
- **Live check: owed.**
  - Rule 1 applies, because the diff touches `nodes.py` and `baseline.py`.
  - Rule 3 applies too: Haiku's output with thinking off, on real input, is
    model output.
  - **Steps:** with the keys loaded and the local Langfuse running
    (http://localhost:3000), run these in the worktree:
    1. `uv run mediathek research "Wie haben ARD und ZDF in den letzten zwei
       Jahren über Hitzewellen berichtet?"`
    2. the same command again, because the heatwave question failed in three of
       its workers;
    3. `uv run mediathek research "Welche Dokumentationen über Wärmepumpen hat
       der NDR?"`
    4. `uv run mediathek research "Welche Dokumentationen und Reportagen gibt es
       über Leuchttürme an der Nord- und Ostsee?"`
  - **You should see in the terminal:**
    - no gap containing `Field required`;
    - every worker with candidates showing hits, or a gap that names its cause;
    - no traceback, and no `thinking` or sampling-parameter error.
  - **In Langfuse,** every `claude-haiku-5-5` generation of the four
    `mediathek-graph` traces shows:
    - a stop reason other than `max_tokens`;
    - 0 reasoning tokens;
    - output tokens below 1_024.
  - **The owner judges** whether each worker's picks still look sensible for its
    brief, against the §15/§16 runs of 2026-12-13. Only the owner can judge
    this.
  - A remaining cut-off would show as `reply: cut off at the output cap of 1024
    tokens`. Record it, but it isn't a failure of this fix. If it happens, the
    cap is the next question.

## Assumptions I made

- **The cap stays at 1_024.** With no reasoning, the largest successful visible
  output was 815 tokens, so the cap leaves 209 tokens of headroom.
- **Cost: it goes down.**
  - **The worst case is unchanged:**
    - 2 calls × 1_024 output tokens per worker, which `ATTEMPTS = 2` bounds;
    - 10_240 for a run of 5 workers, 5.1% of the 200_000 budget.
    - Before, reasoning tokens took up to that same cap and were billed as
      output. Now every billed output token is visible reply.
  - **The expected spend drops:**
    - successful calls no longer spend up to 766 tokens thinking;
    - the cut-off calls (13 of 23, 383 to 1_024 reasoning tokens each) and the
      retries they forced should mostly disappear, along with the retries'
      re-sent candidate lists.
  - **No new call.** `ATTEMPTS` stays 2. No `max_model_calls` setting exists.
  - **The budget:** `run_token_budget` is still checked at dispatch (spec I6).
- **The cut-off correction ("fewer, shorter picks") is dropped.**
  - It was designed against picks overflowing the cap. The trace showed
    thinking overflowing it, and thinking is now off.
  - No call in the trace came near the cap with visible output alone.
  - The existing `_correction` already tells the model the cause, through the
    `CUT_OFF` problem line.
  - A special correction would add a function, tests and model-facing wording
    for a failure nobody has seen. If the live check or a later run shows
    visible-output cut-offs, it is a new fix.
- **`WORKER_THINKING` is a constant, not a setting.** A `MEDIATHEK_*` variable
  would invite turning thinking back on, which is this bug.
  - **The cheap model can be overridden.** If `MEDIATHEK_MODEL_CHEAP` names a
    model that refuses `disabled` (`claude-sonnet-5-5` through the library;
    Opus 5.5 at the API), each worker ends with a truthful `model call failed`
    gap. Nothing is silent.
  - A per-model table like the tagger's `THINKING_OFF` would cover that. It is
    left out until a second cheap model is actually used.
- **No effort is set.** Haiku 5.5's default effort, `medium`, is within the
  `high`-or-below range that `disabled` needs. An explicit effort is one more
  value with nothing to gain.
- **Rejected alternatives:**
  - **B, effort `low` with a 2_048 cap.** Thinking stays on and stays unbounded
    within the cap. The trace's cut-off calls spent 383 to 1_024 tokens
    thinking, so a lower effort only shifts that range. The cap would double the
    worst case to 4_096 per worker, 20_480 per run.
  - **C, a 4_096 cap only.** That is the top of the range. It quadruples the
    worst case to 8_192 per worker, 40_960 per run (20.5% of the budget). It
    pays for thinking that the successful calls (0 to 766 reasoning tokens)
    show isn't needed, and it still moves the edge rather than removing it.
  - **The earlier draft** (a 2_048 cap plus a "fewer, shorter picks" retry):
    superseded. The correction doesn't shorten thinking, and the cap only
    moves the edge (trace finding).
  - **A third attempt:** it would change §9 B7, and add a call per failing
    worker.
- **The planner and §15's reader are left alone,** per the owner ("only the
  worker changes"). The reader is also `claude-haiku-5-5` with default thinking.
- **No `blocked_by`.** §15 isn't needed (intent, Assumptions).
- **No README change.** The README doesn't describe the worker's model
  settings.

## Progress

<!-- The implementer appends here, one entry per phase: date, commits, what
shipped, test counts, anything that diverged from the plan. Nothing above
this line is the implementer's to edit. -->

### 2026-12-22 — subtasks 1 and 2

- **Commits:** `33c2af6` (thinking off for the worker), `c435ab5` (the cut-off gap).
- **Shipped:** `make_model` takes an optional `thinking`; `worker_model` passes
  `WORKER_THINKING = {"type": "disabled"}`; `_cut_off` and `CUT_OFF` in the
  worker's reply loop. The failing-first test failed on `KeyError: 'thinking'`.
- **Tests:** `test_nodes`, `test_baseline`, `test_synthesis`, `test_graph` and
  `test_architecture`: 269 passed. ruff check, ruff format --check and mypy
  clean. 13 mutants tried, all killed. `npm run verify` not run yet (heavy-step
  slot held elsewhere).
- **Verified entries after §15 merged:** all still hold in meaning. Moved lines:
  `cli.py:227` is `:241`; in `nodes.py`, planner `make_model` `:58` is `:59`,
  `worker_model` `:189-192` is `:190-193` (before this change), and `ATTEMPTS`,
  `_refusal`, `_tool_args`, `_correction`, `NO_REPLY`, `_reply_problems` and the
  reply loop sit about one line lower. §15 added `ask_checked`, which the worker
  doesn't use; `synthesis.py:76,82` call `make_model` without the keyword.
- **Divergences:** `baseline.py` grew by 5 lines, not about 3 (494 to 499; the
  formatter splits the signature). The limit is 500, and §17 also edits this
  file, so whichever merges second should check it. `nodes.py` grew to 373
  (352 before). Added one test not named in Subtask 2's list but described
  under Tests, `test_an_invalid_reply_with_another_stop_reason_names_the_fields`.

### 2026-12-22 — subtask 3, close

- **Verify:** run by the coordinator on `cfa0b54`: ruff check and format clean
  (166 files), mypy clean (43 files), pytest 972 passed, kit tests 679 passed,
  0 failed. `check:intent`: PASS (intent 20, fix).
- **Commits:** this one, which sets `status: in-review`.
- **Divergences:** none further.

### 2026-12-22 — round 1 rework

- **Commit:** `216f8b1`, F1 fixed: the comment above `WORKER_THINKING` now matches
  the trace finding. Comment only.
- **Ran:** `ruff check` clean; `tests/test_nodes.py` 74 passed;
  `ruff format --check src tests experiments` clean (54 files).
- **Open:** the unscoped `ruff format --check` fails on the Python block in
  `review.md` (live-check step 1, committed at `2950970`), so `npm run verify`
  would fail on it. Not edited here.
