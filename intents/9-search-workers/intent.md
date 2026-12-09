<!-- generated-by: mediathek-assistant/intent@0.3.0 -->
# §9 — Search workers: each brief runs in parallel and returns a condensed result

**Type:** feature
**Originator:** me (owner): "/intent 2.2"
**Source:** `OUTLINE.md` → "Plan", Session 2, step 2 ("`search_worker` with
`Send` fan-out, and the condensed result schema"); `OUTLINE.md` →
"Architecture" (Nodes, Edges, Limits); `intents/8-graph-state-and-planner/spec.md`
(the brief, `Brief.queries()`, B4's exact channel rule, I3: the worker results
field arrives here)

## Problem

After §8, the graph turns a question into 1–5 search briefs, but nothing runs
them. The outline's `search_worker` "runs one task against the API (cached),
filters, ranks, and returns a **condensed result** in a fixed schema: up to 8
hits (id, title, channel, date, duration, url, one-line why), plus confidence
and gaps", with "fan-out with `Send`, one per task, run in parallel".

The condensed result is the handoff the project is meant to measure: the
outline's interview points ask "what condensed handoffs saved", and session
2's checkpoint wants the owner to "point to the plan, the parallel workers and
the condensed results" in the trace. Without workers, the synthesiser (step
2.3) has nothing to write from, and the graph can't answer a question.

§8 also left two things to this step on purpose: the worker results field in
the graph state (its type is this step's schema), and the code behind its
exact-channel rule ("`ZDF` is not `ZDF-tivi`; the worker in step 2.2 keeps
only hits whose channel equals the brief's").

## Outcome

- Every brief in the plan runs as its own `search_worker`, dispatched with
  LangGraph's `Send` and running in parallel; each returns one condensed
  result of at most 8 hits with the outline's fields, a confidence and its
  gaps, and the graph state collects them all.
- A worker that fails (API error, model error, budget) returns a result with
  the gap stated, and the other workers' results still arrive.
- The owner can run the graph on a real question and read the plan and each
  worker's condensed result, and see the workers side by side in one Langfuse
  trace.
- The suite proves it with recorded API responses and a fake model.

## Constraints

- **Layers:** the condensed result schema and any filtering or ranking that
  can be pure live in the core (`state` or `search`); the worker node is an
  agent (`nodes`); the graph wiring is `graph`.
- **The film-list API is shared:** `MediathekClient` is thread-safe and keeps
  one request start per second across threads (`api.py`), so parallel workers
  are parallel in their model calls and queue at the API. Every response is
  cached on disk.
- **Models:** the outline gives workers the cheap model (`model_cheap`). No
  temperature or other sampling parameter (`REVIEW-POLICY.md` pass 9), with a
  payload test through the worker's own binding.
- **Budget:** the run's token budget (`run_token_budget`) covers every
  worker; at most `max_workers` workers.
- **Untrusted input:** titles and descriptions from the film list are data,
  never instructions, wherever a model reads them.
- **No new dependency** beyond what §8 brings (`langgraph`).
- **Out of scope:** subtitles and quotes, the synthesiser and the `Answer`
  (step 2.3), per-node tracing and cost reporting beyond the tally (step 2.4),
  the verifier and checkpointer (session 3).

## Type-specific questions

### Feature
- **Users:** the owner, reading plans and condensed results and traces;
  later, the synthesiser and the eval runner.
- **What exists today (after §8 merges):** `Brief` with `queries()` (one or two
  `SearchQuery` per brief), `GraphState` without a worker results field, the
  tally reducer, `planner` in `nodes.py`, `START → planner → END` in
  `graph.py`, and `mediathek plan`. `MediathekClient.search` (cached,
  rate-limited, thread-safe). The baseline (§4) already ranks and summarises
  hits with one model.
- **Open design questions for the spec:**
  1. **What the worker's model does.** Rank and write each hit's "one-line
     why" and the confidence (one cheap-model call per worker), or rank by a
     pure heuristic and use the model only for the "why" lines, or no model at
     all (the "why" taken from the matched fields).
  2. **How many hits it reads.** The request `size` per query (1–50), how the
     German and English results are merged and deduplicated, and how much of
     each description the model sees.
  3. **Confidence:** a number (0–1) or a label (high, medium, low), and what
     it means (enough relevant hits for the brief's `expected`?).
  4. **Duplicates across workers:** the same programme found by two workers
     is merged by the worker results reducer, or left for the synthesiser.
  5. **What the owner runs:** extend `mediathek plan` to run the workers too,
     or a new command (for example `mediathek research "<question>"`) that
     prints the plan and the condensed results, with `--json`.
  6. **A worker's failure:** one gap per failed query, or one per worker, and
     whether a worker with no hits counts as a gap.
  7. **The 8-hit cap:** a hard cap after ranking, or fewer when the model
     finds fewer relevant.

## Assumptions I made

- The type is feature: new behaviour with design questions.
- `review_tier: reviewed`: the worker likely ships a model prompt
  (`src/mediathek/prompts/**`), and it sends queries to MediathekViewWeb.
- `blocked_by: 8`: the workers run §8's briefs, extend its `GraphState` and
  graph, and implement its exact-channel rule.
- The live check runs a few real searches (a few seconds at one request per
  second, mostly cached on reruns) and a few cents of cheap-model calls.
- The eval set's holdout questions stay out of the worker prompt and its
  tuning.
