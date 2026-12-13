<!-- generated-by: mediathek-assistant/review@0.3.0 -->
# §16 review — The planner's search terms find almost nothing (every word must match)

verdict: rework
tier: reviewed
reviewed-commit: ac4abdf0eacb5d4339571ea8daf523ce60642698
round: 1
sampled: no
run: auto
live-check: owed

**Tier:** Reviewed, set by the path table: the diff touches
`src/mediathek/prompts/planner.md`. `review_tier: reviewed` in metadata.yml
agrees.

## Passes

| # | Pass | Result |
| --- | --- | --- |
| 1 | Intent and plan match | findings (1): the `state.py` cap change is outside the plan (Worth a look) |
| 2 | Type check | pass |
| 3 | Behaviour against the intent's reproduction | pass |
| 4 | Tests prove the behaviour | findings (4) |
| 5 | Conventions (CLAUDE.md) | pass |
| 6 | Numbers in prose | findings (1) |
| 7 | Documentation | pass |
| 8 | Guardrails and hygiene | pass |
| 9 | Repo-specific footguns | pass. No model or sampling settings are touched, and the plan's line citations match main at `790881e`. |
| 10 | Architecture | pass |

## Type check

```
> node scripts/check-intent.mjs
type-check: PASS (intent 16, fix)
  note:  7 file(s), 236 line(s) changed outside intents/.
exit 0
```

## Findings

- **HIGH** `src/mediathek/nodes.py:262-265` and `tests/test_nodes.py`
  (`test_a_fallback_that_finds_nothing_too_is_not_retried_again`). No test
  proves the intent's bound of at most one extra search per query.
  - Mutant N8 survives the full suite. In it, a retry that finds nothing is
    broadened and searched a second time.
  - The test can't catch that. Its terms are `Bienensterben Dokumentation`,
    whose retry `Bienensterben` has no broader form.
  - The `le=4` cap doesn't catch it either: one language gives 3 searches,
    which is under the cap.

  Needs rework: in that test or a new one, use terms that broaden in two
  steps, for example `AndSearcher(())` with `bee_task("Leuchtturm
  Dokumentation Nordsee")`. Assert that the client saw exactly `["Leuchtturm
  Dokumentation Nordsee", "Leuchtturm Nordsee"]` and that `searches == 2`.
- **MEDIUM** `tests/test_search.py:331-348` (`test_broader_terms`). The case,
  punctuation and English format-word cases can't fail. Each format word comes
  second in a two-word string, so if it isn't dropped, the "nothing dropped,
  keep the first word" step gives the same answer. These mutants survive:
  - S2: `"doku"` removed from FORMAT_WORDS (`search.py:22`);
  - S3: `"documentary"` removed (`search.py:24`);
  - S10: `.strip(_PUNCTUATION)` removed (`search.py:38`);
  - S11: the comma removed from `_PUNCTUATION` (`search.py:28`).

  The plan names the punctuation-strip mutant as one the `DOKU,` case kills.
  Needs rework: make these cases three words, with the format word not last.
  For example `("Bienensterben DOKU, Imker", "Bienensterben Imker")` and
  `("lighthouse documentary Heligoland", "lighthouse Heligoland")`. S2, S3,
  S10 and S11 must then be killed.
- **LOW** `tests/test_nodes.py` (`test_a_query_with_hits_gets_no_fallback`).
  This test can't detect a fallback that fires on every search, because its
  terms `Bienensterben` have no broader form. N1 and N2 are killed only by the
  CLI test `test_research_prints_the_plan_the_workers_the_stats_and_the_honesty_line`,
  whose fixture raises KeyError on unknown terms. Worth a look: give it
  two-word terms that get hits, such as `bee_task("Bienensterben Folge")`, and
  assert one query.
- **LOW** `src/mediathek/search.py:19-27`. Most FORMAT_WORDS entries aren't
  pinned: S5 (`magazin`), S6 (`sendung`), S7 (`series`) and S8 (`film`)
  survive. Worth a look: one parametrised case per word family, or an equality
  check against the plan's list.
- **LOW** `src/mediathek/prompts/planner.md:17`. Two new prompt sentences
  aren't pinned:
  - P5 drops "A format the question asks for belongs in `goal` and
    `expected`."
  - P6 drops "the subject first", which the fallback's keep-the-first-two rule
    relies on.

  Both survive. Worth a look: add "the subject first" to
  `test_the_prompt_teaches_short_terms_without_format_words`.
- **LOW** `intents/16-planner-terms-find-nothing/plan.md` (Progress, "Tests:"
  line). The entry says "870 passed (was 856 on main plus 14 net new here)".
  The branch adds 23 test cases and removes none, so main had 847. Needs
  rework: correct it to "847 on main plus 23 new". The line is below the
  Progress marker, so it's the implementer's to edit.
- **LOW** `src/mediathek/state.py:376-378`, a deviation from the plan, which
  said `state.py` "gets nothing new". `WorkerResult.searches` was raised from
  `le=2` to `le=4`.
  - **Correct:** the intent's bound (two languages, each with at most one
    fallback) is exactly 4.
  - **Necessary:** with `le=2`, a two-language brief where both queries fall
    back raises ValidationError. T1 and T2 are killed; T3 is killed by the new
    test in `test_state.py`.
  - **Disclosed:** the Progress entry records it.
  - **Within scope:** it isn't the `Plan`/`SearchBrief` shape the intent
    protects, and the file stays under 500 lines (489 → 491).

  Worth a look; no rework. Nit: ruff-format puts the default `0` and its
  comment inside parentheses. A comment above the field would read better.

## Mutants (full suite each)

| # | file:line | change | result | killing test |
| --- | --- | --- | --- | --- |
| S1 | search.py:21 | drop `"dokumentation"` | killed | test_search::test_broader_terms[Leuchtturm Dokumentation Nordsee Ostsee] |
| S2 | search.py:21 | drop `"doku"` | **survived** | (MEDIUM) |
| S3 | search.py:24 | drop `"documentary"` | **survived** | (MEDIUM) |
| S4 | search.py:22 | drop `"reportage"` | killed | test_broader_terms[Dokumentation Reportage] |
| S5 | search.py:22 | drop `"magazin"` | **survived** | (LOW) |
| S6 | search.py:22 | drop `"sendung"` | **survived** | (LOW) |
| S7 | search.py:25 | drop `"series"` | **survived** | (LOW) |
| S8 | search.py:23 | drop `"film"` | **survived** | (LOW) |
| S9 | search.py:38 | no `casefold()` | killed | test_broader_terms[Leuchtturm…] |
| S10 | search.py:38 | no `.strip(_PUNCTUATION)` | **survived** | (MEDIUM) |
| S11 | search.py:28 | comma removed from `_PUNCTUATION` | **survived** | (MEDIUM) |
| S12 | search.py:38 | `not in` → `in` | killed | test_nodes::test_a_query_with_no_hits_is_retried_once_with_broader_terms |
| S13 | search.py:39 | `[:2]` → `[:3]` | killed | test_broader_terms[Leuchtturm…] |
| S14 | search.py:39 | `[:2]` → `[:1]` | killed | test_broader_terms[Leuchtturm…] |
| S15 | search.py:40 | `len(words) == 2` → `== 3` | killed | test_broader_terms[Leuchtturm Nordsee] |
| S16 | search.py:41 | first-word step removed | killed | test_broader_terms[Leuchtturm…] |
| S17 | search.py:42 | drop `not broader or` | killed | test_broader_terms[Dokumentation…] |
| S18 | search.py:42 | drop `or broader == words` | killed | test_nodes::test_a_single_word_query_has_no_fallback |
| S19 | search.py:44 | join reversed | killed | test_broader_terms[Leuchtturm…] |
| S20 | search.py:41 | `words[:1]` → `words[1:]` | killed | test_broader_terms[Leuchtturm…] |
| N1 | nodes.py:263 | fallback even with hits | killed | test_cli::test_research_prints_the_plan_the_workers_the_stats_and_the_honesty_line |
| N2 | nodes.py:263 | `found.hits` (inverted) | killed | same |
| N3 | nodes.py:266 | retry result not appended | killed | test_a_query_with_no_hits_is_retried_once_with_broader_terms |
| N4 | nodes.py:264 | retry from a fresh `SearchQuery(terms=broader)` | killed | test_the_fallback_keeps_channel_since_and_size |
| N5 | nodes.py:264 | retry from the unsized `query` | killed | same |
| N6 | nodes.py:256 | `sized = query` | killed | same |
| N7 | nodes.py:258-259 | fallback after the first search raised | killed | test_a_failed_search_gets_no_fallback |
| N8 | nodes.py:265-266 | a retry with no hits broadened and searched again | **survived** | (HIGH) |
| N9 | nodes.py:247 | `searches += 0` | killed | test_cli::test_research_prints_the_plan_… |
| N10 | nodes.py:252 | search error not recorded | killed | test_cli::test_research_cleans_film_list_and_model_text |
| N11 | nodes.py:264 | retry with the original terms | killed | test_a_query_with_no_hits_is_retried_once_with_broader_terms |
| T1 | state.py:376 | `le=4` → `le=2` | killed | test_a_failed_fallback_is_a_gap_and_the_other_language_still_counts |
| T2 | state.py:376 | `le=4` → `le=3` | killed | same |
| T3 | state.py:376 | `le=4` → `le=5` | killed | test_state::test_a_worker_result_counts_up_to_four_searches_and_no_more |
| P1 | planner.md:17 | old "Query terms are…" rule back | killed | test_the_prompt_teaches_short_terms_without_format_words |
| P2 | planner.md:20 | example terms with Dokumentation/documentary | killed | test_the_prompts_examples_use_no_format_word_in_their_terms |
| P3 | planner.md:21 | old breadth example | killed | same |
| P4 | planner.md:15 | "angle, format or period" back | killed | test_the_prompt_teaches_short_terms_without_format_words |
| P5 | planner.md:17 | drop the "goal and expected" sentence | **survived** | (LOW) |
| P6 | planner.md:17 | drop "the subject first" | **survived** | (LOW) |

**Do the tests prove the behaviour?** Mostly. They prove the fallback itself:
it fires on no hits, its result is pooled, it keeps channel, `since` and size,
an error is a gap, and there's no fallback after an error. They do **not**
prove the bound of one extra search (N8), and some `broader_terms` cases pass
whatever the code does.

**Failing first: confirmed.** `c4ee746` was exported and its
`tests/test_nodes.py` run against that commit's own `src`, which has no
fallback: 5 failed and 58 passed. The 5 are the retry test, the no-third-search
test, the failed-fallback test, the English-fallback test and the
channel/since/size test.

**AndSearcher fidelity:** it ANDs every query word, casefolded, over title,
topic and description, as the intent's measured table shows MediathekViewWeb
does. It matches by substring and ignores channel and `since`.

**Prompt against the plan:** the new line 17, both examples and line 15 match
the plan's wording exactly. The pinned sentences (`tests/test_nodes.py:77-95`,
`:407-413`) are unchanged and green.

## Not checked

- **Live MediathekViewWeb matching:** substring or whole tokens, and whether the
  fallback terms really find films. The intent's live hit counts were not
  reproduced, because no live calls were allowed.
- **The planner's real terms:** whether the model now writes 1–3 word terms with
  no format word. Only the live check shows that.
- **The Langfuse trace:** one `claude-haiku-5-5` call per `search_worker` that has
  hits.
- **The merge with §15:** §15 also edits `nodes.py` and fills `state.py` to its
  500-line limit. No merge was tried.
- **Duplicate fallbacks across briefs:** two briefs that narrow to the same terms
  get the same films twice. They are served from cache and deduplicated later,
  but no test covers it.

## Live check

- **owed:** rule 1 (the diff touches `src/mediathek/nodes.py`), rule 3 (the
  first three Not-checked items), and `prompts/**` is a Reviewed path.
- **steps:** in `C:/Users/eric/src/mediathek-assistant-wt/16-planner-terms-find-nothing`,
  with `ANTHROPIC_API_KEY` and the Langfuse keys loaded and the local Langfuse
  running:
  1. `uv run mediathek research "Welche ZDF-Sendungen gibt es über das Bienensterben?"`
  2. `uv run mediathek research "Welche Dokumentationen und Reportagen gibt es über Leuchttürme an der Nord- und Ostsee?"`
  3. Open http://localhost:3000 and look at the newest `mediathek-graph` trace.
- **you should see:**
  1. For the ZDF question: at least two workers with hits, only `ZDF` in the
     channel column, and every brief's `de:` terms at most three words with no
     format word.
  2. For the lighthouse question: most workers with hits about North Sea or
     Baltic lighthouses, and more than one model call in the stats line.
  3. In the trace: `planner`, then overlapping `search_worker` spans, each
     worker with hits carrying one `claude-haiku-5-5` call.
  4. No traceback and no sampling-parameter error in any run.

## Verified myself vs. taken on trust

- **Reviewer, ran:**
  - `npm run verify`: exit 0. Kit tests 375/375, ruff and format clean (141
    files), mypy clean (39 files), pytest 870 passed.
  - `npm run check:intent`: PASS.
  - `npm run sdlc:scan -- --sample-due auto --exclude 16`: `sample-due auto:
    nth attested auto change = 4, every 3, sampled: no`.
  - The failing-first replay of `c4ee746` in an exported tree: 5 failed, 58
    passed.
  - 40 mutants, each against the full suite (table above).
  - Line counts: search.py 221 → 250, nodes.py 294 → 307, state.py 489 → 491.
  - The plan's citations re-checked against main at `790881e`.
  - `git status --short` clean at the end.
- **Coordinator, re-run:**
  - `npm run verify`: exit 0, pytest 870 passed.
  - `npm run check:intent`: `type-check: PASS (intent 16, fix)`, 7 files and
    236 lines changed outside `intents/`.
- **Coordinator, re-run of every listed survivor:** S2, S3, S5, S6, S7, S8,
  S10, S11, N8, P5 and P6, each against the full suite. All 11 survived (870
  passed each time), which matches the reviewer. Each was restored by copy
  with a byte-equality check, and `git status --short` was clean afterwards.
- **Taken on trust:**
  - the intent's live hit counts;
  - that the planner really puts the subject first;
  - that `c4ee746` was committed with the `src` change stashed. Only its tree's
    lack of a fallback was confirmed.
