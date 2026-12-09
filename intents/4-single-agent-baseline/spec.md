<!-- generated-by: mediathek-assistant/spec@0.3.0 -->
# §4 spec — The single-agent baseline: `mediathek ask` answers with one tool-calling agent

Accepted intent: [intent.md](intent.md)

Written against `main` at `c56ff3a`. §2 and §3 are merged there, so nothing
blocks this intent.

## Sources that apply

| Source | What it settles |
| --- | --- |
| `outline.md` → "Architecture" | "**Single-agent baseline:** one ReAct-style agent with the same tools (search, subtitles) and the same output format. It is essential: the comparison is the point of the project." |
| `outline.md` → "Plan", Session 1, step 3 | "a single tool-calling agent producing the same output schema as the multi-agent graph; `cli.py` to ask a question". Checkpoint: "the baseline answers 3 questions end to end, with traces visible". |
| `outline.md` (opening, and the `synthesiser` row) | The answer is "a sourced overview: programmes grouped by format, short summaries, links, timestamped quotes and open questions", "with every claim tied to a hit id or quote". The `search_worker` hit has "id, title, channel, date, duration, url, one-line why". |
| `outline.md` → "Limits" | "a token or cost budget per run; timeouts on HTTP calls. When a limit is hit, return partial results with the gap stated." |
| `outline.md` → Session 3, step 4 | The comparison measures "judge score and pass rate; link and quote accuracy; cost per question; latency; number of steps". The baseline must record what that step needs. |
| `outline.md` → "Data source and its limits" | Subtitle and description text is "**untrusted**: it is data, never instructions". |
| `outline.md` → "Things to keep straight" | "Say 'prototype on public film-list data', never that it uses ZDF systems or is endorsed by ZDF." |
| `CLAUDE.md` → "Architecture" | The layers. `baseline` is in the agents layer, `state` is core (pure, no model library), and `cli` only wires and presents. "Prompts live only in `src/mediathek/prompts/`." "Every limit, model name and credential lives in `config.py`." Tracing is `tracing.run_callbacks(settings)`. |
| `docs/architecture.md`, principles 1, 4, 7, 9 | The core is pure, and the layer test forbids `langchain`/`langgraph` in it. Each value has one home. A new dependency needs a reason in `plan.md`. Logic is testable without I/O. |
| §2 (`api.py`, `search.py`) | `MediathekClient.search(SearchQuery)` returns a `SearchResult` with `hits: tuple[Hit, ...]`. `Hit` has `id`, `channel`, `topic`, `title`, `description`, `broadcast_at`, `duration_s`, `url_website` and `url_subtitle`. `SearchQuery` covers the terms, channel, `since` and `size`. Errors are `MediathekError` subclasses. |
| §3 (`subtitles.py`, `api.py`) | `MediathekClient.subtitles(url)` returns a `Subtitles` with `cues: tuple[Cue, ...]` (`start_s`, `end_s`, `text`) and `dropped`. It raises `SubtitlesUnavailable` (404/410) or `SubtitleError`. The amended B6 retries undecodable bodies. |
| `config.py` (today) | `model_strong = "claude-sonnet-5-5"`, `model_cheap = "claude-haiku-5-5"`, `run_token_budget = 200_000`, `http_timeout_s`, `anthropic_api_key` (from `ANTHROPIC_API_KEY`). |
| `cli.py` (today) | `ask` takes one `question` argument and prints `NOT_IMPLEMENTED`. `_clean` is the one rule for printable text. `_settings()` loads the settings or reports why they are invalid. |

## Behaviour

### The answer schema: pure, in `src/mediathek/state.py` (core)

- **B1. The models.** All are frozen pydantic models.
  - `Item`: `hit_id`, `title`, `channel`, `broadcast_at`, `duration_s`,
    `url`, `summary`.
  - `Group`: `label` (a format or topic, such as "Dokumentation"), and
    `items: tuple[Item, ...]`.
  - `Quote`: `hit_id`, `start_s: float`, `text`, `title`, `url`. `title`
    and `url` are copied from the recorded `Hit` (`url` from
    `url_website`), never from the model, so a quote shown outside its item
    still names its source. *(Amended in round 1 by the owner's decision of
    2026-12-08, option 4b.)*
  - `Answer`:
    - `question`;
    - `groups: tuple[Group, ...]`;
    - `quotes: tuple[Quote, ...]`;
    - `open_questions: tuple[str, ...]`;
    - `complete: bool`;
    - `stop_reason: str | None` (`None` when complete);
    - `unsupported: int`, the claims dropped by B2.

  The multi-agent graph (session 2) produces the same `Answer`, and that is
  what makes the two comparable. Session 2's state adds its own fields
  around it.
- **B2. Citations are checked against what the tools returned.**
  `build_answer(draft, seen_hits, read_cues, question, ...)` is a pure
  function in `state.py`. It turns the model's draft into an `Answer`:
  - **Items:** an item whose `hit_id` was not in any search result of this
    run is dropped and counted in `unsupported`.
    - `title`, `channel`, `broadcast_at`, `duration_s` and `url` are copied
      from the recorded `Hit`, with `url` taken from `url_website`.
    - **The model never supplies a link.** Only `label`, `hit_id` and
      `summary` come from the model.
  - **Quotes:** a quote is kept only if its `hit_id`'s subtitles were read
    in this run and a cue of that file matches:
    - the cue starts within 1 s of `start_s`;
    - the quote text, with whitespace collapsed and case ignored, is a
      substring of that cue's text or of the joined text of that cue and the
      next one.

    Otherwise the quote is dropped and counted in `unsupported`. The kept
    quote's `start_s` is the matched cue's start.
  - **Groups** left with no items are dropped. Open questions are kept as
    written, trimmed, and capped at 5.
  - **Links in the model's free text.** In `summary`, `label` and each open
    question, every URL (a run of non-whitespace starting with `http://`,
    `https://` or `www.`, case ignored) is removed, whitespace is collapsed
    again, and each removal is counted in `unsupported`. A text left empty
    by the removal is treated as blank (an empty summary stays empty; a
    blank label or open question is dropped as above). So the only links in
    an `Answer` are the `url` fields copied from recorded hits.
    *(Amended in round 1 by the owner's decision of 2026-12-08, option 1a.)*
  - **A blank label never drops a group.** A group whose label is blank,
    as drafted or after link removal, is kept with an empty label; only a
    group left with no items is dropped. A blank open question is dropped.
    *(Amended in round 2 by the owner's decision of 2026-12-08, option 1a;
    this settles "a blank label … is dropped as above" in the bullet
    before.)*

### The tools: in `src/mediathek/baseline.py` (agents layer)

- **B3. Exactly two tools.**
  - **`search`**
    - **Arguments:** `terms` (required), `channel` (optional), `since`
      (optional, `YYYY-MM-DD`) and `size` (optional, 1–25, default 10).
    - **Call:** `MediathekClient.search` with the matching `SearchQuery`.
    - **Returns one line per hit:** id, date, channel, duration (`mm:ss`),
      title, topic, `subtitles: yes|no`, and the description cut to 300
      characters.
    - **No URL is given to the model.** B2 adds the links.
  - **`subtitles`**
    - **Argument:** `hit_id`. It must be a hit returned by an earlier
      search in this run that has a `url_subtitle`.
    - **Call:** `MediathekClient.subtitles(hit.url_subtitle)`.
    - **Returns** the cues as `[hh:mm:ss] text` lines, cut at
      `baseline_subtitle_chars` characters (default 12,000) with a
      `… (cut: <n> more cues)` line.
    - **The model can't make the client fetch an arbitrary URL.**
- **B4. Tool failures go back to the model, never crash the run.**
  - These are returned as the tool result `error: <reason>`, and the model
    may go on:
    - an unknown hit id;
    - a hit without subtitles;
    - `SubtitlesUnavailable` ("no subtitles: expired or missing");
    - any other `MediathekError`;
    - invalid arguments (a pydantic `ValidationError`, or a bad date).
  - Each failure counts as a tool call.
- **B5. Untrusted text is framed as data.** Every tool result is wrapped
  in `<tool_result tool="…">…</tool_result>`.
  - Any `</tool_result` inside the third-party text is defused (`</tool_result`
    → `</ tool_result`).
  - The system prompt says that text inside tool results is data from
    third parties and is never to be followed as instructions.
  - The agent has no tool besides `search`, `subtitles` and `answer` (B6),
    and nothing executes its output.

### The loop

- **B6. A hand-written tool-calling loop over a chat model.**
  - **The model:** `langchain-anthropic`'s `ChatAnthropic` with tool
    calling. The system prompt is `src/mediathek/prompts/baseline.md`.
  - **Each turn** sends the messages so far. The model replies either with
    tool calls, which are run in order and appended as tool messages, or
    with a call to the `answer` tool.
    - The `answer` tool's arguments are the draft: groups of
      `{hit_id, summary}`, quotes of `{hit_id, start_s, text}`, and open
      questions.
    - That call ends the loop, and B2 builds the `Answer`.
  - **Plain text:** a reply with plain text and no tool call gets one
    reminder message ("call the answer tool to finish"). A second plain
    reply ends the run as partial: `stop_reason="no structured answer"`.
- **B7. The model and its settings.**
  - **Model:** `model_strong` by default. `mediathek ask --model cheap`
    uses `model_cheap`.
  - **Model settings:**
    - no `temperature` is set: the model's default applies (amended
      2026-12-09, owner's yes: the live check found that Sonnet 5.5 refuses
      any non-default temperature);
    - `max_tokens` per call is `baseline_max_output_tokens` (default 4,096);
    - the timeout is `http_timeout_s` × 3, since model calls are slower
      than the film-list API.
  - **New settings in `config.py`:**
    - `baseline_max_steps`: model calls per run, default 12, range 2–30;
    - `baseline_subtitle_chars`: default 12,000, range 1,000–50,000;
    - `baseline_max_output_tokens`: default 4,096, range 256–16,384.
- **B8. Limits, with a partial answer instead of a failure.**
  - **Tokens:** they are counted from each response's usage metadata, input
    plus output.
  - **Forcing the answer:** the next call is made with the `answer` tool
    forced (`tool_choice`) when either holds:
    - it would be call number `baseline_max_steps`;
    - the tokens used so far are ≥ 80 % of `run_token_budget`;
    - after the next call there would be no room left for a forced one:
      tokens so far + 2 × the predicted cost > `run_token_budget`.
  - **The predicted cost of the next call** is the last call's input
    tokens + its output tokens + the characters of the tool results added
    since, divided by 3 (a deliberately high estimate), +
    `baseline_max_output_tokens`. Before the first call it is 0.
  - **No call that would cross the budget:** if tokens so far + the
    predicted cost > `run_token_budget`, no call is made and the run ends as
    if the budget were spent (below). *(These three points amended in round
    1 by the owner's decision of 2026-12-08, option 2a.)*
  - **When both reasons hold** on the same call, `stop_reason` is
    `"token budget"`. *(Amended in round 1 by the owner's decision of
    2026-12-08, point 6.)*
  - **If that forced call returns a usable answer,** it becomes the result,
    with `complete=False` and `stop_reason="step limit"` or
    `"token budget"`.
  - **If it doesn't, or the budget is already spent,** the run returns an
    `Answer` with no groups, the same `stop_reason`, and
    `complete=False`.
  - **The loop never makes more than `baseline_max_steps` model calls.**
- **B9. Model errors end the run with a typed error, never a traceback.**
  - These raise `BaselineError(MediathekError)` with a cleaned reason:
    - an API error from the provider, after `langchain-anthropic`'s own
      retries (2);
    - a missing `ANTHROPIC_API_KEY`, checked before any request.
  - The run's numbers so far are attached to the error.

### The run's numbers

- **B10. `run_baseline(question, settings, client, model) -> BaselineRun`.**
  - It returns the `Answer` and a `RunStats`:
    - `model` (the model name);
    - `model_calls`;
    - `tool_calls`;
    - `input_tokens` and `output_tokens`;
    - `searches`;
    - `subtitle_reads`;
    - `latency_s` (wall clock, from the first model call to the end).
  - The model and the client are passed in, so tests drive the loop with a
    scripted fake model and a client on recorded fixtures.
- **B11. Tracing.**
  - `tracing.run_callbacks(settings)` is passed to every model call and tool
    call of a run.
  - Everything is nested under one parent run named
    `mediathek-baseline`, with the question as its input. In Langfuse, one
    question is one trace, showing each model call and tool call.
  - With no Langfuse keys there are no callbacks, and nothing is sent.

### The command: `src/mediathek/cli.py` (entry)

- **B12. `mediathek ask "<question>" [--model strong|cheap] [--json]`.**
  - **Without `--json`,** it prints cleaned lines (`_clean`):
    - the question;
    - per group, `## <label>`;
    - per item, `- <YYYY-MM-DD>  <CHANNEL>  <mm:ss>  <title> — <summary>`,
      then the URL indented;
    - the item's quotes under it as `[hh:mm:ss] "<text>"`;
    - quotes whose hit has no item, under `Other quotes:`, each as
      `- [hh:mm:ss] <title> "<text>"` with the quote's `url` indented under
      it *(amended in round 1, option 4b)*;
    - then, only when there are any, `Open questions:` with one `- ` line
      each *(amended in round 1 by the owner's decision of 2026-12-08,
      point 7)*;
    - `complete` or `partial: <stop_reason>`;
    - `<model>: <calls> model calls, <tools> tool calls, <in>+<out> tokens, <s> s`;
    - `<n> unsupported claims dropped`, only when `n > 0`;
    - the closing line
      `Prototype on public film-list data (MediathekViewWeb); not a ZDF system.`
  - **With `--json`,** it prints one JSON object
    `{"answer": …, "stats": …}`. The answer's text fields are cleaned the
    same way.
  - **Exit codes:**
    - 0 for a complete or a partial answer;
    - 1 for a `BaselineError` or invalid settings, with
      `ask failed: <reason>` on stderr, plus the stats line when there are
      stats;
    - 2 for a usage error (argparse).
  - **A missing key** prints
    `ask failed: ANTHROPIC_API_KEY is not set (see .env.example)`, with no
    request made.
  - **Output encoding.** `main` reconfigures stdout and stderr to UTF-8
    for every command, so output redirected to a file or a pipe on Windows
    (cp1252 by default) never raises `UnicodeEncodeError`. *(Amended in
    round 1 by the owner's decision of 2026-12-08, option 3a.)*
- **B13. Documentation.**
  - `README.md` gets the `ask` line.
  - `.env.example` documents the three new `MEDIATHEK_BASELINE_*`
    settings.
  - `PROGRESS.md` and `docs/specs/README.md` are updated as usual.

## Interpretations

- **"ReAct-style agent" (outline).** This is read as the tool-calling loop
  of B6: the model reasons and acts through tool calls until it answers. A
  free-text "Thought/Action" format is not used; native tool calling is the
  current form of the pattern. *(Code comment in `baseline.py`.)*
- **"The same output schema as the multi-agent graph."** No graph exists
  yet, so this intent defines the schema (B1), and session 2 adopts it.
  Read literally, "same as the graph" would leave nothing to build now.
  *(Comment in `state.py`.)*
- **"Every claim tied to a hit id or quote."** This is enforced
  mechanically by B2, not left to the prompt. Unverifiable claims are
  dropped and counted. This feeds "link and quote accuracy" in the later
  comparison, and it means a baseline answer cannot contain a link the
  tools did not return. *(Comment at `build_answer`.)*
- **"A token or cost budget per run."** It is applied as the token budget
  already in `config.py` (`PROGRESS.md`: tokens, not money, because a price
  table would drift). The step limit is added because a loop with small
  calls could otherwise run long before tokens run out.
  *(Comment at the B8 check.)*
- **"Return partial results with the gap stated."** This is the forced
  `answer` call of B8. One last call, within the step limit, lets the
  model state what it found and what it couldn't cover. The partial answer
  must still pass B2. *(Comment at B8.)*
- **Which model is "the baseline".** The single agent does the planning and
  the synthesis, the strong model's jobs in the graph. So it uses
  `model_strong`, with `--model cheap` available for the comparison's
  variants. *(Comment at B7.)*

## Acceptance criteria

- **AC1** (B1, B2). `build_answer` behaves as follows:
  - it drops an item with an unknown hit id and counts it;
  - it fills title, channel, date, duration and url from the recorded hit,
    ignoring any the draft brings;
  - it keeps a quote that matches a read cue within 1 s, ignoring case and
    whitespace, including across two cues;
  - it drops a quote whose hit's subtitles were not read, whose time is off
    by more than 1 s, or whose text isn't in the cue;
  - it drops empty groups;
  - it caps open questions at 5.

  Proof: `tests/test_state.py`, pure and with no I/O.
- **AC2** (B3, B5). On a client over the recorded §2 search fixture:
  - the `search` tool's text has one line per hit, with id, date, channel,
    duration, title, topic, the subtitle flag, and the description cut at
    300 characters;
  - it has no URL;
  - it is wrapped in `<tool_result>`;
  - a planted `</tool_result>` in a description is defused.

  Proof: `tests/test_baseline.py`.
- **AC3** (B3, B4). On a client over a recorded TTML fixture, the
  `subtitles` tool:
  - returns `[hh:mm:ss]` lines for a hit seen in an earlier search;
  - cuts at the character cap with the `… (cut: n more cues)` line;
  - returns `error: …` for an unknown hit id, for a hit with no
    `url_subtitle`, and for a 404 (`SubtitlesUnavailable`), with the run
    going on.

  Proof: `tests/test_baseline.py`.
- **AC4** (B6, B10). A scripted fake chat model plays `search`, then
  `subtitles`, then `answer`, and `run_baseline` returns:
  - an `Answer` with `complete=True`;
  - the hit's real URL;
  - a matched quote;
  - `RunStats` with `model_calls=3`, `tool_calls=2`, `searches=1` and
    `subtitle_reads=1`, and the token counts summed from the fake's usage
    metadata.

  No network and no model are used. Proof: `tests/test_baseline.py`.
- **AC5** (B6). A fake model replies with plain text twice. The run ends
  after 2 calls with `complete=False` and
  `stop_reason="no structured answer"`. When the second reply is the
  `answer` call, the run completes. Proof: `tests/test_baseline.py`.
- **AC6** (B8). Each case checks the call count, `complete`, `stop_reason`
  and what was forced. Proof: `tests/test_baseline.py`.
  - **Step limit:** with `baseline_max_steps=3` and a fake that keeps
    searching, the third call is made with the `answer` tool forced, the
    run makes exactly 3 calls, and the result is `complete=False` with
    `stop_reason="step limit"`.
  - **Token budget:** a fake whose usage passes 80 % of a small budget gets
    a forced `answer` next, giving `stop_reason="token budget"`.
  - **Forced call fails:** a forced call that still doesn't answer gives an
    `Answer` with no groups.
- **AC7** (B9). These end with `BaselineError` and no traceback:
  - a fake model that raises the provider's API error;
  - an unset `ANTHROPIC_API_KEY`, before any model or HTTP call.

  `cli` exits 1 with `ask failed: …`. Proof: `tests/test_baseline.py` and
  `tests/test_cli.py`.
- **AC8** (B11). With a recording callback handler passed through the
  settings path, a run's model and tool events all sit under one root run
  named `mediathek-baseline`. With no Langfuse keys, no callback is
  attached. Proof: `tests/test_baseline.py`.
- **AC9** (B12). On a fake run:
  - the plain output has the layout of B12, with control characters in a
    title, a summary and a quote stripped;
  - the closing honesty line is always printed;
  - `--json` gives valid JSON with `answer` and `stats`;
  - `--model cheap` reaches the model factory as `model_cheap`.

  Proof: `tests/test_cli.py`, with the model factory patched.
- **AC10** (B7). The new settings have their defaults and ranges.
  `MEDIATHEK_BASELINE_MAX_STEPS=1` is refused as invalid settings, and
  `ask` exits 1. Proof: `tests/test_config.py`, `tests/test_cli.py`.
- **AC11** (all). `npm run verify` is green, with no network and no model
  call in the suite. The layer test passes:
  - `state` imports no `langchain`;
  - `baseline` imports `api`, `state`, `config` and `tracing` only from the
    package;
  - `cli` wires it.
- **AC12 (live check, the owner).** With `ANTHROPIC_API_KEY` and the
  Langfuse keys in `.env`, run `uv run mediathek ask "<question>"` for 3
  questions of your choice: for example a simple lookup, a breadth
  question, and one with little coverage.
  - Each prints a grouped answer with real `zdf.de` (or other broadcaster)
    links, ending with the stats line and the honesty line.
  - At least one has a timestamped quote.
  - None shows a traceback.
  - In Langfuse, each question is one trace showing the model calls and the
    tool calls.
  - The stats line's token count stays under the 200,000 budget.

## Non-functional

- **Boundaries.**
  - `state.py` (core, pure) holds the answer models and `build_answer`.
  - `baseline.py` (agents) holds the tools, the loop, the limits and the
    stats.
  - `cli.py` (entry) builds the client and the model, and prints.
  - `prompts/baseline.md` is the only home of the prompt. It is read at run
    time, and the package data includes it.
  - **Every text the model reads lives in `prompts/`:** the tool
    descriptions, the argument descriptions, the reminder and the
    "invalid answer" and "call answer alone" texts. `baseline.py` keeps only
    tool names and schema types and loads the texts. *(Amended in round 1
    by the owner's decision of 2026-12-08, option 5a.)* This includes the
    fixed texts of the tool results (B3, B4): "no hits", "(no cues)", the
    cut line, and every fixed `error: …` text, such as "unknown hit id …",
    "since must be a date …", "this programme has no subtitles" and "no such
    tool". Only the interpolated parts (counts, the error detail from the
    client) are filled in by code. *(Amended in round 2 by the owner's
    decision of 2026-12-08, option 2a.)* The layout of a tool result is code,
    not prompt text, and stays in `baseline.py`: the search line's field
    labels (`id: `, `topic: `, `subtitles: yes`/`no`), the ` | ` separator,
    the `…` of a cut description, the `[hh:mm:ss] ` cue prefix, and the B5
    frame `<tool_result tool="…">…</tool_result>` with its `"unknown"` name.
    The frame is the boundary around untrusted text, so it is not editable
    as prose; the tests of B3 and B5 pin the layout. *(Amended after round 3
    by the owner's decision of 2026-12-09, option a.)*
  - `config.py` holds the new limits.
- **New dependency.** `langchain-anthropic` (`ChatAnthropic`): tool
  calling, usage metadata and LangChain callbacks, which tracing already
  uses.
  - LangGraph is **not** added here. The baseline's loop is plain, and
    LangGraph arrives with the graph in session 2.
  - `plan.md` gives the line on why.
- **Data.**
  - Questions and answers go to Anthropic (the model) and, with keys set,
    to Langfuse.
  - The film-list text and subtitle excerpts go to Anthropic as tool
    results.
  - No personal data is stored. Answers are printed, not saved; saving them
    is `run_eval.py`'s job (session 3).
- **Model use.**
  - Calls per question: up to `baseline_max_steps`, 12 by default, and up
    to 200,000 tokens. That is roughly a few cents to some tens of cents per
    question on the strong model; it is not computed here, because prices
    drift.
  - Model or API down: B9.
  - A wrong answer is bounded by B2, since unverifiable links and quotes
    are dropped. Its quality is the judge's job (session 3).
- **Autonomy.**
  - The agent can only search the cached film list and read subtitles of
    hits it found.
  - It can't fetch arbitrary URLs, write files other than the existing
    cache, or act on anything.
  - The answer goes to the owner's terminal only.
  - No human gate here; that is the graph's `editor_review` (session 3).

## Out of scope

- `evals/questions.yaml`, the judge and `run_eval.py` (steps 1.4, 3.3 and
  3.4).
- Saving runs or answers to disk.
- The multi-agent graph, its state fields, the verifier, the editor gate
  and the SQLite checkpointer.
- The Wikipedia background tool.
- Streaming output.
- A conversation or follow-up questions.
- Answer language control beyond the prompt's "answer in the question's
  language".
- A price table.
- The full injection security check (step 3.5). This spec only frames tool
  results as data (B5).

## Assumptions I made

- **A hand-written loop, not LangGraph's prebuilt agent.** It is about 80
  lines, with every limit visible and testable with a fake model, and one
  dependency fewer. The prebuilt agent's API has moved between LangGraph
  and LangChain releases. The graph in session 2 brings LangGraph in. If
  you'd rather the baseline use the prebuilt agent for symmetry, say so
  before accepting: it changes B6 and B8 and adds `langgraph` now.
- **The baseline uses `model_strong` by default** (B7), with `--model cheap`
  for variants.
- **Subtitles are addressed by hit id, not URL** (B3). This is safer, and
  it gives B2 a hit to tie quotes to.
- **No URL is shown to the model** (B3). Links come only from recorded
  hits.
- **The citation check** (B2) uses a 1 s tolerance and a case- and
  whitespace-insensitive substring match across one or two cues. It
  doesn't attempt fuzzy matching. A paraphrased quote is dropped, by
  design.
- **The limit values:**
  - 12 steps;
  - the answer is forced at 80 % of the token budget;
  - 12,000 subtitle characters per read;
  - 4,096 output tokens per call;
  - 300 description characters;
  - 5 open questions.

  These are first guesses, all of them settings except the last two, which
  are constants in `state.py`/`baseline.py`.
- **The answer schema lives in `state.py`** rather than a new module. The
  layer table already reserves `state` as core, and the graph's state will
  wrap the answer there.
- **The prompt is written in English,** and asks for the answer in the
  question's language. German source text stays as it is.
- **The live check's 3 questions are yours to pick.** They don't become
  eval questions, so the holdout rule in `outline.md` isn't touched.
