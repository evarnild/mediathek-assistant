<!-- generated-by: mediathek-assistant/intent@0.3.0 -->
# §17 — Tracing per node and a cost tally the comparison can use

**Type:** feature
**Originator:** me (the owner): outline step 2.4, "/intent 2.4"
**Source:** `OUTLINE.md` → "Plan", Session 2, step 4; Session 2's checkpoint; Session 3, step 4

## Problem

The outline's step 2.4 reads: "Langfuse tracing per node, and a cost tally in
state." Session 2's checkpoint reads: "the graph answers the same 3 questions.
In the trace, Eric can point to the plan, the parallel workers and the
condensed results."

What exists today:

- **One trace per run.** §8 B11: the graph runs "under a run named
  `mediathek-graph`… one trace per run". `planner` and each `search_worker`
  show up in it as spans (seen in §9's live check on 2026-12-13).
- **The tally** (`state.py:322`, `Tally`) counts `model_calls`,
  `input_tokens` and `output_tokens` for the whole run, and each node adds its
  own share (§8 I6). Its docstring records an earlier decision: "Cost in money
  is computed from tokens at report time, not stored." `PROGRESS.md` gives the
  reason: "Run budget is in tokens (200000), not money: token counts come from
  the API, a price table would drift."

What's missing for the demo, and for the comparison in Session 3, step 4,
which measures "cost per question; latency; number of steps":

- **The tally can't be priced.** It adds the strong model's tokens (planner,
  synthesiser) to the cheap model's (workers, readers) in one count, so no
  price table, now or at report time, can turn it into money. The baseline
  (§4) has the same gap for any model mix.
- **No breakdown per node.** "Was multi-agent worth it?" needs to know where
  the spend went: planner, workers, readers, synthesiser. Today there is one
  total.
- **The trace shows spans, not the content Eric must point to.** Whether the
  plan, each worker's condensed result and the quotes can be read in Langfuse
  without opening raw JSON has not been checked. Nor has whether the parallel
  workers and readers are easy to see as parallel.
- **The local Langfuse is fragile.** On 2026-12-13 it took a database password
  reset, a ClickHouse volume reset and a new API key before a trace arrived.
  The export failed with only a warning ("Failed to export spans batch"), and
  nothing told the user that tracing was off. The README says nothing about
  running it.

## Outcome

- After one `mediathek research` run, the output (text and `--json`) shows the
  run's spend per node and per model: model calls, input and output tokens,
  latency. The totals still match the existing stats line.
- In Langfuse, one `mediathek-graph` trace per run, where someone who didn't
  build it can point to:
  - the plan;
  - the workers running side by side, each with its condensed result;
  - the readers and their quotes;
  - the synthesiser's answer.

  All of it is readable in the UI. Session 2's checkpoint, run on 3 questions,
  passes.
- The record of a run has what Session 3, step 4 needs to compute cost per
  question for both the graph and the baseline, without re-running anything.
  Whether that record also holds money is for the spec (below).

## Constraints

- Layers as in CLAUDE.md:
  - the tally and its reducers stay in core (`state.py`, pure; `state.py` is
    at 489 of 500 lines, so new types may need their own core module);
  - Langfuse only in `tracing.py`;
  - prices, if any, only in `config.py`.
- §8 I6 holds: each node returns only its own increment, and no node
  overwrites another's spend.
- Tracing stays optional. It is off without both keys (`tracing_enabled`),
  and a Langfuse outage never fails or slows a run.
- **Data:** the question, plan, results, quotes and answer go to Langfuse,
  which is why `tracing.py` is Reviewed. Nothing new leaves the machine beyond
  what §8 I7 already sends: no keys, and no personal data (none is stored).
- **Cost:** no extra model call to produce the breakdown. It comes from the
  `usage_metadata` the replies already carry.
- Nothing in the suite calls Langfuse or a model; the tracing tests use fakes.
- Out of scope:
  - the verifier (3.1) and the editor's review (3.2), which get their own
    tracing when they arrive;
  - the comparison itself (3.4);
  - moving the run budget from tokens to money.

## Type-specific questions

### Feature
- **Users:** the owner, for the ZDF Sparks demo (pointing at a trace) and for
  the Session 3 comparison; later, an editor reading the stats line.
- **What exists today:**
  - one trace per run with node spans;
  - one run-wide `Tally` (calls and tokens);
  - the `research` stats line `<n> model calls, <in>+<out> tokens, <s>
    searches, <t> s`;
  - the baseline's own stats (`baseline.py:62`, "for the later comparison with
    the multi-agent graph").
- **Open design questions** for `spec.md`:
  1. **Money now or at 3.4?** Either a price table in `config.py` and a cost
     line in the output, or only per-model token counts, priced by 3.4. Note
     PROGRESS.md's "a price table would drift".
  2. **Where the breakdown lives:** in `GraphState` (a per-node tally,
     reduced like `Tally`), or only in the trace. 3.4 reads state, not
     Langfuse.
  3. **What a span carries.** Inputs and outputs as LangGraph's callback sends
     them, or explicit names, metadata and readable summaries per node; tags
     for the model and the worker position.
  4. **The baseline:** does it get the same per-model breakdown in this intent,
     so 3.4 compares like with like, or later?
  5. **A Langfuse that can't be reached:** stay silent as now, or one line in
     the output saying the trace wasn't sent.
  6. **The local Langfuse note:** a README section only, or also a check
     command (for example `mediathek config` reporting that Langfuse can be
     reached).

## Assumptions I made

- **It's a feature, and Reviewed.** It changes user-facing output, and
  `tracing.py` and `config.py` are Reviewed paths in REVIEW-POLICY. A live
  check is owed: the trace can only be judged in Langfuse.
- **`blocked_by: 15`.** The reader and synthesiser nodes must exist before
  their spans and spend can be counted and shown. Spec and plan can be drafted
  now; building waits for §15 to merge.
- **The 3 checkpoint questions** are the two from §9's live check plus one
  simple lookup. The spec names them, or picks from `evals/questions.yaml`.
- **Per-model tokens are the minimum.** Even if money waits for 3.4, the tally
  must split strong from cheap. Without that split, no later step can price a
  run.
