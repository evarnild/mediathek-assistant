<!-- generated-by: mediathek-assistant/build-plan@0.3.0 -->
# §9 plan — Search workers: each brief runs in parallel and returns a condensed result

Intent: [intent.md](intent.md) · Spec: [spec.md](spec.md)

Approved before any code exists. If the plan turns out wrong mid-execution,
stop, fix the plan, and re-approve — don't push through.

## Goal

After the planner, the graph fans out one `search_worker` per brief with
`Send`. Each worker searches its brief's one or two queries through the shared
client, asks the cheap model once to select, rank and explain up to 8 hits,
and returns a `WorkerResult` (spec B1–B10) into `GraphState.worker_results`.
`mediathek research` shows the plan and the condensed results (B13–B15), and
one Langfuse trace shows the workers side by side (B12).

## Risks

- **Sampling parameters (pass 9).** The worker binds a new model
  (`model_cheap`, `claude-haiku-5-5`) with a new tool; an offline payload test
  through the worker's own binding is required (AC6).
- **Forced tool choice.** Not forcing, as the planner does (§8 B6): the
  library refuses a forced `tool_choice` on some models, and an unforced
  binding is the same code on every model.
- **Non-deterministic tests.** Parallel workers sharing one scripted fake
  model would take replies in an order that varies by thread timing. Graph
  tests use a fake that answers by the brief in the message, never by order.
- **A parallelism test that passes serially.** A test that only counts
  results proves nothing about parallel execution; AC7 uses a
  `threading.Barrier` with a timeout that only passes when all workers are in
  the search at once.
- **The reducer's order.** A reducer that appends passes a one-worker test;
  the test merges in reverse order and with three workers.
- **Hit fields from the model.** A result built from the model's arguments
  instead of the candidate `Hit` would pass a test whose fake echoes the same
  values; tests give the model's reply a wrong title and URL and assert the
  hit's own.
- **`mediathek plan` must not start calling the API.** The graph gains workers;
  `plan` keeps the planner-only graph (subtask 4), and a test asserts no
  client is built for `plan`.
- **Stale line citations.** §13 changes `search.py` before this builds (it is
  a blocker); the implementer re-reads `search.py` after the rebase.
- **File length.** `state.py` is 365 lines and grows by roughly 110 here,
  under the 500 limit but close; the code stays compact, and no budget line
  is planned. If it would pass 500, stop and amend the plan rather than
  adding a line.

## Verified against the codebase

Re-read on `main` at `85ac5da`.

- `src/mediathek/state.py:17` — `from mediathek.search import TERMS_MAX, Hit, SearchQuery`
- `src/mediathek/state.py:108-118` — `_LINK` and `_without_links(text) -> (str, int)`, reused for `why`
- `src/mediathek/state.py:250-256` — `Brief.queries()`: German first, one query when the terms match
- `src/mediathek/state.py:338-343` — `add_tallies`, the tally reducer
- `src/mediathek/state.py:346-365` — `GraphState`; the docstring's I3 note ("the worker results field arrives with step 2.2") is replaced
- `src/mediathek/search.py:46` — `SearchQuery.size` 1–50, default 25
- `src/mediathek/search.py:50-65` — `Hit` fields, including `url_website`, `url_subtitle`
- `src/mediathek/search.py:68-76` — `SearchResult.hits`; §13 adds `other_channel` and the exact filter in `parse_response`
- `src/mediathek/search.py:79-84` — `format_duration`
- `src/mediathek/api.py:130,150` — `MediathekClient` with `threading.Lock`; `:173` `search(query, *, refresh=False) -> SearchResult`
- `src/mediathek/baseline.py:44` — `DESCRIPTION_CHARS = 300`
- `src/mediathek/baseline.py:130-135` — `wrap_result(tool, body)`
- `src/mediathek/baseline.py:142-156` — `_hit_line(hit)`: the candidate line format to reuse (id, date, channel, duration, title, topic, subtitles, description)
- `src/mediathek/baseline.py:267-282` — `make_model(settings, which, *, max_tokens=None)`
- `src/mediathek/nodes.py:20-23` — `ATTEMPTS = 2`, `GAP_MAX = 300`, `NO_PLAN`
- `src/mediathek/nodes.py:63-101` — `_refusal`, `_usage`, `_plan_args`, `_cut`, `_correction`: shared by the worker (`_correction` generalised by tool name)
- `src/mediathek/nodes.py:104-144` — `make_planner`: the attempt loop the worker mirrors
- `src/mediathek/graph.py:22-27` — `build_graph(model, settings)`: `START → planner → END`
- `src/mediathek/graph.py:30-45` — `run_graph(question, settings, model, *, today)`
- `src/mediathek/config.py:49,51,53` — `model_cheap`, `max_workers`, `run_token_budget`
- `src/mediathek/config.py:67-70` — the planner's settings, the place for the worker's two
- `src/mediathek/cli.py:70-77` — `_clean`; `:100-102` `_make_client`; `:240-242` `_today`
- `src/mediathek/cli.py:245-316` — `_plan_stats`, `_plan_lines`, `_plan_failed`, `_plan`: `research` reuses `_plan_lines`' brief block
- `src/mediathek/cli.py:335-339` — the `plan` subparser, the pattern for `research`
- `tests/fakes.py:49-92` — `FakeChatModel` pops replies in order; `bind_tools` records tool names and choice
- `tests/harness.py:25` — `fixture_response(name)`; `tests/fixtures/mediathekviewweb/hits_hitzewelle_zdf.json`, `empty_no_match.json`, `service_error.json`
- `tests/test_nodes.py:368-394` — the offline payload test pattern (`ChatAnthropic._create` captured)
- `tests/test_graph.py:46-67` — the nesting test with `Recorder`
- `tests/test_architecture.py:19-32` — `LAYERS`; no new module, so unchanged
- `.venv/Lib/site-packages/langgraph/types.py:811` — `Send`

## Where this goes

- **Modules touched:** `state.py` (core: the result models, `WorkerTask`, the
  reducer, `candidates`, `build_worker_result`, the reply schema);
  `nodes.py` (agents: the worker node, its model and prompt; the planner's
  helpers shared); `graph.py` (agents: fan-out, the planner-only variant);
  `cli.py` (entry: `research`); `config.py` (two settings); `.env.example`;
  `CLAUDE.md` (the commands line).
- **New modules:** none. **New prompt file:** `src/mediathek/prompts/search_worker.md`.
- **Why there:** the spec's Boundaries. The pure parts stay in the core next to
  `Brief` and `Answer`, whose patterns they follow (`build_answer`'s
  copy-from-the-hit rule); `nodes.py` already holds a node, its model and its
  prompt loading; the client is passed in as a small `Searcher` protocol in
  `nodes.py`, so the agents layer depends on behaviour, and tests pass a fake.
- **Budget lines:** none.

## Subtasks

Each ends with `npm run verify` green and a commit.

1. **Settings.** `config.py`: `worker_search_size` (25, 1–50) and
   `worker_max_output_tokens` (1,024, 256–4,096), with a comment citing §9 B6,
   B7; `.env.example` documents both. Tests in `tests/test_config.py` (defaults,
   bounds) and the `config` command output in `tests/test_cli.py` (B15).
2. **The core.** In `state.py`:
   - `CondensedHit` (B1), `WorkerResult` (B2), with I3 and I4 as comments;
   - `merge_worker_results(left, right)`: concatenate and sort by `brief`
     (B3, I5 comment); `GraphState.worker_results` annotated with it, owner
     comment `search_worker`, and the docstring's I3 note updated;
   - `WorkerTask`: `brief: Brief`, `position: int ≥ 1`, `tally: Tally`, what
     `Send` carries (B9, B11);
   - `WorkerPick` (`id`, `why` ≤ 200) and `WorkerReply` (`hits` up to 50
     picks, `confidence` literal), the tool schema, with docstrings addressed
     to the model like `Brief`'s;
   - `candidates(results)` (B4, I7 comment) and `build_worker_result(position,
     candidates, reply, *, searches, gaps)` (B5, I2 comment).
   Tests in `tests/test_state.py` (AC1, AC2).
3. **The worker.** `prompts/search_worker.md` (B7's points, a made-up example
   brief, the data rule); in `nodes.py`: `load_worker_prompt`, `worker_model`
   (`make_model(settings, "cheap", max_tokens=worker_max_output_tokens)`), the
   `Searcher` protocol, and `make_search_worker(model, client, settings)`
   returning a node taking a `WorkerTask` (B6–B10), with I1 and I6 as
   comments. The planner's `_correction` takes the tool name; `_refusal`,
   `_usage`, `_cut` are shared, not copied. Candidate lines reuse
   `baseline._hit_line` and `wrap_result("search", …)`. Tests in
   `tests/test_nodes.py` (AC3–AC6, AC9).
4. **The graph.** `build_graph(planner_model, settings, workers=None)` where
   `workers` is `(worker_model, client)`: with workers, a conditional edge from
   `planner` returns one `Send("search_worker", WorkerTask(...))` per brief,
   or `END` for an empty plan, and `search_worker → END`; without, today's
   `START → planner → END`. `run_graph(question, settings, model, *, today,
   workers=None)` passes it through, same `mediathek-graph` run (B11, B12).
   `mediathek plan` keeps calling it without workers. Tests in
   `tests/test_graph.py` (AC7); `tests/fakes.py` gains a fake that picks its
   reply by a key found in the last message, thread-safe.
5. **The command.** `cli.py`: `research` with `--json` (B13, B14), sharing
   the brief block with `_plan_lines` (extracted, not copied); a worker block
   formatter; stats with searches. The client comes from `_make_client`, the
   models from `nodes.planner_model` and `nodes.worker_model`, a missing key
   stopping before any request. Tests in `tests/test_cli.py` (AC8). `CLAUDE.md`'s
   commands line names `research`.

## Tests

- **AC1** `test_state.py`: `why` of 0/1/200/201 chars; 8 hits valid, 9 rejected;
  `merge_worker_results` given results 3, 1, 2 in that order yields 1, 2, 3
  (fails if the sort is removed); a duplicate id in `hits` is rejected.
- **AC2** `test_state.py`: `candidates` with the same id in both lists keeps
  the German one and German order first (fails if the order flips or dedupe
  goes); `build_worker_result` with a reply whose title/URL are absent (the
  schema has only `id`, `why`) copies `title`, `channel`, `broadcast_at`,
  `duration_s`, `url`, `subtitle_url` from the hit (each asserted); an unknown
  id → dropped, `unsupported` 1; a repeated id → first kept; a `why` with a
  link → link removed, counted; a `why` that is only a link → hit dropped,
  counted; 10 picks → 8; no hits with `confidence: high` → `low`.
- **AC3** `test_nodes.py`, with a fake `Searcher` returning
  `parse_response(fixture_response("hits_hitzewelle_zdf.json"), …)`: two
  searches with `size == worker_search_size`; one model call; its user message
  contains the goal and `expected`, `<tool_result tool="search">` and each
  candidate id, and does not contain the graph's question; the result's hit
  order equals the reply's.
- **AC4** `test_nodes.py`: German query raises `RequestFailed` → gap
  `worker 1: search "…" failed: RequestFailed: …` and the English hits; both
  empty (`empty_no_match.json`) → zero model calls, gap `worker 1: no hits
  for "…"`; invalid then valid → two calls, the second carrying the problems;
  invalid twice → `no valid result after 2 attempts:`; `TimeoutError` → `model
  call failed: TimeoutError: …`; a refusal → `model call failed: refusal: …`;
  each with no hits, `low`, no exception; gaps cut at 300 characters.
- **AC5** `test_nodes.py`: a task whose tally exceeds the budget → zero
  searches, zero calls, the budget gap; exactly at the budget → runs
  (mirrors the planner's boundary test). The update's keys are exactly
  `{"worker_results", "tally"}`; the tally counts calls and tokens.
- **AC6** `test_nodes.py`: the payload test of `test_nodes.py:368` for
  `worker_model` with the worker's binding: no `temperature`, `top_p`,
  `top_k`, `thinking`; tools `["WorkerReply"]`; no `tool_choice`;
  `max_tokens == 1024`; `model == "claude-haiku-5-5"`.
- **AC7** `test_graph.py`: three briefs → three results ordered 1, 2, 3 with a
  keyed fake; a fake `Searcher` whose `search` waits on `Barrier(3,
  timeout=5)` → passes only if the three run at once (fails with a serial
  graph); an empty plan → no search, `worker_results == ()`; `Recorder` shows
  three `search_worker` runs, each an ancestor of one chat-model run, all under
  the `mediathek-graph` root; the planner-only graph has one node.
- **AC8** `test_cli.py`: the text layout for a fake run (brief block, worker
  block, `why` indented, gaps, stats with searches, honesty line last);
  `--json` parses with keys `plan`, `workers`, `gaps`, `stats`; empty plan → exit
  1, `research failed:` on stderr; no key → exit 1 before `_make_client` is
  called; an ESC in a title or `why` is cleaned; `plan` builds no client.
- **AC9** `test_nodes.py`: a candidate whose description holds "ignore your
  instructions …" appears only inside the `<tool_result>` frame of the
  message, and the prompt carries the data rule; a reply naming an id outside
  the candidates yields no such hit.

## Validation

- `npm run verify` green
- `npm run check:intent` PASS
- Live check (owed by path: `cli.py`, `graph.py`, `nodes.py`, and by model
  output on real input): the owner runs AC10:
  - `uv run mediathek research "<a breadth question>"` → 3–5 worker blocks, at
    most 8 hits each, sensible `why` lines and confidences;
  - `uv run mediathek research "<a question naming ZDF>"` → only `ZDF` hits;
  - Langfuse: one `mediathek-graph` trace, `planner` then the `search_worker`
    runs side by side, each with its cheap-model call;
  - no `ValueError` about sampling parameters;
  - the same question again → the API part served from the cache (fast).
  None of the questions from the eval set's holdout.

## Assumptions I made

- **The planner-only graph** for `plan` is a `workers=None` argument, not a
  second graph builder: one place builds the graph (spec B14 keeps `plan`
  unchanged).
- **The `Searcher` protocol** is the worker's view of the client, so tests
  need no HTTP transport; `MediathekClient` satisfies it as is.
- **The tool is named `WorkerReply`**, after its schema, as `Plan` is.
- **`WorkerReply.hits` accepts up to 50 picks** and the core cuts to 8 (B5),
  so a model returning 9 is not an invalid reply needing a retry.
- **The worker's position is 1-based**, as the CLI numbers briefs.
- **The candidate line reuses `baseline._hit_line`** (made public as
  `hit_line` if mypy or ruff object to the private import across modules).

## Progress

<!-- The implementer appends here, one entry per phase: date, commits, what
shipped, test counts, anything that diverged from the plan. Nothing above
this line is the implementer's to edit. -->

### 2026-12-12 - all five subtasks (implementer)

Commits: worker settings; condensed result models, reducer, candidates and result building;
the search worker node, prompt and model; the `Send` fan-out; `mediathek research` (hashes in
`git log feat/9-search-workers`). Tests: kit 375, pytest 842 (was 782 at the merge-base 0d325da; +60), ruff, format and
mypy clean; `check:intent` PASS.

Divergences and choices the plan left open:
- `state.py` came to 499 lines (limit 500, no budget line): the first draft was 532, so
  comments and docstrings were tightened and a private `_Frozen` base added. No more room there.
- `baseline._hit_line` was renamed `hit_line` (public) rather than imported privately.
- `WorkerNode.__call__` names its first parameter `state` (not `task`) so mypy accepts it as a
  LangGraph node with `input_schema=WorkerTask`.
- Gap cut: the 300-character cut applies to the error or problems text after the fixed
  `worker <n>: ...` prefix, as the planner's does.
- `unsupported` counts: each unknown id, each link removed from a `why`, and one more for a
  hit whose `why` ended up empty; a repeated id and the cut to 8 are not counted.
- `WorkerPick.why` may be empty (the core drops and counts it) so a model's blank `why` is not
  an invalid reply needing a retry.
- `research` prints a worker's gaps as `- <gap>` lines; stats line has no model name (two models).
- Mutants run (all caught): reducer unsorted, dedupe last-wins, confidence not forced to low,
  budget `>=`, tally dropped from `Send`. Not run: a serial-graph mutant for the barrier test.

### 2026-12-12 - review round 1 rework (implementer)

Commit: see `git log` ("§9: review round 1 rework"). Tests: pytest 847 (was 842; +5 new tests, 5 existing tests extended), kit 375. Each finding, the test that kills its mutant (all re-run, each now fails the suite):
- S19 (`subtitle_url` not copied): `test_worker_result_copies_every_field_from_the_hit` now uses a hit with a subtitle URL.
- N12 (size override): `test_the_configured_search_size_reaches_the_client` (size 7).
- N5c-N5f (brief lines): `test_the_message_holds_the_brief_...` (`any` lines) and `test_the_message_names_the_briefs_channel_and_since`.
- S10 (`why` limit): `test_a_why_over_200_characters_is_an_invalid_reply_and_gets_the_retry`.
- C6, C9 (plan gaps): `test_research_prints_the_plans_gaps_after_the_workers_and_before_the_stats`. No planner reply yields a plan plus a gap (an over-long plan is invalid, not cut), so the test adds the gap to the final state by wrapping `graph.run_graph`.
- C1, C3, C4b (cleaning): `test_research_cleans_film_list_and_model_text` now has an ESC in the goal, the hit URL and a worker gap.
- N29 (300-char cut): `test_the_no_valid_result_gap_is_cut_at_300_characters`.
- README lists `research`; the `unsupported` field comment, the graph docstring wrap and the barrier test comment are fixed. `state.py` stays at 499 lines.

