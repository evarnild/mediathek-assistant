<!-- generated-by: mediathek-assistant/build-plan@0.3.0 -->
# §17 plan — Tracing per node and a cost tally the comparison can use

Intent: [intent.md](intent.md) · Spec: [spec.md](spec.md)

Approved before any code exists. If the plan turns out wrong mid-execution,
stop, fix the plan, and re-approve — don't push through.

**Base.** Re-read on `main` at `e6a8af6`, **plus §15's branch**
`feat/15-subtitle-reader-and-synthesiser` at `90a44a2` (in rework: its
worktree has uncommitted edits to `answering.py`, `synthesis.py` and their
tests), **plus §16's** `fix/16-planner-terms-find-nothing` at `eda1709`
(changes the worker's search loop in `nodes.py` and `WorkerResult.searches`).
§17 is `blocked_by: 15`; this plan is built only after §15 and §16 merge.
Citations marked **§15** are from `git show 90a44a2:<path>`; the
implementer re-checks every one on `main` before starting (Subtask 0).

## Goal

After one `mediathek research` (or `plan`, or `ask`) run, the output, text
and `--json`, shows where the run's spend went: per node and model, the calls,
tokens, wall time and cost in USD, with totals equal to today's stats line.
The state of a graph run holds the raw material: one spend line per node
instance (`GraphState.spend`). Money is computed from it at report time, with
prices from `config.py`. The baseline's `RunStats` carries the same breakdown,
so 3.4 can compare like with like without re-running anything. In Langfuse,
one `mediathek-graph` trace per run shows the command, the plan, the workers
and readers side by side (each with `position` and `goal`), their outputs as
JSON, the model calls under the model's id, and the answer. When the trace
can't be sent, one stderr line says so. The README tells a newcomer how to run
a local Langfuse.

## Risks

- **REVIEW-POLICY pass 9: provider libraries restrict sampling parameters.**
  Subtask 5 gives `make_model`'s `ChatAnthropic` a `name` (the run name).
  `name` is a LangChain runnable field, not an API parameter. The offline
  payload test (`tests/test_baseline.py:544`) is extended to assert that the
  payload holds no `name` key and still no sampling parameter.
- **Tests that pass whatever the code does.**
  - A sum check over `spend` that also passes when every line is zero. AC1's
    tests use distinct token counts per fake reply, and assert each instance's
    line, not only the sums.
  - A trace test that passes because the `Recorder` never sees metadata. The
    test asserts the exact `position` and `goal` values per worker and reader
    run, and the `command` value on the root.
  - A B11 test that passes because nothing was built. The test asserts the
    line is printed with keys set and the check failing, and that nothing is
    printed with no keys, and with keys and a passing check.
  - Mutation targets for review pass 4 are listed under Tests.
- **Stale line citations.** §15 is in rework, so its line numbers in
  `synthesis.py` and `answering.py` will move; `nodes.py` moves again with
  §16. Subtask 0 re-reads them on merged `main`.
- **The 500-line limit** (`scripts/size-budget-lib.mjs:8`, `LIMIT = 500`;
  `scripts/size-baseline.json` is `{}`). On §15, `state.py` is at exactly
  500, `cli.py` at 499 and `baseline.py` at 494. Each grows in this intent,
  so "Where this goes" moves code out of all three. No file passes 500 and
  no `budget:` line is needed. A miscount fails `check:intent`; the
  implementer runs `npm run size:baseline` after each subtask.
- **The trace shape depends on SDK internals.**
  - Langfuse 5.3.0 and LangGraph 1.3.0 are newer than any documentation.
    Every mechanism below was read in `.venv` or probed offline with the
    repo's fakes. A minor SDK upgrade can still change callback signatures,
    so the subclass passes `**kwargs` through untouched.
  - The live check (AC9) is the only proof that Langfuse shows it as
    intended (spec I5).
- **Tracing must never fail or slow a run** (intent constraint).
  - The new handler hooks and the delivery check catch every exception.
  - The delivery check runs after the output is printed. When the host
    accepts the TCP connection but never answers, it can add up to the SDK's
    5 s API timeout (`langfuse/_client/client.py:356`) to the command's exit.
    It never adds to the run itself.
  - The SDK's own exit flush, unchanged, already waits up to the same
    timeout when Langfuse is down.
- **Global state in `tracing.py`.** The delivery check needs the client the
  run built. A module-level record could leak between tests, so an autouse
  fixture in `tests/conftest.py` clears it. Without that clearing, one test's
  fake client would be checked in a later test.
- **`no_implicit_reexport` (mypy `strict = true`, `pyproject.toml`).** Moving
  `Tally` and `RunStats` means every importer must import from the new home.
  mypy finds any it misses.
- **Moving code is refactoring inside a feature** (pass 1). The three moves
  (`Tally`/`add_tallies`, `RunStats`, the CLI's stats builders) are planned
  here for the size limit and principle 3. They are moves only: no wording,
  field or behaviour change beyond the spec's.

## Verified against the codebase

Re-read on `main` at `e6a8af6`; **§15** = `90a44a2`; **§16** = `eda1709`.

**State and spend**
- §15 `src/mediathek/state.py:324-346` — `class Tally(_Frozen)` (`model_calls`, `input_tokens`, `output_tokens`, `total_tokens`), docstring "Cost in money is computed from tokens at report time, not stored."; `add_tallies`. Main: `state.py:322`, `:339`.
- §15 `src/mediathek/state.py:396-401` — `WorkerTask`: `brief`, `position`, `tally`.
- §15 `src/mediathek/state.py:479-500` — `GraphState`; line 500 is `tally: Annotated[Tally, add_tallies] = Tally()  # every model-calling node, by adding`. The file is 500 lines.
- §15 `src/mediathek/answering.py:47-53` — `ReadTask`: `entry` (`ReadEntry`: `position`, `brief`, `hit`), `goal`, `question`, `tally`.
- `PROGRESS.md:13` — "Run budget is in tokens (200000), not money: token counts come from the API, a price table would drift."

**Nodes**
- §15 `src/mediathek/nodes.py:89-95` — `_usage(message)` reads `usage_metadata`, returning a `Tally` with no calls.
- §15 `src/mediathek/nodes.py:125-165` — `make_planner`; returns `plan`, `plan_gaps`, `tally`; counts a failed call (`:141`).
- §15 `src/mediathek/nodes.py:219-295` — `make_search_worker`; returns `worker_results`, `tally`; a spent budget returns `Tally()` (`:239-241`), no hits returns `Tally()` (`:262-263`).
- §15 `src/mediathek/nodes.py:301-339` — `ask_checked`, the readers' and synthesiser's loop.
- §16 `src/mediathek/nodes.py` — the worker's search loop gains a `search()` helper and a broader-terms retry. It does not touch `tally` or `_usage`.
- §15 `src/mediathek/synthesis.py:119-172` — `make_subtitle_reader`; returns `quotes`, `reader_gaps`, `quotes_unsupported`, `tally`.
- §15 `src/mediathek/synthesis.py:231-286` — `make_synthesiser`; returns `answer`, `tally`; no hits returns `Tally()` (`:246-248`).

**Graph**
- §15 `src/mediathek/graph.py:67-104` — `build_graph`, where every node is registered with `add_node`. Workers and readers use `input_schema=WorkerTask` / `ReadTask`. Planner and synthesiser have none, so they get the state schema.
- §15 `src/mediathek/graph.py:107-130` — `run_graph`; `execute` returns the full state dict, `RunnableLambda(execute, name=RUN_NAME)` (`:128`), and `runner.invoke(question, {"callbacks": run_callbacks(settings), "run_name": RUN_NAME})` (`:129`). Main: `graph.py:78-79`.

**Baseline**
- `src/mediathek/baseline.py:61-73` — `RunStats` ("What one run cost, for the later comparison with the multi-agent graph."), fields `model` … `latency_s`; `:56` `BaselineError(reason, stats: "RunStats | None")`.
- `src/mediathek/baseline.py:271-286` — `make_model` builds `ChatAnthropic(model=…, max_tokens=…, timeout=…, max_retries=…, api_key=…)`.
- `src/mediathek/baseline.py:340-351` — `_Loop.stats()` builds `RunStats`; `latency_s` is rounded to 3 decimals.
- `src/mediathek/baseline.py:402-406` — `model_calls` is counted after a successful call only. The baseline's spend line copies those counts as they are.
- `src/mediathek/baseline.py:492-494` — `runner.invoke(question, {"callbacks": run_callbacks(settings), "run_name": RUN_NAME})`. Unchanged on §15.

**CLI** (§15 `src/mediathek/cli.py`)
- `:171-175` — `_stats_line(stats: baseline.RunStats)`.
- `:228-232` — `_ask_failed` prints `_stats_line(stats)` on stderr.
- `:249` — `ask --json` dumps `run.stats.model_dump()`.
- `:261-275` — `_plan_stats` (a dict: `model`, `model_calls`, `input_tokens`, `output_tokens`, `latency_s`) and `_plan_stats_line`.
- `:303-307` — `_plan_failed` prints the stats line.
- `:362-380` — `_research_stats` (`model_calls`, `input_tokens`, `output_tokens`, `searches`, `subtitle_reads`, `latency_s`; uses `answering.subtitle_reads`) and `_research_stats_line`.
- `:415-439` — research output. The stats line is the last block before `HONESTY_LINE`, in both the no-answer and the answer branch (`_answer_tail`, `:201-205`).
- `:443-495` — `main` dispatches per command.
- `:30-37` — `_show_settings` prints every `Settings` field, so a new one shows in `mediathek config`.

**Config and tracing**
- §15 `src/mediathek/config.py:45-49` — `model_strong = "claude-sonnet-5-5"` and `model_cheap = "claude-haiku-5-5"`; `:86-95` holds the Langfuse keys and `langfuse_host`; `:97-105` is the blank-credential validator.
- `src/mediathek/tracing.py:15-32` — `_make_handler` builds `Langfuse(public_key, secret_key, base_url)` and returns `CallbackHandler(public_key=…)`; `:35-39` `run_callbacks`.
- `tests/test_tracing.py:42-63` — monkeypatches `tracing.Langfuse` and `tracing.CallbackHandler`.

**Tests**
- `tests/conftest.py:14-20` — the autouse `isolated_environment` clears `MEDIATHEK_*` and `LANGFUSE_*`.
- `tests/fakes.py:50-55` — `FakeChatModel` has `model = "fake-model"`. `:95-101` — `KeyedChatModel` has no `model` attribute.
- `tests/fakes.py:134-176` — `Recorder` records chain, chat-model and tool starts with their parents. It does not record metadata or outputs.
- `tests/test_graph.py:49-71`, `:217-243` — trace tests monkeypatch `mediathek.tracing._make_handler` to return a `Recorder`.
- `tests/test_cli.py:16` imports `RunStats` from `mediathek.baseline`; `:815` builds one. `:60-67` is the invalid-setting test pattern.
- `tests/test_baseline.py:544-558` — the offline payload test (pass 9).
- §15 `tests/test_architecture.py:19-32` — `LAYERS`, with `answering` in core.

**Kit**
- `scripts/size-budget-lib.mjs:8` — `LIMIT = 500`.
- `scripts/size-baseline.json` — `{}`.
- §15 `scripts/intent-check-lib.mjs:156` — `CORE_CODE` lists `state|subtitles|search|answering|api|nodes|graph|baseline|synthesis`.

**Installed libraries** (read in `.venv`, probed offline with `tests/fakes.py`)
- `langgraph/types.py:858` — `Send.__slots__ = ("node", "arg", "timeout")`. A `Send` carries no metadata or config, so per-instance metadata can't ride on it.
- Probe: a `Send` node's `on_chain_start` receives the `WorkerTask` itself as `inputs`. Its metadata holds only `langgraph_*` keys and `ls_integration`. Its `on_chain_end` receives the update dict. The root run's output is the whole state dict.
- `langfuse/langchain/CallbackHandler.py:531-620` — `on_chain_start(serialized, inputs, *, run_id, parent_run_id, tags, metadata, **kwargs)` passes `metadata` to the span; `:789` `on_chain_end(outputs, …)`.
- `langfuse/langchain/CallbackHandler.py:409-421` — a span is named by `kwargs["name"]`, else `serialized["name"]`. Probe: a chat model built with `name="claude-haiku-5-5"` reports `serialized["name"] == "claude-haiku-5-5"`; without one it reports the class name.
- `langfuse/_utils/serializer.py:196-213` — pydantic models are dumped and tuples become lists, so outputs are already JSON. Subtask 5 still converts them explicitly, so readability doesn't depend on this serializer.
- `langfuse/_client/client.py:3547-3575` — `auth_check()` calls `api.projects.get()` and returns True. It re-raises API errors (`langfuse.api.core.api_error.ApiError`, `status_code`) and anything else as raised. `:356` — the API timeout defaults to 5 s.
- `langfuse/_client/client.py:2373` — `flush()` returns `None`. The OTLP exporter's failure reaches only a log line (`opentelemetry/exporter/otlp/common/http.py:221-233`), so a flush can't confirm delivery (spec I6).
- `pydantic_settings` 2.16.4 exports `NoDecode`.

## Where this goes

**New modules** (both core, pure)

- `src/mediathek/spend.py` holds what a run spends and what it costs: the
  tally, one spend line per node instance, prices applied at report time, and
  the per-node summary with its text. It is a leaf: stdlib and pydantic only.
  - `Tally` and `add_tallies`, moved verbatim from `state.py`, docstring
    included;
  - `SpendLine` (B1): `node`, `position: int | None`, `model`,
    `model_calls`, `input_tokens`, `output_tokens`, `seconds`, all ≥ 0;
  - `PricedLine` (B6 as amended): `position`, `model_calls`,
    `input_tokens`, `output_tokens`, `seconds`, `cost_usd: float | None`,
    one instance's line with its cost;
  - `SpendGroup` (B5): `node`, `model`, `instances`, `model_calls`,
    `input_tokens`, `output_tokens`, `seconds`, `cost_usd: float | None`,
    `lines: tuple[PricedLine, ...]` in position order (B6 as amended);
  - `Prices = Mapping[str, tuple[float, float]]`;
  - `line_cost(line, prices) -> float | None` (B4);
  - `summarise(lines, prices) -> tuple[SpendGroup, ...]` (B5), in
    `NODE_ORDER = ("planner", "search_worker", "subtitle_reader",
    "synthesiser", "baseline")`, any other node after these by name;
  - `total_cost(groups) -> float | None` and `unpriced(groups) -> tuple[str, ...]`;
  - `spend_block(groups) -> list[str]` (`Spend:` and B6's rows);
  - `cost_suffix(groups) -> str` (` · $<total>` or ` · $? (no price for <model>)`).
- `src/mediathek/run_stats.py` holds the numbers each command reports about
  its run, as typed models with their stats line. It imports `state`,
  `answering` and `spend`.
  - `RunStats`, moved from `baseline.py` with its fields unchanged, plus
    `spend: tuple[SpendGroup, ...] = ()` and `cost_usd: float | None = None`
    (B8), and `baseline_stats(...)`, which builds it from the loop's counts
    and the prices;
  - `PlanStats` and `ResearchStats` replace the CLI's stats dicts. The
    existing keys come first and in today's order, then `cost_usd` and
    `spend` (B6, B7). Each has a `line()` that is today's stats line plus
    `cost_suffix`;
  - `plan_stats(state, model, latency_s, prices)` and
    `research_stats(state, reader_hits, latency_s, prices)` replace
    `cli._plan_stats` / `cli._research_stats`. Their bodies are moved, and
    `reader_hits` is passed in because core never imports `config`.

**Modules touched**

- `state.py` loses `Tally`/`add_tallies` (−23 lines), imports them and
  `SpendLine` from `spend`, and gains one field:
  `spend: Annotated[tuple[SpendLine, ...], operator.add] = ()  # every model-calling node, by adding`
  (B2). About 500 → 479.
- `nodes.py`, `answering.py` and `synthesis.py` import `Tally` (and
  `add_tallies`) from `spend` instead of `state`.
- `nodes.py` gains `with_spend(node, model_id, body, position)`. It wraps a
  node function with `functools.wraps`, so LangGraph still sees the
  signature and the type hints. It times the call with `time.monotonic()`
  around the whole body, and adds `"spend": (SpendLine(...),)` built from
  the update's own `tally`. So the B2 invariant holds by construction, and
  §8 I6 holds: each node still returns only its own increment. No node body
  changes, which keeps §16's worker edit conflict-free. About 339+§16 → 370.
- `graph.py`:
  - registers every model-calling node through `with_spend`, with the model
    id `str(getattr(model, "model", None) or <settings.model_strong |
    model_cheap>)`. The position is `None` for planner and synthesiser,
    `task.position` for workers and `task.entry.position` for readers;
  - `run_graph` passes `metadata={"command": "plan" if workers is None else
    "research"}` (B9). The command is derived, since `plan` is exactly the
    planner-only graph; a code comment says so (principle 11);
  - `execute` keeps the final state for `run_graph` to return and returns
    `_trace_output(state)` as the root run's output: `{"answer": …}` when
    there is one, else `{"plan": …, "worker_results": …}`.

  About 130 → 165.
- `baseline.py`:
  - loses `RunStats` (−14) and imports it from `run_stats`;
  - `stats()` calls `baseline_stats(...)` with `self.settings.model_prices`;
  - `make_model` gains `name=<the model id>`, so model calls are named by
    model in the trace (B9) for graph and baseline alike;
  - `run_baseline` adds `"metadata": {"command": "ask"}` (B10).

  About 494 → 488.
- `config.py` gains `model_prices` (B3), about 110 → 128.
- `tracing.py`:
  - gains `ReadableRuns`, a callback mixin. Its `on_chain_start` adds
    `position` and `goal` to `metadata` when `inputs` is a `WorkerTask` or
    `ReadTask`, and converts `inputs` to JSON types. Its `on_chain_end`
    converts `outputs` to JSON types with `pydantic_core.to_jsonable_python`
    (already imported by `cli.py`). Both hooks catch every exception and
    fall back to the untouched arguments;
  - `_make_handler` returns `_Handler(ReadableRuns, CallbackHandler)` and
    records `(host, client)` of the client it built;
  - gains `trace_problem() -> str | None` (B11), which takes the record and
    clears it. With no record it returns None. Otherwise it calls the
    client's `auth_check()`:
    - an `ApiError` with status 401 or 403 gives `rejected the keys`;
    - any other exception, or a False return, gives `could not be reached`;
    - success gives None, so nothing is printed.

  It never raises. About 39 → 100. Tracing stays Langfuse-only and is the
  only module that imports it.
- `cli.py`:
  - loses `_plan_stats`, `_plan_stats_line`, `_research_stats` and
    `_research_stats_line` (−38), and uses `run_stats`;
  - `_stats_line` appends `cost_suffix(stats.spend)`;
  - research text puts `spend_block(...)` immediately before the stats line
    in both branches;
  - JSON uses `stats.model_dump(mode="json")`, so tuples become lists and
    `_cleaned` reaches every string;
  - `main` prints `tracing.trace_problem()` on stderr after the command
    returns, if it is not None, and returns the command's exit code
    unchanged.

  About 499 → 475. Every printed stats line still passes through `_clean`.
- `.env.example` documents `MEDIATHEK_MODEL_PRICES` (Reviewed path:
  credentials file; no secret added).
- `README.md` gains the Langfuse section (B12).
- Kit bookkeeping for the two new core modules, as §15 did for `answering`:
  - `tests/test_architecture.py` `LAYERS` gains `"spend": CORE` and
    `"run_stats": CORE`;
  - `docs/architecture.md` principle 1 and its layer table name them;
  - `CLAUDE.md`'s layer table, its "Today only … exist" line and
    "Kit bookkeeping" `CORE_CODE` line name them;
  - `scripts/intent-check-lib.mjs:156` `CORE_CODE` adds `spend|run_stats`,
    with its test in `scripts/intent-check-lib.test.mjs` (Reviewed: kit
    enforcement; the intent is Reviewed anyway).
- Tests touched or added: `tests/test_spend.py`, `tests/test_run_stats.py`
  (new), `tests/test_state.py`, `test_nodes.py`, `test_graph.py`,
  `test_config.py`, `test_cli.py`, `test_baseline.py`, `test_tracing.py`,
  `tests/fakes.py` (`Recorder` also records `metadata` and chain outputs),
  `tests/conftest.py` (clear `tracing`'s record).

**Why there** (`docs/architecture.md`)

- Principle 3: the pricing, grouping, row text and stats lines are logic, so
  they go in the core, and the CLI only wires and prints.
- Principle 9: the new logic is pure and tested without I/O.
- Principle 1: `spend.py` and `run_stats.py` import only stdlib, pydantic
  and core.
- Principle 4: prices live only in `config.py`, and Langfuse only in
  `tracing.py`. The spend line is built from the node's own `tally`, never
  counted a second time.
- Principle 6: `spend.py` is a leaf because `state.py` must import
  `SpendLine` for `GraphState`. If it also held the stats builders, which
  need `GraphState`, the two modules would import each other. That is why
  there are two modules.
- The clock read (`time.monotonic`) stays in the agents layer (`nodes.py`),
  as `baseline.py` keeps its own `_now`.
- Moving `Tally` and `RunStats` gives each concept one home next to its
  cost, and keeps `state.py`, `baseline.py` and `cli.py` under 500 (principle 8).

**Budget lines:** none. The targets: `state.py` ≈ 479, `baseline.py` ≈ 488
and `cli.py` ≈ 475. If a count lands over 500, stop and fix the plan rather
than add a line.

## Subtasks

0. **Re-check on merged `main`.**
   - Confirm §15 and §16 are merged.
   - Re-read every citation above, and note moved line numbers in Progress.
   - Run `npm run verify` green before any change.
1. **`spend.py`, and `Tally` moved** (B1 types, B2, B4, B5; AC3).
   - Create `spend.py` with `Tally`/`add_tallies` moved verbatim and the
     functions listed above.
   - `state.py` imports from it and gains `GraphState.spend`.
   - Repoint every `Tally`/`add_tallies` import (`nodes.py`,
     `answering.py`, `synthesis.py`, tests).
   - Do the kit bookkeeping for `spend` (`LAYERS`, `docs/architecture.md`,
     `CLAUDE.md`, `CORE_CODE` and its test).
   - Write `tests/test_spend.py`, and point `tests/test_state.py`'s tally
     tests at `spend` with unchanged assertions.
2. **Prices in `config.py`** (B3; AC2).
   - Add `model_prices: Annotated[dict[str, tuple[NonNegativeFloat,
     NonNegativeFloat]], NoDecode]`, defaults
     `{"claude-sonnet-5-5": (2.00, 10.00), "claude-haiku-5-5": (0.10, 0.50)}`.
   - Add a comment dated to the Claude API model table (cached
     2026-11-03), and the note that Haiku's price is the ≤100K-prompt rate,
     far above this project's calls (spec I4).
   - Add a `mode="before"` validator that parses a string as JSON and raises
     `ValueError("MEDIATHEK_MODEL_PRICES: …")` on malformed JSON. A pydantic
     `ValidationError` naming `model_prices` then comes out, which the CLI
     already reports, instead of pydantic-settings' `SettingsError` and a
     traceback.
   - Document it in `.env.example`, and update `mediathek config`'s
     expected output in `test_cli.py`.
3. **Spend lines through the graph** (B1, B2; AC1).
   - Add `nodes.with_spend` and register every node through it in
     `build_graph`.
   - Add tests in `test_nodes.py` (the wrapper alone) and `test_graph.py`
     (whole faked runs).
4. **Stats models and the output** (B6, B7, B8; AC4, AC5).
   - Create `run_stats.py`: move `RunStats` in from `baseline.py` and the
     four stats helpers in from `cli.py`, and add `baseline_stats`.
   - `baseline.stats()` uses `baseline_stats`.
   - `cli.py` uses the models, prints the `Spend:` block and the suffix, and
     writes `cost_usd` and `spend` in `--json`.
   - Do the kit bookkeeping for `run_stats`.
   - Write `tests/test_run_stats.py`, and update `test_cli.py` (the
     `RunStats` import, plus new cases) and `test_baseline.py`.
5. **A readable trace** (B9, B10; AC6).
   - In `tracing.py`, add the `ReadableRuns` mixin and `_Handler`.
   - In `graph.py`, add the `command` metadata and `_trace_output`.
   - In `baseline.py`, add `make_model(name=…)` and `{"command": "ask"}`.
   - In `tests/fakes.py`, the `Recorder` also records `metadata` and chain
     outputs.
   - Adapt `test_tracing.py` (it now monkeypatches `tracing._Handler`, not
     `CallbackHandler`), and add the trace tests in `test_graph.py` and
     `test_baseline.py`.
   - Extend the payload test (pass 9).
6. **The undelivered-trace line** (B11; AC7).
   - Add `tracing.trace_problem` and the record, the call in `cli.main`, and
     the autouse fixture in `conftest.py` that clears the record.
   - Write tests in `test_tracing.py` and `test_cli.py`.
7. **README and bookkeeping** (B12; AC8).
   - Write the README's "Tracing with a local Langfuse" section with B12's
     five points.
   - Correct the `research` command line, which still says "the plan plus
     one search worker per brief" if §15 hasn't already updated it.
   - Update `CLAUDE.md`'s module and commands lines.
   - Write the Progress entry, then set `status: in-review`.

Each subtask ends with `npm run verify` green and its own commit.

## Tests

Every model and every Langfuse call is faked. Nothing reaches the network.

**AC1** (B1, B2): `tests/test_nodes.py`, `tests/test_graph.py`
- `with_spend` on a fake node returning `tally=Tally(1, 30, 7)` gives exactly
  one line `("planner", None, "m", 1, 30, 7, seconds ≥ 0)`, and the update's
  other keys are unchanged.
  - Mutation: drop the line, or build it from anything but the update's
    `tally`.
- `with_spend` on a node returning `Tally()` gives one line with zero calls.
- `seconds` is measured around the body: with a fake body that advances a
  monkeypatched `time.monotonic` by 2.5 s, `seconds == 2.5`.
  - Mutation: time only part of the body, or swap start and end.
- A faked `research` run with three briefs, two readers and the synthesiser
  (distinct token counts per reply), then a failed worker call, a worker
  without hits, and a spent budget (`run_token_budget=40`):
  - one line per instance with the right node, position and model id;
  - the sums over `spend` equal `tally` in each case.
  - Mutation: a wrong position source, the model id from the wrong model, or
    a dropped wrapper on one node, each fails a named node's assertion.
- The planner-only graph has exactly one `planner` line.

**AC2** (B3): `tests/test_config.py`
- The defaults equal the two prices.
- `MEDIATHEK_MODEL_PRICES='{"x": [1, 2]}'` replaces them.
- A negative price, a one-element pair, and `not json` are each a
  `ValidationError` naming `model_prices`. Through `main(["config"])`, the
  exit code is 1, stderr has `invalid setting model_prices` and no
  `Traceback`.
  - Mutation: drop `NonNegativeFloat`, or drop the JSON validator.

**AC3** (B4, B5): `tests/test_spend.py`
- `line_cost`: 1,000,000 input and 100,000 output tokens at (2.00, 10.00) is
  exactly 3.0. An unpriced model gives None.
  - Mutation: swap in and out, or drop the `/1e6`.
- `summarise`:
  - lines given in shuffled order come back in `NODE_ORDER`, with
    `instances` counted, tokens and calls summed, `seconds` the maximum (not
    the sum) and the cost summed;
  - one unpriced line makes its group's cost None.
  - Mutation: `max`→`sum`, or a dropped sort key.
- `total_cost` is None when any group is None, and `unpriced` names that
  model.
- `spend_block`:
  - `×<n>` appears only when n > 1;
  - the row is exactly `search_worker ×3  claude-haiku-5-5  3 calls  300+60 tokens  1.2 s  $0.0001`;
  - an unknown cost prints `$?`.
- `cost_suffix` gives ` · $0.0123`, and ` · $? (no price for x)`.
- `Tally`/`add_tallies` keep their existing tests, now imported from `spend`.

**AC4** (B6, B7): `tests/test_cli.py`, `tests/test_run_stats.py`
- On a faked `research` run, the text output has the `Spend:` block right
  before the stats line, in both the answer and the no-answer case. The
  stats line ends with the suffix, and every other line is byte-identical to
  today's.
- `--json`:
  - `stats` has today's keys, in today's order with today's values, then
    `cost_usd` and `spend`;
  - `spend` groups have exactly B6's nine keys, and each `lines` entry
    exactly its six keys;
  - a faked run with two workers gives one `search_worker` group with
    `instances == 2` and two `lines` in position order, whose sums equal the
    group's counts.
- `plan` prints the suffix, and its `--json` has `cost_usd` and one
  `planner` group.
- The `research failed` and `plan failed` stderr stats lines carry the
  suffix too.
- With `MEDIATHEK_MODEL_PRICES='{}'`, the output prints `$?` and the
  unpriced model, and JSON `cost_usd` is null.
  - Mutation: the block in the wrong place, the suffix dropped from one
    command, or the wrong key order.

**AC5** (B8): `tests/test_baseline.py`, `tests/test_cli.py`
- A faked baseline run's `RunStats.spend` is one `baseline` group with the
  run's model, calls, tokens and `seconds == latency_s`, and `cost_usd`
  priced.
- `ask`'s text line ends with the suffix, and `--json` has both fields.
- A `BaselineError` with stats prints the line with the suffix on stderr.
  - Mutation: a wrong node name, or prices not passed.

**AC6** (B9, B10): `tests/test_graph.py`, `tests/test_tracing.py`, `tests/test_baseline.py`
- A `Recorder` composed with `ReadableRuns` (`class R(ReadableRuns,
  Recorder)`) is returned by a monkeypatched `_make_handler`. A faked
  `research` run then shows:
  - the root named `mediathek-graph`, with the question as input and
    metadata `command == "research"`;
  - `plan` for the planner-only run;
  - each `search_worker` run with `position` 1..3 and its brief's `goal`,
    and each `subtitle_reader` run with its reading-list `position` and
    `goal`;
  - every node run's output `json.dumps`-able with no `default=`, holding
    no `<…object at` repr;
  - the root's output as `{"answer": …}`, or `{"plan", "worker_results"}`
    when there is no answer;
  - each chat-model run nested in its node run, named by the model id.
  - Mutation: drop the metadata, the conversion, or the root output view.
- The mixin's hooks swallow an exception raised by the parent hook and the
  run still completes.
- `ask` with the composed `Recorder` has root metadata `command == "ask"`.
- The payload test still has no sampling parameter and no `name` key.

**AC7** (B11): `tests/test_tracing.py`, `tests/test_cli.py`
- `trace_problem()` with no record is None. With a fake client whose
  `auth_check`:
  - raises `httpx.ConnectError`: `trace not sent: Langfuse at http://localhost:3000 could not be reached`;
  - raises `ApiError(status_code=401)`, then 403: `… rejected the keys`;
  - returns True: None.
  - The record is cleared after one call.
- `main(["research", …])`, `plan` and `ask` with keys set and the check
  faked as failing:
  - stderr's last line is exactly the B11 line;
  - the exit code equals the same run's without keys;
  - stdout is unchanged and `--json` stdout still parses;
  - no `Traceback`.
- With no keys: no such line.
  - Mutation: the wrong reason mapping, printing to stdout, or a changed
    exit code.

**AC8** (B12): manual check in review. The section names the compose file's
source, `LANGFUSE_HOST=http://localhost:3000`, Settings → API Keys, new keys
after a reset, and the B11 line.

## Validation

- `npm run verify` green.
- `npm run check:intent` PASS. The size budget passes with no `budget:`
  line, and core changes are covered by tests.
- `npm run size:baseline` shows no file over 500.
- **Live check: owed.** The diff touches `cli.py`, `tracing.py`, `graph.py`,
  `nodes.py` and `baseline.py` (REVIEW-POLICY "Live checks", rule 1). The
  owner runs spec AC9:
  1. Start a local Langfuse as the new README section says, and load its
     keys and `LANGFUSE_HOST` into `.env`.
  2. `uv run mediathek research "<q>"` for each of the three questions:
     - "Welche ZDF-Sendungen gibt es über das Bienensterben?"
     - "Welche Dokumentationen und Reportagen gibt es über Leuchttürme an der Nord- und Ostsee?"
     - "Gibt es Beiträge über die Restaurierung der Gorch Fock?"

     Each time, check that:
     - the `Spend:` block's calls and tokens add up to the stats line;
     - the cost is plausible (Sonnet tokens × 2/10, Haiku × 0.1/0.5 per
       million);
     - no `trace not sent` line appears.
  3. In the Langfuse UI, open each `mediathek-graph` trace and find:
     - metadata `command: research`;
     - the plan in the `planner` span's output;
     - the `search_worker` spans overlapping in time, each with `position`,
       `goal` and its condensed result as JSON;
     - the `subtitle_reader` spans with their quotes;
     - the `synthesiser`'s answer and the trace's output;
     - model calls named `claude-sonnet-5-5` / `claude-haiku-5-5`.

     Note whether Langfuse's own cost matches the `Spend:` block (spec: out
     of scope, noted only).
  4. `uv run mediathek ask "<q1>"`: the trace has `command: ask`, and the
     stats line has a cost.
  5. Stop the Langfuse containers, and run `research` once more. Stderr ends
     with `trace not sent: Langfuse at http://localhost:3000 could not be
     reached` and the exit code is 0. Then, with a wrong secret key and
     Langfuse up, the line says `rejected the keys`.

## Assumptions I made

- **B6 and I1 disagreed about `--json`; settled by the owner ("17B").**
  The spec was amended on 2026-12-13: each `--json` group carries its
  instances' `lines` (B6, AC4). The text output is unchanged: one row per
  group.
- **Formats the spec leaves open:**
  - the stats-line total has 4 decimals, as the rows do;
  - row seconds have 1 decimal, as the stats lines do;
  - JSON `seconds` is rounded to 3 decimals (as `RunStats.latency_s`), and
    `cost_usd` is unrounded;
  - rows have no prefix or indent, exactly as B6 writes them;
  - several unpriced models are joined with `, ` in `(no price for a, b)`.
- **The B11 mechanism (spec I6) is an auth check after the run**, by the
  client the run built (`auth_check()`, one GET to the trace's own host).
  The installed SDK reports no flush result, and the exporter's failure
  reaches only a log line. So:
  - an export that fails while the host is reachable and the keys are
    accepted is not reported;
  - a 5xx reply counts as `could not be reached`;
  - so does the "no project found" exception from `auth_check`.
- **"Under the model's name"** means the chat-model run is named by its
  model id, through `ChatAnthropic(name=…)` in `make_model`. That also
  renames the baseline's model calls in its trace. B10's "as today" is read
  as "the same structure", and the comparison gains from both traces
  naming models the same way.
- **The `command` metadata is derived in `run_graph`** from whether workers
  are given, not passed in by the CLI. The CLI's `plan` is exactly the
  planner-only graph.
- **The spend line is added by a wrapper**, not by each node body. B1 says
  each node "returns" it, and the registered node does. Building the line
  from the node's own `tally` makes B2's "always equal" hold by
  construction.
- **The baseline's line copies `RunStats` as it is**, including its rule
  that a failed model call is not counted (`baseline.py:402`). Spec B8 asks
  for "its calls", and changing the baseline's counting is out of scope.
- **The three code moves** (`Tally`, `RunStats`, the CLI's stats helpers)
  are in scope because the 500-line limit leaves no room in `state.py`
  (500), `cli.py` (499) or `baseline.py` (494). This plan's brief asked that
  no file pass 500. A `budget: src/mediathek/cli.py +<n>` line is the
  alternative if the owner prefers fewer moves.
- **No new dependency.**
  - `pydantic_core` (already imported by `cli.py`) and `functools`/`time`
    (stdlib) are used.
  - `httpx` and `langfuse.api.core.api_error` are imported in tests only, or
    already installed.

## Progress

<!-- The implementer appends here, one entry per phase: date, commits, what
shipped, test counts, anything that diverged from the plan. Nothing above
this line is the implementer's to edit. -->

### 2026-12-22 — Subtasks 0 to 3 (re-check, `spend.py`, prices, spend lines)

Commits: `88a07a5` (spend module), `c5af60a` (prices), and the spend-line
commit before this entry.

- **Subtask 0.** §15 (`9e2d9d4`) and §16 (`a258537`) are in the base.
  `npm run verify` was green before any change (kit tests, 964 pytest). The
  cited meanings hold; these lines moved:
  - `nodes.py`: `_usage` 89-95 unchanged, `make_planner` 125-169, the worker
    222-312 (with §16's retry), `ask_checked` 318-352;
  - `synthesis.py`: `make_subtitle_reader` 133-205, `make_synthesiser`
    255-308;
  - `CORE_CODE` is now `scripts/intent-check-lib.mjs:184` (kit 0.5.0);
  - the line counts are the plan's (`state.py` 500, `cli.py` 499,
    `baseline.py` 494).
- **Shipped.** `Tally`/`add_tallies` moved to `spend.py` with `SpendLine`,
  `SpendGroup`, pricing and the block and suffix text; `GraphState.spend`;
  `Settings.model_prices` with `.env.example`; `nodes.with_spend` around every
  model-calling node.
- **Tests.** 988 pytest and 679 kit tests, `npm run verify` green after each
  subtask.
- **Divergences.** `spend.py` has its own two-line `_Frozen` base, since it is
  a leaf. The `spend` field's comment is shortened to fit the line limit. The
  `×` in the row and in one test carries `noqa: RUF001`. A spend line takes
  the model's own id when it has one, so the faked runs name `fake-model`.

### 2026-12-22 — Subtasks 4 to 7 (stats and output, trace, unsent line, README)

Commits: `2b2a208` (stats and output), `4dd0738` (readable trace),
`ff9c8a3` (the unsent-trace line), `4c3c0ca` (README and CLAUDE.md).

- **Shipped.** `run_stats.py` (`RunStats`, `PlanStats`, `ResearchStats` and
  their builders); the `Spend:` block, the cost suffix and the `--json`
  fields; `tracing.ReadableRuns` and `_Handler`; the `command` metadata, the
  root output view and model-named chat runs; `tracing.trace_problem` and its
  line; the README sections.
- **Tests.** 1022 pytest and 679 kit tests; `npm run verify` green,
  `check:intent` PASS, no `budget:` line (`state.py` 477, `cli.py` 476,
  `baseline.py` 490). 34 mutants tried by file copy, each killed.
- **Red seen.** Twice `npm run verify` failed only because a suite in
  `scripts/deliver.test.mjs` passed its own 90 s limit (100 to 109 s). That
  file is untouched, and the next run was green each time.
- **Divergences.**
  - `cli.main` dispatches through a new `_run`, so the B11 line has one home.
  - The mixin's `on_chain_start` needs one `type: ignore[arg-type]`:
    Langfuse passes `serialized=None`, the base class type does not allow it.
  - The README also has a short "Spend and cost" section, and links
    Langfuse's self-hosting page rather than one deeper URL.
  - AC6's "model calls under the model's id" is proven on `make_model`'s
    serialised name; the faked graph runs have no model names.
- **Still owed.** The live check (AC9), and the README check in review (AC8).
