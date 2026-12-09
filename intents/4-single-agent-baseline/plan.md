<!-- generated-by: mediathek-assistant/build-plan@0.3.0 -->
# §4 plan — The single-agent baseline: `mediathek ask` answers with one tool-calling agent

Intent: [intent.md](intent.md) · Spec: [spec.md](spec.md)

Approved before any code exists. If the plan turns out wrong mid-execution,
stop, fix the plan, and re-approve — don't push through.

## Goal

`mediathek ask "<question>"` answers with one tool-calling agent. The agent
has two tools, `search` and `subtitles`, both on the §2/§3 client, and it
produces the shared `Answer` (spec B1). Every link and quote in that answer
is checked against what the tools returned (B2). Each run stays within a
step limit and the token budget, ending with a partial answer when a limit
is hit (B8). It reports its numbers (B10), and it is one Langfuse trace when
the keys are set (B11). All of it is tested with a scripted fake model, with
no network and no model call.

## Risks

- **Tests that pass whatever the code does.**
  - **A fake model that never forces a branch.** A scripted fake that always
    returns the same thing proves nothing about the loop. Every loop test
    asserts the exact call count, and what each call received (the tool
    list, and `tool_choice` when forced).
  - **Zero token counts.** A fake model with no `usage_metadata` gives 0
    tokens, so the budget test would never trigger. The fake must report
    usage.
- **This repo's own footguns** (pass 9 candidates from §3).
  - **Number parsing.** A guard that catches only `ValueError` while
    `float()` and `int()` raise `OverflowError`. This applies to `start_s`
    from the model (a huge number) and to the `since` date.
  - **Checking one text and using another.** Defusing `</tool_result` must
    happen on the exact string that goes into the message.
- **Model output is untrusted too.** The draft's `hit_id`, `start_s`,
  `summary` and `label` may be of the wrong type, missing, huge, or contain
  control characters.
  - A draft that fails to validate counts as "no structured answer": the
    run ends partial, with no traceback.
  - Printing goes through `_clean`.
- **Provider and library specifics.**
  - **`tool_choice` syntax.** It differs between `ChatAnthropic` versions:
    a tool name, or `{"type": "tool", "name": "answer"}`.
  - **Usage keys.** They are read from `AIMessage.usage_metadata`
    (`input_tokens`, `output_tokens`).
  - **`temperature`.** If the current model refuses `temperature=0`, that is
    a spec change (B7). **Stop and report it, don't drop it silently.** The
    suite can't see this; only the live check can.
- **One trace, not one per call.** LangChain callbacks start a new trace
  per top-level invoke. Only a parent runnable that passes its `config` down
  nests the calls (B11), and AC8 must check `parent_run_id`, not just that
  events arrived.
- **The prompt file not shipped.** `prompts/baseline.md` must be read
  through `importlib.resources` from the package, not a path relative to
  the working directory. A test loads it that way.
- **Stale line citations.** They were re-read at `d47625c`. The implementer
  re-checks the line numbers below before editing.
- **Cost leaks.** A test that builds a real `ChatAnthropic` and calls it
  would need a key and the network.
  - `tests/conftest.py` already isolates the environment, so no key reaches
    the tests.
  - Model construction goes through one factory that tests patch, and no
    test may call the real factory with `invoke`.

## Verified against the codebase

Re-read on `main` at `d47625c`.

- **`pyproject.toml:11-17`:** the dependencies are `httpx`,
  `langchain-core>=1.9.2`, `langfuse`, `pydantic` and `pydantic-settings`.
  `langchain-anthropic` is not there.
  - `:1-4` is the dependency note: langchain-anthropic "arrive[s] with the
    intent that first imports" it.
  - `:22-27` is `uv_build`, with `module-name = "mediathek"`.
- **`src/mediathek/config.py`:**
  - `:12`: `class Settings`.
  - `:23`, `:25`: `model_strong`, `model_cheap`.
  - `:29`: `run_token_budget = 200_000`.
  - `:30`: `http_timeout_s = 20.0`.
  - `:38`: `anthropic_api_key: SecretStr | None` (alias `ANTHROPIC_API_KEY`;
    blank means unset).
- **`src/mediathek/tracing.py`:** `run_callbacks(settings) ->
  list[BaseCallbackHandler]`, which is empty without both Langfuse keys.
- **`src/mediathek/search.py`:**
  - `:17`: `MediathekError`.
  - `:33`: `SearchQuery(terms, fields, channel, since, size 1–50 default 25,
    offset)`.
  - `:47-63`: `Hit(id, channel, topic, title, description, broadcast_at,
    duration_s, url_website, url_subtitle)`.
  - `:65`: `SearchResult.hits`.
- **`src/mediathek/subtitles.py`:**
  - `:24`: `SubtitleError(MediathekError)`.
  - `:28`: `SubtitlesUnavailable`.
  - `:32`: `Cue(start_s, end_s, text)`.
  - `:55`: `Subtitles(url, cues, dropped, from_cache)`.
- **`src/mediathek/api.py`:** `:173` is `MediathekClient.search(query, *,
  refresh)`, and `:193` is `.subtitles(url, *, refresh)`.
- **`src/mediathek/cli.py`:**
  - `:16`: `NOT_IMPLEMENTED`.
  - `:39`: `_settings()`.
  - `:56`: `_clean`.
  - `:66-70`: `_duration(hit)` (`mm:ss`, or `--:--`).
  - `:93`: `_make_client`.
  - `:119-122`: `_cue_line` (`[hh:mm:ss]`, rounded down).
  - `:150-151`: the `ask` subparser with one `question` argument.
  - `:167-168`: `ask` prints `NOT_IMPLEMENTED` and exits.
- **`tests/test_architecture.py`:**
  - `:19-31`: the layer table already lists `state` (core) and `baseline`
    (agent).
  - `:43`: core may not import `langchain*`.
  - Prompts as data files need no table entry, because only `*.py` files
    are walked (`:137`).
- **`scripts/intent-check-lib.mjs:156`:** `CORE_CODE` covers `state.py`,
  `baseline.py` and `prompts/`.
- **`tests/conftest.py`:**
  - `:15`: `isolated_environment`, so no developer `.env` or key reaches
    the tests.
  - `:24`: the `mock_client` fixture.
- **Fixtures:**
  - `tests/fixtures/mediathekviewweb/hits_hitzewelle_zdf.json`: real hits.
    Its first hit's `url_subtitle` is the ZDF tivi subtitle URL.
  - `tests/fixtures/subtitles/zdf_ebu_tt_d.xml`: 20 real cues.
- **`.env.example`:** documents the `MEDIATHEK_*` settings and says
  `ANTHROPIC_API_KEY` is "Needed only where a model is called (not yet)".
  That wording changes.
- **`README.md:19`:** "`uv run mediathek ask "<question>"`  # the CLI (a stub for
  now)".

## Where this goes

- **Modules touched:**
  - **`config.py`:** the three `baseline_*` settings (B7).
  - **`cli.py`:** `ask` (B12). `_duration` and the `_cue_line` timestamp
    move to the core (below), and `cli.py` imports them.
  - **`search.py`:** gains `format_duration(seconds) -> str`, moved from
    `cli._duration`.
  - **`subtitles.py`:** gains `format_timestamp(seconds) -> str`
    (`hh:mm:ss`, rounded down), moved from `cli._cue_line`.
  - **Docs:** `README.md`, `.env.example`, `PROGRESS.md` and
    `docs/specs/README.md`.
  - **`pyproject.toml` and `uv.lock`:** `langchain-anthropic`.
- **New modules:**
  - **`src/mediathek/state.py`** (core): the answer models and
    `build_answer`, the citation check.
  - **`src/mediathek/baseline.py`** (agents): the two tools and the answer
    tool, the tool-calling loop with its limits, the run's numbers, the
    tracing parent, and the model factory.
  - **`src/mediathek/prompts/baseline.md`** (data): the system prompt.
- **Why there:**
  - The answer schema and the citation check are pure. They are shared
    with the session-2 graph, so they go in the core (principles 1, 3 and
    9).
  - Model calls and the loop are agents-layer work (principle 2).
  - The CLI only wires and prints.
  - **The two formatting helpers move down to the core.** `baseline` (the
    agents layer) needs the same `mm:ss` and `hh:mm:ss` renderings as
    `cli`, and can't import `cli`. Moving them keeps one home for each
    (principles 4 and 5) instead of copying them.
  - The prompt lives only in `prompts/` (`CLAUDE.md`).
- **New dependency:** `langchain-anthropic`, the newest release compatible
  with the installed `langchain-core`.
  - **Why:** `ChatAnthropic` gives tool calling, `usage_metadata` and
    LangChain callbacks, which `tracing.py` already feeds to Langfuse. The
    Anthropic SDK directly would need a second tracing path.
  - Pinned by `uv.lock` (principle 7).
  - The comment block in `pyproject.toml:1-4` is updated to say it has now
    arrived.
- **Budget lines:** none. `cli.py` is 178 lines and will grow by about 80.
  `baseline.py` should land under roughly 350 lines.

## Subtasks

Each one is committable with `npm run verify` green.

1. **The dependency.**
   - Run `uv add langchain-anthropic`. This reaches the package index only,
     never the Anthropic API.
   - Update the note at `pyproject.toml:1-4`.
   - `uv sync --locked` must still work.
2. **Settings (B7 and AC10).**
   - Add these to `config.py`:
     - `baseline_max_steps: int = Field(12, ge=2, le=30)`;
     - `baseline_subtitle_chars: int = Field(12_000, ge=1_000, le=50_000)`;
     - `baseline_max_output_tokens: int = Field(4_096, ge=256, le=16_384)`.
   - Document them in `.env.example`, and reword the `ANTHROPIC_API_KEY`
     line.
   - Tests in `tests/test_config.py`.
3. **Move the two formatters (no behaviour change).**
   - `search.format_duration` and `subtitles.format_timestamp`.
   - `cli._duration` and `_cue_line` use them.
   - The existing CLI tests must pass unchanged, and a direct test is added
     for each formatter.
4. **The answer schema and `build_answer` (B1, B2 and AC1).** In `state.py`,
   tests first, in `tests/test_state.py`.
   - **Models:** `Item`, `Group`, `Quote` and `Answer` (frozen), plus the
     draft models: `DraftItem(hit_id, summary)`,
     `DraftGroup(label, items)`, `DraftQuote(hit_id, start_s, text)` and
     `Draft(groups, quotes, open_questions)`.
   - **Draft constraints:**
     - `start_s` is finite and ≥ 0;
     - string lengths are capped: a label ≤ 80, a summary ≤ 600, a quote
       ≤ 400, an open question ≤ 300;
     - each list is capped at 50.
   - **The signature:** `build_answer(question, draft, seen: Mapping[str,
     Hit], read: Mapping[str, tuple[Cue, ...]], *, complete, stop_reason) ->
     Answer`, with the matching rules of B2.
   - **A shared constant:** `OPEN_QUESTIONS_MAX = 5`.
5. **The prompt.**
   - Write `src/mediathek/prompts/baseline.md`, with:
     - the task;
     - the two tools, and when to read subtitles;
     - "answer via the `answer` tool, citing only hit ids you saw";
     - the untrusted-data rule for `<tool_result>` content;
     - "answer in the question's language";
     - group by format or topic;
     - state gaps as open questions;
     - never claim to be a ZDF system.
   - It is loaded with `importlib.resources.files("mediathek") / "prompts"
     / "baseline.md"`. A test loads it.
   - The wheel must include it. Check with `uv build`, or by confirming that
     `uv_build` ships non-Python files under the module. If it doesn't, stop
     and report.
6. **The tools (B3, B4, B5, AC2 and AC3).** In `baseline.py`.
   - A `RunState` (or the equivalent) holds:
     - `seen: dict[str, Hit]`;
     - `read: dict[str, tuple[Cue, ...]]`;
     - the counters.
   - `search` and `subtitles` are functions that return the `<tool_result>`
     text, built as LangChain `StructuredTool`s with pydantic argument
     models.
   - **Errors:** every error of B4 becomes `error: <reason>`. That covers
     `MediathekError`, `ValidationError`, a bad date and `OverflowError`.
   - **`</tool_result` is defused** on the final text.
   - Tests use the `mock_client` fixture with the recorded search and TTML
     fixtures.
7. **The loop (B6, B8, B9, B10, B11 and AC4–AC8).**
   - **The model factory:** `make_model(settings, which) -> BaseChatModel`.
     - It builds `ChatAnthropic(model=…, temperature=0, max_tokens=…,
       timeout=http_timeout_s * 3, max_retries=2, api_key=…)`.
     - It raises `BaselineError("ANTHROPIC_API_KEY is not set (see
       .env.example)")` when the key is unset.
   - **The run:** `run_baseline(question, settings, client, model) ->
     BaselineRun(answer, stats)`.
     - The whole run executes inside a `RunnableLambda` named
       `mediathek-baseline`, invoked with `{"callbacks":
       run_callbacks(settings), "run_name": …}`. Model and tool invokes
       receive that `config`, so they nest.
     - The step and token checks of B8 come before each call.
     - The forced call uses `tool_choice` for `answer`.
     - B6's plain-text reminder.
     - **The draft:** it is validated as `Draft`. A failure counts as "no
       structured answer" on the second miss; the first miss gets the
       reminder.
     - **Errors:** a provider exception, anything from `anthropic` or
       `langchain`, except a `MediathekError` from a tool (handled in
       subtask 6), becomes `BaselineError` with the stats so far.
   - **Tests:**
     - A scripted fake chat model in `tests/fakes.py` or `harness.py`: a
       `BaseChatModel` subclass whose `bind_tools` records the tools and
       `tool_choice`, and that returns queued `AIMessage`s with
       `tool_calls` and `usage_metadata`.
     - A recording `BaseCallbackHandler` for AC8.
8. **The command (B12, AC7 for the CLI, AC9 and AC10 for the CLI).**
   - `ask` gains `--model {strong,cheap}` (default `strong`) and `--json`.
   - `_ask` loads the settings, builds the client (`_make_client`) and the
     model (`baseline.make_model`, patched in tests), runs, and prints per
     B12. All text goes through `_clean`.
   - `NOT_IMPLEMENTED` is removed if nothing else uses it.
   - Tests in `tests/test_cli.py`.
9. **Docs (B13).**
   - `README.md`: the `ask` line.
   - `.env.example`: done in subtask 2.
   - `docs/specs/README.md`: the §4 row.
   - `PROGRESS.md`:
     - `current step`, `last session`;
     - `decisions`: the hand-written loop, the citation check, the strong
       model;
     - `next: 1.4 evals/questions.yaml`.
   - The `CLAUDE.md` sentence "Today only `config`, `tracing`, `search`,
     `api`, `subtitles` and `cli` exist" gains `state` and `baseline`.
     Two more `CLAUDE.md` lines change: the installed-dependency list in
     "Project overview" gains httpx and langchain-anthropic, and the
     command list's "ask is a stub for now" is replaced by what `ask` does.
     Nothing else in `CLAUDE.md` changes. *(Amended in round 1 by the
     owner's decision of 2026-12-08, point 8.)*
   - **Model-facing texts** (spec, Non-functional, amended option 5a): the
     tool and argument descriptions, the reminder and the error texts sent
     to the model move to one file in `src/mediathek/prompts/` (for example
     `baseline_tools.md`, one `## <name>` section per text), loaded like the
     prompt and shipped in the wheel. *(Amended in round 1 by the owner's
     decision of 2026-12-08, option 5a.)*

## Tests

Each behavioural line has the test that fails when it is mutated.

- **`state.build_answer`** (`tests/test_state.py`):
  - **Hit-id check:** removing the seen-hit check fails
    `test_unknown_hit_is_dropped_and_counted`.
  - **Fields from the hit:** using the model's fields instead of the hit's
    fails `test_item_fields_come_from_the_hit` (the draft carries a fake
    URL and title; neither may appear).
  - **The 1 s tolerance:** changing `1.0` to `0` or `2` fails the boundary
    cases at 0.99 s and 1.01 s.
  - **Normalisation:** dropping case or whitespace normalisation fails
    `test_quote_matches_ignoring_case_and_whitespace`.
  - **The two-cue join:** removing it fails `test_quote_across_two_cues`.
  - **Unread subtitles:** a quote on a hit whose subtitles were not read
    fails `test_quote_needs_subtitles_read_in_this_run`.
  - **Groups:** keeping empty groups fails `test_empty_group_is_dropped`.
  - **The open-questions cap:** fails at 6.
  - **The matched start:** `start_s` must be replaced by the cue's start.
  - **Huge numbers:** `start_s=1e309` and `start_s=-1` are rejected by
    `Draft` validation.
- **The tools** (`tests/test_baseline.py`):
  - **The search line format:** its fields, the description cut at exactly
    300 (299 and 301 around it), and no `http` in the text.
  - **Wrapping and defusing:** `<tool_result tool="search">`, and the
    defused `</tool_result`.
  - **The subtitles cut:** at the character cap, with the `(cut: n more
    cues)` count exact.
  - **Each B4 error path:**
    - an unknown id;
    - no `url_subtitle`;
    - a 404 through `MockTransport`, giving `SubtitlesUnavailable`;
    - `size=0`;
    - `since="2025-13-01"`;
    - `since` with an overflow-sized year.
  - **Recording:** `searches` and `subtitle_reads` are counted, and `seen`
    and `read` are filled.
- **The loop** (`tests/test_baseline.py`, with the scripted fake):
  - **The happy path (AC4):** 3 calls, 2 tool calls, the real URL, the
    matched quote, and the token sums.
  - **No structured answer (AC5):** two plain replies, and a reminder then
    an answer.
  - **An invalid draft:** a draft with a wrong type counts as a miss.
  - **The step limit (AC6):**
    - with `max_steps=3`, exactly 3 calls;
    - the third has `tool_choice` set to `answer`;
    - `stop_reason="step limit"`;
    - an off-by-one in either direction fails.
  - **The token budget (AC6):** a small budget, with usage passing 80 %.
    The next call is forced, and its `stop_reason` is `"token budget"`. A
    test sits exactly at 80 %.
  - **The forced call fails (AC6):** a forced call that returns no answer
    gives empty groups.
  - **Errors (AC7):** a provider error gives `BaselineError` with the stats
    so far. With no key, `make_model` raises before any call.
  - **One trace (AC8):** every model and tool event's root is the
    `mediathek-baseline` run. With no Langfuse keys, the callback list
    passed is empty.
  - **The prompt (AC11):** it is read from the package, and the system
    message equals the file.
- **The CLI** (`tests/test_cli.py`, with `baseline.make_model` patched to
  return the fake, and the client on `MockTransport`):
  - the B12 layout, line by line;
  - `_clean` on a planted ESC in a title, a summary and a quote;
  - the honesty line, always;
  - `--json` parses;
  - `--model cheap` passes `model_cheap`;
  - exit 1 and the `ask failed:` text for `BaselineError`, a missing key
    and invalid settings (`MEDIATHEK_BASELINE_MAX_STEPS=1`).
- **The formatters:** `format_duration` (None → `--:--`, 0 → `00:00`, 3599,
  3600 and more) and `format_timestamp` (rounds down at 1.999, hours above
  24).
- **Architecture:** the layer test passes as it stands. `state` imports only
  pydantic and the core, and `baseline` imports `api`, `state`, `search`,
  `subtitles`, `config`, `tracing`, `langchain_core` and
  `langchain_anthropic`.

## Validation

- `npm run verify` green: kit tests, ruff, ruff format, mypy (strict) and
  pytest. No network and no model call.
- `npm run check:intent` PASS. After review it may FAIL only on the owed
  live check.
- **The live check** (spec AC12, owed by rule 1 because `prompts/**` is new
  and `baseline.py` is core code, and by rule 3 because of the model's real
  behaviour). Run it in the worktree with `ANTHROPIC_API_KEY` and both
  Langfuse keys in `.env`:
  1. Run `uv run mediathek ask "<a simple lookup>"`, `uv run mediathek ask
     "<a breadth question>"` and `uv run mediathek ask "<a question with
     little coverage>"`.
     - Each should print grouped items with real broadcaster links, the
       stats line and the honesty line.
     - At least one should have a `[hh:mm:ss] "…"` quote.
     - No traceback.
     - The little-coverage one may say `partial: …` or carry open questions.
  2. In Langfuse, there should be 3 traces named `mediathek-baseline`, each
     showing model calls and `search`/`subtitles` tool calls nested under
     it.
  3. Run `uv run mediathek ask "<any>" --json`. The output should be one
     valid JSON object.
  4. Run with `ANTHROPIC_API_KEY` blanked. It should print
     `ask failed: ANTHROPIC_API_KEY is not set …` with exit 1 and no
     request.

## Assumptions I made

- **The `Draft` length caps** (label 80, summary 600, quote 400, question
  300, 50 per list) are plan-level guards against runaway model output.
  They are not in the spec: they only reject output, and they surface as
  "no structured answer".
- **The fake model** lives in the tests (`tests/fakes.py` or
  `tests/harness.py`), never in `src/`.
- **The model factory** sits in `baseline.py` (agents), not `cli.py`, so
  the session-2 graph can reuse it.
- **The newest `langchain-anthropic`** is the one `uv add` resolves
  against `langchain-core>=1.9.2`. If it needs a newer `langchain-core`,
  that upgrade is accepted as part of the same line.
- **The live check** runs on the reviewed and tidied commit, in the
  worktree, as for §2 and §3.

## Progress

<!-- The implementer appends here, one entry per phase: date, commits, what
shipped, test counts, anything that diverged from the plan. Nothing above
this line is the implementer's to edit. -->

### 2026-12-08: subtasks 1-9 (implementer)

Commits (branch `feat/4-single-agent-baseline`): dependency (`langchain-anthropic` 1.9.0,
`langchain-core` stays 1.9.2), settings, formatter move, `state.py`, prompt/tools/loop, their tests,
`mediathek ask`, docs. Tests: 415 pass (was 294), no network, no model.

Shipped as planned: B1-B13 and AC1-AC11. AC12 (live check) is the owner's.

Divergences and decisions:
- `read` keeps only the cues the model was shown (after the character cut), so a quote can only match
  text a tool returned (B2). The plan left this open.
- `run_baseline` takes an extra keyword-only `model_name` (default: the model's `.model`, else
  `model_strong`) so the stats name the model that ran.
- `make_model` wraps `ChatAnthropic` without a type-ignore; `tool_choice="answer"` (a tool name) is
  accepted by `ChatAnthropic.bind_tools` 1.9.0, so no stop was needed. `temperature=0` is untested
  against the live API (the live check covers it).
- `wrap_result` defuses `</ tool_result` case-insensitively, with any whitespace after `</`.
- Quotes whose hit has no item print under `Other quotes:`; `Open questions:` prints only when there
  are some.
- The wheel ships `prompts/baseline.md` (checked with `uv build --wheel`).
- Found by a test: pydantic's `ValidationError` is a `ValueError`, so the `since` handler had to catch it first.
- `CLAUDE.md`'s command list still says "ask is a stub for now" (the plan limits CLAUDE.md edits to the
  "Today only" sentence); the owner may want that line changed.

### 2026-12-08: round 1 rework (implementer)

All owner decisions and findings of review round 1 are done in one pass. Tests: 463 pass (was 415).
Every mutant below was re-applied by byte replacement, run against the full suite, and restored by
copy; all are killed.

Owner decisions:
- **H2 (1a), links in free text.** `state._without_links` removes every URL from `summary`, `label`
  and each open question, collapses whitespace, and counts each removal in `unsupported`. A blank label
  drops its group, a blank open question is dropped, an empty summary stays. Kills: H2a (no count)
  `test_links_in_a_summary_are_removed_and_counted`; H2b (blank label kept)
  `test_links_in_a_label_are_removed_and_a_blank_label_drops_the_group`.
- **M1 (2a), token budget.** `_Loop.predicted_cost` = last call's input + output + tool-result and
  reminder characters since / 3 + `baseline_max_output_tokens` (0 before the first call). Force at
  tokens + 2 x predicted > budget; make no call at tokens + predicted > budget. Tests at both
  boundaries (budget 1000, output limit 256, a 48-character result: forced at 153 not 152, no call at
  365 not 364), for the characters term and the reminder text, and for zero before the first call.
  Kills: M1a (no factor 2) `test_the_answer_is_forced_when_two_more_calls_would_not_fit[153-True]`;
  M1b (`>=`) `test_no_call_is_made_that_would_cross_the_budget[364-2]`; M1c and M1d (dropped terms)
  the 153 case.
- **M2 (3a), UTF-8.** `main` reconfigures stdout and stderr. Kill: `test_main_writes_utf8_to_redirected_output`
  (cp1252 stand-in, a music note in a title through `ask --json`) and `..._errors`.
- **M3 (4b), `Quote.title` and `Quote.url`** copied from the recorded hit. `Other quotes:` prints
  `- [hh:mm:ss] <title> "<text>"` and the url indented. Kill: `test_ask_quote_without_an_item_names_its_source`.
- **M4 (5a), model-facing texts** moved to `prompts/baseline_tools.md` (`## <name>` sections: tool and
  argument descriptions, `reminder`, `invalid_answer`, `not_run`). `uv build --wheel --offline` ships
  it. Tests: `test_every_text_section_is_present_and_not_empty`, `test_the_tools_use_the_loaded_texts`,
  `test_the_loop_sends_the_loaded_texts_back`. The tool error results of B4 ("error: unknown hit id" and
  so on) stay in code: they are specified result texts, not instructions.
- **L2.** Token budget wins; pinned by `test_token_budget_wins_when_the_step_limit_also_holds`
  (kills B76). **L3:** `Open questions:` only when present (spec amended). **L4:** CLAUDE.md lines 14-15
  and 25 updated.

Mechanical findings (mutant -> killing test):
- H1 S20 -> `test_quote_is_not_matched_against_another_hits_cues`.
- H3 B18 -> `test_since_reaches_the_query`; B81 -> `test_the_api_key_reaches_the_chat_model`;
  B70, B78 -> `test_latency_runs_from_the_first_model_call_to_the_end` (a patched `_now`; the clock now
  starts at the first model call, as B10 says); C17 -> `test_ask_quotes_print_under_their_own_item`;
  B66 -> `test_an_answer_beside_another_tool_call_ends_the_run`; C06, C07, C09 ->
  `test_ask_cleans_the_item_url_the_question_the_model_name_and_the_stop_reason`.
- M5 B13 -> `test_untrusted_whitespace_cannot_forge_a_hit_line`.
- L1: S12b -> `test_start_exactly_one_second_off_is_kept`; S19 -> `test_quote_text_is_trimmed_but_otherwise_as_written`;
  S36, S37 -> `test_the_list_caps_apply_to_items_and_quotes`; B02 -> `test_wrap_result_defuses_every_closing_form`;
  B16 -> `test_since_is_trimmed`; B23, B27 -> `test_long_tool_errors_are_cut`; B28 ->
  `test_a_line_that_exactly_fills_the_cap_is_shown`; B29, B30 -> `test_a_line_one_character_too_long_is_cut`;
  B34 -> `test_subtitles_without_cues`; C08 -> `test_ask_cleans_a_stop_reason`. B75 no longer exists: the
  old `tokens >= budget` check is replaced by the prediction check (M1b).
- L5: "about 80 lines" removed. L6: the dead `name == "answer"` arm in `run_tool` is removed (the
  `OverflowError` arm stays). The `ValidationError` formatter nit is not done.

Decisions and notes:
- The URL pattern removes from `http://`, `https://` or `www.` to the next whitespace wherever it
  starts, so `(https://x.example)` is caught; the spec's "run starting with" would leave it.
- After the first call the predicted cost is never below the tokens used, so the fixed 80 % rule can
  no longer fire before the prediction does. It stays, as the spec lists it.
- A group whose label is blank after link removal is dropped with its items, without counting them.
- A quote also needs its hit in `seen` (a hit no search returned cannot have a title or url to copy).

### 2026-12-08: round 2 rework (implementer)

Owner decisions 1a and 2a plus the mechanical findings of review round 2. Tests: 479 pass (463 before).
Each mutant below was re-applied by exact text replacement, run against the full suite, and restored
by copy; all are killed. `git status` is clean.

- **M1 (1a).** A group with a blank label (as drafted, `"   "`, or after link removal) is kept with an
  empty label; only a group with no items is dropped. URL removals in a label still count. Renamed to
  `test_links_in_a_label_are_removed_and_counted`, plus
  `test_a_blank_label_keeps_the_group_with_an_empty_label` (labels `www.x.example`, `"   "`, `""`).
  The CLI prints such a group as a bare `## ` heading (spec: `## <label>`, nothing says otherwise);
  `test_ask_prints_a_group_with_an_empty_label_as_a_bare_heading`. Mutant M1 (`if items and label`)
  is killed by that test.
- **L1 (2a).** Every fixed tool-result text moved to `prompts/baseline_tools.md`: `no_hits`,
  `no_cues`, `cut` (`{count}`), `bad_date`, `unknown_hit`, `no_subtitles`, `subtitles_unavailable`,
  `no_such_tool`, `invalid_arguments` (`{problems}`), `search_failed` and `subtitles_failed`
  (`{detail}`). Code fills only the placeholders. `test_every_text_section_is_present_and_not_empty`
  lists all 22 names; the sentinel tests `test_the_fixed_search_texts_are_loaded`,
  `test_the_fixed_subtitles_texts_are_loaded`, `test_the_no_cues_text_is_loaded`,
  `test_the_cut_text_is_loaded` and `test_the_unknown_tool_text_is_loaded` replace each text and
  check the output. Mutants T1-T10 (each fixed text put back into code): all killed by those tests
  and the existing behaviour tests.
- **H1 (a).** `test_the_80_percent_rule_forces_the_answer_on_its_own` (16 replies of 450+50, budget
  10,000, output limit 256, 30 steps: the 17th call forced at exactly 80 %) and
  `test_just_under_80_percent_does_not_force_the_answer` (7,999). Kills N25 and N26.
- **H1 (b).** `test_only_the_characters_since_the_last_call_count` (a large then a small result; the
  third call is free only if the large one no longer counts). Kills N30 (also killed by the 7,999
  test).
- **H1 (c).** `test_the_prediction_counts_the_invalid_answer_replies` (budget just under the forcing
  threshold that includes the `invalid_answer` and `not_run` characters). Kills N33.
- **H2.** N35 -> `test_latency_is_measured_from_the_first_model_call_only` (four scripted clock values,
  three calls, latency is the first read to the end read). N53 ->
  `test_ask_cleans_the_url_of_an_other_quote`.
- **L2.** N41 -> `test_an_unknown_tool_name_is_never_echoed_into_the_frame` (tool `x">`).
- **L3, L4:** no action (owner's, above the marker).
- Note: the round 1 Progress remark that the 80 % rule is dead code was wrong (the prediction uses
  only the last call, while `tokens` is cumulative), as the reviewer found.

### 2026-12-09: round 3 rework (implementer)

Tests and one comment only; no code change. Tests: 483 pass (479 before). Each mutant was re-applied
by exact text replacement, run against the full suite, and restored by copy; all killed.

- **H1 (a)** `test_invalid_arguments_text_is_loaded_on_the_loop_path` (sentinel for
  `invalid_arguments`, a `search` call with `size: 0` through the loop). Kills R19.
- **H1 (b)** `test_the_loop_names_the_bad_field_in_an_invalid_arguments_error` (`size:` inside the
  parentheses, the `run_tool` path) kills R20; `test_the_search_tool_names_the_bad_field_in_an_invalid_arguments_error`
  (`terms:`, the `_search` path) kills R02.
- **H1 (c)** `test_invalid_subtitles_arguments_are_framed_as_subtitles` (`subtitles` with `{}`). Kills R21.
- **L2** The header comment of `prompts/baseline_tools.md` now lists `{problems}`, `{reminder}`,
  `{detail}` and `{count}` and which code fills each.
- **L1:** the owner decided the tool-result layout stays in code; nothing moved.

### 2026-12-09: round 4 rework (implementer)

One test, no code change. Tests: 484 pass (483 before).
- **L1** `test_the_problems_in_an_invalid_answer_reply_are_cut_at_300_characters` (an `answer` call with
  10 invalid groups through the loop; the text inside `error: invalid answer (...)` is exactly 300
  characters). Mutant B-probcut (`)[:_ERROR_MAX]` removed at the end of `_problems`) was re-applied,
  killed by that test, and restored by copy.

### 2026-12-09: spec B7 amended (coordinator, owner's yes)

The live check on 1730a69 failed at its first question: `claude-sonnet-5-5` refuses `temperature`
at non-default values, so every `ask` failed before the first model call (the stop that the
`temperature` note above predicted). The owner said yes to the amendment: spec B7 now sets no
temperature, so the model's default applies, for both `model_strong` and `model_cheap`. The
`temperature=0` in the `make_model` step above is superseded. `make_model` no longer passes it, and
`test_make_model_builds_the_configured_chat_model` asserts `model.temperature is None`.
