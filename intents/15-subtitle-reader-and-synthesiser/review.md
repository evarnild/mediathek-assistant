<!-- generated-by: mediathek-assistant/review@0.3.0 -->
# §15 review — Subtitle reader and synthesiser: the graph turns its workers' results into a sourced answer

verdict: escalate
tier: reviewed
reviewed-commit: 1f2fe12d2ba574e0d1a2c1fe62322f3bf36a04a2
round: 6
sampled: no
run: manual
live-check: owed

**Tier:** Reviewed, set by the path `src/mediathek/prompts/synthesiser.md` and
by `review_tier: reviewed`. Nothing needs rework, so the verdict is escalate:
the owner reads the diff and does the live check.

**In short:**
- **Scope:** `a25f291..1f2fe12`, one commit adding a test (+15) and a Progress
  entry (+13).
- **No `src/` change.**
- **Round 5's HIGH and its LOW are resolved.**

## Resolution of round 5's findings

| Round 5 finding | Status | Evidence |
| --- | --- | --- |
| HIGH: M3b and M10 survive | **resolved** | `tests/test_synthesis.py:481-493` `test_every_repeated_id_is_named_once_in_the_correction`. Group A has h1, h1 and h2; group B has h1 and h2. The test asserts the exact line `- groups: hit h1, h2 appears more than once`, and that the retried answer has each hit once. M3b and M10 are killed. |
| LOW: the Progress claim on mutant (3) | **resolved** | `plan.md:415-426`: a new entry says the claim did not hold at df7e603 and holds now; the old entry is unedited |
| LOW: M11 (the prompt clause) | open, worth a look | not in scope |
| LOW: the B12 fallback can repeat a hit two briefs returned | open, worth a look | the owner's spec decision |
| LOW: AC3 to AC5 cite `tests/test_nodes.py` | open, worth a look | a spec edit, the owner's |
| Nit: "hit h1, h2 appears" | open | cosmetic |

## Passes (this round's scope)

| # | Pass | Result |
| --- | --- | --- |
| 1 | Intent and plan match | pass: test only, plus Progress |
| 2 | Type check | pass, except the owed live check |
| 3 | Behaviour against the spec | pass: B12's "names the repeated ids" is pinned for several ids and for an id repeated 3 times |
| 4 | Tests prove the behaviour | pass: M3b, M10, M13 and M14 killed |
| 5 | Conventions | pass |
| 6 | Numbers in prose | pass: 961 passed, and the mutant claims match |
| 7 | Documentation | pass |
| 8 | Guardrails and hygiene | pass |
| 9 | Repository-specific footguns | pass |
| 10 | Architecture | pass (no src change) |

## Type check

```
type-check: FAIL (intent 15, feature)
  error: A live check is owed and not recorded. Do the steps in intents/15-subtitle-reader-and-synthesiser/review.md → ## Live check, then set live_checked: <date> in intents/15-subtitle-reader-and-synthesiser/metadata.yml.
  note:  21 file(s), 2150 line(s) changed outside intents/.
exit: 1
```

The only error is the owed live check, which is the owner's to clear.

## Findings

None new.

`main` is 10 commits ahead of the branch, all of them intent bookkeeping for
§17 to §20 with no code. That is for `/deliver`'s preconditions.

## Mutants

All ran on the full suite (961 tests), each restored by copy with a SHA-256
check.

| id | target | change | result |
| --- | --- | --- | --- |
| M3b | synthesis.py:112 | `not in repeated` guard removed | **killed** (`test_every_repeated_id_is_named_once_in_the_correction`) |
| M10 | synthesis.py:116 | only the first repeated id named | **killed** (same test) |
| M13 | synthesis.py:113 | `repeated.insert(0, …)`, so the order is reversed | killed (same test) |
| M14 | synthesis.py:112 | collects only one id | killed (same test) |

Survivors: none in scope. M11 (`synthesiser.md:13`, LOW) still stands from
round 5.

## Not checked

- **Real-model behaviour:**
  - whether the strong model lists each programme once;
  - how often a run reaches the B12 fallback;
  - whether the misattributed summary is gone. No test can check that.
- **Typical hit overlap between briefs.**
- **Earlier rounds' mutants** other than M3b and M10. No `src/` line changed
  since round 5.
- **Rounds 4 and 5's Not-checked items still stand.**
- **No second KonMari pass.** The only code since the KonMari is round 5's
  20-line `_once_each` and its tests. The coordinator did not re-run KonMari
  for it.
- **A merge onto the current main** was not tried.

## Live check

- **owed:**
  - rule 1: `cli.py`, `graph.py` and `nodes.py`;
  - rule 3: real model output. Does each programme appear once, with its own
    summary? Plus quotes, §16's fallback in a full run, and the trace.
- **steps:** the check restarts from the NDR and heatwave runs.
  1. In `C:/Users/eric/src/mediathek-assistant-wt/15-subtitle-reader-and-synthesiser`,
     run `set -a && . /c/Users/eric/src/mediathek-assistant/.env && set +a`.
     Both `LANGFUSE_*` keys must be set.
  2. `uv run mediathek research "Welche Dokumentationen über Wärmepumpen hat der NDR?"`
  3. `uv run mediathek research "Wie haben ARD und ZDF in den letzten zwei Jahren über Hitzewellen berichtet?"`
  4. Run step 2 again, so the subtitles come from the cache.
  5. In Langfuse, open these runs' `mediathek-graph` traces.
- **you should see:**
  - **In a `complete` answer:**
    - no title or link in more than one item;
    - each summary describing the programme it stands under (compare it with
      that hit's `why` in the worker blocks).
  - **If a run ends `partial: synthesiser failed: … appears more than once`:**
    report it. The synthesiser span's second request names the ids.
  - **Quotes:** at least one `[hh:mm:ss] "<quote>"` said at that time, one
    passage. Where the hits have no subtitles, the answer says so.
  - **Links:** every link equals one in the worker blocks.
  - **Status:** `complete`, or `partial` only for a stated limit.
  - **Counts:** at most 4 searches per brief, and the honesty line last.
  - **Errors:** no traceback.
  - **In Langfuse:** the `subtitle_reader` spans, then `synthesiser`.
  - **Cost:** a few cents per run.
  - **Known and separate:** a worker gap `hits: Field required` is §20 (the
    worker's thinking uses up its output cap), not this change.

## Verified myself vs. taken on trust

- **Reviewer, ran at 1f2fe12:**
  - `git diff --numstat a25f291..1f2fe12`: two files, additions only;
  - `npm run verify`: exit 0, 961 passed, ruff and mypy clean;
  - `npm run check:intent`: FAIL, with the owed live check as the only error;
  - M3b, M10, M13 and M14, all killed by the new test only;
  - `npm run sdlc:scan -- --sample-due manual --exclude 15`: `sampled: no`;
  - the branch is not pushed, and `git status --short` was clean.
- **Coordinator, re-run at 1f2fe12:**
  - `git diff --stat a25f291..1f2fe12`: 2 files, +28;
  - `npm run verify`: 961 passed;
  - `npm run check:intent`: FAIL, with the owed live check as the only error.
- **Coordinator, re-run of the mutants:** M3b KILLED and M10 KILLED (1 failed,
  960 passed each, by `test_every_repeated_id_is_named_once_in_the_correction`).
  This matches the reviewer's result. `git status --short` was clean.
- **Taken on trust:** round 5's results for the mutants not re-run.


# Round 5 (history)

verdict: rework
tier: reviewed
reviewed-commit: df7e603b87c6ae4900cefc52c6bc7869452940fd
round: 5
sampled: no
run: manual
live-check: owed

**Tier:** Reviewed. It is set by the path `src/mediathek/prompts/synthesiser.md`
and by `review_tier: reviewed`.

**In short:**
- **Why this round.** The owner asked for it ("yes, amend 15 and fix") after
  live-check step 3, where one programme was listed 3 times and another hit's
  summary stood under its link.
- **Scope:** `1e6dd5e..df7e603`, which is the spec amendment 2ccad85 (B10, B12,
  AC4) and the fix df7e603.
- **The fix matches the amendment.** Its tests prove only a single id repeated
  twice, so the verdict is one mechanical rework.

## Passes (this round's scope)

| # | Pass | Result |
| --- | --- | --- |
| 1 | Intent and plan match | pass. Only `_once_each`, its wiring, the prompt sentence and tests changed; the reader, `ask_checked`, nodes.py and state.py are untouched |
| 2 | Type check | pass, except the owed live check |
| 3 | Behaviour against the spec | pass. One `seen` set runs across all groups, and each repeated id is collected once; the problem goes through the existing retry and then the B12 fallback |
| 4 | Tests prove the behaviour | findings (1): M3b and M10 survive |
| 5 | Conventions | pass |
| 6 | Numbers in prose | findings (1): the Progress claim for mutant (3) |
| 7 | Documentation | pass |
| 8 | Guardrails and hygiene | pass |
| 9 | Repository-specific footguns | pass |
| 10 | Architecture | pass. synthesis.py is 308 lines, and state.py is unchanged at 500 |

## Type check

```
> node scripts/check-intent.mjs
type-check: FAIL (intent 15, feature)
  error: A live check is owed and not recorded. Do the steps in intents/15-subtitle-reader-and-synthesiser/review.md → ## Live check, then set live_checked: <date> in intents/15-subtitle-reader-and-synthesiser/metadata.yml.
  note:  21 file(s), 2135 line(s) changed outside intents/.
exit: 1
```

The only error is the owed live check, which is the owner's to clear.

## Findings

- **HIGH** `tests/test_synthesis.py:463-487` against
  `src/mediathek/synthesis.py:113-118`. B12 says the correction "names the
  repeated ids", but every test repeats exactly one id, exactly twice.
  - **M3b survives:** with the `not in repeated` guard dropped, a programme
    listed 3 times (the live case) gives `hit h1, h1 appears …`.
  - **M10 survives:** naming only the first repeated id.
  - Needs rework: add one test whose first draft lists h1 three times (within
    and across groups) and h2 twice, and assert that the correction contains
    exactly `groups: hit h1, h2 appears more than once`.
- **LOW** `plan.md`, the latest Progress entry, mutant (3): it says the guard's
  removal is caught by the correction assertions, but it survives. Needs
  rework: the test above makes the claim true; otherwise, correct it.
- **LOW** `tests/test_synthesis.py:336-344`: removing "; a draft that repeats a
  hit id is rejected" from the prompt survives (M11). The spec only needs "the
  prompt says so", which the pinned phrase does. Worth a look.
- **LOW** `src/mediathek/answering.py:223-241`: the B12 fallback is one group per
  worker result, so a hit that two briefs returned appears twice there. That is
  B12 as written, since the amendment covers drafts only. Worth a look (a spec
  change, the owner's).
- **LOW** `spec.md`: AC3, AC4 and AC5 cite `tests/test_nodes.py`, but the tests
  are in `tests/test_synthesis.py`. This predates the round. Worth a look (a
  spec edit).
- **Carried over:** `answering.py:174,178` (now resolved by the KonMari
  `9b57520`), and the nit at `synthesiser.md:7` (resolved by `3ecb8b2`).
- **Nit:** with several ids, the text reads "hit h1, h2 appears".

## Mutants

All ran on the full suite (960 tests), each restored by copy with a SHA-256
check.

| id | target | change | result |
| --- | --- | --- | --- |
| M1 | synthesis.py:117 | duplicate check never fires | killed (the 3 new tests) |
| M2 | synthesis.py:111-112 | `seen` reset per group | killed (`…across_groups…`) |
| M3a | synthesis.py:118 | id dropped from the text | killed |
| M3b | synthesis.py:113 | `not in repeated` guard removed | **survived** |
| M4 | synthesiser.md:13 | new sentence removed | killed (`test_the_prompts_have_the_rules`) |
| M5 | synthesis.py:261 | wrapper not applied | killed |
| M6 | synthesis.py:115 | `seen.add` removed | killed |
| M7 | synthesis.py:107-108 | early return of schema problems removed | killed |
| M8 | synthesis.py:111-115 | across groups only | killed (`…within_a_group…`) |
| M9 | synthesis.py:111 | first group skipped | killed |
| M10 | synthesis.py:118 | only the first repeated id named | **survived** |
| M11 | synthesiser.md:13 | "; a draft that repeats … rejected" removed | **survived** (LOW) |
| M12 | synthesis.py:112 | first item per group skipped | killed |

## Not checked

- **Real-model behaviour:**
  - whether the strong model follows the new sentence;
  - how often a real run ends in the fallback;
  - whether the misattributed summary is gone. No code can check that a
    summary matches its hit.
- **Typical hit overlap between briefs**, which matters for the fallback's
  repeats.
- **Round 4's Not-checked items still stand.**
- **Earlier rounds' mutants** were not re-run. No other `src/` line changed.

## Live check

- **owed:**
  - rule 1: `cli.py`, `graph.py` and `nodes.py`;
  - rule 3: real model output. Does each programme appear once, with its own
    summary? Plus quotes, §16's fallback in a full run, and the trace.
- **steps:** do these after the rework lands. The check restarts from the NDR
  and heatwave runs.
  1. In `C:/Users/eric/src/mediathek-assistant-wt/15-subtitle-reader-and-synthesiser`,
     run `set -a && . /c/Users/eric/src/mediathek-assistant/.env && set +a`.
     Both `LANGFUSE_*` keys must be set.
  2. `uv run mediathek research "Welche Dokumentationen über Wärmepumpen hat der NDR?"`
  3. `uv run mediathek research "Wie haben ARD und ZDF in den letzten zwei Jahren über Hitzewellen berichtet?"`
  4. Run step 2 again, so the subtitles come from the cache.
  5. In Langfuse, open these runs' `mediathek-graph` traces.
- **you should see:**
  - **In a `complete` answer:**
    - no title or link in more than one item;
    - each summary describing the programme it stands under (compare it with
      that hit's `why` in the worker blocks).
  - **If a run ends `partial: synthesiser failed: … appears more than once`:**
    report it. The synthesiser span's second request carries the correction
    naming the id.
  - **Quotes:** at least one `[hh:mm:ss] "<quote>"` that is said at that time
    and is one passage. Where the hits have no subtitles, the answer says so.
  - **Links:** every link equals one in the worker blocks.
  - **Status:** `complete`, or `partial` only for a stated limit.
  - **Counts:** at most 4 searches per brief, and the honesty line last.
  - **Errors:** no traceback.
  - **In Langfuse:** the `subtitle_reader` spans, then `synthesiser`.
  - **Cost:** a few cents per run.
  - **Known and separate:** a worker gap `hits: Field required` is §20, not this
    change.

## Verified myself vs. taken on trust

- **Reviewer, ran at df7e603:**
  - read `git diff 1e6dd5e..df7e603` (5 files, +97/−6);
  - `npm run verify`: exit 0, 960 passed;
  - `npm run check:intent`: FAIL, with the owed live check as the only error;
  - `npm run sdlc:scan -- --sample-due manual --exclude 15`: `sampled: no`;
  - the 13 mutants above;
  - `git status --short` clean.
- **Coordinator, re-run at df7e603:**
  - `npm run verify`: 960 passed;
  - `npm run check:intent`: FAIL, with the owed live check as the only error.
- **Coordinator, re-run of the mutants:** M3b SURVIVED, M10 SURVIVED and M11
  SURVIVED (960 passed each), with the reviewer's harness
  `scratchpad/m15r5/harness.py`. This matches the reviewer's result.
  `git status --short` was clean afterwards.
- **Taken on trust:** the KonMari commits, checked in round 4's KonMari check.


# Round 4 (history)

verdict: escalate
tier: reviewed
reviewed-commit: ce6b076046bf13990d7916a927bd29b42162cf20
round: 4
sampled: no
run: manual
live-check: owed

**Tier:** Reviewed. The paths set it (`src/mediathek/prompts/**`,
`config.py`, `.env.example`, `scripts/intent-check-lib.mjs`), and so does
`review_tier: reviewed`. Nothing needs rework, so the verdict is escalate:
the owner reads the diff.

**In short:**
- **This was a narrow manual round, the owner's request** ("15 fix and short
  re-review"). It came after the auto run stopped out of rounds.
- **Scope:** `e7a5aa7..ce6b076`, which is the review and stop bookkeeping
  (338294b, 5f11ec2) plus ce6b076.
- **ce6b076 touches no `src/` file.** It adds two tests (37 lines) and a
  Progress entry, and removes nothing.
- **Both of round 3's survivors are killed.**

## Resolution of round 3's findings

| # | Round 3 finding | Resolution (ce6b076) | Checked by |
| --- | --- | --- | --- |
| 1 | MEDIUM: M07b, the `quotes_unsupported` sum (state.py:495) | **Resolved.** `test_graph.py::test_quotes_dropped_by_the_readers_add_up_in_state_and_answer`: three readers each drop one quote, and it asserts `quotes_unsupported == 3` and `answer.unsupported == 3`. | M07b killed |
| 2 | LOW (worth a look): M02, the searches sum (cli.py:367) | **Resolved.** `test_cli.py::test_research_counts_the_fallback_searches_in_the_stats`, with 8 client queries and `searches == 8` (2 briefs × 2 languages × 2 tries). | M02 killed |
| 3 | LOW (worth a look): `state._normal` repeated in answering.py:174,178 | Not done; still worth a look (principle 5). | — |
| nit | `prompts/synthesiser.md:7`, "confidence and gaps" | Not addressed; still a nit. | — |

## Passes (this round's scope)

| # | Pass | Result |
| --- | --- | --- |
| 1 | Intent and plan match | pass |
| 2 | Type check | pass, except the owed live check |
| 3 | Behaviour against the spec | pass: B8's "adds up" is now proven |
| 4 | Tests prove the behaviour | pass |
| 5 | Conventions | pass |
| 6 | Numbers in prose | pass |
| 7 | Documentation | pass |
| 8 | Guardrails and hygiene | pass |
| 9 | Repository-specific footguns | pass |
| 10 | Architecture | one finding, carried over (LOW, worth a look) |

## Type check

```
> node scripts/check-intent.mjs
type-check: FAIL (intent 15, feature)
  error: A live check is owed and not recorded. Do the steps in intents/15-subtitle-reader-and-synthesiser/review.md → ## Live check, then set live_checked: <date> in intents/15-subtitle-reader-and-synthesiser/metadata.yml.
  note:  21 file(s), 2071 line(s) changed outside intents/.
exit: 1
```

The only error is the owed live check. It is the owner's to clear.

## Findings

- **LOW** `src/mediathek/answering.py:174,178` (carried over). This repeats
  `state._normal` (state.py:126). Worth a look.

Nits: `prompts/synthesiser.md:7`. The gaps are in the separate `Gaps:` block,
not in each worker block.

Nothing needs rework or a decision.

## Mutants

All ran against the full suite (957 tests), from
`scratchpad/m15r3/muts_r3.json`. Each was backed up and restored by copy and
checked by SHA-256.

| id | target | change | result |
| --- | --- | --- | --- |
| M07b | state.py:495 | reducer keeps the larger, not the sum | **killed** (`test_quotes_dropped_by_the_readers_add_up_in_state_and_answer`) |
| M02 | cli.py:367 | searches capped at 2 per worker | **killed** (`test_research_counts_the_fallback_searches_in_the_stats`) |
| R01 | synthesis.py:275 | `single_verified` bypassed | killed |
| R03 | answering.py:177 | 1 s tolerance removed | killed |
| R13 | answering.py:183 | dropped count always 0 | killed |
| R14 | synthesis.py:285 | `spliced` not added | killed |
| M06 | state.py:475 | `merge_ordered` doesn't sort | killed |

Survivors: none.

## Not checked

- **Real-model behaviour:** the reader on real German subtitles; the
  synthesiser's grouping and its open questions; injection resistance; and
  whether the strong model quotes exactly enough for `single_verified` to keep
  the quotes.
- **The spec's token estimates.**
- **The Langfuse trace shape.**
- **Real subtitle fetches** with five readers at once.
- **Real fallback searches in a full research run.** They were checked with a
  fake client only.
- **Round 3's other mutants** were not re-run, since no `src/` file changed.
- **The suite on a merge with main's latest commits.** Those commits are
  intent bookkeeping for §19 and touch no code.

## Live check

- **owed:**
  - rule 1: `cli.py`, `graph.py` and `nodes.py`;
  - rule 3: real model output, the quote check against a real synthesiser
    draft, §16's fallback in a full run, and the trace.
- **steps:**
  1. In `C:/Users/eric/src/mediathek-assistant-wt/15-subtitle-reader-and-synthesiser`,
     run `set -a && . /c/Users/eric/src/mediathek-assistant/.env && set +a`.
     Both `LANGFUSE_*` keys must be set.
  2. `uv run mediathek research "Welche Dokumentationen über Wärmepumpen hat der NDR?"`
  3. `uv run mediathek research "Wie haben ARD und ZDF in den letzten zwei Jahren über Hitzewellen berichtet?"`
  4. Run step 2 again, so the subtitles come from the cache.
  5. In Langfuse, open these runs' `mediathek-graph` traces.
- **you should see:**
  - the plan, the `Worker n:` blocks and `Reader gaps:` (if any), then
    `Answer:` with `## <label>` groups;
  - at least one `  [hh:mm:ss] "<quote>"` line whose words are said or shown
    at that time (within a second or so), and that is one passage, not two
    joined. If no run shows a quote while `unsupported claims dropped` is
    high, report that instead;
  - every `https://` link in the answer equal to one in the worker blocks;
  - `complete`, or `partial: <reason>` only for a stated limit;
  - at most 4 searches per brief, 3 to 5 `subtitle reads`, and the honesty
    line last;
  - no traceback and no sampling-parameter `ValueError`;
  - in Langfuse, overlapping `subtitle_reader` spans, then `synthesiser`, with
    the framed `Gaps:`;
  - a few cents per run.

## Verified myself vs. taken on trust

- **Reviewer, ran at ce6b076:**
  - `git diff e7a5aa7..ce6b076`: no `src/` change, and nothing removed except
    the metadata's empty `auto_stopped:`.
  - `npm run verify`: exit 0, 957 passed.
  - `npm run check:intent`: exit 1, whose only error is the owed live check.
  - `npm run sdlc:scan -- --sample-due manual --exclude 15`: `sample-due
    manual: nth attested manual change = 1, every 5, sampled: no`.
  - The seven mutants on the full suite.
  - The branch is not pushed, and `git status --short` was clean.
- **Coordinator, re-run at ce6b076:**
  - `npm run verify`: 957 passed.
  - `npm run check:intent`: FAIL, with the owed live check as the only error.
- **Coordinator, re-run of the mutants:** all 7 killed, each by the test the
  reviewer names or one of them: M07b, M02, R01, R03, R13, R14 and M06.
  They match. `git status --short` was clean afterwards.
- **Taken on trust:** round 3's results for the mutants not re-run here, and
  round 3's rebase analysis.


## KonMari check

The tidy-up ran from base `9f01c12`. Its outcome is `kept`, and its record is
`konmari.md` (`d670ecc`). There are four tidy-up commits:
- `9b57520`: `single_verified` reuses `state._normal`;
- `82b7242`: `synthesis.py` reuses `baseline._line`;
- `a68d44d`: one `_checker` replaces `_reply_problems` and `_draft_problems`;
- `3ecb8b2`: `prompts/synthesiser.md:7` no longer says the gaps are in each
  worker block.

No ceiling changed, because `scripts/size-baseline.json` is `{}`.

- **Coordinator, re-run:**
  - `npm run verify`: exit 0, 957 passed (the same as the review), ruff `All
    checks passed!` (0 warnings).
  - `npm run check:intent`: FAIL, with the owed live check as the only error,
    as before.
  - Line counts: `state.py` 500, `cli.py` 499, `synthesis.py` 283.
    `git status --short` is clean.
- **Coordinator, re-run of the mutants on the changed files** (each on the
  full suite, restored by copy):
  - **The review's killed mutants, still killed:** R01, R03, R04, R10, R13 and
    R14.
  - **R02, R09 and R08 re-applied to the tidied lines** as K1, K2 and K3: all
    killed.
  - **K4 (the checker skips validation):** killed.
  - **K5 (the "no tool call" text loses the tool name) and K6 (the reader
    names the synthesiser's tool):** survived. No test pins that correction
    wording, and none did before the tidy-up (`git grep "carried no"` at
    `9f01c12` finds only the planner's). The text is byte-identical to the
    base, so this is an old gap, not a change. Worth a look: assert the
    reader's and the synthesiser's correction message.
- **The reviewer's read of `9f01c12..HEAD`:**
  - It stays within reach: yes.
  - Behaviour changed: no. `_normal`, `_line` and the `_checker` texts are
    identical to what they replace.
  - Test assertions or cases changed: no (`git diff -- tests` is empty).
  - Dependency or lint suppression added: no.
  - The layer rules hold: answering → state is core to core, and synthesis →
    baseline is agents to agents.
  - `konmari.md` is in its own commit, with `outcome: kept` on its own line:
    yes.

# Round 3 (history)

verdict: rework
tier: reviewed
reviewed-commit: e7a5aa7fb8b19502951f926afeab7cad0540ed99
round: 3
sampled: no
run: auto
live-check: owed

**Tier:** Reviewed. The paths set it (`src/mediathek/prompts/**`,
`config.py`, `.env.example`, `scripts/intent-check-lib.mjs`), and so does
`review_tier: reviewed`.

**In short:**
- **Round 2:** all five survivors (R02, R03, R04, R09, R10) are now killed,
  and R01, R13, R14 and R15 are still killed.
- **The rebase onto §16 is clean:**
  - `git range-diff` shows all 12 of §15's patches identical;
  - §16's tests pass;
  - an offline probe of the whole graph shows §16's fallback feeding the
    readers and the synthesiser.
- **One new survivor, M07b, needs a mechanical rework.** This is round 3, the
  last round an auto run allows.

## Resolution of round 2's findings

| # | Round 2 finding | Resolution (e936469) | Checked by |
| --- | --- | --- | --- |
| 1 | HIGH: R03, the 1 s rule | **Resolved.** `test_a_quote_at_the_start_of_a_neighbouring_verified_quote_is_dropped` | R03 killed |
| 2 | MEDIUM: R02, containment | **Resolved.** `test_a_strict_part_of_one_verified_quote_is_kept` | R02 killed |
| 3 | LOW: R04, `<=` | **Resolved.** `test_a_quote_exactly_one_second_off_is_kept` | R04 killed |
| 4 | LOW: R09 and R10 | **Resolved.** `test_whitespace_in_the_verified_quote_is_ignored` and `test_a_verified_quote_of_another_hit_does_not_back_a_draft_quote` | R09 and R10 killed |
| 5 | LOW (worth a look): `state._normal` repeated | Not done; still worth a look | — |
| nit | The `_synthesiser_message` docstring | **Done** (synthesis.py:201) | — |

**Assertions weakened in e936469:** none. It adds 44 test lines and changes
one docstring line.

## Passes

| # | Pass | Result |
| --- | --- | --- |
| 1 | Intent and plan match | pass |
| 2 | Type check | pass, except the owed live check |
| 3 | Behaviour against the spec | pass, but B8's "adds up" is unproven (pass 4) |
| 4 | Tests prove the behaviour | findings (1) |
| 5 | Conventions | pass |
| 6 | Numbers in prose | pass |
| 7 | Documentation | pass |
| 8 | Guardrails and hygiene | pass |
| 9 | Repository-specific footguns | pass |
| 10 | Architecture | findings (1, worth a look; carried over) |

## Type check

```
> mediathek-assistant@0.0.0 check:intent
> node scripts/check-intent.mjs

type-check: FAIL (intent 15, feature)
  error: A live check is owed and not recorded. Do the steps in intents/15-subtitle-reader-and-synthesiser/review.md → ## Live check, then set live_checked: <date> in intents/15-subtitle-reader-and-synthesiser/metadata.yml.
  note:  21 file(s), 2034 line(s) changed outside intents/.
exit: 1
```

The only error is the owed live check. It is the owner's to clear.

## The rebase onto §16

- **The patches:** `git range-diff 895657a..46b7f6e main..ab88954` shows all
  12 as `=`.
- **`nodes.py`:** §15 only appends `ask_checked` (nodes.py:311-352). §16's
  worker (nodes.py:220-308) is untouched.
- **`state.py`:** §16's `le=4` is intact (state.py:378), and the file is
  exactly 500 lines.
- **The offline probe** (`scratchpad/m15r3/fallback_probe.py`):
  - each worker searched 4 times;
  - a hit that only the broader search found was read, verified and cited;
  - the stats were `searches: 8, subtitle_reads: 1`;
  - a failed fallback's gap reached the synthesiser inside
    `<tool_result tool="gaps">`.
- **Main has moved again:** `a4afd9e` (a tagger revert), then §19's intent
  commits. None of them touches `src/` or `tests/`.

## Findings

- **MEDIUM** `src/mediathek/state.py:495` (`quotes_unsupported:
  Annotated[int, operator.add]`). **M07b survives:** with the reducer changed
  to keep the larger value instead of the sum, all 955 tests pass.
  - **The spec:** B8 says "`quotes_unsupported` adds up".
  - **Reproduced offline** (`scratchpad/m15r3/sum_probe.py`): three readers,
    each with one quote at 99 s that is in no cue. At HEAD, 3 and 3; under
    M07b, 1 and 1. The user's "N unsupported claims dropped" would undercount.
  - **Why the tests miss it:** no test has two or more readers drop quotes.

  Needs rework: a test in `tests/test_graph.py` using `run_reading(ReadingClient(),
  reader=KeyedChatModel(...))`, where each of three readers replies with one
  quote (`start_s` 99.0) that matches no cue. Assert
  `final.quotes_unsupported == 3` and `final.answer.unsupported == 3`.
- **LOW** `src/mediathek/cli.py:367` (`"searches": sum(...)`, §9's line).
  **M02 survives:** capping each worker's count at 2 passes. No `research`
  test has a fallback, so §16's extra searches are never seen on the stats
  line. The probe shows the code is correct. Worth a look: a `research` test
  with zero hits for the first terms, expecting `… 6 searches …`.
- **LOW** `src/mediathek/answering.py:174,178` (carried over). This repeats
  `state._normal` (principle 5). Worth a look.

Nits:
- `prompts/synthesiser.md:7` says each worker block carries "the worker's
  confidence and gaps"; the gaps are in the separate `Gaps:` block.
- R11 stays equivalent.

## Mutants

All ran against the full suite (955 tests). Each was backed up and restored by
copy and checked by SHA-256. The definitions are in
`scratchpad/m15r3/muts_r3.json`.

| id | target | change | result |
| --- | --- | --- | --- |
| R01 | synthesis.py:275 | `single_verified` bypassed | killed |
| R02 | answering.py:178 | containment → equality | killed |
| R03 | answering.py:177 | 1 s tolerance removed | killed |
| R04 | answering.py:177 | `<=` → `<` | killed |
| R09 | answering.py:178 | verified whitespace not normalised | killed |
| R10 | answering.py:176 | `hit_id` match removed | killed |
| R13 | answering.py:183 | dropped count always 0 | killed |
| R14 | synthesis.py:285 | `spliced` not added | killed |
| R15 | synthesis.py:228 | gaps unframed | killed |
| M01 | answering.py:190 | worker gaps left out of the synthesiser's gaps | killed |
| M02 | cli.py:367 | searches capped at 2 per worker | **survived** (LOW) |
| M03 | nodes.py:332 | `ask_checked` stops counting the call | killed |
| M04 | nodes.py:337 | `ask_checked` stops counting usage | killed |
| M05 | nodes.py:350 | `ask_checked` sends no correction | killed |
| M06 | state.py:475 | `merge_ordered` doesn't sort | killed |
| M07 | state.py:495 | reducer `max` (builtin) | killed, only by a `ValueError` at graph build |
| M07b | state.py:495 | reducer keeps the larger, not the sum | **survived** (MEDIUM) |
| M08 | graph.py:90 | `search_worker` → END | killed |
| M09 | answering.py:201 | `subtitle_reads` ignores budget stops | killed |
| M10 | synthesis.py:147 | reader's budget check removed | killed |
| M11 | graph.py:54 | reader gets brief 1's goal | killed |

**After the rework:** M07b must die. R01, R03, R13, R14 and M06 must stay
killed.

## Not checked

- **Real-model behaviour:** the reader on real German subtitles; the
  synthesiser's grouping and its open questions; injection resistance; and
  whether the strong model quotes exactly enough for `single_verified` to keep
  the quotes.
- **The spec's token estimates.**
- **The Langfuse trace shape.**
- **Real subtitle fetches** with five readers at once.
- **Real fallback searches inside a full research run.** They were checked
  offline only.
- **Earlier killed mutants** were not re-run. The range-diff shows their code
  unchanged.
- **The suite on a merge with main's latest commits.** Those commits touch no
  code.

## Live check

- **owed:**
  - rule 1: `cli.py`, `graph.py` and `nodes.py`;
  - rule 3: real model output, the quote check against a real synthesiser
    draft, §16's fallback in a full run, and the trace.
- **steps:**
  1. In `C:/Users/eric/src/mediathek-assistant-wt/15-subtitle-reader-and-synthesiser`,
     run `set -a && . /c/Users/eric/src/mediathek-assistant/.env && set +a`.
     Both `LANGFUSE_*` keys must be set.
  2. `uv run mediathek research "Welche Dokumentationen über Wärmepumpen hat der NDR?"`
  3. `uv run mediathek research "Wie haben ARD und ZDF in den letzten zwei Jahren über Hitzewellen berichtet?"`
  4. Run step 2 again, so the subtitles come from the cache.
  5. In Langfuse, open these runs' `mediathek-graph` traces.
- **you should see:**
  - the plan, the `Worker n:` blocks and `Reader gaps:` (if any), then
    `Answer:` with `## <label>` groups;
  - at least one `  [hh:mm:ss] "<quote>"` line whose words are said or shown
    at that time (within a second or so), and that is one passage, not two
    joined. If no run shows a quote while `unsupported claims dropped` is
    high, report that instead;
  - every `https://` link in the answer equal to one in the worker blocks;
  - `complete`, or `partial: <reason>` only for a stated limit;
  - at most 4 searches per brief, 3 to 5 `subtitle reads`, and the honesty
    line last;
  - no traceback and no sampling-parameter `ValueError`;
  - in Langfuse, overlapping `subtitle_reader` spans, then `synthesiser`, with
    the framed `Gaps:`;
  - a few cents per run.

## Verified myself vs. taken on trust

- **Reviewer, ran at e7a5aa7:**
  - `npm run verify`: exit 0. 955 passed, ruff clean, 154 files formatted,
    mypy clean (43 files).
  - `npm run check:intent`: exit 1, whose only error is the owed live check.
  - `npm run sdlc:scan -- --sample-due auto --exclude 15`: `sample-due auto:
    nth attested auto change = 4, every 3, sampled: no`.
  - `git range-diff` of the rebase, and the `src/` diff read.
  - Offline probes `fallback_probe.py` and `sum_probe.py`.
  - 21 mutants on the full suite.
  - `git status --short` clean, and the branch is not pushed.
- **Coordinator, re-run:**
  - `npm run verify`: 955 passed.
  - `npm run check:intent`: FAIL, with the owed live check as the only error.
- **Coordinator, re-run of the mutants:** 12 mutants on the full suite, each
  restored by copy with a byte check.
  - **Killed (10):** R01, R02, R03, R04, R09, R10, R13, R14, R15 and M06.
  - **Survived (2):** M02 and M07b, with 955 passed each.

  Every result matches the reviewer. `git status --short` was clean
  afterwards.
- **Taken on trust:**
  - the implementer's "no conflicts" during the rebase (consistent with the
    range-diff);
  - "950 passed right after the rebase";
  - the reviewer's M01, M03–M05 and M07–M11.


# Round 2 (history)

verdict: rework
tier: reviewed
reviewed-commit: 46b7f6e5c161548ec016d29789e6967711ae0bd9
round: 2
sampled: no
run: auto
live-check: owed

**Tier:** Reviewed. All three inputs set it:
- **the paths:** `src/mediathek/prompts/**`, `config.py`, `.env.example` and
  `scripts/intent-check-lib.mjs`;
- **the metadata:** `review_tier: reviewed`;
- **the findings:** there is a HIGH finding.

**In short:** round 1's 8 survivors and the splice mutant are all killed. The
new quote check, `single_verified`, has 5 real survivors, and one of them (R03)
lets a quote through with the wrong time stamp. All 5 can be fixed
mechanically.

## Resolution of round 1's findings

| # | Round 1 finding | Resolution (6be208c, 90a44a2) | Checked by |
| --- | --- | --- | --- |
| 1 | HIGH: splice of two verified quotes | **Resolved.** `answering.single_verified` (answering.py:168-183) runs before `build_answer` (synthesis.py:275), and the dropped count is added to `unsupported` (:285). | R01 killed. Five mutants inside `single_verified` survive (new findings). |
| 2 | HIGH: Y06, programme framing | **Resolved.** The test asserts that `Titel h1` and `why h1` appear only inside the frame. | Y06 killed |
| 3 | MEDIUM: G05 / C09, the reader model's wiring | **Resolved.** The readers get their own `KeyedChatModel` in `test_graph.py` and `test_cli.py`. | G05 killed, including by `test_one_reader_per_listed_hit_and_the_quotes_keep_reading_order`; C09 killed |
| 4 | MEDIUM: Y04, synthesiser `max_tokens` | **Resolved** with 2048. The 4096 default stays pinned in `test_config.py:167`. | Y04 killed |
| 5 | MEDIUM: G02, the question sent to readers | **Resolved.** The reader keys include the question and the goal. | G02 killed, including by the graph test |
| 6 | MEDIUM: C05, reader gaps `_clean`ed | **Resolved.** `test_research_prints_reader_gaps_without_terminal_controls` | C05 killed |
| 7 | MEDIUM: third retry loop | **Closed by the owner's decision "1A".** Accepted as built; the follow-up is §18. | — |
| 8 | LOW: B3, gap length | **Closed by the owner's decision "2A".** B3 amended (90a44a2); the code already matches. | — |
| 9 | LOW: A09, `cue_line` whitespace | **Resolved.** | A09 killed |
| 10 | LOW: C01, `reader_hits` | **Resolved.** | C01 killed |
| 11 | LOW: the Progress count | **Resolved:** 847 / 915 / 68. The branch now collects 919. | — |
| 12 | LOW (worth a look): `Gaps:` unframed | **Done:** `wrap_result("gaps", …)`. | R15 killed |
| 13 | LOW (worth a look): private `_matching_cue` import, duplicated `baseline._line` | Not done; Progress records why. Still worth a look. | — |

## Passes

| # | Pass | Result |
| --- | --- | --- |
| 1 | Intent and plan match | pass |
| 2 | Type check | pass, except the owed live check |
| 3 | Behaviour against the spec | pass |
| 4 | Tests prove the behaviour | findings (4) |
| 5 | Conventions | pass |
| 6 | Numbers in prose | pass |
| 7 | Documentation | pass |
| 8 | Guardrails and hygiene | pass |
| 9 | Repository-specific footguns | pass |
| 10 | Architecture | findings (1, worth a look) |

## Type check

```
> mediathek-assistant@0.0.0 check:intent
> node scripts/check-intent.mjs

type-check: FAIL (intent 15, feature)
  error: A live check is owed and not recorded. Do the steps in intents/15-subtitle-reader-and-synthesiser/review.md → ## Live check, then set live_checked: <date> in intents/15-subtitle-reader-and-synthesiser/metadata.yml.
  note:  21 file(s), 1990 line(s) changed outside intents/.
exit: 1
```

The only error is the owed live check. It is the owner's to clear.

## Findings

- **HIGH** `src/mediathek/answering.py:177` (the 1 s rule in `single_verified`).
  **R03 survives: with the rule removed, the full suite passes.** The rule is
  not redundant.
  - **Reproduced:** verified quotes `h1 [10 s] "Guten Abend."` and `h1 [600 s]
    "Die Regierung lehnt jede Verantwortung ab."`, with the draft `{h1, 10,
    "Die Regierung lehnt jede Verantwortung ab."}`. `build_answer` alone keeps
    it at 10 s. `single_verified` drops it and counts it.
  - **Impact:** a regression would show real words at a time when they were
    not said.

  Needs rework: a test in `tests/test_synthesis.py` with exactly that setup,
  expecting no quote and `unsupported == 1`.
- **MEDIUM** `answering.py:178` (`wanted in …`). **R02 survives:** containment
  changed to equality passes. Nothing keeps a draft that is a strict part of a
  verified quote. Needs rework: a draft `{h1, 600, "jede Verantwortung"}`
  against a longer verified quote, asserted kept.
- **LOW** `answering.py:177` (`<=`). **R04 survives:** `<` passes. Here the
  boundary at exactly 1.0 s isn't pinned, while `state._matching_cue` accepts
  1.0 s. Needs rework: a draft exactly 1.0 s off a verified quote's start,
  expected kept.
- **LOW** `answering.py:176,178`. **R09 and R10 survive.**
  - R09: the verified side's whitespace isn't normalised.
  - R10: the `hit_id` match is removed.

  Needs rework:
  - for R09, a verified quote `"Die  Regierung\nlehnt"` and the draft `"Die
    Regierung lehnt"`, expected kept;
  - for R10, h1 verified `"A B"` at 10 s, h2 verified `"A"` at 10 s and `"B"`
    at 600 s, and the draft `{h2, 10, "A B"}`, expected dropped and counted.
- **LOW** `answering.py:174,178`. `" ".join(x.split()).casefold()` is
  `state._normal` verbatim (principle 5). Worth a look, together with round
  1's item 13.

Nits:
- The `_synthesiser_message` docstring (synthesis.py:203-204) still says only
  film-list and subtitle text is framed.
- R11 (the empty-text guard removed) survives but is equivalent: the total is
  the same.

**Assertions weakened in 6be208c:** none. The two removed assert lines were
replaced by stronger ones.

## Mutants

All 24 ran against the full suite (919 tests), each backed up and restored by
copy with a byte check. The definitions are in
`scratchpad/m15r2/muts_r2.json`.

**Killed:**
- **round 1's survivors:** A09, Y04, Y06, G02, G05, C01, C05 and C09;
- **the rework's mutants:** R01, R05, R06, R07, R08, R12, R13, R14, R15 and
  R16.

| id | target | change | result |
| --- | --- | --- | --- |
| R02 | answering.py:178 | containment → equality | **survived** |
| R03 | answering.py:177 | 1 s tolerance removed | **survived** (real: the HIGH finding) |
| R04 | answering.py:177 | `<=` → `<` | **survived** |
| R09 | answering.py:178 | verified whitespace not normalised | **survived** |
| R10 | answering.py:176 | `hit_id` match removed | **survived** |
| R11 | answering.py:175 | empty-text guard removed | survived, **equivalent** |

**After the rework:**
- must die: R02, R03, R04, R09 and R10;
- must stay killed: R01, R13, R14 and R15.

## Not checked

- **Real-model behaviour:**
  - whether the reader picks relevant quotes from real German subtitles;
  - whether the synthesiser groups well and turns the framed gaps into open
    questions;
  - whether either model resists the AC8 injection;
  - whether the strong model quotes verified quotes exactly enough for
    `single_verified` to keep them. A slight paraphrase loses the quote, and
    this only shows live.
- **The spec's token estimates.**
- **The Langfuse trace shape.** Only the offline nesting is tested.
- **Real subtitle fetches** with five readers at once.
- **Round 1's 98 killed mutants,** which weren't re-run because the rework
  touched only `single_verified`, its call site and the gaps frame.
- **The rebase onto main.** Main has moved: §16 is merged (`a258537`) and
  touches `nodes.py`, `search.py`, `state.py` and `planner.md`. The rebase
  wasn't tried.

## Live check

- **owed:**
  - rule 1: `cli.py`, `graph.py` and `nodes.py`;
  - rule 3: model output on real subtitles, the quote check against a real
    synthesiser draft, and the trace.
- **steps:**
  1. In `C:/Users/eric/src/mediathek-assistant-wt/15-subtitle-reader-and-synthesiser`,
     run `set -a && . /c/Users/eric/src/mediathek-assistant/.env && set +a`.
     Both `LANGFUSE_*` keys must be set.
  2. `uv run mediathek research "Welche Dokumentationen über Wärmepumpen hat der NDR?"`
  3. `uv run mediathek research "Wie haben ARD und ZDF in den letzten zwei Jahren über Hitzewellen berichtet?"`
  4. Run step 2 again, so the subtitles come from the cache.
  5. In Langfuse, open these runs' `mediathek-graph` traces.
- **you should see:**
  - the plan, the `Worker n:` blocks and `Reader gaps:` (if any), then
    `Answer:` with `## <label>` groups;
  - at least one `  [hh:mm:ss] "<quote>"` line. Open that programme at that
    time and confirm the words are said or shown there (within a second or
    so), and that the quote is one passage, not two joined. If no run shows a
    quote while `unsupported claims dropped` is high, the quote check may be
    too strict: report that rather than recording the check;
  - every `https://` link in the answer equal to one in the worker blocks;
  - `complete`, or `partial: <reason>` only for a stated limit;
  - 3 to 5 `subtitle reads` on the stats line, and the honesty line last;
  - no traceback and no sampling-parameter `ValueError`;
  - in Langfuse, overlapping `subtitle_reader` spans with `synthesiser` after
    them, and the synthesiser's `Gaps:` inside `<tool_result tool="gaps">`;
  - a few cents per run.

## Verified myself vs. taken on trust

- **Reviewer, ran at 46b7f6e:**
  - `npm run verify`: exit 0, 919 passed, ruff and format clean (147 files),
    mypy clean (43 files).
  - `npm run check:intent`: exit 1, whose only error is the owed live check.
  - `npm run sdlc:scan -- --sample-due auto --exclude 15`: `sample-due auto:
    nth attested auto change = 4, every 3, sampled: no`.
  - `git diff dea1968..HEAD` read in full.
  - 24 mutants on the full suite.
  - R03 reproduced offline (`scratchpad/m15r2/probe/mistimed.py`).
    `build_answer` alone gave `[(10.0, 'Die Regierung lehnt jede Verantwortung
    ab.'), (600.0, 'lehnt jede Verantwortung')] 0`, and with `single_verified`,
    `[(600.0, 'lehnt jede Verantwortung')] 1`.
  - `state.py` 500 lines and `cli.py` 499. `sha256sum -c` OK, and
    `git status --short` clean.
- **Coordinator, re-run:**
  - `npm run verify`: 919 passed.
  - `npm run check:intent`: FAIL, with the owed live check as the only error.
- **Coordinator, re-run of the mutants:** 18 mutants on the full suite, each
  restored by copy with a byte check.
  - **Killed (13):** A09, Y04, Y06, G02, G05, C01, C05 and C09 (round 1's
    survivors), and R01, R13, R14 and R15.
  - **Survived (6):** R02, R03, R04, R09, R10 and R11, each with 919 passed.

  Every result matches the reviewer's. `git status --short` was clean
  afterwards.
- **Taken on trust:** round 1's 98 killed mutants, and the reviewer's R05–R08,
  R12 and R16.


# Round 1 (history)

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
