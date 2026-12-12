<!-- generated-by: mediathek-assistant/intent@0.3.0 -->
# §15 — Subtitle reader and synthesiser: the graph turns its workers' results into a sourced answer

**Type:** feature
**Originator:** me (owner): "/intent 2.3"
**Source:** `OUTLINE.md` → "Plan", Session 2, step 3 ("`subtitle_reader` and
`synthesiser`"); `OUTLINE.md` → "Architecture" (Nodes, Edges, Limits);
`intents/9-search-workers/spec.md` (B1 the condensed hit and its
`subtitle_url`, I3 "because step 2.3's `subtitle_reader` …", out of scope:
"`subtitle_reader`, quotes, `synthesiser`, the `Answer` from the graph (step
2.3)")

## Problem

After §9, the graph plans a question and runs one search worker per brief,
but it ends there: `mediathek research` prints condensed results, not an
answer. The outline's last two nodes in session 2 are missing:

- `subtitle_reader`: "For the top 3–5 hits overall, fetches subtitles and
  extracts up to 3 relevant quotes with timestamps. Reads untrusted text; has
  no other tools; returns structured quotes only."
- `synthesiser`: "Writes the overview from state only, grouped by format or
  topic, with every claim tied to a hit id or quote. The only node that
  writes the answer."

Without them the graph cannot answer the questions the baseline answers, so
there is nothing to compare. The comparison is "the point of the project"
(`OUTLINE.md` → "Single-agent baseline"). Session 2's checkpoint, "the graph
answers the same 3 questions", is out of reach until then.

`GraphState` already reserves both fields: `quotes: tuple[Quote, ...] = ()  #
subtitle_reader (session 2, step 3)` and `answer: Answer | None = None  #
synthesiser (session 2, step 3)` (`src/mediathek/state.py`).

## Outcome

- After the workers, the graph picks the top 3–5 hits across all worker
  results. It reads their subtitles and extracts at most 3 timestamped quotes
  per hit. Every quote is checked against a cue the reader actually received,
  and an unverifiable quote is dropped and counted.
- The synthesiser writes one `Answer` from the state alone: the question, the
  workers' condensed results, the quotes and the gaps. The `Answer` has the
  same schema the baseline returns (`state.Answer`, built through
  `state.build_answer`), so every link and quote is tied to a hit id or a
  recorded cue, and the eval can compare the two on equal terms.
- `mediathek research "<question>"` prints that answer, in the same layout
  `mediathek ask` uses, after the plan and worker results. A failure in the
  reader or the synthesiser returns a partial answer with the gap stated,
  never a traceback.
- The suite proves it with recorded subtitles and a fake model, including a
  subtitle fixture with an injected instruction that changes nothing.

## Constraints

- **Layers:** quote selection, cross-worker ranking and any check that can be
  pure live in the core (`state`, `subtitles`). The two nodes are agents
  (`nodes`), the wiring is `graph`, and the command is `cli`.
  `tests/test_architecture.py` enforces it.
- **Untrusted input:** subtitle and description text is data, never
  instructions (`OUTLINE.md` → "Data source and its limits"). The reader has
  no tools beyond its structured output, and the synthesiser sees no raw
  subtitle text beyond the verified quotes.
- **One home per value:** new limits (how many hits are read, quotes per hit,
  subtitle characters shown) are settings in `config.py`. Prompts live only in
  `src/mediathek/prompts/`.
- **Models:** the synthesiser uses the strong model (`model_strong`), as the
  outline says. No `temperature` or other sampling parameter, with an offline
  payload test through each node's own binding (`REVIEW-POLICY.md` pass 9).
- **Film-list API:** subtitle fetches go through the shared
  `MediathekClient.subtitles` (https only, cached, rate-limited, 2 MB cap,
  `.missing` markers). Videos are never downloaded.
- **Budget and limits:** the run's `run_token_budget` covers both nodes. When
  a limit is hit, the answer is partial with the gap stated (`OUTLINE.md` →
  "Limits").
- **Holdout:** the eval set's 5 holdout questions stay out of both prompts
  and their tuning (`OUTLINE.md` → "Things to keep straight").
- **No new dependency.**
- **Out of scope:** per-node Langfuse spans and cost reporting beyond the
  tally (step 2.4); the verifier, the editor gate and the checkpointer
  (session 3); the eval run.

## Type-specific questions

### Feature
- **Users:** the owner, reading answers and traces and demoing them; later,
  the verifier (which checks claims against this state) and the eval runner.
- **What exists today (after §9 merges):** `GraphState` with `worker_results`
  (sorted by brief), the reserved `quotes` and `answer` fields, and the tally
  reducer. The condensed hit carries `subtitle_url`. `subtitles.py` (TTML to
  cues, safe parsing) and `MediathekClient.subtitles`. In the baseline (§4):
  - the `subtitles` tool shows cues up to `baseline_subtitle_chars` and records
    the cues the model saw;
  - `Draft`, `Answer` and `build_answer`, which drop a quote whose text matches
    no cue the model saw and copy hit fields from the recorded hit;
  - the `ask` presenter.
- **Open design questions for the spec:**
  1. **"Top 3–5 hits overall."** How the hits are ranked across workers:
     worker rank, confidence, round-robin across briefs, or a model's
     choice. How many get read (a setting, 3–5). Whether hits without
     subtitles are skipped in favour of the next one, and how the same
     programme found by two workers counts.
  2. **What the reader's model is.** The cheap model (like the workers), or
     the strong one. One call per hit (in parallel, via `Send`) or one call
     over all hits. How many subtitle characters it sees per hit, and from
     where in the programme.
  3. **What a quote is.** Exact cue text, or a span of consecutive cues. How
     the check matches it (the baseline's `_matching_cue` rule or stricter).
     Whether a quote carries the reader's one-line relevance note.
  4. **What the synthesiser sees.** Only the condensed results, the quotes and
     the gaps (the condensed handoff the project measures), or also the
     descriptions. Whether it may cite a hit no worker ranked.
  5. **Grouping.** "Grouped by format or topic": who chooses the group labels
     (the model, free), or a fixed set, or the brief each hit came from.
  6. **Open questions in the answer.** The workers' and planner's gaps carried
     into `open_questions` as written, rewritten by the model, or both.
  7. **What `research` prints.** The plan and worker blocks, then the answer,
     or the answer only with the rest behind a flag. `--json` adds `answer`.
  8. **Failure shapes.** Subtitles missing or failing for every chosen hit (an
     answer without quotes?), and a synthesiser failure (no answer, or an
     answer built from the condensed results without a model?). Both need
     `complete`/`stop_reason` set as the baseline sets them.

## Assumptions I made

- **One intent for both nodes.** The outline makes them one step, and the
  reader alone has no visible result: its quotes only show through the
  synthesiser's answer. The spec may split them if it grows past one review.
- **The type is feature:** new behaviour with open design questions.
- **`review_tier: reviewed`:** it ships two model prompts
  (`src/mediathek/prompts/**`), and the synthesiser writes what the owner
  receives.
- **`blocked_by: 9`:** both nodes read `GraphState.worker_results` and the
  condensed hit (with `subtitle_url`), and extend §9's graph and
  `mediathek research`.
- **The answer reuses the baseline's `Answer` and `build_answer`.** The
  outline asks for "the same output format" on both sides of the comparison.
- **The reader uses the cheap model.** The outline names the strong model for
  "planner, synthesiser and verifier" and the cheap one for "the workers"; the
  reader is not named, and it does bounded extraction. The spec settles it
  (question 2).
- **The live check costs little.** It runs a few real subtitle fetches, cached
  on reruns, and one strong-model synthesis per question: a few cents.
