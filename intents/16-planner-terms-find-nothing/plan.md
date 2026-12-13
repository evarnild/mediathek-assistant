<!-- generated-by: mediathek-assistant/build-plan@0.3.0 -->
# §16 plan — The planner's search terms find almost nothing (every word must match)

Intent: [intent.md](intent.md)

Approved before any code exists. If the plan turns out wrong mid-execution,
stop, fix the plan, and re-approve — don't push through.

## Goal

Two changes, as the intent allows ("Which words to drop, how many tries, and
whether the prompt changes too are for the plan"):

- **A deterministic fallback in the search worker.** When a query returns no
  hits, the worker searches once more with broader terms. This is a pure
  function in `search.py`: drop the format words and keep the first two
  remaining words. If nothing was dropped, keep only the first word. The suite
  can hold this.
- **Shorter terms from the planner.** The prompt tells the planner that every
  word must match, asks for one to three words with no format word, and fixes
  the two examples that teach the opposite. No test can show the model obeys,
  so the live check covers it.

Together they meet the intent's outcome. The two live-check questions find
hits, a brief whose full terms match nothing still finds the films its shorter
terms match, and the workers that have hits make their `claude-haiku-5-5` call,
which the trace shows.

## Risks

- **Pass 9 classes for this repo.** A test that passes whatever the code does
  (a fake that ignores terms); exact string match versus case and whitespace;
  an off-by-one in "first two words"; stale line citations.
- **A fake that doesn't behave like MediathekViewWeb.** Today's `FakeSearcher`
  (`tests/test_nodes.py:430`) looks the terms up by exact string and raises
  `KeyError` for anything else. The failing-first test needs a fake that matches
  only when every word matches, as the live service does. Otherwise the test
  proves nothing about the real failure.
- **Counts pinned by existing tests.** `searches` is asserted in
  `tests/test_nodes.py:478` and `:553`, and in `tests/test_cli.py:1242`. Those
  tests use single-word terms (`Hitzewelle`, `heatwave`), or a CLI fixture whose
  queries get hits, so no fallback should fire there. If one does fire, the
  implementer reports it rather than editing an assertion to fit.
- **Unbounded searches.** At most one extra search per query (intent,
  Constraints). A fallback that itself finds nothing must not search again.
- **Rate and cache.** The extra search goes through the same `client.search`,
  so `MediathekClient`'s one request per second and its disk cache still
  apply. Nothing new touches HTTP.
- **Prompt regressions.** The prompt's other rules are pinned by
  `tests/test_nodes.py:77-95` and `:407-413`. Those sentences stay as they are,
  word for word.
- **A parallel branch.** §15 (reader and synthesiser) is being built at the
  same time and also edits `nodes.py`. This plan touches only the worker's
  search loop (`nodes.py:243-251`) and adds nothing elsewhere in that file, to
  keep the merge small.

## Verified against the codebase

Re-read on `main` at `895657a`.

- `src/mediathek/nodes.py:243-251`:
  ```python
  searches = 0
  for query in brief.queries():
      searches += 1
      try:
          results.append(
              client.search(query.model_copy(update={"size": settings.worker_search_size}))
          )
      except MediathekError as error:
  ```
  This is the loop the fallback goes into.
- `src/mediathek/nodes.py:252` — `pool = candidates(results)`. Every result is
  pooled, so a fallback result is pooled the same way.
- `src/mediathek/nodes.py:261-262` — `if not pool: return partial(f'no hits for
  "{brief.terms_de}"', Tally())`. The gap still names the brief's own German
  terms.
- `src/mediathek/state.py:253-259` — `Brief.queries()` returns one query per
  language, or one when `_normal(terms_de) == _normal(terms_en)`.
- `src/mediathek/state.py:124-125` — `def _normal(text: str) -> str: return "
  ".join(text.split()).casefold()`.
- `src/mediathek/state.py:423-429` — `candidates(results)` dedupes by id, the
  first kept: "German first, each list in service order".
- `src/mediathek/search.py:34-47` — `SearchQuery` with `terms`, `fields`,
  `channel`, `since`, `size`, `offset`; frozen (`model_copy(update=…)` is how the
  worker changes it).
- `src/mediathek/search.py:88-92` — `build_request` sends `query.terms` as one
  query over `title`, `topic` and `description`. The service ANDs its words: the
  intent's table, measured on 2026-12-13.
- `src/mediathek/search.py`: 221 lines. `nodes.py`: 294. `state.py`: 489, so it
  gets nothing new.
- `src/mediathek/prompts/planner.md:17` — "Query terms are the words a film-list
  search matches in titles, topics and descriptions: short and concrete, no full
  sentences."
- `src/mediathek/prompts/planner.md:20` — the example `terms_de "Leuchtturm
  Helgoland Dokumentation", terms_en "Heligoland lighthouse documentary"`.
- `src/mediathek/prompts/planner.md:21` — the breadth example "for example one
  on reports and magazines, one on documentaries, one on the economic side".
- `src/mediathek/prompts/planner.md:15` — "…gets 3 to {max_briefs} briefs, each
  covering a different angle, format or period."
- `tests/test_nodes.py:407-413` — pins "A simple lookup (one programme, one
  series, one fact) gets 1 brief.", "gets 3 to {max_briefs} briefs", "at most
  {max_briefs}", the `Plan` tool sentence and "Name a channel only when the
  question asks for one."
- `tests/test_nodes.py:430-446` — `FakeSearcher(**by_terms)`, an exact-terms
  lookup; `searcher(de, en)` maps `Hitzewelle` and `heatwave`.
- `tests/test_nodes.py:478`, `:553`; `tests/test_cli.py:1242` — the pinned
  `searches` counts (see Risks).
- `tests/test_architecture.py` — `search` is core: no I/O, no `config`.

## Where this goes

- **Modules touched:**
  - `src/mediathek/search.py`: `FORMAT_WORDS` and `broader_terms`;
  - `src/mediathek/nodes.py`: the worker's search loop;
  - `src/mediathek/prompts/planner.md`;
  - `tests/test_search.py` and `tests/test_nodes.py`.
- **New modules:** none.
- **Why there:**
  - `broader_terms` describes how MediathekViewWeb matches a query, which is
    the job of `search.py` ("the MediathekViewWeb query … request building").
    It is pure and depends on nothing.
  - The decision to search again belongs to the worker, which owns its
    searches, the `searches` count and the gaps (§9 B10). So it goes in the
    worker's loop.
  - The word list is domain knowledge about the film list, not a limit or a
    credential, so CLAUDE.md's "one home per value" doesn't put it in
    `config.py`.
- **Budget lines:** none. Every touched file stays under 500 lines:
  `search.py` about +30, `nodes.py` about +8.

## Subtasks

1. **`broader_terms`, test first** (`search.py`, `tests/test_search.py`).
   - `FORMAT_WORDS`: a frozenset of casefolded format words, in German and
     English:
     - dokumentation, dokumentationen, doku, dokus, dokumentarfilm;
     - reportage, reportagen, magazin, magazine, sendung, sendungen;
     - beitrag, beiträge, bericht, berichte, film, filme, serie, serien;
     - documentary, documentaries, report, reports, programme, programmes,
       program, programs, show, shows, series.
   - `broader_terms(terms: str) -> str | None`:
     - split on whitespace;
     - drop the words whose casefold, with `.,;:!?"'` stripped, is in
       `FORMAT_WORDS`;
     - take the first two remaining words;
     - if that equals the original words (nothing dropped, at most two words),
       take only the first word instead, when there were two;
     - return `None` when nothing shorter exists: one word, or nothing left
       after dropping.
   - The result keeps the planner's spelling and order. Commit.
2. **The failing-first test and the fallback** (`tests/test_nodes.py`,
   `nodes.py`).
   - Add `AndSearcher`, a fake that holds hits with titles. It returns the hits
     whose title, topic or description contain **every** word of the query,
     casefolded, and records each query. It sits next to `FakeSearcher`.
   - Write the intent's test first, for the brief `terms_de "Bienensterben
     Dokumentation"`, and see it fail.
   - Then, in the loop: when `client.search` returns a result with no hits and
     `broader_terms(query.terms)` is not `None`, search once more with the
     terms replaced, add 1 to `searches`, and append that result. An error on
     the fallback is a gap, as the first search's error is today. Commit.
3. **The planner prompt** (`planner.md`, `tests/test_nodes.py`).
   - Replace line 17 with: "The film-list search returns a programme only when
     every word of the query is in its title, topic or description. So each
     search string has one to three words: the subject first, then at most two
     narrowing words (a place, a person, an aspect). Never put a format word
     (Dokumentation, Reportage, Magazin, documentary, report) in the terms:
     programmes rarely name their format, and the word hides them. A format the
     question asks for belongs in `goal` and `expected`."
   - Change the example terms to `terms_de "Leuchtturm Helgoland", terms_en
     "Heligoland lighthouse"`.
   - Change the breadth example to "for example one on fishing fleets and
     catches, one on the economic side, one on protection areas".
   - Line 15 changes from "a different angle, format or period" to "a different
     angle or period". The pinned sentences stay as they are.
   - Add a test that pins the new rule: "every word of the query", "one to three
     words", "Never put a format word". Add one asserting that neither example
     contains a word in `FORMAT_WORDS`. Commit.
4. **Docs.**
   - In `README.md`'s `research` paragraph, one sentence: a query that finds
     nothing is retried once with broader terms. This applies only if the
     paragraph describes the searches.
   - Append to `## Progress`, set `status: in-review`, and run `npm run verify`
     and `npm run check:intent`. Commit.

## Tests

- **The failing-first test** (`tests/test_nodes.py`): with an `AndSearcher`
  holding films titled "Bienensterben: …", a worker with `terms_de
  "Bienensterben Dokumentation"` makes the model call and returns at least one
  hit. It also shows that the client received `Bienensterben Dokumentation`,
  then `Bienensterben`. Today the worker returns no hits and the `no hits` gap.
- **`broader_terms`** (`tests/test_search.py`, parametrised):
  - `"Bienensterben Dokumentation"` → `"Bienensterben"`;
  - `"Leuchtturm Dokumentation Nordsee Ostsee"` → `"Leuchtturm Nordsee"`;
  - `"Leuchtturm Nordsee"` → `"Leuchtturm"`;
  - `"Leuchtturm"` → `None`;
  - `"Dokumentation Reportage"` → `None`;
  - `"lighthouse documentary"` → `"lighthouse"`;
  - case and punctuation: `"Bienensterben DOKU,"` → `"Bienensterben"`;
  - extra whitespace;
  - an empty string → `None`.
  - Mutants these cases kill:
    - the slice `[:2]` changed to `[:3]` (the Leuchtturm case);
    - "nothing dropped → first word" removed (`"Leuchtturm Nordsee"`);
    - the casefold removed (`DOKU`);
    - the punctuation strip removed (`DOKU,`);
    - `None` returned for one word replaced by that word, which would search
      the same terms again.
- **The worker** (`tests/test_nodes.py`):
  - **Fallback succeeds.** `searches` is 2 for a single-language brief; the
    candidates come from the second search; no gap.
  - **Fallback finds nothing too.** No third search, `searches` 2 for that
    query, the `no hits for "<terms_de>"` gap, no model call. This kills
    mutants that loop the fallback or drop its bound.
  - **First search has hits.** No fallback (the client sees one query per
    language). This kills a fallback that fires unconditionally.
  - **First search raises.** No fallback, and the existing gap. This kills a
    fallback that runs on an error.
  - **Fallback raises.** The gap `search "<broader>" failed: …`, and the other
    language still counts.
  - **No broader form** (one word). No second search; the existing
    `test_no_candidates_means_no_model_call_and_the_no_hits_gap` stays green
    unchanged.
  - **English query.** Falls back on its own terms.
  - The fallback search keeps the brief's channel, `since` and
    `worker_search_size`. This kills a fallback built from a fresh
    `SearchQuery`.
- **The prompt:** the two tests in subtask 3. The pinned sentences
  (`tests/test_nodes.py:77-95`, `:407-413`) stay green unchanged.
- **No live call:** every test uses the fakes. Nothing touches the network or a
  model.

## Validation

- `npm run verify` green.
- `npm run check:intent` PASS. The live check is owed and recorded only by the
  owner.
- **Live check** (owed: `src/mediathek/prompts/**` is Reviewed, and the change
  alters what queries reach MediathekViewWeb). In the worktree, with the keys
  loaded and the local Langfuse running:
  1. `uv run mediathek research "Welche ZDF-Sendungen gibt es über das
     Bienensterben?"`. At least two of the workers show hits, the channel
     column shows only `ZDF`, and the briefs' `de:` terms have at most three
     words and no format word.
  2. `uv run mediathek research "Welche Dokumentationen und Reportagen gibt es
     über Leuchttürme an der Nord- und Ostsee?"`. Most workers show hits about
     North Sea or Baltic lighthouses, and the stats line shows more than one
     model call.
  3. In Langfuse (http://localhost:3000), in the newest `mediathek-graph`
     trace: `planner`, then the `search_worker` spans overlapping, each worker
     with hits carrying one `claude-haiku-5-5` call.
  4. No traceback and no sampling-parameter error in any run.

## Assumptions I made

- **Fallback rule: drop the format words, keep the first two; if nothing was
  dropped, keep the first word.** The planner puts the subject first: the
  prompt now says so, and every brief in the live check did. So the first words
  are the ones to keep. Among the live-check terms, this rule turns
  `Leuchtturm Dokumentation Nordsee Ostsee` into `Leuchtturm Nordsee`, which the
  intent's table measured at 4 hits, and `Bienensterben Dokumentation` into
  `Bienensterben` (7 ZDF hits).
- **No gap line when the fallback found the films.** The films are there, so
  nothing is missing. The `searches` count shows that one more search ran. If
  you want the editor told which broader terms were used, that is a small
  follow-up.
- **The word list lives in `search.py`, not `config.py`.** It describes the
  film list, not a setting someone would tune per run.
- **The breadth example's new angles** (fishing fleets and catches, the
  economic side, protection areas) are my wording. They only show subject
  angles in place of formats.
- **The baseline is untouched,** as the intent's Constraints say.

## Progress

<!-- The implementer appends here, one entry per phase: date, commits, what
shipped, test counts, anything that diverged from the plan. Nothing above
this line is the implementer's to edit. -->

### 2026-12-13 — build (all four subtasks)

Commits: `4d3fefb` (`broader_terms`, `FORMAT_WORDS`, 12 parametrised cases), `c4ee746`
(failing-first worker tests), `b4b86ee` (fallback in the worker loop, planner prompt,
`WorkerResult.searches` cap, prompt and cap tests).

- **Failing first.** Commit `c4ee746` holds the worker tests with no fallback code in
  the tree (the `src` change was stashed for that commit). Run against it, 5 of the 7
  new worker tests failed: the Bienensterben retry (`AndSearcher` saw only
  `Bienensterben Dokumentation`, no hits, `no hits` gap), the no-third-search bound, the
  failed-fallback gap, the English fallback and the channel/since/size test. The other
  tests (first search has hits, first search raises, single word) passed, as they should
  without a fallback.
- **Worker.** The loop now calls a local `search()`; a query with no hits and a
  `broader_terms` form is searched once more; the retry is never retried; an error on
  either search is a gap; a search that raised gets no fallback. A fallback that finds
  films adds no gap.
- **Prompt.** Line 17, both examples and "angle, format or period" changed as planned;
  the pinned sentences are untouched. Two new tests pin the rule and the examples.
- **Tests:** 870 passed (was 856 on main plus 14 net new here; the pre-existing
  `searches` assertions in `test_nodes.py` and `test_cli.py` needed no change).

Divergence (plan gap): `WorkerResult.searches` in `state.py:376` was capped `le=2`, so a
brief whose two languages both fall back (4 searches) raised a ValidationError. I raised
the cap to `le=4` and added a test (`test_state.py`). The plan said `state.py` gets
nothing; this is a model-constraint change, not an assertion edited to fit. The README's
`research` line does not describe the searches, so subtask 4's README sentence was not
added.

Assumptions: `broader_terms` also returns None when the broader form equals the original
(for example one word); the stats line's search count can now reach 4 per brief. Live
check still owed (owner).

### 2026-12-13 — review round 1 rework (tests only, no src change)

- **Correction to the entry above:** its "Tests:" line should read "847 on main plus 23
  new" (870 total); "856 on main plus 14 net new" was wrong. This rework adds 8 more
  (878 total).
- **N8 (HIGH):** `test_the_fallback_is_one_step_even_when_it_could_be_broadened_again`
  searches `Leuchtturm Dokumentation Nordsee` against an empty list and pins exactly
  that query then `Leuchtturm Nordsee`, `searches == 2`.
- **S2, S3, S10, S11 (MEDIUM):** the `broader_terms` cases are now three words with the
  format word not last (`Bienensterben DOKU, Imker`, `lighthouse documentary
  Heligoland`).
- **S5-S8:** one case per word family (Magazin, Sendung, Series, Film, Reportage).
- **N1/N2:** `test_a_query_with_hits_gets_no_fallback` now uses `Bienensterben Folge`.
- **P5/P6:** the prompt test pins "the subject first" and "belongs in `goal` and
  `expected`".

Mutants (each applied by file copy against the suite, restored by copy; `git status`
showed only the test files afterwards) and the test that kills each:

| mutant | killed by |
| --- | --- |
| S2 drop "doku" | test_search::test_broader_terms[Bienensterben DOKU, Imker] |
| S3 drop "documentary" | test_broader_terms[lighthouse documentary Heligoland] |
| S5 magazin / S6 sendung / S7 series / S8 film | test_broader_terms[Bienensterben Magazin / Sendung / Series / Film Imker] |
| S10 no strip / S11 no comma | test_broader_terms[Bienensterben DOKU, Imker] |
| N1 fallback even with hits | test_nodes::test_a_query_with_hits_gets_no_fallback |
| N2 inverted condition | test_nodes: test_a_query_with_no_hits_is_retried_once…, …not_retried_again, …one_step… |
| N8 retry broadened again | test_nodes::test_the_fallback_is_one_step_even_when_it_could_be_broadened_again |
| P5, P6 | test_nodes::test_the_prompt_teaches_short_terms_without_format_words |
