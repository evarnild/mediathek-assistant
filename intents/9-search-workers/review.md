<!-- generated-by: mediathek-assistant/review@0.3.0 -->
# §9 review — Search workers: each brief runs in parallel and returns a condensed result

verdict: rework
tier: reviewed
reviewed-commit: 67b322a9ddb1414abed85364a6ce08b477e066b7
round: 1
sampled: no
run: auto
live-check: owed

**Summary.** The code meets every spec item from B1 to B15. The tests do not yet prove all of it:
- 13 non-equivalent mutants survive, behind 3 HIGH and 3 MEDIUM proof gaps: `subtitle_url`, `worker_search_size`, the brief's terms/channel/since in the message, the reply's `why` cap, the plan gaps in `research`, and part of the CLI cleaning;
- 4 LOW items: a 300-character cut, README, a Progress number, and comments.

Every finding is mechanical ("Needs rework:"), and none needs a decision. `verify` is green (842 passed) and `check:intent` passes. The tier is Reviewed, so after rework the verdict at best is escalate: the owner reads the diff and runs the live check.

**Tier: reviewed.** Set by input 1 (paths): `src/mediathek/prompts/search_worker.md`, `src/mediathek/config.py` and `.env.example`. Input 2 (`review_tier: reviewed`) and input 3 (three HIGH findings) agree. `npm run sdlc:scan -- --sample-due auto --exclude 9` gives "nth attested auto change = 4, every 3, sampled: no". That is moot here: the verdict is not attest.

## Passes
| # | Pass | Result |
| --- | --- | --- |
| 1 | Intent and plan match | findings (1): README (counted under pass 7) |
| 2 | Type check | pass |
| 3 | Behaviour against the spec | pass: every B and AC is met in the code; the proof gaps belong to pass 4 |
| 4 | Tests prove the behaviour | findings (6) |
| 5 | Conventions | pass |
| 6 | Numbers in prose | findings (1) |
| 7 | Documentation | findings (1) |
| 8 | Guardrails and hygiene | pass |
| 9 | Repository-specific footguns | pass |
| 10 | Architecture | pass (2 Worth a look) |

## Type check
```
> mediathek-assistant@0.0.0 check:intent
> node scripts/check-intent.mjs

type-check: PASS (intent 9, feature)
  note:  15 file(s), 1356 line(s) changed outside intents/.
```

## Findings
- **HIGH** `tests/test_state.py:650-663`, `src/mediathek/state.py:465`: no test shows `subtitle_url` copied from the hit. The "copies every field" test uses a hit with `url_subtitle=None` and asserts `None`. Mutant S19 (`subtitle_url=None`) survives. B1 and I3 need this field for step 2.3's reader. Needs rework: give the pool hit a non-null `url_subtitle` in that test and assert `only.subtitle_url == hit.url_subtitle`.
- **HIGH** `tests/test_nodes.py:474`, `src/mediathek/nodes.py:248`: no test shows `worker_search_size` reaching the client. The test compares against 25, which is also `SearchQuery.size`'s default. Mutant N12 (the size override dropped) survives, so B6 is unproven. Needs rework: run the worker with `Settings(worker_search_size=7)` and assert `{q.size for q in client.queries} == {7}`.
- **HIGH** `tests/test_nodes.py:484`, `src/mediathek/nodes.py:200-203`: B7 and AC3 require the brief in the message, including the terms, `channel` and `since`. The test asserts only `goal` and `expected`, and mutants N5c, N5d, N5e and N5f (each line removed) survive. Needs rework: in `test_the_message_holds_the_brief_and_the_framed_candidates_not_the_question`, assert `terms (German): …`, `terms (English): …`, `channel: …` and `since: …`. Use one brief that has a channel and a `since`, and one that shows `any`.
- **MEDIUM** `src/mediathek/state.py:416`: the 200-character limit on `WorkerPick.why` is unproven. Without it (mutant S10, survives), a 201-character `why` passes the reply schema, and then `CondensedHit` raises `ValidationError` inside the worker. That breaks B8's "a worker never raises" and shows up as a misattributed `research failed: …`. Needs rework: a test in which a reply with a 201-character `why` gets the retry (two calls, the second carrying the problems).
- **MEDIUM** `src/mediathek/cli.py:401`, `:396`: `research` is never shown printing the plan's gaps. Mutants C6 (`_gap_lines` dropped from the text) and C9 (JSON `"gaps": []`) survive, because every research test has `plan_gaps == ()`. So B13 item 3 and the JSON `gaps` key are unproven. Needs rework: a research test whose planner reply yields a non-empty plan with a plan gap (for example more briefs than `max_workers`, which §8 cuts with a gap). Assert that `Gaps:` and its lines sit after the worker blocks and before the stats line, and that `data["gaps"]` holds the gap with `--json`.
- **MEDIUM** `src/mediathek/cli.py:332`, `:341`, `:344`: B13 says "all model and film-list text passes through the CLI's cleaning", but only the cleaning of the title and of `why` is proven. Mutants C3 (`hit.url` uncleaned), C1 (brief `goal` uncleaned) and C4b (worker gaps uncleaned) survive. Needs rework: extend `test_research_cleans_film_list_and_model_text` with an ESC in the hit URL, in a brief `goal` and in a worker gap (for example a `RequestFailed` message), and assert each is cleaned.
- **LOW** `src/mediathek/nodes.py:291`: the 300-character cut of the final `no valid result after 2 attempts: …` gap is unproven (mutant N29 survives). AC4 requires "gaps cut at 300 characters". Needs rework: a test with two invalid replies whose problems exceed 300 characters, asserting `len(gap) == len("worker 1: no valid result after 2 attempts: ") + 300`.
- **LOW** `README.md:19-24`: the command list does not mention `mediathek research`. Pass 7 requires README to document new behaviour, and CLAUDE.md was updated. Needs rework: add `uv run mediathek research "<question>" [--json]  # the plan plus one search worker per brief with its condensed result: needs ANTHROPIC_API_KEY`.
- **LOW** `intents/9-search-workers/plan.md` (Progress, below the marker): "pytest 842 (was 790; +52)" does not reproduce. The merge-base `0d325da` collects 782 tests, so the change adds 60. Needs rework: correct the Progress entry to "842 (was 782; +60)".
- **LOW** `tests/test_graph.py:193`: the comment says a serial graph "would break the barrier at its timeout and every search would fail". With the serial mutant G6, the test fails because `threading.BrokenBarrierError` propagates out of the graph, not through the gaps assertion. The test still kills the mutant. Worth a look.
- **LOW** `src/mediathek/state.py:388`: the field comment `# unknown ids, links removed` leaves out the emptied `why`, which `unsupported` also counts (the docstring says so). Worth a look.
- **LOW** `src/mediathek/graph.py:69-71`: a broken line wrap in the docstring. Worth a look.

**Mutants the rework must kill:** S19 (`state.py:465`), N12 (`nodes.py:248`), N5c–N5f (`nodes.py:200-203`), S10 (`state.py:416`), C6 (`cli.py:401`), C9 (`cli.py:396`), C1 (`cli.py:341`), C3 (`cli.py:332`), C4b (`cli.py:344`), N29 (`nodes.py:291`).

**Survivors accepted as they are:**
- Low, internal bounds or untested wording: S5, S9, S12, N7, and N25 (the model call without `config`; LangGraph's contextvars still nest the run offline, so the live Langfuse trace is the check).
- Equivalent: S11, N1b, G2, G4, G5.

### Pass 3, item by item (reviewer, from the code)
- **B1:** `CondensedHit` is frozen. Every field but `why` comes from the hit (`state.py:461-466`), and `why` is 1–200 characters.
- **B2:** `WorkerResult` has its limits and a no-duplicate-id check.
- **B3:** `merge_worker_results` sorts by `brief`.
- **B4:** `candidates` keeps the first occurrence, German first, and adds no second channel filter.
- **B5:** unknown ids, links and emptied `why`s are counted; a repeat is skipped; the list is cut to 8; no hits forces `low`.
- **B6:** `size=worker_search_size`; a failing search is a gap; no candidates means no call and the no-hits gap.
- **B7:** one unforced `bind_tools([WorkerReply])`; the question is absent; the candidates go through `hit_line` and `wrap_result`; max tokens come from the setting.
- **B8:** `ATTEMPTS=2` with a correction; the code produces the model-error, refusal and two-invalid gaps and never raises.
- **B9:** a tally over the budget at dispatch stops the worker.
- **B10:** the update is `{worker_results, tally}`.
- **B11:** one `Send(WorkerTask)` per brief; an empty plan goes to `END`.
- **B12:** one `mediathek-graph` run, with `config` passed to the model call.
- **B13–B15:** the layout, exit codes and `config` lines are as specified.
- **AC1–AC9:** each has a test; the proof gaps are listed above. AC10 is the live check.

### Pass 4: the reviewer's full mutant run
- **Scope:** 95 mutants, the full suite each time (`uv run pytest -q -p no:cacheprovider`).
- **Harness:** an exact-once match, `git diff --quiet` non-zero, a byte-copy backup, and a SHA-256 check after the restore. `git status --short` was empty after both batches.
- **Results:** 76 killed and 19 survived (counting N5c–N5f as one).
- **The implementer's kills reproduce:** S7 (reducer unsorted), S13 (last-wins dedupe), S21 (confidence not forced low), N9 (budget `>=`).
- **The two the implementer left open:** G1 (`Send` without the tally) is killed by `test_a_worker_is_sent_the_tally_at_dispatch…`, with no `NameError` involved. G6 (a serial graph, `max_concurrency: 1`) is killed by `test_the_workers_run_at_the_same_time`.

### Passes 5–10, notes
- **Pass 5:** the model and the API are faked; there is no network in the suite; there is one home per value.
- **Pass 6:**
  - `state.py` grew from 365 to 499 lines, against the plan's "roughly 110" more.
  - The pytest count is wrong (see the findings).
  - "First draft 532" is not in history.
- **Pass 7:** CLAUDE.md names `research` and `docs/specs/README.md` indexes §9; README is the gap.
- **Pass 8:**
  - lint and format are clean, with no disable comments;
  - no dependency change;
  - no secrets beyond the existing test sentinel;
  - film-list text reaches the model only inside `wrap_result`.
- **Pass 9:** `test_the_worker_request_carries_no_sampling_parameter` builds the real `ChatAnthropic` payload offline through `worker_model` and the worker's own binding. It asserts:
  - no `temperature`/`top_p`/`top_k`/`thinking`;
  - tools `["WorkerReply"]` and no `tool_choice`;
  - `max_tokens == 1024`;
  - `model == "claude-haiku-5-5"`.

  N3, N4 and N8 are killed.
- **Pass 10:**
  - Principles 1–5, 9 and 11 hold.
  - The worker's attempt loop mirrors the planner's, as the plan states, and the helpers are shared.
  - The 499-line `state.py` hides no logic. Worth a look: it has no headroom, so step 2.3 (§15) needs a budget line or a split.
- **The implementer's ten deviations:** each was judged acceptable against the spec and plan (the 300-character cut after the prefix matches §8's `GAP_MAX`). Two items follow from them: deviation 5, the `unsupported` comment (LOW above); and a nit, that `GAP_MAX`'s comment cites only the planner's B9.

## Not checked
- Real model output: whether Haiku follows `search_worker.md`, the quality of the `why` lines, the calibration of the confidence, and injection resistance on a live model (live-check rule 3).
- The live Langfuse layout: workers side by side, each with its model call. Mutant N25 shows that offline nesting survives without `config`.
- Real MediathekViewWeb behaviour with parallel workers: the rate limiter across threads, cache hits, and real timing (about 10 s cold, per the spec).
- The spec's token estimate (6,000–8,000 input tokens for 50 candidates) and the cost per run.
- mypy on the equivalent mutants (G5 especially); only pytest ran per mutant.
- `npm run size:baseline`; only `check:intent`'s size check ran.
- No end-to-end suite exists.

## Live check
- **Owed:** under rule 1 (`cli.py`, `graph.py`, `nodes.py`, `baseline.py`) and rule 3 (real model output and the Langfuse trace, from Not checked).
- **Steps:** in `C:/Users/eric/src/mediathek-assistant-wt/9-search-workers`, with the keys loaded (`set -a && . /c/Users/eric/src/mediathek-assistant/.env && set +a`):
  1. `uv run mediathek research "Welche Dokumentationen und Reportagen gibt es über Leuchttürme an der Nord- und Ostsee?"` (breadth; not in `evals/questions.yaml`)
  2. `uv run mediathek research "Welche ZDF-Sendungen gibt es über das Bienensterben?"` (names a channel; not in the eval set)
  3. Langfuse: the newest `mediathek-graph` trace of run 1.
  4. Step 1 again, unchanged.
  5. Optionally, step 1 with `--json | python -m json.tool`.
- **You should see:**
  - **Run 1:**
    - a plan of 3–5 briefs;
    - one `Worker <n>: <goal>` block per brief, in order, each with `confidence: high|medium|low` and at most 8 lines `<date> | <channel> | <mm:ss> | <title> | <url>`;
    - an indented `why` under each hit: sensible, drawn from the hit's own fields, with no links;
    - worker gaps as `- worker <n>: …`;
    - the stats line, then the disclaimer;
    - exit code 0.
  - **Run 2:** only `ZDF` in the channel column (no `ZDF-tivi`, `ZDFneo` or `ZDFinfo`).
  - **Langfuse:** one trace with `planner` and n `search_worker` spans overlapping under it, each with one `claude-haiku-5-5` call (two on a retry).
  - **The repeated run:** faster at the API (cached).
  - **Throughout:** no sampling-parameter `ValueError` and no traceback.

## Verified myself vs. taken on trust
- **Reviewer**, in the worktree at `67b322a`:
  - `npm run verify` exit 0: kit 375/375; ruff "All checks passed!"; "134 files already formatted"; mypy "Success: no issues found in 39 source files"; "842 passed".
  - `npm run check:intent` PASS.
  - `sdlc:scan --sample-due auto --exclude 9`: `sampled: no`.
  - The merge-base `0d325da` collects 782 tests.
  - `state.py`: 365 lines at the merge-base, 499 now.
  - 95 mutants, as above, with `git status --short` empty at the end.
  - `grep temperature|top_p|top_k src/`: none.
  - Not pushed (`git branch -r`: only `origin/main`).
- **Coordinator, re-run**, in the worktree at `67b322a`:
  - `npm run verify` exit 0: kit `tests 375 / pass 375 / fail 0`; `All checks passed!`; `134 files already formatted`; `Success: no issues found in 39 source files`; `842 passed`. This matches the reviewer and the implementer.
  - `npm run check:intent`: `type-check: PASS (intent 9, feature)`, 15 files, 1356 lines. This matches.
  - Every surviving mutant re-run through the reviewer's harness (byte backup, `git diff --quiet` non-zero, SHA-256-verified restore):
    - Survived (842 passed), as the reviewer reported: S5, S9, S10, S11, S12, S19, N1b, N5c, N5d, N5e, N5f, N7, N12, N25, N29, G2, G4, G5, C1, C3, C4b, C6, C9.
    - No mismatch. `git status --short` is `''` after both batches.
  - `git merge-tree --write-tree main HEAD`: exit 0. `main` is ahead only by §15's intent artefacts and `docs/specs/README.md`.
- **Taken on trust:** the reviewer's 72 killed mutants (not re-run); §13's exact-channel filter on `main`; the thread safety of `MediathekClient` (§2's tests).
- No live MediathekViewWeb, Anthropic or Langfuse call was made.
