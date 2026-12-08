<!-- generated-by: mediathek-assistant/review@0.3.0 -->
# §4 review — The single-agent baseline: mediathek ask answers with one tool-calling agent

verdict: rework
tier: reviewed
reviewed-commit: feb2cdbde6ffbc9e3ebe05e2d8afa30233bc71a3
round: 1
sampled: no
run: auto
live-check: owed

**Why this tier.** The path input sets it. `src/mediathek/prompts/baseline.md`,
`src/mediathek/config.py` and `.env.example` are all Reviewed by path. The
other two inputs agree: `metadata.yml` has `review_tier: reviewed`, and this
round has HIGH findings.

**Why this verdict.**
- There are HIGH findings that need rework: test gaps on spec behaviours,
  including the B2 citation rule.
- Five findings need the owner's decision, so the auto run stops.

**Sampling.** `npm run sdlc:scan -- --sample-due auto --exclude 4`
printed `nth attested auto change = 1, every 3, sampled: no`.

**Status.** `metadata.yml` has `status: in-review`, which is correct.

## Passes

| # | Pass | Result |
| --- | --- | --- |
| 1 | Intent and plan match | pass. The diff is subtasks 1–9. The extra `model_name` keyword and the "Other quotes" section are recorded in Progress. |
| 2 | Type check | pass |
| 3 | Behaviour against the spec | findings (5) |
| 4 | Tests prove the behaviour | findings (4). 172 mutants: 139 killed, 33 survived, 7 of them equivalent. |
| 5 | Conventions | findings (1): instructions outside `prompts/` |
| 6 | Numbers in prose | findings (1) |
| 7 | Documentation | findings (1): `CLAUDE.md` |
| 8 | Guardrails and hygiene | pass |
| 9 | Repository-specific footguns | pass. A new footgun is proposed below. |
| 10 | Architecture | pass. One nit, at the end. |

## Type check

```
> mediathek-assistant@0.0.0 check:intent
> node scripts/check-intent.mjs

type-check: PASS (intent 4, feature)
  note:  21 file(s), 2101 line(s) changed outside intents/.
exit: 0
```

## Findings

### HIGH

- **HIGH (H1)** `src/mediathek/state.py:161`, `tests/test_state.py:142`.
  **B2's rule that this hit's subtitles must have been read is not
  proven.**
  - **The surviving mutant:** S20, `read.get(draft_quote.hit_id, ())` →
    `read.get(draft_quote.hit_id, next(iter(read.values()), ()))`. With it,
    a quote naming an unread hit is matched against another hit's cues.
  - **Why the test misses it:** `test_quote_needs_subtitles_read_in_this_run`
    uses only `read={}`.
  - **Needs rework:** a case where the quote names `h1`, `read` holds only
    `h2`, and `h2`'s cues contain the quote text at that `start_s`. Assert
    the quote is dropped and `unsupported == 1`.

- **HIGH (H2)** `src/mediathek/state.py:154,158,168`, printed at
  `cli.py:156,174,184`. **Model free text can carry a link or a quote no
  tool returned.**
  - **Unchecked fields:** `summary`, `label` and `open_questions` are only
    stripped and capped. A summary like `"… siehe https://evil.example"`, or
    an invented quote inside an open question, reaches the plain output and
    `--json`.
  - **Why it matters:** a planted description could also steer the model
    into writing one. This contradicts the spec's Interpretation that "a
    baseline answer cannot contain a link the tools did not return".
  - **Every other path is closed:**
    - item URLs come only from `hit.url_website`;
    - quotes must match cues that were shown;
    - partial and forced answers go through `build_answer`;
    - `--json` dumps only `Answer`;
    - "Other quotes" holds only checked quotes.
  - **Needs decision:** choose one:
    - **(a)** strip or reject URLs in model free text, counting each in
      `unsupported`;
    - **(b)** drop the drafted item or question that contains one;
    - **(c)** narrow the spec's claim to "no item link".

- **HIGH (H3) Spec behaviours whose tests pass without proving them.** Each
  mutant below survives the full suite. Needs rework: one test per mutant.
  - **B18** (`baseline.py:145`, B3: `since` reaches the query).
    - Change: `since=since, size=args.size)` → `since=None, size=args.size)`.
    - Test: assert that a hit before `since` is filtered out of the tool
      text and out of `state.seen`.
  - **B81** (`baseline.py:260`, B7/B9: the key reaches the client).
    - Change: the `api_key=settings.anthropic_api_key,` line removed.
    - Why it matters: pydantic-settings doesn't export a `.env`-only key to
      `os.environ`, so without this line the key never reaches the client.
    - Test: assert
      `model.anthropic_api_key.get_secret_value() == "sk-sentinel-0123456789"`.
  - **B70 and B78** (`baseline.py:306`, `:294`, B10: `latency_s`).
    - Changes: `latency_s=0.0`, and `self.started = time.monotonic() - 5`.
    - Test: a scripted clock, asserting the exact difference.
  - **C17** (`cli.py:176`, B12: each quote prints under its own item).
    - Change: `quotes = list(answer.quotes)`.
    - Test: two items with one quote each.
  - **B66** (`baseline.py:364`, B6: `answer` after another tool call).
    - Change: `answer_call = calls[0] if calls and calls[0]["name"] == "answer" else None`.
    - Test: a reply `(SEARCH, ANSWER)` ends the run with that answer.
  - **C06** (`cli.py:158`, B12: printed lines are cleaned).
    - Change: `f"  {_clean(item.url)}"` → `f"  {item.url}"`.
    - Test: plant ESC in `url_website` and assert it is stripped.

### MEDIUM

- **MEDIUM (M1)** `src/mediathek/baseline.py:316-324,358`. **The token
  budget can be overshot, so AC12 ("under 200,000") isn't guaranteed.**
  - **Why:** the check uses cumulative tokens, and every call re-sends the
    whole conversation. Two paths go over:
    - the forced call at ≥ 80 % adds the full context's input tokens plus
      up to 4,096 output tokens;
    - an unforced call just under 80 % can itself pass 100 %.
  - The loop still stops.
  - **Needs decision:** choose one:
    - **(a)** predict the next call's cost (the last call's input plus
      `baseline_max_output_tokens`), and force the answer or stop before
      crossing the budget;
    - **(b)** accept an overshoot of one call, and reword AC12 and the
      README.

- **MEDIUM (M2)** `src/mediathek/cli.py:226,228`. **Redirected output can
  crash with `UnicodeEncodeError` after a paid run.**
  - **Why:** on Windows a piped or redirected stdout is cp1252. Characters
    like ♪ (common in subtitles), → or ≈ (common in model prose) raise
    `UnicodeEncodeError` on `--json > out.json` or `| jq`, after every model
    call has been paid for.
  - **What it contradicts:** B12's "never a traceback" and AC12. `search`
    and `subtitles` have the same exposure already.
  - **Needs decision:** choose one:
    - **(a)** `sys.stdout.reconfigure(encoding="utf-8")` in `main`;
    - **(b)** `errors="replace"`;
    - **(c)** document `PYTHONUTF8=1`.

- **MEDIUM (M3)** `src/mediathek/cli.py:178-181`. **"Other quotes" lines
  carry no source.**
  - **What happens:** a checked quote whose hit has no item prints as
    `- [hh:mm:ss] "text"`, with no title, id or link. `--json` keeps the
    `hit_id`.
  - **Needs decision:** choose one:
    - **(a)** drop such quotes and count them;
    - **(b)** add the hit's title and URL to `Quote`;
    - **(c)** print the hit id.

- **MEDIUM (M4)** `src/mediathek/baseline.py:43,98-105,216-243,370-373`.
  **Model-facing instructions live outside `prompts/`.**
  - **What:** the tool descriptions, the `Field(description=…)` texts,
    `REMINDER`, and the "call answer alone" and "invalid answer" texts.
  - **What it contradicts:** `CLAUDE.md` says "Prompts live only in
    `src/mediathek/prompts/`", and principle 4 asks for one home per
    prompt. The texts also escape the `prompts/**` path rule.
  - **Needs decision:** choose one:
    - **(a)** move them into `prompts/` and load them;
    - **(b)** record in `docs/architecture.md` that tool schemas and
      descriptions are code, as an exception.

- **MEDIUM (M5)** `src/mediathek/baseline.py:126` (B3, B5). **"One line per
  hit" is untested against untrusted newlines.**
  - **The surviving mutant:** B13,
    `description = _line(hit.description or "")` →
    `description = hit.description or ""`.
  - **The risk:** a planted `\n id: … | …` could forge a hit line, and no
    test would notice.
  - **Needs rework:** plant `\n` and `\t` in a description, a title and a
    topic, and assert exactly one line per hit.

### LOW

- **LOW (L1) Guard and boundary survivors.** Needs rework: one test each.

  | Mutant | Target | Change |
  | --- | --- | --- |
  | S12b | state.py:111 | `> QUOTE_START_TOLERANCE_S:` → `>=`. There is no case at exactly 1.0 s. |
  | S19 | state.py:166 | `text=draft_quote.text.strip())` → `text=draft_quote.text)` |
  | S36 | state.py:82 | the `items` list cap removed |
  | S37 | state.py:95 | the `quotes` list cap removed |
  | B02 | baseline.py:110 | `r"</\s*(tool_result)"` → `r"</(tool_result)"`. The whitespace form is not planted. |
  | B16 | baseline.py:144 | `args.since.strip()` → `args.since` |
  | B23 | baseline.py:154 | `[:_ERROR_MAX]` dropped from the search error |
  | B27 | baseline.py:175 | `[:_ERROR_MAX]` dropped from the subtitles error |
  | B28 | baseline.py:181 | `+ 1 >` → `+ 1 >=` (nothing is tested exactly at the cap) |
  | B29 | baseline.py:181 | `used + len(line) + 1 >` → `used + len(line) >` |
  | B30 | baseline.py:184 | `used += len(line) + 1` → `used += len(line)` |
  | B34 | baseline.py:191 | the `"(no cues)"` fallback removed |
  | B75 | baseline.py:358 | `tokens >= run_token_budget` → `>` |
  | C07 | cli.py:171 | the question printed without `_clean` |
  | C08 | cli.py:185 | `stop_reason` printed without `_clean` |
  | C09 | cli.py:164 | the model name printed without `_clean` |

- **LOW (L2)** `src/mediathek/baseline.py:320-323`. **The stop-reason
  precedence is untested.**
  - **The surviving mutant:** B76, the token and step checks swapped.
  - **Today's behaviour:** "token budget" wins when both hold; the spec is
    silent.
  - **Needs decision:** confirm that "token budget" wins, then pin it with
    a test.

- **LOW (L3)** `src/mediathek/cli.py:182`. **The `Open questions:`
  heading.** B12 lists it unconditionally, but the code prints it only when
  there are questions. This deviation is recorded in Progress. **Needs
  decision:** accept the deviation, or always print the heading.

- **LOW (L4)** `CLAUDE.md:25` and `:14-15`. **Stale text.**
  - Line 25 says "ask is a stub for now".
  - Lines 14-15 list the installed dependencies without httpx (§2) or
    langchain-anthropic (§4).
  - The plan allowed only the "Today only" sentence to change. **Needs
    decision:** allow the two-line fix in this intent.

- **LOW (L5)** `src/mediathek/baseline.py:8`. **A wrong number.** The
  docstring says the loop is "about 80 lines"; it is about 150. Needs
  rework: drop or correct the number.

- **LOW (L6) Dead code.** Worth a look.
  - `name == "answer"` in `run_tool` (`:347`) can't run (B36 and B36b are
    equivalent).
  - The `OverflowError` arm in `_search` (`:148`) is unreachable but
    harmless (B15 is equivalent).

**Equivalent mutants (no test expected):**
- S12 (`>` → `>= +0.01`);
- S35 (`extra="allow"`);
- B15 (the `OverflowError` arm);
- B36 and B36b (the dead `answer` branch);
- B68 (`loop.run({})`: LangChain's context-variable config propagation
  still nests);
- B79 (the `RunnableLambda` name: `run_name` overrides it).

**Killed mutants.** 139 were killed. They span:
- `state.py`: S01–S34, except the survivors above;
- `baseline.py`: B01–B80, except the survivors above;
- `cli.py`: C01–C37, except the survivors above;
- `config.py`: K01–K09;
- the moved formatters: F01–F06.

The killing tests include:
- `test_happy_path`;
- `test_step_limit_forces_the_answer_on_the_last_call`;
- `test_token_budget_forces_the_answer_at_80_percent`;
- `test_one_root_run_holds_every_model_and_tool_event`;
- `test_two_plain_replies_end_the_run`;
- `test_an_invalid_draft_counts_as_a_miss`;
- `test_search_lines_have_the_fields_and_no_url`;
- `test_search_defuses_a_planted_closing_tag`;
- `test_subtitles_are_cut_at_the_character_cap`;
- `test_make_model_builds_the_configured_chat_model`;
- `test_ask_prints_the_layout`;
- `test_ask_json_is_one_object_with_answer_and_stats`.

The reviewer's report lists each killed mutant with its line, change and
killing test. It was returned to the coordinator in this run and is
summarised here.

**Do the tests prove the behaviour?** Mostly. The loop, the limits, the
forced `tool_choice`, the trace nesting, the settings and the layout are
well pinned. The gaps are H1 and H3, where tests pass rather than prove.
The most important is S20, on the citation check.

**The implementer's assumptions, checked against the spec:**
- `read` holds only the cues that were shown: it agrees with B2, and is
  proven (B31 killed).
- `model_name` is extra to B10's signature, and harmless.
- Token budget winning over the step limit is untested (L2).
- An invalid draft counting as a miss matches the plan, and is proven.
- A forced unusable draft ending the run at once matches B8, and is proven.
- "Other quotes" is outside B12 (M3).
- The invalid-settings wording fits B12.
- The em dash is fine in cp1252, but other characters crash when the output
  is redirected (M2).
- The `CLAUDE.md` line is stale (L4).

**A proposed pass-9 footgun:** Windows stdout is cp1252 when redirected, so
any `print` of third-party or model text can raise `UnicodeEncodeError`.

**Nit:** `baseline._problems` repeats `cli._describe`. That format could
live in the core.

## Not checked

- **Real `ChatAnthropic` behaviour.** Only a live run shows these:
  - whether `temperature=0` is accepted;
  - whether `tool_choice="answer"` forces the tool on the API;
  - the real `usage_metadata` keys;
  - the retries;
  - the tool_use and tool_result pairing after an invalid-answer reply.
- **Real Langfuse nesting,** one trace per question in the UI. The suite
  checks `parent_run_id` with a recording handler.
- **Answer quality on real questions:** the unsupported rate and the
  language. That is for the live check and the judge.
- **The token overshoot on real context sizes.** It follows from reading the
  code; it was not measured.
- **Unicode format characters** (bidi and zero-width) are not stripped by
  `_clean`. That rule predates this intent.
- **The `--json` encoding crash** was reproduced through a bare `print`,
  not through `mediathek ask`.
- **The prompt's wording against injection** is step 3.5.
- **Mutation coverage of prompt prose** is not possible.

## Live check

- **Why it is owed:**
  - Rule 1: `cli.py` and `baseline.py` are runtime paths.
  - Rule 3: real `ChatAnthropic` behaviour, Langfuse nesting, and the
    encoding of redirected output.
- **Setup,** after the rework, on the reviewed commit: in the worktree
  `C:/Users/eric/src/mediathek-assistant-wt/4-single-agent-baseline`, put
  `ANTHROPIC_API_KEY`, `LANGFUSE_PUBLIC_KEY` and `LANGFUSE_SECRET_KEY` in
  `.env`.
  - Check with `uv run mediathek config`: you should see
    `anthropic_api_key: set` and `tracing: on`.
- **Steps:**
  1. Run `uv run mediathek ask "<a simple lookup>"`, then a breadth
     question, then one with little coverage. These are your own questions,
     not eval questions.
     - Each prints the question, `## <label>` groups, and items as
       `- YYYY-MM-DD  CHANNEL  mm:ss  title — summary` with a real
       broadcaster link indented under them.
     - At least one answer has a `[hh:mm:ss] "…"` quote.
     - Each ends with `complete` or `partial: …`, then the stats line, then
       `Prototype on public film-list data (MediathekViewWeb); not a ZDF system.`
     - No traceback.
     - The token sum is under 200,000.
     - No summary or open question carries a link or a quote the items don't
       show.
  2. Open Langfuse.
     - You should see 3 traces named `mediathek-baseline`, each with the
       question as input and the model and `search`/`subtitles` calls nested
       under it.
  3. Run `uv run mediathek ask "<any>" --json > out.json`, then
     `uv run python -c "import json; json.load(open('out.json', encoding='utf-8'))"`.
     - You should see no `UnicodeEncodeError`, and one JSON object with
       `answer` and `stats`.
  4. Run `ANTHROPIC_API_KEY= uv run mediathek ask "x"` in Git Bash, then
     `echo $?`.
     - You should see
       `ask failed: ANTHROPIC_API_KEY is not set (see .env.example)`, exit
       code `1`, and no request.

## Verified myself vs. taken on trust

**Coordinator, re-run** (in the worktree at feb2cdb):
- `npm run verify` exited 0: kit tests 375/375, ruff check passed, 73 files
  already formatted, mypy found no issues in 24 source files, and pytest
  passed 415. This matches the reviewer and the implementer.
- `npm run check:intent`: PASS, with 21 files and 2101 lines changed. This
  matches.
- **Every surviving mutant the review lists** was re-applied by byte
  replacement, run against the full `uv run pytest -q -x`, and restored by
  copy. All 31 SURVIVED, matching the review:
  - not equivalent: S20, S12b, S19, S36, S37, B02, B13, B16, B18, B23, B27,
    B28, B29, B30, B34, B66, B70, B75, B76, B78, B81, C06, C07, C08, C09,
    C17;
  - equivalent: S35, B15, B36, B68, B79.
  - S12 and B36b were not re-run separately; their equivalence is taken
    from the review.
- **Harness sanity check:** B17 (`channel=None`) is KILLED by
  `test_search_passes_the_arguments_on`.
- **M2 reproduced:** `uv run python -c "print('\u266a x')" | cat` raises
  `UnicodeEncodeError: 'charmap' codec can't encode character '\u266a'`.
- `git status --short` was clean afterwards.

**Reviewer, ran itself:**
- `npm run verify` and `check:intent`, as above;
- `sdlc:scan` printed `sampled: no`;
- pytest with sockets blocked: 415 passed, with the blocker checked against
  `api.anthropic.com`;
- 294 tests on `main` from `git archive`;
- `uv build --wheel --offline`: the wheel contains
  `mediathek/prompts/baseline.md`;
- `uv.lock` adds `langchain-anthropic` 1.9.0, `anthropic` 2.18.0, `jiter`
  and `docstring-parser`;
- only sentinel keys in the diff;
- 172 mutants, each restored by copy, with `git status` clean at the end.

**Taken on trust:**
- that `tool_choice="answer"` works on the live API;
- that the Langfuse handler renders one trace per root chain.
