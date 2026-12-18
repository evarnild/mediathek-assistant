<!-- generated-by: mediathek-assistant/build-plan@0.3.0 -->
# §15 plan — Subtitle reader and synthesiser: the graph turns its workers' results into a sourced answer

Intent: [intent.md](intent.md) · Spec: [spec.md](spec.md)

Approved before any code exists. If the plan turns out wrong mid-execution,
stop, fix the plan, and re-approve — don't push through.

## Goal

After §9's workers, the graph builds a reading list of up to `reader_hits`
hits (spec B1) and fans out one `subtitle_reader` per entry. Each reader
returns at most 3 quotes, each checked against the cues it was shown (B2–B8).
One `synthesiser` then writes `state.Answer` from the condensed results and
verified quotes only, through `build_answer`, falling back to a model-free
partial answer when it fails (B9–B15). `mediathek research` prints that answer
in `ask`'s layout (B16–B18), so the graph and the baseline can be compared on
one output schema.

## Risks

- **Built on unmerged code.** §9 is not on `main`; this plan cites its
  accepted spec for `WorkerResult`, the condensed hit, `worker_results`,
  `Send` fan-out and `research`. **Subtask 0 re-reads them on `main` after §9
  merges** and adapts names. A material difference (for example no
  `subtitle_url` on the condensed hit) is a stop for a plan amendment, not a
  workaround.
- **Sampling parameters (pass 9).** Two new bindings: `model_cheap` for the
  reader and `model_strong` for the synthesiser. AC5 needs an offline payload
  test through each node's own binding, for the default model names.
- **A quote check that passes whatever the reader saw.** The check must use
  the cues **shown** (cut at `reader_subtitle_chars`), not all cues; a test
  quotes a real cue just past the cut and expects it dropped.
- **The synthesiser quoting around the check.** `build_answer` checks quotes
  against `read`; built from verified quotes (one cue each), a quote the
  reader never verified must fail. A test gives the synthesiser's draft a
  quote that is in the subtitles fixture but was not verified, and expects it
  dropped.
- **`build_answer`'s sources.** It takes `Mapping[str, Hit]` today
  (`state.py:141`); the graph has condensed hits. Changing its signature
  touches the baseline. Keep the baseline's tests untouched and green; any
  test edit in `tests/test_baseline.py` is a finding.
- **Non-deterministic merge order.** Readers finish in any order; the
  reducers must order by reading-list position. The test merges in reverse.
  A parallelism test that passes serially proves nothing: AC6 uses a
  `threading.Barrier` with a timeout, as §9 AC7.
- **A presenter refactor that changes `ask`.** `_answer_lines(run)`
  (`cli.py:177`) takes a `BaselineRun`. Splitting it must leave `ask`'s
  output byte-identical: the existing `ask` tests in `tests/test_cli.py` stay
  unedited.
- **Duplicated retry loops.** The planner, §9's worker, the reader and the
  synthesiser all do "one request, one retry with the problems, refusal ends
  at once". Copying it a third and fourth time breaks principle 5; subtask 1
  shares it (below).
- **File sizes.** `state.py` is 365 lines and `nodes.py` 144 before §9 adds
  to both; with this change both would pass 500. New modules take the new
  code (Where this goes); `cli.py` (369 before §9) may pass 500 and carries
  a budget line.
- **Stale line citations.** Every line below is from `main` at `fa5fd03`;
  §9's merge moves `state.py`, `nodes.py`, `graph.py` and `cli.py`. Subtask 0
  re-reads them.

## Verified against the codebase

Re-read on `main` at `fa5fd03`.

- `src/mediathek/state.py:50` — `class Quote` (`hit_id`, `start_s`, `text`,
  `title`, `url`).
- `src/mediathek/state.py:64` — `class Answer` (`question`, `groups`,
  `quotes`, `open_questions`, `complete`, `stop_reason`, `unsupported`).
- `src/mediathek/state.py:97` — `class Draft` (the `answer` tool's schema).
- `src/mediathek/state.py:125` — `_matching_cue(quote, cues)`: start within
  `QUOTE_START_TOLERANCE_S` (1.0), text in the cue or the cue plus the next.
- `src/mediathek/state.py:138` — `build_answer(question, draft, seen:
  Mapping[str, Hit], read: Mapping[str, tuple[Cue, ...]], *, complete,
  stop_reason)`; it reads `hit.id`, `title`, `channel`, `broadcast_at`,
  `duration_s`, `url_website`.
- `src/mediathek/state.py:346` — `class GraphState`; `:360` `quotes: tuple[Quote,
  ...] = ()  # subtitle_reader`; `:361` `answer: Answer | None = None  #
  synthesiser`; `:365` `tally: Annotated[Tally, add_tallies]`.
- `src/mediathek/subtitles.py` — `class Cue` (`start_s`, `end_s`, `text`),
  `class Subtitles` (`url`, `cues`, `dropped`, `from_cache`),
  `SubtitlesUnavailable`, `format_timestamp`.
- `src/mediathek/api.py:193` — `MediathekClient.subtitles(url, *, refresh=False)
  -> Subtitles`; 404/410 raise `SubtitlesUnavailable`.
- `src/mediathek/baseline.py:130` — `wrap_result(tool, body)`; `:259-262` the
  `answer` tool with `args_schema=Draft`; `:271` `make_model(settings, which, *,
  max_tokens=None)`.
- `src/mediathek/nodes.py:20` — `ATTEMPTS = 2`; `:32` `load_planner_prompt`
  (reads `prompts/planner.md` via `importlib.resources`); `:52` `_bound`;
  `:63` `_refusal`; `:70` `_usage`; `:104` `make_planner`.
- `src/mediathek/graph.py:22` — `build_graph(model, settings)`; `:30`
  `run_graph(question, settings, model, *, today)`, one `mediathek-graph` run.
- `src/mediathek/cli.py:154` `_quote_line`; `:159` `_item_lines`; `:170`
  `_stats_line(stats: baseline.RunStats)`; `:177` `_answer_lines(run)`; `:221`
  `_ask`.
- `src/mediathek/config.py:47` `model_strong`; `:49` `model_cheap`; `:53`
  `run_token_budget`; `:64` `baseline_subtitle_chars` (12,000, 1,000–50,000);
  `:65` `baseline_max_output_tokens` (4,096, 256–16,384).
- `src/mediathek/prompts/` — `baseline.md`, `baseline_tools.md`, `planner.md`.
- `tests/test_architecture.py:19` — `LAYERS`; `:21` `"state": CORE`, `:28-30`
  `nodes`, `graph`, `baseline`: `AGENT`.
- `tests/test_nodes.py:219` — the offline payload pattern (§7) asserting no
  `temperature`.
- `tests/fixtures/zdf_ebu_tt_d.xml` — one real EBU-TT-D excerpt.
- `scripts/intent-check-lib.mjs:156` — `CORE_CODE` regex.
- `docs/architecture.md` principle 1 ("The core is `state`, `subtitles` and
  `search`"); `CLAUDE.md:162` the module list, `:177` the `CORE_CODE` note.

From §9's accepted spec (not yet code; subtask 0 re-reads): the condensed hit
(B1), `WorkerResult` (B2), `GraphState.worker_results` sorted by `brief`
(B3), the worker's retry and gap wording (B8), the dispatch-time budget check
(B9), the `Send` fan-out after `planner` (B11), `run_graph` taking the client
and the workers' model (B12), `mediathek research` (B13, B14).

## Where this goes

- **Modules touched:**
  - `state.py`: new `GraphState` fields `reader_gaps` and
    `quotes_unsupported`, with reducers for `quotes` and `reader_gaps`; and
    `build_answer` accepting condensed hits as sources;
  - `nodes.py`: the shared retry helper (subtask 1);
  - `graph.py`: the reader fan-out and the synthesiser edges;
  - `cli.py`: `research`'s answer and one answer presenter shared with `ask`;
  - `config.py`: the four settings;
  - `tests/test_architecture.py`, `docs/architecture.md`, `CLAUDE.md`,
    `scripts/intent-check-lib.mjs` (`CORE_CODE`): list the new modules.
- **New modules:**
  - `src/mediathek/answering.py` (core): turns worker results into the
    answer's inputs. It holds the reading list (B1), the reader's quote check
    (B5) and the model-free fallback answer (B12, B13). It is pure, imports
    only `state`, `search` and `subtitles`, and has no I/O.
  - `src/mediathek/synthesis.py` (agents): the `subtitle_reader` and
    `synthesiser` nodes, their model bindings and prompt loading.
  - `src/mediathek/prompts/subtitle_reader.md` and
    `src/mediathek/prompts/synthesiser.md`: the two system prompts.
- **Why there:**
  - The reading list, the quote check and the fallback are pure logic, which
    principles 3 and 9 put in the core. `state.py` would pass the 500-line
    limit with them (principle 8), and they have one job of their own
    (principle 6).
  - The two nodes are agents. `nodes.py` keeps the planner and the worker, so
    no file holds four nodes past its limit.
  - The retry loop stays in one place (principle 5); `synthesis.py` imports it
    from `nodes.py`, which is the same layer.
- **Budget lines:**
  - `budget: src/mediathek/cli.py +40: research's answer block and the shared
    presenter, if §9 leaves cli.py near 500`. Unused if `cli.py` stays under
    the limit.

## Subtasks

0. **Re-read after §9 merges.** Re-read on `main`, with the merge hash noted
   in Progress: the condensed hit, `WorkerResult`, `worker_results`, the
   worker node, its retry and budget code, the graph and `research`. Fix this
   plan's names in your code, not here. A difference that changes behaviour is
   a stop for a plan amendment.
1. **Share the retry.** If §9 has not already done so, extract the
   planner/worker "request, one retry with the problems, refusal ends, usage
   counted" loop into one helper in `nodes.py`, used by both. This is
   behaviour-preserving: the planner's and the worker's tests pass unedited.
2. **Settings.** Add the four B18 settings to `config.py` and
   `.env.example`, and show them in `mediathek config`.
3. **Core: `answering.py`.**
   - the reading list (B1);
   - the quote check (B5);
   - the fallback and no-hits answers (B12, B13).

   Then the `state.py` changes:
   - the new fields and reducers (B8);
   - `build_answer` taking sources that are either `Hit` or a condensed hit
     (B11): a small source protocol, or a conversion, whichever keeps
     `build_answer`'s body unchanged.

   Register `answering` as `CORE` in `test_architecture.py`.
4. **The reader** in `synthesis.py`, with `prompts/subtitle_reader.md`:
   fetch, gaps, the framed message, one call, the check, the retry, the
   budget, the update (B2–B8).
5. **The synthesiser** in `synthesis.py`, with `prompts/synthesiser.md`: the
   condensed message, the `Draft` tool bound unforced, `build_answer` with
   condensed sources and quote cues, the retry, the fallback, no hits, the
   budget, `complete` (B9–B15). Register `synthesis` as `AGENT`.
6. **The graph.** Fan out readers after the workers (an empty list goes
   straight to the synthesiser), then the synthesiser, then `END` (B16). One
   trace.
7. **The CLI.**
   - Split `_answer_lines` into a presenter that takes an `Answer` and a
     stats line, used by both `ask` (output unchanged) and `research` (B17).
   - `research`'s reader gaps, its `Answer:` block, the stats line with the
     subtitle reads, and the `--json` fields.
8. **Bookkeeping.**
   - The new modules go into `docs/architecture.md` principle 1 (core) and
     the module list, `CLAUDE.md`'s layer table and module list, and
     `CORE_CODE` in `scripts/intent-check-lib.mjs`, so that `answering`,
     `synthesis` and the prompts count as core code.
   - `README.md` describes `research`'s answer.
   - `npm run size:baseline` is run; `--write` only if a ceiling moves.

Each subtask is committed with `npm run verify` green.

## Tests

- **`tests/test_state.py`, or a new `tests/test_answering.py`:**
  - **AC1:** round-robin order, high confidence first, a hit without subtitles
    skipped, a repeated id skipped, the cap, empty results.
  - **AC2:** a quote within 1 s is kept with the hit's title and url; one at
    2 s, one with a changed word, and one from a cue past the cut are dropped
    and counted; a repeated cue keeps its first quote; 4 quotes are cut to 3.
  - The fallback and no-hits answers field by field.
  - The reducers merged in reverse order.
  - `build_answer` with condensed sources: fields from the hit, an unknown id
    dropped.
- **`tests/test_nodes.py`, or a new `tests/test_synthesis.py`:**
  - **AC3:** the reader runs with the recorded `zdf_ebu_tt_d.xml` through a
    fake client and a scripted fake model. Cover:
    - the message content and framing;
    - missing subtitles, a failed fetch and no cues, each with no call;
    - invalid then valid;
    - invalid twice, a raised error and a refusal;
    - a spent budget;
    - the update's keys.
  - **AC4:** the synthesiser's message holds no description text; draft to
    answer; a foreign hit id and an unverified quote (real subtitle text, not
    verified) are dropped; the fallback; no hits with no call; the budget;
    `complete` with an ordinary gap and with a budget gap; the update's keys.
  - **AC5:** two payload tests, §7's pattern, one per binding.
  - **AC8:** an injected cue fixture (new, made up, no real data) appears only
    inside `<tool_result>`; a reply quoting the injected sentence as if it
    were a cue at a wrong time is dropped; the synthesiser's message holds no
    cue text other than verified quotes.
- **`tests/test_graph.py`, AC6:**
  - three workers, so readers are sent per the reading list;
  - readers finishing in reverse order leave the quotes ordered;
  - a `threading.Barrier(timeout=…)` proves the readers run in parallel;
  - an empty reading list skips the readers;
  - a recording callback shows each reader and the synthesiser nested under
    `mediathek-graph`.
- **`tests/test_cli.py`, `tests/test_config.py`, AC7:** `research`'s full
  layout for a fake run, `--json` keys, `ask`'s tests unedited and green, and
  the four settings in `config`.
- **Mutants the review will try:**
  - the quote check against all cues instead of the shown ones;
  - `>` against `>=` at the 1 s tolerance;
  - the round-robin turned into worker-by-worker order;
  - confidence order dropped;
  - the subtitles skip removed;
  - the dedupe removed;
  - the reducers' sort removed;
  - the fallback returning `None`;
  - `complete` ignoring the budget gap;
  - the synthesiser seeing descriptions;
  - `build_answer` taking quotes from the draft unchecked.

  Each mutant has a test above that fails.

## Validation

- `npm run verify` green.
- `npm run check:intent` PASS, apart from the owed live check, which is the
  owner's.
- Live check (owed by rule 1: `nodes.py`/`synthesis.py`, `graph.py`, `cli.py`;
  rule 3: real model output and real subtitles). It is spec AC9. In the
  worktree, with the main checkout's keys loaded (`set -a && .
  /c/Users/eric/src/mediathek-assistant/.env && set +a`), run:
  1. `uv run mediathek research "<a narrow, non-holdout question>"`, for
     example "Welche Dokumentationen über Wärmepumpen hat der NDR?";
  2. `uv run mediathek research "<a breadth, non-holdout question>"`;
  3. step 1 again, to see the cache.

  You should see:
  - plan, worker blocks, reader gaps (if any), then `Answer:` grouped by
    format or topic;
  - at least one quote whose `[hh:mm:ss]` you can find in the programme;
  - every link a hit's own url;
  - `3–5 subtitle reads` in the stats line;
  - `complete`;
  - Langfuse: one trace with readers side by side and the synthesiser after
    them;
  - no sampling-parameter `ValueError`.

  Cost: a few cents per run.

## Assumptions I made

- **Two new modules** (`answering`, `synthesis`) rather than budget lines on
  `state.py` and `nodes.py`. Both would exceed the +50 allowance after §9's
  growth.
- **The retry helper is shared in subtask 1** unless §9 already did it. It is
  behaviour-preserving, kept to the loop itself, and proven by the planner's
  and the worker's tests passing unedited.
- **`CORE_CODE` gains the new modules.** This is a kit-enforcement edit, and
  it falls in the Reviewed tier this intent already has.
- **Test file names** (`test_answering.py`, `test_synthesis.py`) follow the
  modules; adding the tests to the existing files is fine too.
- **The injected-cue fixture is made up**, and is not a copy of real
  subtitles.

## Progress

<!-- The implementer appends here, one entry per phase: date, commits, what
shipped, test counts, anything that diverged from the plan. Nothing above
this line is the implementer's to edit. -->

### 2026-12-13 — build (one phase)

Commits: 22eb086 (settings, state ordering, `answering.py`), b53d060 (reader, synthesiser,
prompts, `ask_checked`), plus the graph, CLI, bookkeeping commit (see `git log`).

Shipped: the four settings; `answering.py` (reading list, `ReaderReply`, quote check, model-free
and no-hits answers, `as_sources`, `quote_evidence`); `synthesis.py` (`subtitle_reader`,
`synthesiser`, `reader_model`, `synthesiser_model`); the two prompts; the graph's
`reading_list -> subtitle_reader x m -> synthesiser -> END`; `research`'s `Reader gaps:`,
`Answer:`, `subtitle_reads` and `--json` fields; one answer presenter shared with `ask`.
`npm run verify`: 914 pytest tests green (about 90 new); the kit tests, ruff and mypy green.

Subtask 0 (re-read of §9): names matched the plan (`CondensedHit` with `subtitle_url`,
`WorkerResult`, `worker_results` sorted by brief, `Workers` tuple, `research`). One difference
that changes no behaviour: the worker and planner keep their own retry loops.

Divergences:
- Subtask 1: the shared loop is `nodes.ask_checked`, used by the reader and the synthesiser
  only. The planner and the worker were not migrated, so this branch does not touch the worker
  that §16 edits (merge safety). Follow-up: migrate them after §16 lands.
- `state.py` stays at exactly 500 lines: `Quote.position` (excluded from dumps) and
  `merge_ordered` carry the reading-list order; `reader_gaps` is `tuple[tuple[int, str], ...]`
  so `Answer`'s schema is unchanged.
- A join node `reading_list` sits between the workers and the readers, so the fan-out runs once.
- `build_graph` and `run_graph` gained optional `reader=` and `synthesiser=` models (default:
  the workers' and the planner's), so the CLI can give each its own output limit.
- §9's tests changed because the graph now ends with the synthesiser: `tests/test_graph.py`
  (`plan_model` scripts the synthesiser's reply; tally and chat counts) and the `research`
  tests in `tests/test_cli.py` (fixture patches the two new models; the layout and stats line
  and `--json` keys changed). `ask`'s tests and `tests/test_baseline.py` are untouched.
- `cli.py` is 503 lines; `scripts/size-baseline.json` records it (plan's budget line).
- `CORE_CODE` and its kit test list `answering` and `synthesis`.

Assumptions: `subtitle_reads` is readers dispatched less those stopped by the budget (a failed
fetch counts as a read); duplicates and the cut to 3 are not counted as unsupported; gap detail
is cut at 300 characters, not the whole line.

Correction to the entry above (same day, commit after 7ba3434's parent): `subtitle_reads` moved
into `answering.py`, so `cli.py` ends at 499 lines and `scripts/size-baseline.json` stays `{}`;
the plan's `cli.py` budget line is unused. Final: `npm run verify` 915 passed, `check:intent` PASS.

### 2026-12-13 — review round 1 rework

Owner decisions recorded: (1) the shared retry loop is accepted as built (`nodes.ask_checked`
used by the reader and the synthesiser only); follow-up intent §18 moves the planner and the
worker onto it after §15 and §16 merge, and they are not moved here. (2) Spec B3 is amended
(90a44a2): the detail after `reader <hit_id>: ` is cut at 300 characters; the code already did
this, and `test_a_hit_without_a_subtitle_url_is_a_gap_and_the_fetch_error_is_cut` pins it.

Count correction: main collects 847 tests and the branch 915 before this rework, so 68 were
new, not "about 90" (the earlier "914" line is superseded).

Fixed: the quote splice (HIGH): `answering.single_verified` keeps a draft quote only if it is
inside one verified quote of its hit (start within 1 s, case and whitespace ignored) and
counts the rest in `unsupported`; `build_answer` and the baseline are unchanged. Also: the
synthesiser's `Gaps:` block is now framed with `wrap_result("gaps", ...)`. Not done (judged
out of the diff): `state._matching_cue` stays imported privately and `baseline._line` stays
duplicated; `state.py` is still 500 lines.

Mutants, each applied by copy, full suite run, restored by copy (`git status` clean after):
- A09 (`cue_line` without whitespace normalisation): `test_a_cue_with_inner_whitespace_is_one_clean_line`
- Y04 (`max_tokens=None` in `synthesiser_model`): `test_the_synthesiser_request_carries_no_sampling_parameter` (now 2048)
- Y06 (programme fields unframed): `test_the_message_holds_question_goal_programme_and_framed_cues`
- G02 (question dropped from the `ReadTask`): `test_one_reader_per_listed_hit_and_the_quotes_keep_reading_order` and the research reader test (reader models are keyed on the question)
- G05 (`reader or worker_model`): the same graph test (readers' own model sees 3 messages) and the research reader test
- C01 (`reader_hits` hard-coded to 5): `test_research_counts_subtitle_reads_against_the_readers_setting`
- C05 (reader gaps not cleaned): `test_research_prints_reader_gaps_without_terminal_controls`
- C09 (`reader=` not passed by the CLI): `test_research_prints_the_readers_gaps_then_the_answer_with_its_quotes`
- splice re-allowed (`single_verified` returns the draft): `test_a_draft_quote_joining_two_verified_quotes_is_dropped_and_counted`

### 2026-12-13 — review round 2 rework

Rebase: `git rebase main` onto §16 (a258537 and later bookkeeping) applied all 13 commits with
no conflicts. §16's worker fallback and §15's reader, synthesiser and `ask_checked` coexist;
`state.py` is still 500 lines; `npm run verify` was green (950 passed) right after the rebase.

Tests added (test-only, `tests/test_synthesis.py`, through the synthesiser's `single_verified`
call) and the docstring of `_synthesiser_message` now says the gaps are framed. Mutants, each
applied by copy on the full suite and restored by copy:
- R01 (splice re-allowed): `test_a_draft_quote_joining_two_verified_quotes_is_dropped_and_counted`, `test_a_quote_at_the_start_of_a_neighbouring_verified_quote_is_dropped`, `test_a_verified_quote_of_another_hit_does_not_back_a_draft_quote`
- R02 (containment to equality): `test_a_strict_part_of_one_verified_quote_is_kept`
- R03 (1 s rule removed): `test_a_quote_at_the_start_of_a_neighbouring_verified_quote_is_dropped`
- R04 (`<=` to `<`): `test_a_quote_exactly_one_second_off_is_kept`
- R09 (verified side's whitespace): `test_whitespace_in_the_verified_quote_is_ignored`
- R10 (hit id match removed): `test_a_verified_quote_of_another_hit_does_not_back_a_draft_quote`
- R13, R14 (count lost): the splice tests above, `test_the_draft_becomes_the_answer_and_unverified_claims_are_dropped` and two `research` tests in `tests/test_cli.py`
- R15 (gaps unframed): `test_the_message_holds_the_handoff_and_no_description_or_other_cue_text`

### 2026-12-13 — review round 3 rework (tests only)

No source change. Two tests added; mutants applied by copy on the full suite, restored by copy:
- M07b (`quotes_unsupported` reducer keeps the larger): `tests/test_graph.py::test_quotes_dropped_by_the_readers_add_up_in_state_and_answer` (three readers, 3 in state and in the answer)
- M02 (`research` searches capped per worker): `tests/test_cli.py::test_research_counts_the_fallback_searches_in_the_stats` (8 searches with §16's broader retry)
- M06 (`merge_ordered` unsorted): `tests/test_answering.py::test_quotes_merge_by_reading_position_whichever_reader_finishes_first`, `test_gaps_merge_by_reading_position`
- R01: the splice tests in `tests/test_synthesis.py`; R03: `test_a_quote_at_the_start_of_a_neighbouring_verified_quote_is_dropped`; R13, R14: the two `research` reader tests in `tests/test_cli.py` and `test_the_draft_becomes_the_answer_and_unverified_claims_are_dropped`

### 2026-12-13 — spec amendment B10/B12/AC4: each programme appears once

`src/mediathek/synthesis.py`: `_once_each` wraps the draft's generic checker; a `hit_id` named in
more than one item (within or across groups) is invalid with the problem `groups: hit <ids> appears
more than once`, so the existing corrective retry and B12 fallback apply. The reader's checker,
`ask_checked`, `nodes.py` and `state.py` are unchanged. `prompts/synthesiser.md` now says each
programme appears in exactly one item of one group (replacing "once or twice at most").
Tests (`tests/test_synthesis.py`, 3 added, prompt test extended): repeat across groups retried with
the id named in the correction and the second draft kept once each; repeat within a group; two
repeats give the fallback (`complete: false`, `synthesiser failed:`). Suite: 960 passed.
Mutants for a reviewer: (1) `_once_each` returns `checked` unconditionally (retry tests fail);
(2) only check within a group by resetting `seen` per group (across-groups test fails);
(3) drop the `not in repeated` guard or the id from the problem text (correction assertions);
(4) remove the prompt sentence (prompt test fails).

### 2026-12-13 — review round 5 rework (test only)

No source change. One test added in `tests/test_synthesis.py`:
`test_every_repeated_id_is_named_once_in_the_correction` (first draft lists h1 three times, within a
group and across groups, and h2 twice; asserts the correction holds `groups: hit h1, h2 appears
more than once` and the final answer has each hit once). Mutants, applied by backup and copy on the
full suite, restored by copy:
- M3b (`and item.hit_id not in repeated` removed): killed by this test.
- M10 (`repeated[:1]` in the problem text): killed by this test.
The earlier entry's mutant (3) claim (the `not in repeated` guard and the id in the problem text
caught by the correction assertions) did not hold at df7e603; it holds now, because of this test.
Suite: 961 passed.
