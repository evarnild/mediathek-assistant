<!-- generated-by: mediathek-assistant/review@0.3.0 -->
# §15 review — Subtitle reader and synthesiser: the graph turns its workers' results into a sourced answer

verdict: rework
tier: reviewed
reviewed-commit: dea19685c97cd367eee3ea4e0676dab6a32598de
round: 1
sampled: no
run: auto
live-check: owed

**Tier:** Reviewed, from all three inputs:
- **the paths:** `src/mediathek/prompts/**`, `src/mediathek/config.py`,
  `.env.example`, and `scripts/intent-check-lib.mjs`, which is part of the
  kit's enforcement;
- **the metadata:** `review_tier: reviewed`;
- **the findings:** there are HIGH findings.

## Passes

| # | Pass | Result |
| --- | --- | --- |
| 1 | Intent and plan match | findings (1) |
| 2 | Type check | pass |
| 3 | Behaviour against the spec | findings (2) |
| 4 | Tests prove the behaviour | findings (5) |
| 5 | Conventions | pass |
| 6 | Numbers in prose | findings (1) |
| 7 | Documentation | pass |
| 8 | Guardrails and hygiene | pass |
| 9 | Repository-specific footguns | pass |
| 10 | Architecture | findings (2) |

## Type check

```
> node scripts/check-intent.mjs
type-check: PASS (intent 15, feature)
  note:  21 file(s), 1890 line(s) changed outside intents/.
exit: 0
```

## Findings

- **HIGH** `src/mediathek/answering.py:212-218` (`quote_evidence`) with
  `src/mediathek/synthesis.py:1030-1035` (the `build_answer` call). **The
  synthesiser can splice two verified quotes from one programme into a single
  quote, and the answer accepts it with nothing counted as unsupported.**
  - **Why:** each verified quote becomes a cue of its own, and
    `build_answer`'s rule ("alone or joined with the next cue") lets a draft
    quote span two adjacent evidence cues, even minutes apart.
  - **Reproduced:** verified quotes `[10 s] "Die Regierung lehnt"` and
    `[600 s] "jede Verantwortung ab."` with the draft `{start_s: 10, text:
    "Die Regierung lehnt jede Verantwortung ab."}` give `[(10.0, 'Die
    Regierung lehnt jede Verantwortung ab.')]` and `unsupported 0`.
  - **Impact:** this contradicts B11 ("a quote must repeat a verified
    quote"), and the reader would see a sentence nobody said. No test covers
    it.
  - Needs rework: in the synthesiser path, keep a draft quote only if it is
    contained, case and whitespace ignored, in a single verified quote of that
    hit starting within 1 s. Count the rest in `unsupported`. Add a test where
    a draft joins two verified quotes of one hit, expecting it dropped and
    counted. The baseline's `build_answer` stays unchanged.
- **HIGH** `src/mediathek/synthesis.py:869` (`_reader_message`,
  `wrap_result('search', fields)`). **Nothing proves the programme fields are
  framed.**
  - **The survivor:** Y06, which sends the title, channel and `why` unframed,
    still passes the full suite.
  - **Why it matters:** B4 and the intent's untrusted-input constraint require
    the framing, and `why` is worker-model text derived from untrusted
    descriptions.
  - Needs rework: in `test_the_message_holds_question_goal_programme_and_framed_cues`,
    assert that `Titel h1` and `why h1` sit inside the `<tool_result
    tool="search">` frame and nowhere outside it.
- **MEDIUM** `src/mediathek/graph.py:553` (`reader or worker_model`) and
  `src/mediathek/cli.py:387` (`synthesis.reader_model(settings)`). G05 and C09
  survive.
  - **Why:** the `research` tests give `reader_model` the same fake as the
    workers, and at default settings both build identical models.
  - **Impact:** nothing proves the reader gets its own model, or that
    `reader_max_output_tokens` reaches a real run.
  - Needs rework: in `tests/test_cli.py`, give `mediathek.synthesis.reader_model`
    a separate fake and assert the reader calls land on it. In
    `tests/test_graph.py`, pass `reader=` to `run_graph` and assert the same.
- **MEDIUM** `src/mediathek/synthesis.py:835` (`synthesiser_model`). Y04
  survives: `max_tokens=None` falls back to `baseline_max_output_tokens`,
  which is also 4,096. Needs rework: build the synthesiser payload with a
  non-default `synthesiser_max_output_tokens` (for example 2048) and assert it.
- **MEDIUM** `src/mediathek/graph.py:515` (`question=state.question` in the
  `ReadTask`). G02 survives: nothing proves the graph sends the question to the
  readers (B2, B4). Needs rework: in `test_one_reader_per_listed_hit_and_the_quotes_keep_reading_order`,
  or a sibling test, assert that a reader's message holds the question.
- **MEDIUM** `src/mediathek/cli.py:425` (`_clean(text)` on reader gaps). C05
  survives. Reader gaps carry service error and model refusal text printed to
  the terminal. Needs rework: a `research` test whose reader gap contains
  `\x1b[31m`, asserting that the printed line has no ESC.
- **MEDIUM** `src/mediathek/nodes.py:608-646` (`ask_checked`). Plan subtask 1
  asked for one shared retry loop for the planner and the worker.
  - **What was built:** a third loop, used only by the reader and the
    synthesiser. The planner's and the worker's loops stay; Progress gives
    "merge safety" with §16 as the reason.
  - **Why it matters:** the plan's own Risks calls a further copy of the loop
    a breach of principle 5.

  Needs decision: accept the third loop and record a follow-up intent to move
  the planner and worker onto it after §16 merges, or require the move in this
  branch.
- **LOW** `src/mediathek/synthesis.py:910` and
  `src/mediathek/answering.py:240`. B3 says "Gap lines are cut at 300
  characters". The code cuts the detail at 300 and then prefixes `reader <id>:
  `, so a line can be longer than 300. That matches §9's convention, and
  Progress records it. Needs decision: cut the whole line as B3 says, or amend
  B3 to "the detail is cut at 300", as §9 does.
- **LOW** `src/mediathek/answering.py:148` (`cue_line` whitespace
  normalisation). A09 survives. Needs rework: add a cue `"a\n  b"` to a reader
  message or `shown_cues` test and assert the line `[..] a b`.
- **LOW** `src/mediathek/cli.py:368` (`settings.reader_hits` in
  `subtitle_reads`). C01 survives: a hard-coded 5 passes. Needs rework: one
  `research` test with `MEDIATHEK_READER_HITS=1` and two subtitle hits,
  expecting `1 subtitle reads`.
- **LOW** `plan.md` Progress says "914 pytest tests green (about 90 new)".
  Main collects 847 and the branch 915, so 68 are new. Needs rework: correct
  it in a new Progress line below the marker.
- **LOW** `src/mediathek/synthesis.py:981-982`. The `Gaps:` block goes to the
  strong model unframed, and reader gaps can carry the cheap reader's refusal
  text. B9 frames only film-list and subtitle text, so this meets the spec.
  Worth a look: frame the gaps, or drop refusal text from reader gaps.
- **LOW** `src/mediathek/answering.py:25` imports the private
  `state._matching_cue`, and `synthesis.py:838` redefines `baseline._line`
  verbatim (principle 5). Worth a look.

Nits: `_reply_problems` and `_draft_problems` copy each other, and `_prompt`
repeats the nodes' prompt loader.

**Points judged:**
- **Deviations:**
  - `state.py` has exactly 500 lines, which is at the limit, not over it.
  - `reader_gaps` as `tuple[tuple[int, str], ...]` is fine: the JSON and the
    printed output strip the position (S02 killed).
  - `Quote.position` is `exclude=True` (S04 killed).
  - The `reading_list` join node is a harmless addition to B16's edges, and the
    readers still fan out once.
  - The optional `reader=`/`synthesiser=` arguments are sound, but their
    wiring isn't proven (the MEDIUM finding above).
- **§9's test edits:** every edited assertion was read, and none was weakened:
  - `test_graph`: the tally and chat counts gained the synthesiser's call, and
    `answer is not None` was added.
  - `test_cli`: the layout test asserts the whole answer block and the new
    stats line, `--json` asserts the new keys, and the plan's-gaps test now
    checks `Answer:` after the gaps.
  - `ask`'s tests and `tests/test_baseline.py` are untouched.
- **B5, the quotes are checked only against the cues shown:** proven (Y17,
  A10, A11 killed). B11 is proven for unverified text (Y25, A22) but not for
  the splice.
- **Untrusted text:**
  - The cues are framed (Y07 killed), and a closing tag inside a cue is
    defused.
  - The reader has only the `ReaderReply` tool, and its output is a verified
    `Quote`.
  - AC8: an injected sentence quoted at its own time is kept, because its
    words really are in the cue. That is correct by the rule, but it means the
    injected words can reach the answer.
- **Payloads:** reader (`claude-haiku-5-5`) and synthesiser
  (`claude-sonnet-5-5`), with no `temperature`, `top_p`, `top_k` or
  `thinking`, and no `tool_choice` (Y11, Y34 killed).
- **B13 and B7:** no hits means no call (Y21). The budget paths are proven
  (Y12, Y13, Y22, Y23).

**Spec map:**
- **Fully covered:**
  - B1 and AC1: A01–A08;
  - B3: Y14–Y16;
  - B5 and AC2: A12–A19;
  - B6: N04–N08;
  - B7: the spent-budget test;
  - B8: S01–S03;
  - B9: Y26–Y30 and Y37;
  - B10: Y34, plus a keyword test of the prompt;
  - B12: A27–A33, Y31–Y33 and Y35;
  - B13: Y21 and A34;
  - B14: Y23;
  - B15 and B16: the update-key and nesting tests;
  - B18: F01–F04;
  - AC5, AC6 and AC8: the payload tests, the graph tests with their barrier,
    and the injection test.
- **Gaps:**
  - B2: the question isn't proven (G02);
  - B4: the programme framing isn't proven (Y06);
  - B11: the splice isn't covered;
  - B17 and AC7: C01 and C05 survive.

## Mutants

106 mutants, each against the full suite, backed up and restored by copy,
sha-checked. 98 were killed. Killed, with their killing tests in
`tests/test_answering.py`, `tests/test_synthesis.py`, `tests/test_graph.py`,
`tests/test_cli.py` and `tests/test_config.py`:
- **answering.py:** A01–A08 and A10–A34;
- **state.py:** S01–S04;
- **synthesis.py:** Y01–Y03, Y05 and Y07–Y37. Y33's full-suite run timed out
  at 900 s, and it was killed on a re-run of the four §15 test files;
- **nodes.py:** N01–N08;
- **graph.py:** G01, G03, G04, G06 and G07;
- **cli.py:** C02–C04, C06–C08 and C10–C12;
- **config.py:** F01–F04.

**Survivors:**

| id | file:line | change | result |
| --- | --- | --- | --- |
| A09 | answering.py:148 | cue_line whitespace normalisation removed | **survived** |
| Y04 | synthesis.py:835 | synthesiser `max_tokens=None` | **survived** (equivalent at defaults) |
| Y06 | synthesis.py:869 | programme fields unframed | **survived** |
| G02 | graph.py:515 | question not sent to readers | **survived** |
| G05 | graph.py:553 | `reader=` ignored | **survived** |
| C01 | cli.py:368 | `subtitle_reads` limit hard-coded 5 | **survived** |
| C05 | cli.py:425 | reader gap not `_clean`ed | **survived** |
| C09 | cli.py:387 | reader model from `worker_model` | **survived** (equivalent at defaults) |

**After the rework:**
- each survivor above must be killed;
- re-allowing the join in the synthesiser's quote check must fail a test.

## Not checked

- **Real-model behaviour:**
  - whether the cheap reader picks relevant quotes from real German subtitles;
  - whether the synthesiser groups by format or topic and turns gaps into open
    questions;
  - whether either model resists the AC8 injection.
- **The spec's token estimates:** about 4,000 input tokens at 12,000
  characters, and 3,000–6,000 for the synthesiser.
- **The Langfuse trace:** readers side by side, then the synthesiser. Only the
  offline recorder's nesting was tested.
- **Real subtitle fetches** under the shared one-request-per-second pacing,
  with five readers at once.
- **The hang in Y33's full-suite run:** which test hung wasn't found.
- **The prompts' content** beyond the keyword test: read, not executed.

## Live check

- **owed:** rule 1 (the diff touches `cli.py`, `graph.py` and `nodes.py`),
  rule 3 (real model output on real subtitles, and the Langfuse trace).
- **steps:**
  1. In `C:/Users/eric/src/mediathek-assistant-wt/15-subtitle-reader-and-synthesiser`,
     load the keys with `set -a && . /c/Users/eric/src/mediathek-assistant/.env && set +a`.
     Both `LANGFUSE_*` keys must be set for the trace.
  2. `uv run mediathek research "Welche Dokumentationen über Wärmepumpen hat der NDR?"`
  3. `uv run mediathek research "Wie haben ARD und ZDF in den letzten zwei Jahren über Hitzewellen berichtet?"`
  4. Run step 2 again, so the subtitles come from the cache.
  5. In Langfuse, open these runs' `mediathek-graph` traces.
- **you should see:**
  - the question, the plan, the `Worker n:` blocks and `Reader gaps:` (if
    any), then `Answer:` with `## <label>` groups;
  - at least one `  [hh:mm:ss] "<quote>"` line. Open that programme at that
    time and confirm the words are spoken or shown there, and that the quote
    is not two separate sentences joined;
  - every `https://` link in the answer equal to a link in the worker blocks;
  - `complete`, or `partial: <reason>` only for a stated limit;
  - a stats line with 3 to 5 `subtitle reads`, then the honesty line last;
  - no traceback and no sampling-parameter `ValueError`;
  - in Langfuse, `subtitle_reader` spans overlapping in time, with
    `synthesiser` after them;
  - a cost of a few cents per run.

## Verified myself vs. taken on trust

- **Reviewer, ran:**
  - `npm run verify`: exit 0. 915 passed, ruff and format clean (146 files),
    mypy clean (43 files).
  - `npm run check:intent`: PASS.
  - `npm run sdlc:scan -- --sample-due auto --exclude 15`: `sample-due auto:
    nth attested auto change = 4, every 3, sampled: no`.
  - 106 mutants through the full suite, with the harness at
    `scratchpad/m15/harness.py`.
  - The splice reproduced offline (`scratchpad/probe/splice.py`).
  - Test counts: 847 on main, 915 on the branch.
  - Line counts: `state.py` 500, `cli.py` 499; `scripts/size-baseline.json`
    is `{}`.
  - `git status --short` clean at the end.
- **Coordinator, re-run:**
  - `npm run verify`: 915 passed.
  - `npm run check:intent`: `type-check: PASS (intent 15, feature)`, 21 files
    and 1,890 lines changed outside `intents/`.
- **Coordinator, re-run of every listed survivor:** A09, Y04, Y06, G02, G05,
  C01, C05 and C09, each against the full suite. All 8 survived (915 passed
  each time), which matches the reviewer. Each was restored by copy with a
  byte-equality check, and `git status --short` was clean afterwards.
- **Coordinator, re-run:** `scratchpad/probe/splice.py` printed `[(10.0, 'Die
  Regierung lehnt jede Verantwortung ab.')] 0`, which matches.
- **Taken on trust:**
  - that the reviewer's harness used the worktree's locked environment;
  - the 98 mutants reported killed. Only the survivors were re-run.
