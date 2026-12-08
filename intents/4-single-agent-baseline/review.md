<!-- generated-by: mediathek-assistant/review@0.3.0 -->
# §4 review — The single-agent baseline: mediathek ask answers with one tool-calling agent

verdict: rework
tier: reviewed
reviewed-commit: 10213c0f5be5ead3c4d95b2fcf4c0d1103b4c407
round: 2
sampled: no
run: auto
live-check: owed

**Why this tier.** The path input sets it, and the other two inputs agree:
- **Paths:** these are all Reviewed by path:
  - `src/mediathek/prompts/baseline.md`;
  - the new `src/mediathek/prompts/baseline_tools.md`;
  - `src/mediathek/config.py`;
  - `.env.example`.
- **Metadata:** `review_tier: reviewed`.
- **This round:** it has HIGH findings.

**Why this verdict.**
- **Needs rework (mechanical):**
  - H1 and H2: test gaps, among them the spec's 80 % rule. Its test was
    deleted in the rework.
  - L2: the `unknown` frame name is untested.
- **Needs decision (the owner), so the auto run stops:**
  - M1: a blank label now drops verified items without counting them;
  - L1: the B3/B4 tool texts stay in code.

**Sampling.** `npm run sdlc:scan -- --sample-due auto --exclude 4` printed
`nth attested auto change = 1, every 3, sampled: no`.

**Status.** `metadata.yml` has `status: in-review`, which is correct.

**Main has moved.** `main` is at 5743c7e (the owner's "Rename outline.md to
OUTLINE.md"), one commit past the base 38efce1.
- `git merge-tree --write-tree main HEAD` merges cleanly.
- A rebase before the merge would start a new review round.

## Passes

| # | Pass | Result |
| --- | --- | --- |
| 1 | Intent and plan match | pass. The rework is the eight owner decisions plus the round-1 mechanical findings. The extra behaviour (a blank label drops its group) is under pass 3. |
| 2 | Type check | pass. It fails only on the owed live check, which is the owner's to clear. |
| 3 | Behaviour against the spec | findings (2): M1, L1 |
| 4 | Tests prove the behaviour | findings (2): H1, H2, plus L2. 79 mutants: 69 killed, 10 survived, 3 of them equivalent. |
| 5 | Conventions | findings (1): L1 |
| 6 | Numbers in prose | findings (1): L3 |
| 7 | Documentation | pass. `CLAUDE.md` changes exactly the lines decision 8 allows. `README.md` and `.env.example` are accurate. |
| 8 | Guardrails and hygiene | pass. Only sentinel keys, no new dependency, and the wheel ships both prompt files. |
| 9 | Repository-specific footguns | pass. The round-1 cp1252 footgun is fixed for every command (`cli.py:236-240`). |
| 10 | Architecture | pass. `_without_links` is pure and in the core; `load_texts` sits beside `load_prompt`. |

## Type check

```
> mediathek-assistant@0.0.0 check:intent
> node scripts/check-intent.mjs

type-check: FAIL (intent 4, feature)
  error: A live check is owed and not recorded. Do the steps in intents/4-single-agent-baseline/review.md → ## Live check, then set live_checked: <date> in intents/4-single-agent-baseline/metadata.yml.
  note:  22 file(s), 2754 line(s) changed outside intents/.
exit: 1
```

The only error is the owed live check. Per the review skill, that is the
owner's to clear and not a rework finding.

## Findings

### HIGH

- **HIGH (H1)** `src/mediathek/baseline.py:347-350,374,430`. **Three parts
  of the amended B8 budget rule are unproven.**
  - **The 80 % rule (N25, N26).** The rework deleted
    `test_token_budget_forces_the_answer_at_80_percent`. AC6 and the plan
    both require that case.
  - **The 80 % rule is not dead code**, contrary to Progress. The
    prediction uses only the last call, while `tokens` is cumulative.
  - **A run where it fires on its own.** The reviewer ran this against the
    real modules with a fake model:
    - settings: budget 10,000, output limit 256, 30 steps;
    - the fake: 16 replies of 450+50 tokens, then an answer;
    - result: forced only at call 17, at exactly 80 %. There,
      8,000 + 2 × 776.3 ≤ 10,000, so the prediction rule doesn't fire.
  - **The pending characters (N30).** Nothing shows that only the
    characters added since the last call count.
  - **The invalid-answer replies (N33).** Nothing shows that they are
    counted.
  - **Needs rework:**
    - **(a)** The 80 % scenario as a test, at exactly 80 % plus a 79.99 %
      companion. This kills N25 and N26.
    - **(b)** Two tool calls, one with a large result and one with a small
      one. Assert that the third call's decision uses only the second
      result. This kills N30.
    - **(c)** An invalid `answer` beside a `search`, where the
      `invalid_answer` and `not_run` characters tip the next call into being
      forced. This kills N33.
  - **Worth a look (the owner):** at the defaults the 80 % rule is
    near-redundant. Dropping it would be a spec change. While the spec keeps
    it, it must be tested.

- **HIGH (H2) Spec behaviours whose tests pass without proving them.** Needs
  rework: one test per mutant.
  - **N35** (`baseline.py:362`, B10: latency runs from the first model
    call).
    - With the mutant, the clock restarts at every call.
    - Test: two or three calls, with a patched `_now` returning distinct
      times; assert `latency_s == last - first`.
  - **N53** (`cli.py:184`, B12: every printed line is cleaned).
    - The `Other quotes` url is printed without `_clean`.
    - Test: plant ESC in `url_website` of a hit whose quote prints under
      `Other quotes:`, and assert it is stripped.

### MEDIUM

- **MEDIUM (M1)** `src/mediathek/state.py:183-185`. **A blank label
  silently drops verified items.**
  - **What the code does:** a group whose label is blank, whether after
    link removal or as drafted (`"   "`), is dropped with its items, and
    the items are not counted in `unsupported`. Before the rework, such a
    group was kept with an empty label.
  - **What the spec says:** amended B2 says "a blank label or open question
    is dropped as above". Nothing above defines dropping a label.
  - **Why it matters:** checked programmes vanish without a trace. That
    skews the later accuracy comparison.
  - **Needs decision:**
    - **(a)** keep the group with an empty label;
    - **(b)** drop the group and count each item in `unsupported`;
    - **(c)** keep today's behaviour, and say so in B2.

### LOW

- **LOW (L1)** `src/mediathek/baseline.py:163,171,180,182,187,204-205,382`.
  **Model-read texts remain in code.**
  - **The texts:**
    - `error: unknown hit id (use an id from a search result of this run)`,
      which contains an instruction;
    - `error: since must be a date like 2025-07-31`;
    - `error: this programme has no subtitles`;
    - `no hits`;
    - `(no cues)`;
    - `… (cut: n more cues)`;
    - `error: no such tool`.
  - **The conflict:** amended Non-functional says "every text the model
    reads lives in `prompts/`", then lists texts that do not include these.
  - **Needs decision:**
    - **(a)** move them to `baseline_tools.md` too;
    - **(b)** amend the line to "the tool result texts of B3 and B4 stay in
      code".

- **LOW (L2)** `src/mediathek/baseline.py:382`. **The `unknown` frame name
  is untested.**
  - **The surviving mutant:** N41.
  - **Needs rework:** call a tool named `x">` and assert the result starts
    with `<tool_result tool="unknown">`.

- **LOW (L3) Stale estimates in the spec and plan.**
  - The plan expects `baseline.py` "under roughly 350 lines"; it is 461.
  - The spec's "Assumptions" says the loop is "about 80 lines".
  - The size budget passes. **Worth a look (the owner):** both sit above the
    Progress marker.

- **LOW (L4)** `src/mediathek/state.py:107`. **Bare-domain links pass.**
  `evil.example/x` passes, as the amended B2 definition allows. Worth a look.

**Equivalent mutants (no test expected):**
- N36 (comment stripping in `load_texts` removed) and N60 (the same without
  `re.DOTALL`): the file's only comment precedes the first `## ` and is
  discarded with it.
- N45 (the dead `answer` arm restored): an `answer` call never reaches
  `run_tool`.

**Survivors to re-run after rework** (exact old → new):

| Mutant | File | Old | New |
| --- | --- | --- | --- |
| N25 | baseline.py:348 | `self.state.tokens * 100 >= budget * FORCE_AT_PERCENT\n            or ` | `` |
| N26 | baseline.py:348 | `self.state.tokens * 100 >= budget * FORCE_AT_PERCENT` | `… > budget * FORCE_AT_PERCENT` |
| N30 | baseline.py:374 | `        self.state.pending_chars = 0\n` | `` |
| N33 | baseline.py:430 | `self.add(messages, replies)` | `messages.extend(replies)` |
| N35 | baseline.py:362 | `        if self.started is None:\n            self.started = _now()` | `        if True:\n            self.started = _now()` |
| N41 | baseline.py:382 | `return wrap_result("unknown", "error: no such tool")` | `return wrap_result(name, "error: no such tool")` |
| N53 | cli.py:184 | `lines.append(f"  {_clean(quote.url)}")` | `lines.append(f"  {quote.url}")` |

### Round 1 findings: resolution

| Round 1 | Resolution |
| --- | --- |
| H1 | Resolved: S20 is killed. |
| H2 (1a) | Resolved. `_without_links` covers the summary, the label and the open questions, and counts each removal. The label part left M1 open. |
| H3 | Resolved: all killed. |
| M1 (2a) | Resolved in code. The force rule is `tokens + 2 × predicted > budget` (`:349`), and no call is made when `tokens + predicted > budget` (`:397`). The boundaries recompute: 152/153 and 364/365. The test gaps are H1. |
| M2 (3a) | Resolved. `main` reconfigures stdout and stderr before parsing (N55, N57–N59 killed). |
| M3 (4b) | Resolved. `Quote.title` and `Quote.url` come from the hit, and `Other quotes:` names the source. The url's cleaning is H2/N53. |
| M4 (5a) | Resolved for the listed texts, and the wheel ships `baseline_tools.md`. The B3/B4 texts are L1. |
| M5, L1 | Resolved: all killed. |
| L2 (6) | Resolved: B76 is killed. |
| L3 (7) | Resolved: N56 is killed. |
| L4 (8) | Resolved: `CLAUDE.md` lines 15 and 25. |
| L5 | Resolved in the docstring. The spec's own number is L3. |
| L6 | The dead `answer` arm is removed. |

B75's target line is gone. The no-call check at `:397` replaces it, and both
of its boundary mutants are killed:
- B75n by `test_no_call_is_made_that_would_cross_the_budget[364-2]`;
- B75m by `[365-1]`.

**New mutants killed** (one per changed behavioural line since feb2cdb):
- N01–N09, N13 and N14, the link removal: by the
  `test_links_in_*` tests and `test_item_fields_come_from_the_hit`.
- N10q–N12, the quote source and the `seen` requirement: by
  `test_ask_quote_without_an_item_names_its_source` and
  `test_quote_of_a_hit_no_search_returned_is_dropped`.
- N20–N24, N27–N29, N31, N32 and N34, the prediction: by
  `test_the_answer_is_forced_when_two_more_calls_would_not_fit[152/153]`,
  `test_a_spent_budget_makes_no_further_call` and
  `test_the_prediction_counts_the_reminder_text`.
- N37–N40 and N42–N44, the loaded texts: by
  `test_the_tools_use_the_loaded_texts`,
  `test_the_loop_sends_the_loaded_texts_back`,
  `test_an_invalid_draft_counts_as_a_miss` and
  `test_answer_beside_other_calls_answers_them_all`.
- N50–N52 and N54, `Other quotes`: by
  `test_ask_quote_without_an_item_names_its_source`.
- N55–N59, UTF-8 and the heading: by
  `test_main_writes_utf8_to_redirected_output` and `…_errors`,
  `test_subtitles_prints_lines_and_summary`, and
  `test_ask_marks_a_partial_answer_and_always_prints_the_honesty_line`.

The reviewer's report lists every mutant with its exact change and killing
test. It was returned to the coordinator in this run and is summarised here.

**The implementer's assumptions, judged against the spec:**
- **The URL pattern matches anywhere.** Accepted: it serves the stated goal.
- **A blank-label group is dropped, uncounted.** Not settled: M1.
- **A quote also needs its hit in `seen`.** Accepted, since 4b needs the
  hit; N12 is killed.
- **"The 80 % rule is now dead code."** False: H1.
- **The latency clock starts at the first model call.** This matches B10,
  but it is not fully proven: N35.
- **The B4 texts stay in code.** A defensible reading of the list: L1.

## Not checked

- **Real `ChatAnthropic` behaviour:**
  - `temperature=0`;
  - the forced `tool_choice="answer"`;
  - the real `usage_metadata` keys;
  - the retries;
  - the tool_use and tool_result pairing after an invalid answer.
- **The chars ÷ 3 estimate on real German text** and the per-message
  overhead. Only a live run shows whether the 200,000 limit holds.
- **Real Langfuse nesting.** The suite checks `parent_run_id` with a
  recording handler.
- **Answer quality:** the unsupported rate, the language, and how often a
  real model writes links or blank labels.
- **The UTF-8 fix on a real Windows console and pipe.** It was tested with a
  cp1252 `TextIOWrapper` stand-in.
- **Lone surrogates** from JSON `\ud800` escapes. This was not probed.
- **Unicode format characters and full-width `ｈｔｔｐ`.** This predates the
  intent.
- **Prompt wording against injection** (step 3.5), and mutation of prompt
  prose.

## Live check

- **Why it is owed:**
  - Rule 1: `cli.py` and `baseline.py` are runtime paths.
  - Rule 3: real `ChatAnthropic` behaviour, the token estimate against the
    real budget, Langfuse nesting, and real redirected output on Windows.
- **Setup,** after the rework, on the reviewed commit:
  - In `C:/Users/eric/src/mediathek-assistant-wt/4-single-agent-baseline`,
    put `ANTHROPIC_API_KEY`, `LANGFUSE_PUBLIC_KEY` and
    `LANGFUSE_SECRET_KEY` in `.env`.
  - Run `uv run mediathek config`. You should see `anthropic_api_key: set`
    and `tracing: on`.
- **Steps:**
  1. **Three questions (AC12).** Run `uv run mediathek ask "<a simple lookup>"`,
     then a breadth question, then one with little coverage. These are your
     own questions, not eval questions.
     - Each prints the question, `## <label>` groups, and items as
       `- YYYY-MM-DD  CHANNEL  mm:ss  title — summary`, with a real
       broadcaster link indented under each.
     - At least one answer has a `[hh:mm:ss] "…"` quote under an item.
     - A quote without an item prints under `Other quotes:` with its title
       and link.
     - `Open questions:` appears only when there are some.
     - Each ends with `complete` or `partial: <reason>`, the stats line,
       optionally `n unsupported claims dropped`, and
       `Prototype on public film-list data (MediathekViewWeb); not a ZDF system.`
     - No traceback.
     - `<in>+<out>` is under 200,000.
     - No summary, label or open question contains a link.
  2. **Langfuse.**
     - You should see 3 traces named `mediathek-baseline`, each with the
       question as input and the model and `search`/`subtitles` calls nested
       under it.
  3. **`--json` redirected to a file.**
     - Run
       `uv run mediathek ask "<a question whose sources have umlauts or ♪>" --json > out.json`.
     - Then run
       `uv run python -c "import json; d=json.load(open('out.json', encoding='utf-8')); print(sorted(d), d['answer']['complete'])"`.
     - You should see no `UnicodeEncodeError`, then `['answer', 'stats']`
       followed by `True` or `False`.
     - Delete `out.json` afterwards.
  4. **The blank key.**
     - In Git Bash, run `ANTHROPIC_API_KEY= uv run mediathek ask "x"; echo "exit $?"`.
     - In PowerShell, comment out the key in `.env` instead, since an empty
       variable is removed there and `.env` would win.
     - You should see `ask failed: ANTHROPIC_API_KEY is not set (see .env.example)`,
       then `exit 1`, and no new Langfuse trace.

## Verified myself vs. taken on trust

**Coordinator, re-run** (in the worktree at 10213c0):
- `npm run verify` exited 0: kit tests 375/375, ruff "All checks passed!",
  "75 files already formatted", mypy "no issues found in 24 source files",
  pytest 463 passed. This matches the reviewer and the implementer.
- `npm run check:intent`: FAIL only on the owed live check, with 22 files
  and 2754 lines. This matches.
- **Every surviving mutant this review lists** was re-applied by byte
  replacement, run against the full `uv run pytest -q -x`, and restored by
  copy.
  - N25, N26, N30, N33, N35, N41 and N53 SURVIVED, matching.
  - The equivalents N36 and N45 SURVIVED, matching. N60 was not re-run.
- **Every round-1 mutant the rework claims to kill** was re-applied:
  - S12b, S36, S37, B02, B13, B16, B18, B23, B27, B28, B29, B30, B34, B66,
    B81, C06, C07, C08, C09 and C17 were applied with their round-1 text;
  - S20, S19, B76, B70 and B78 were applied as S20r, S19r, B76r, B70r and
    B78r, with the same change on the reworked lines.
  - Every one is KILLED, by the test the implementer and the reviewer name.
    For example: S20r by `test_quote_is_not_matched_against_another_hits_cues`,
    B76r by `test_token_budget_wins_when_the_step_limit_also_holds`, and
    B70r and B78r by `test_latency_runs_from_the_first_model_call_to_the_end`.
  - B75n and B75m were not re-run; they are taken from the review.
- `git status --short` was clean afterwards.

**Reviewer, ran itself:**
- `npm run verify` and `check:intent`, as above;
- `sdlc:scan` printed `sampled: no`;
- 79 mutants, each restored by copy and checked with `git diff --quiet`;
- the 80 % reachability run against the real modules with a fake model;
- the boundary arithmetic, recomputed by hand;
- `uv build --wheel --offline`: the wheel has both prompt files;
- a key grep of the diff: only sentinels;
- `git merge-tree --write-tree main HEAD`: a clean merge.

**Taken on trust:**
- that `tool_choice="answer"` and `temperature=0` work on the live API;
- that Langfuse renders one trace per root chain.

# Round 1 (history)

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
