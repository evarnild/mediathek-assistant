<!-- generated-by: mediathek-assistant/intent@0.3.0 -->
# §16 — The planner's search terms find almost nothing

**Type:** fix
**Originator:** the owner, in §9's live check (2026-12-13)
**Source:** intents/9-search-workers (live check); the cause is in intents/8-graph-state-and-planner

## Problem

`mediathek research` returns gaps instead of films for ordinary questions. In
§9's live check on 2026-12-13:

- "Welche Dokumentationen und Reportagen gibt es über Leuchttürme an der Nord-
  und Ostsee?" produced 4 briefs, and 3 of them found no hits. The one hit was
  a reportage about lighthouses in Chile. A second run found no hits at all.
- "Welche ZDF-Sendungen gibt es über das Bienensterben?" produced 3 briefs, and
  none of them found a hit.

The films exist. Probing MediathekViewWeb directly through `MediathekClient`
gave:

| terms | channel | hits |
| --- | --- | --- |
| `Bienensterben` | ZDF | 7 |
| `Bienensterben` | any | 23 |
| `Bienensterben Dokumentation` | ZDF / any | 0 / 0 |
| `Leuchtturm` | any | 50 (the size cap) |
| `Leuchtturm Nordsee` | any | 4 |
| `Leuchtturm Dokumentation Nordsee Ostsee` | any | 0 |

MediathekViewWeb returns a film only when **every** word of the query matches
its title, topic or description. The planner writes 3–5 words per brief, and
often adds a genre word ("Dokumentation", "Reportage", "Magazin") that the film
list rarely contains. Its prompt teaches this: the example brief is
`terms_de "Leuchtturm Helgoland Dokumentation"`, and the breadth example splits
briefs by format ("one on reports and magazines, one on documentaries").

Each extra word can only narrow the result, so the plan's angles cut the
results down to nothing instead of widening them. Everything after the search
then has nothing to work with: §9's workers, and §15's reader and synthesiser.

## Outcome

- On the two questions above, run live, most briefs return at least one hit,
  and the ZDF question returns ZDF films only.
- A brief whose full terms match nothing no longer comes back empty when a
  shorter form of its terms would match. The test named below shows this
  without a live call.
- The trace check §9 couldn't finish: in Langfuse, each `search_worker` that
  has hits shows its one `claude-haiku-5-5` call.

## Constraints

- Layers as in CLAUDE.md: the query logic is pure (`search` or `state`); the
  prompt lives only in `src/mediathek/prompts/`; nothing in the suite calls the
  network or a model.
- MediathekViewWeb keeps its one-request-per-second limit, through
  `MediathekClient`. Any extra searches stay within it and within the cache.
  They must not raise the worker's search count without a bound: at most one
  more search per query (an assumption, below).
- No new dependency. No change to the `Plan` / `SearchBrief` model shape unless
  the plan says why.
- The single-agent baseline (`baseline.md`, `baseline_tools.md`) is out of
  scope. It is the comparison point, and it already tells its model to "try
  several searches with different terms when the first one is thin".
- The prompt is in REVIEW-POLICY's "by meaning" list, so the tier is Reviewed
  and a live check is owed.

## Type-specific questions

### Fix
- **What broke:** expected a brief on a covered subject to find films; observed
  no hits for almost every brief with more than two words.
- **Since when:** §8 (`8e7fa7c`, "the planner node, its prompt and its model"),
  which wrote the prompt and its example. It only became visible in §9, the
  first intent to run the briefs.
- **Impact:** the owner, and any editor trying `research`. The output wasn't
  wrong, only empty, and the gaps said so honestly. No data leaked.
- **Reproduction:** `uv run mediathek research "Welche ZDF-Sendungen gibt es
  über das Bienensterben?"` with `ANTHROPIC_API_KEY` set. Every worker shows
  `confidence: low` and a `no hits for "…"` gap. Offline: the table above, via
  `MediathekClient.search(SearchQuery(terms=…))`.
- **The test that will fail first:** in `tests/test_nodes.py`, a search worker
  given the brief terms `Bienensterben Dokumentation`, against a fake film list
  that matches only when every word matches (as MediathekViewWeb does) and
  holds films titled with "Bienensterben", returns at least one hit. Today it
  returns none and the `no hits` gap.

## Assumptions I made

- **The fix has a deterministic part, not only a prompt change.** Changing the
  planner prompt (shorter terms, no genre words, a corrected example) can't be
  proven by the suite, because the model may still write long terms. So the
  outcome also asks for a fallback that a test can hold: when a query finds
  nothing, retry once with fewer words. Which words to drop, how many tries,
  and whether the prompt changes too are for the plan. If you want a
  prompt-only fix, say so, and the failing-first test becomes a check on the
  prompt text.
- **At most one extra search per query.** The figure is mine, chosen to keep
  the cost of a run predictable. It changes the stats line's search count,
  which §9's tests may pin.
- **The English terms stay.** `terms_en` found nothing in either run too, but
  whether to keep searching in English is a separate question. This fix only
  makes sure each query gets its fallback.
- **`follows_up: 8`.** The prompt that causes this came from §8, although §9
  made it visible.
- **No `blocked_by`.** §9 is merged, and nothing else has to land first.
  §15 can be built without this fix, but its live check would find little to
  read. It's worth merging this before §15's live check, though that's not a
  hard prerequisite.
