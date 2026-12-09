<!-- generated-by: mediathek-assistant/build-plan@0.3.0 -->
# §8 plan — The graph's state and its planner: a question becomes 1–5 search briefs

Intent: [intent.md](intent.md) · Spec: [spec.md](spec.md) (feature only)

Approved before any code exists. If the plan turns out wrong mid-execution,
stop, fix the plan, and re-approve — don't push through.

## Goal

Give the multi-agent graph its shared state and its first node. `state.py`
gains the brief, the plan, the tally, the graph state and a pure plan
validator (spec B1–B5); a new `nodes.py` holds the planner, which asks the
strong model for a structured plan, retries once on an invalid reply, and
otherwise ends partial with the gap stated (B6–B10, B12); a new `graph.py`
runs `START → planner → END` in LangGraph under one traced run (B11); and
`mediathek plan "<question>"` shows the owner the plan (B13–B15). The suite
proves all of it with the existing fake chat model; the owner's live check
(AC12) proves the real model's plans.

## Risks

- **Pass 9, sampling parameters.** The planner builds its own `ChatAnthropic`.
  A `temperature` (or `top_p`, `top_k`, `thinking`) anywhere — on the model or
  in `with_structured_output`'s binding — fails live on `claude-sonnet-5-5`.
  AC7's offline payload test goes through the **same binding the node uses**
  (the gap §7's review L1 left open for the baseline), not a re-implementation.
- **Structured output and the fake model.** `with_structured_output` on
  `ChatAnthropic` forces a tool call and parses it. `tests/fakes.py`'s
  `FakeChatModel` scripts `AIMessage`s with tool calls; whether its
  `bind_tools` accepts what `with_structured_output` passes must be checked
  first (subtask 3). If parsing goes through the model class, the planner
  should bind the plan's schema as a tool itself (`bind_tools([schema],
  tool_choice=<name>)`) and read `tool_calls[0]["args"]`, so the fake and the
  real model take the same path. Validation then stays B5's pure function
  either way.
- **Tests that pass whatever the code does.** A prompt-content test that
  checks only "the prompt is non-empty"; a retry test that doesn't check the
  second request carries the problems; a tally test with zero tokens. Each
  test below names the mutant it kills.
- **LangGraph with a Pydantic state.** Node updates are dicts merged into the
  model; a reducer on `tally` (`Annotated[Tally, add_tallies]`) must be a pure
  function in `state.py` (no `langgraph` import in the core: AC11).
- **The trace shape.** `graph.invoke(..., {"callbacks": ..., "run_name":
  "mediathek-graph"})` must nest the planner and its model call under one run;
  the baseline does this with a `RunnableLambda` parent (`baseline.py:468-469`).
  AC8's recording callback checks it rather than trusting it.
- **Untrusted text.** The question reaches the prompt; model output reaches the
  terminal. The CLI's `_clean` covers terminal controls; B5 keeps the reply to
  schema-valid data; the prompt says the question is data.
- **Stale line citations** below: re-read before launch (`main` moves).
- **Lint cap:** none exists yet.

## Verified against the codebase

Re-read on `main` at `c539cf8`.

- `src/mediathek/state.py:49` — `class Quote(BaseModel)`; `:63` —
  `class Answer(BaseModel)`; the file is 211 lines, core, imports no
  `config`.
- `src/mediathek/search.py:33-44` — `SearchQuery`: `terms` (stripped, 1–200),
  `fields`, `channel: str | None`, `since: date | None` (inclusive,
  client-side), `size` 1–50, `offset`; frozen, `extra="forbid"`.
- `src/mediathek/config.py:23-31` — `model_strong = "claude-sonnet-5-5"`,
  `model_cheap`, `max_workers` (5, 1–5), `max_verifier_loops`,
  `run_token_budget` (200,000), `http_timeout_s` (20.0).
- `src/mediathek/baseline.py:43` — `MODEL_RETRIES = 2`; `:264-275` —
  `make_model`: missing key → `BaselineError("ANTHROPIC_API_KEY is not set
  (see .env.example)")`, `ChatAnthropic(model=…, max_tokens=…,
  timeout=settings.http_timeout_s * 3, max_retries=MODEL_RETRIES,
  api_key=…)`, no temperature; `:278-280` — `load_prompt` reads
  `files("mediathek") / "prompts" / "baseline.md"`; `:40` — `RUN_NAME =
  "mediathek-baseline"`; `:468-469` — the parent `RunnableLambda(execute,
  name=RUN_NAME)` invoked with `{"callbacks": run_callbacks(settings),
  "run_name": RUN_NAME}`.
- `src/mediathek/tracing.py:35` — `run_callbacks(settings)`.
- `src/mediathek/cli.py:25` — `HONESTY_LINE`; `:28` — `_show_settings`;
  `:65` — `_clean`; `:196` — `_cleaned`; `:207` — `_ask_failed`; `:214` —
  `_ask`; `:235` — `main` with the `ask`, `search`, `subtitles`, `config`
  subcommands. 276 lines.
- `tests/test_architecture.py` — `LAYERS` already lists `"nodes": AGENT` and
  `"graph": AGENT`; `CORE_FORBIDDEN_PREFIXES = ("langchain", "langgraph")`.
- `tests/fakes.py:45` — `FakeChatModel(BaseChatModel)` with `bind_tools`
  (`:56`) and `_generate` (`:62`); `:84` — `scripted(*AIMessage |
  Exception)`; `:99-127` — a recording callback handler
  (`on_chain_start`, `on_chat_model_start`, `on_tool_start`).
- `tests/test_baseline.py:542` —
  `test_the_request_payload_is_accepted_and_carries_no_sampling_parameter`
  (§7's pattern: `_get_request_payload` with the bound kwargs, assertions on
  the payload and its `extra_body`).
- `pyproject.toml` dependencies: httpx, langchain-anthropic, langchain-core,
  langfuse, pydantic, pydantic-settings, pyyaml. No `langgraph`.
- `scripts/size-baseline.json` is `{}`: no file is over the size limit.

## Where this goes

- **Modules touched:** `state.py` (core: the new models, the reducer and
  `validate_plan`), `config.py` (two settings), `cli.py` (the `plan`
  command), `tests/test_state.py`, `tests/test_config.py`,
  `tests/test_cli.py`, `.env.example` (the two settings, commented),
  `pyproject.toml` and `uv.lock` (`langgraph`), `CLAUDE.md` (the "today only"
  module list and the dependency sentence), `docs/specs/README.md` (row 2.1),
  `PROGRESS.md` (next: 2.2).
- **New modules:**
  - `src/mediathek/nodes.py` — the graph's nodes; today the planner, its
    model and its prompt loading.
  - `src/mediathek/graph.py` — builds and runs the LangGraph graph under one
    traced run.
  - `src/mediathek/prompts/planner.md` — the planner's system prompt.
  - `tests/test_nodes.py`, `tests/test_graph.py`.
- **Why there:** the brief, plan, tally, state and validation are pure data
  and logic (principle 1: core, tested without I/O; `state` already holds the
  answer models). The planner calls a model and the graph runs nodes: the
  agents layer, in the modules the layer table already reserves (`nodes`,
  `graph`). Limits come from `config.py` and are passed into the core (one
  home per value; the core reads no `config`). The prompt lives only in
  `prompts/`.
  - The planner's model builder is a near-copy of `baseline.make_model`
    with a different `max_tokens`. Factor it: `make_model` gains a
    `max_tokens` keyword (default unchanged), and `nodes` calls it, so one
    function owns how a `ChatAnthropic` is built (principle 5). `nodes`
    importing from `baseline` is same-layer (agents), allowed.
- **Budget lines:** none; every file stays under 500 lines (`state.py` grows
  to about 330).

## Subtasks

1. **Dependency.** Add `langgraph` (the current release; `uv add
   langgraph`), with this line in the commit message and the Progress entry:
   "langgraph: the owner chose a real graph now (spec 1a, B11)". `uv lock
   --check` and `verify` green. Update `CLAUDE.md`'s dependency sentence.
2. **Core models and validation** (B1–B5, I1–I6). In `state.py`: `Brief`
   (with `queries()`), `Plan`, `Tally` and `add_tallies`, `GraphState`
   (`tally: Annotated[Tally, add_tallies]`), `validate_plan(raw, *,
   max_briefs, channels) -> Plan | list[str]`. Interpretation comments at
   their sites. Tests first in `tests/test_state.py` (AC1–AC3).
3. **Settings** (B4, B15). `planner_channels: tuple[str, ...]` (the spec's
   default list) and `planner_max_output_tokens` (2,048, 256–8,192) in
   `config.py`, commented in `.env.example`; `_show_settings` shows them.
   Tests (AC10).
4. **The model and the fake.** `baseline.make_model` gains `max_tokens: int |
   None = None` (default: `baseline_max_output_tokens`, behaviour unchanged);
   check how `with_structured_output` / `bind_tools` behave on
   `FakeChatModel`, and pick the binding path per the Risks note. Write the
   finding in Progress.
5. **The planner** (B6–B10, B12). `nodes.py`: `load_planner_prompt()`,
   `planner_model(settings)`, `planner(state, config, *, model, settings)` (or
   a factory returning the node with its model and limits closed over),
   returning only `plan`, `plan_gaps` and `tally`. `prompts/planner.md` with
   the four required statements of B6, made-up examples only. Tests first in
   `tests/test_nodes.py` (AC4–AC7).
6. **The graph** (B11). `graph.py`: `build_graph(...)` and `run_graph(question,
   settings, model, *, today)`, under a run named `mediathek-graph` with the
   question as input. Tests in `tests/test_graph.py` (AC6's reducer, AC8).
7. **The command** (B13–B15). `cli.py`: `plan` subcommand with `--json`;
   `plan failed: …` on stderr with exit 1 (B14). Tests in `tests/test_cli.py`
   (AC9).
8. **Docs.** `CLAUDE.md` ("today only" adds `nodes` and `graph`; the CLI
   line mentions `plan`), `docs/specs/README.md` row 2.1 → §8,
   `PROGRESS.md` (`next: 2.2 search_worker with Send fan-out`; the channel
   question answered by B4). `status: in-review`, Progress entry.

Each subtask is one or more commits with `npm run verify` green.

## Tests

The suite never calls a model or the network: `tests/fakes.py`'s scripted
model and recording callback, and the offline payload pattern.

| Behaviour | Test (file) | Mutant it kills |
| --- | --- | --- |
| B1 field limits | `test_brief_limits` (state), 0/1/200/201-character terms, 300/301 goal | a limit changed by 1 |
| B1 `queries()` | `test_a_brief_becomes_two_queries` / `…_one_query_when_the_terms_match` (state) | `channel` or `since` not carried; the dedupe dropped or case-sensitive |
| B2 count and duplicates | `test_plan_size` (1, max, 0, max+1), `test_duplicate_briefs_are_invalid` (state) | `>` vs `>=`; the duplicate check removed |
| B4 exact channel | `test_a_channel_outside_the_list_is_named` (`zdf`, `ZDF-tivi` when not listed, `ARTE`) (state) | case-insensitive compare; the check removed |
| B5 never raises | `test_validate_plan_never_raises` on `None`, `"x"`, `[]`, `{"briefs": "x"}`, nested junk (state) | an unguarded `raw["briefs"]` |
| B5 problem paths | `test_problems_name_their_path` (state) | the path prefix dropped |
| B3 state | `test_graph_state_defaults` and `test_question_limit` (state) | a default changed; 2,000 → 2,001 |
| I6 reducer | `test_tallies_add` (state) and through the graph (graph) | `add_tallies` returning the right side only |
| B6 prompt | `test_the_prompt_carries_date_channels_and_limit` (nodes): the system message contains `state.today.isoformat()`, every configured channel, and the `max_workers` number | the date, channel list or limit not formatted in |
| B6 structured | `test_a_valid_plan_is_written_in_order` (nodes) | order reversed; first brief only |
| B7 retry | `test_an_invalid_reply_is_retried_once_with_the_problems` (nodes): the second request's messages contain the first problem's text | the problems not appended; no retry |
| B9 partial | `test_two_invalid_replies_end_partial` and `test_a_model_error_ends_partial` (nodes): exact gap prefixes, 2 and 1 calls, 300-char cut | a third attempt; the cut removed; an exception escaping |
| B10 tally | `test_the_tally_counts_calls_and_tokens` (nodes), with nonzero `usage_metadata` | tokens not added; calls miscounted |
| B10 budget | `test_a_spent_budget_makes_no_call` (nodes) | the budget check removed |
| I5 ownership | `test_the_planner_writes_only_its_fields` (nodes): the update's keys are exactly `{plan, plan_gaps, tally}` | writing `question` or `answer` |
| B6/pass 9 | `test_the_planner_request_carries_no_sampling_parameter` (nodes), through the node's own binding, offline | `temperature=0` / `top_p` added on the model **or** the binding |
| B11 graph and trace | `test_run_graph_returns_the_plan` and `test_one_run_nests_the_planner` (graph), recording callback | `run_name` dropped; callbacks not passed |
| B12 key | `test_a_missing_key_stops_before_any_call` (nodes) | the check removed |
| B13 layout | `test_plan_prints_the_briefs` (cli), exact lines for a two-brief fake plan | a field missing; `any` not printed |
| B13 cleaning | `test_plan_cleans_model_text` (cli) | `_clean` bypassed |
| B13 JSON | `test_plan_json` (cli) | key renamed |
| B14 exits | `test_an_empty_plan_exits_1_with_the_gap`, `test_plan_without_a_key` (cli) | exit 0 on partial |
| B15 config | `test_config_shows_the_planner_settings` (cli), `test_planner_setting_ranges` (config) | a setting not shown; a range edge |
| AC11 layers | existing `tests/test_architecture.py` | `state` importing `langgraph` |

The CLI tests inject a scripted model the way `ask`'s tests do (read
`tests/test_cli.py` first and follow its seam).

## Validation

- `npm run verify` green.
- `npm run check:intent` PASS. It will report the live check as owed once
  the review says so.
- Live check (owed: `nodes.py`, `graph.py` and `cli.py` are runtime paths; a
  new prompt; the real model's structured output): spec AC12, steps for the
  owner in the review's `## Live check`.

## Assumptions I made

- **Structured output path:** decided in subtask 4 from the fake model's
  behaviour, between `with_structured_output(Plan schema)` and an explicit
  forced tool binding; both satisfy B6 ("a forced tool call whose schema is
  the plan's"). The offline payload test covers whichever is chosen.
- **The model builder is shared** with the baseline through a `max_tokens`
  keyword, not copied (principle 5). The baseline's behaviour and tests stay
  unchanged.
- **The node's signature** (a plain function with injected model and
  settings, or a small factory) is the implementer's choice; LangGraph calls
  it with the state and config only.
- **`langgraph` version:** the current release at build time, pinned by
  `uv.lock`.

## Progress

<!-- The implementer appends here, one entry per phase: date, commits, what
shipped, test counts, anything that diverged from the plan. Nothing above
this line is the implementer's to edit. -->

### 2026-12-09 — build (subtasks 1-8, one phase)

Commits: `a67ed7b` (langgraph), `3664e24` (core models), `35ba798`, `e3a05d0`, `f63d086`
(settings), `5a2023a` (planner), `13d26cd` (graph), `beff682` (`plan` command), `8b7d9df`
(docs), plus the final test-hardening and bookkeeping commit.

- **Shipped.** `langgraph` added: the owner chose a real graph now (spec 1a, B11). `state.py`:
  `Brief` (with `queries()`), `Plan`, `Tally`, `add_tallies`, `GraphState`, `validate_plan`.
  `config.py`: `planner_channels` (the spec's default list, `DEFAULT_CHANNELS`) and
  `planner_max_output_tokens`; `.env.example`. `baseline.make_model` gained `max_tokens`.
  `nodes.py` (`make_planner`, `planner_model`, `load_planner_prompt`), `prompts/planner.md`,
  `graph.py` (`build_graph`, `run_graph`, run `mediathek-graph`), `mediathek plan [--json]`.
  Docs: `CLAUDE.md`, `docs/specs/README.md`, `PROGRESS.md`.
- **Tests.** 642 before, 734 after (`npm run verify` green; `check:intent` PASS). New files
  `tests/test_nodes.py`, `tests/test_graph.py`; additions to `test_state`, `test_config`,
  `test_cli`. Every mutant the plan's Tests table names was applied by hand-run script
  (backup copy, full suite, restore by copy): all killed except two equivalent ones (below).
- **Structured-output finding (subtask 4).** `FakeChatModel.bind_tools` accepts what
  `with_structured_output` passes (`tool_choice`, `ls_structured_output_format` via `**kwargs`),
  and `with_structured_output(Plan, include_raw=True)` works on it, returning `raw` (the
  scripted `AIMessage`) and `parsed`. So the planner uses `with_structured_output` for the real
  model and the fake alike, ignores `parsed`, and validates the raw reply's `Plan` tool-call
  args with B5's `validate_plan` (usage comes from `raw`). **Divergence from B6's "forced tool
  call":** langchain-anthropic 1.9.0 does not force the tool on `claude-sonnet-5-5`
  (`_supports_forced_tool_choice` is false for it): it binds the tool without `tool_choice`,
  warns, and raises `OutputParserException` if the model calls no tool. Other models (checked
  offline on `claude-haiku-5-5`) get `tool_choice={"type": "tool", "name": "Plan"}`. The node
  treats that exception as "a reply without a plan" (retry, then partial) and silences that one
  library warning. The prompt says to call `Plan` exactly once. Whether the unforced default
  model reliably calls the tool is for the live check (AC12) to show.
- **AC7's test** runs the node's own binding on a real `ChatAnthropic` with `ChatAnthropic._create`
  patched to capture the payload (no network), for the default model (unforced) and for a model
  with the forced binding; it asserts no `temperature`, `top_p`, `top_k` or `thinking`, top
  level or in `extra_body`.
- **Divergences.** (1) The forced-tool point above. (2) `make_planner(model, settings)` is a
  factory returning the node (the plan allowed this). (3) `planner_channels` in the environment
  is a JSON list (pydantic-settings' rule for tuples); noted in `.env.example`. (4) Duplicate
  briefs: "identical `queries()`" is exact, so two briefs differing only in case are not
  duplicates (spec B2 says identical). (5) The retry puts the invalid reply and the problems in
  one extra human message (an assistant tool call would need a tool result). (6) A failed model
  call counts as a model call in the tally, with no tokens. (7) Two intermediate commits
  (`35ba798`, `e3a05d0`) were made with ruff red: a `verify` piped to `tail` hid the exit code;
  `f63d086` is green. Not rewritten, since history changes are not mine to make.
- **Mutants not killed, both equivalent.** `run_name` dropped from the config in `run_graph`
  (the parent `RunnableLambda` is already named `mediathek-graph`, and the root-name assertion
  still holds); the config not passed on to `graph.invoke` (LangChain passes the parent run's
  callbacks to children through its context in a synchronous run, so the trace is the same).
- **Observation, not changed.** `baseline.py`'s forced `answer` tool call (`tool_choice`) would
  hit the same library rule on `claude-sonnet-5-5`; out of scope here (§4's live check).

### Round 1 rework (2026-12-09)

Commits: `0892a45` (planner binding and its tests), `ef110bf` (CLI question validation, cleaning
tests), `86b570d` (state tests), `279ce66` (README, PROGRESS), plus this entry. `npm run verify`
exit 0 on each code commit; final run 751 passed (734 before the rework, +17).

- **Owner's 1a.** `nodes._bound` is `model.bind_tools([Plan])`, not forced. The raw reply is
  always kept, so `_usage(raw)` counts on every reply, tool call or not. A reply without a `Plan`
  call is NO_PLAN, then B7's one retry, then B9's partial gap. The `OutputParserException` path,
  the warnings filter and the `with_structured_output` call are gone. `tests/fakes.py`'s
  `FakeChatModel.bind_tools` takes the same path (it already recorded `tool_choice`; it now also
  names a class by `__name__`, and `reply()` takes a `stop_reason`), and a test asserts the fake
  sees `Plan` unforced.
- **Owner's b9.** A reply with `response_metadata["stop_reason"] == "refusal"` ends at once with
  `planner: model call failed: refusal` (`: <text>` when it has text), the whole `refusal: <text>`
  part cut at 300 characters like the other gaps; its tokens count.
- **Findings fixed.** 1 and 2: tests for the no-tool path (two calls, NO_PLAN in the correction,
  the exact gap, tokens 24+12), also through a real `ChatAnthropic` for `claude-sonnet-5-5` with
  `_create` patched to return a stub whose `parse()` gives a text-only `anthropic` `Message`.
  3: refusal tests on the fake (with text, without, cut) and the real class. 4: AC7's payload test
  is now the unforced `Plan` binding on `claude-sonnet-5-5` only (no `tool_choice`, no sampling
  keys top level or in `extra_body`, one `Plan` tool, `max_tokens` 2048, warnings as errors). 5:
  `mediathek plan` catches `ValidationError` from `run_graph` and prints `plan failed: question:
  <msg>`, exit 1; tests for `""` and 2,001 characters. 6: control characters in `terms_en` and
  `expected`. 7: `loop_count=-1` and each negative `Tally` field. 8: extra brief key at
  `briefs.1.mood`. 9: the prompt's 1-brief and 3-to-max rules. 10, 11: README and PROGRESS.
- **Divergences.** The haiku-5-5 (forced) payload case of the old AC7 test is dropped: the node
  no longer forces. Commits were checked by exit code, not through a pipe.
- **Mutants** (one change, full suite with `-x`, restored by copy; `git status` clean after):
  - N16 (`[]` for no-plan): KILLED, `test_a_reply_without_a_tool_call_is_retried_with_no_plan_in_the_correction`.
  - N23 (`problems = checked`): KILLED, same test.
  - N16b: no equivalent, the exception path no longer exists.
  - No-tool reply treated as success: KILLED, `test_a_reply_without_a_plan_is_retried`.
  - No-tool reply treated as a model error: KILLED, `test_a_reply_without_a_plan_is_retried`.
  - Usage not added: KILLED, `test_cli.py::test_plan_prints_the_briefs` (first with `-x`; the
    node token tests also assert it).
  - Refusal retried (guard off): KILLED, `test_a_refusal_ends_at_once_with_its_text_and_counts_tokens`.
  - Refusal text not cut: KILLED, `test_a_refusal_text_is_cut_at_300_characters`.
  - C03c (`expected` not cleaned): KILLED, `test_plan_cleans_model_text`.
  - C03f (`terms_en` not cleaned): KILLED, `test_plan_cleans_model_text`.
  - S27 (`loop_count` ge removed): KILLED, `test_loop_count_cannot_be_negative`.
  - S29 (`Tally` ge removed): KILLED, `test_a_tally_field_cannot_be_negative[model_calls]`.
  - S10 (`Brief` extra ignored): KILLED, `test_a_brief_with_an_extra_key_is_a_problem_at_that_key`.
  - P04 (3-to-max rule; 1-brief rule): both KILLED, `test_the_prompt_carries_the_brief_count_rules`.
  - Question-validation catch removed: KILLED, `test_plan_with_a_bad_question_fails_cleanly[empty]`.
  - `temperature=0` on the binding: KILLED, `test_a_text_only_reply_from_the_real_model_class`
    (warnings as errors; the sampling-parameter test also guards it).
  - `temperature=0` on the model: KILLED, `test_the_planner_model_is_the_strong_model_with_its_own_limit`.


### Round-2 rework (2026-12-09)

Tests only, no production or prompt change. `test_the_prompt_carries_the_brief_count_rules` now also
asserts the "call the `Plan` tool exactly once" sentence and "Name a channel only when the question
asks for one."; new `test_a_refusal_text_is_trimmed_and_blank_text_is_just_refusal` pins the
refusal `.strip()`. pytest: 752 passed. Mutants (one change, full suite, restored by copy):
- P-call-plan-once: KILLED, `test_the_prompt_carries_the_brief_count_rules`.
- P-channel-only-when-asked: KILLED, `test_the_prompt_carries_the_brief_count_rules`.
- N-refusal-strip: KILLED, `test_a_refusal_text_is_trimmed_and_blank_text_is_just_refusal`.
