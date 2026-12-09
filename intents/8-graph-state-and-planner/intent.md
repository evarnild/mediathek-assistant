<!-- generated-by: mediathek-assistant/intent@0.3.0 -->
# §8 — The graph's state and its planner: a question becomes 1–5 search briefs

**Type:** feature
**Originator:** me (owner): "2.1 state.py and planner from OUTLINE.md"
**Source:** `OUTLINE.md` → "Plan", Session 2, step 1 ("`state.py` and
`planner`, with structured output"); `OUTLINE.md` → "Architecture" (State,
Nodes, Limits); `PROGRESS.md` (`next: 2.1`, and the open question on loose
channel matching); `docs/specs/README.md`, row 2.1 ("not started")

## Problem

The project measures when a multi-agent graph beats a single agent
(`OUTLINE.md` → "Why this project exists"). The single-agent baseline exists
(§4) and so does the eval set (§5), but the graph has nothing yet: no shared
state for its nodes, and no planner.

The outline asks for:
- **State** holding the question, the plan (a list of search tasks, each with
  a brief), worker results, extracted quotes, the draft, verifier findings,
  the loop count, the approval status, and a cost and token tally. "Write each
  decision to state once, by its owner."
- **A `planner` node** that "turns the question into 3–5 search tasks, each a
  brief: goal, query terms (German and English), channel or time filters,
  expected output". It "owns the plan", and its "effort scales with the
  question: simple questions get 1 task".
- **Limits:** at most 5 workers (`max_workers` in `config.py`, 1–5), and a
  token or cost budget per run. When a limit is hit, partial results with the
  gap stated.

Every later step of sessions 2 and 3 (fan-out workers, subtitle reader,
synthesiser, verifier, editor gate) reads or writes this state, and the
workers run whatever the planner plans. Getting the plan's shape wrong now
costs a rework in every later step.

## Outcome

- The graph state exists, typed, with every field the outline lists and one
  named owner per field. Fields that later steps fill exist as empty defaults,
  so later steps add behaviour, not schema churn.
- Given a question, the planner returns a validated plan of 1 to
  `max_workers` search briefs (goal, German and English query terms, optional
  channel and time filters, expected output), using the strong model with
  structured output. A simple lookup yields 1 brief; a breadth question
  yields several. A reply that fails validation is handled by a stated rule,
  not a crash.
- The owner can run the planner on a real question and read the plan, and see
  it as its own step in Langfuse.
- The suite proves the planner's behaviour with a fake model: no network, no
  model call.

## Constraints

- **Layers** (`CLAUDE.md` → "Architecture"): the state models and the plan's
  validation are pure core (`state`); the planner node is an agent
  (`nodes`); the core imports no model or graph library. A new module goes
  into `tests/test_architecture.py`.
- **One home per value:** the planner's model is `model_strong`; limits live in
  `config.py`; the prompt lives only in `src/mediathek/prompts/`.
- **No temperature or other sampling parameter** on the model
  (`REVIEW-POLICY.md` pass 9; spec B7 of §4): a test builds the planner's
  request offline.
- **Cost:** one strong-model call per question for the plan. The live check
  costs a few cents.
- **Untrusted input:** the question is user text, and the plan's query terms
  go to MediathekViewWeb in the next step. The prompt and the validation keep
  the plan to search briefs only.
- **New dependency:** `langgraph` arrives with the intent that first imports
  it. If this intent builds any graph, the plan says why.
- **Out of scope:** running the briefs (`search_worker`, step 2.2), quotes,
  the synthesiser, the verifier and its loop back to the planner (session 3:
  the planner's input from verifier gaps is a later change), the editor gate,
  the SQLite checkpointer, and the eval runs.
- **Same output:** the graph will end in the same `Answer` the baseline
  produces (`state.Answer`); nothing here changes it.

## Type-specific questions

### Feature
- **Users:** the owner, running `mediathek` on research questions and reading
  traces; later, the eval runner comparing graph and baseline.
- **What exists today:** `state.py` holds the baseline's `Answer`, `Item`,
  `Group`, `Quote` and the draft models with `build_answer` (§4);
  `config.py` has `model_strong`, `model_cheap` and `max_workers` (1–5); the
  `MediathekClient` (§2) takes a `SearchQuery`; no graph, no planner, no
  `nodes.py`, and `langgraph` is not installed.
- **Open design questions for the spec:**
  1. **How the owner sees a plan in this step.** A `mediathek plan
     "<question>"` command that prints the briefs, a `--plan-only` flag on
     `ask`, or a minimal LangGraph graph `START → planner → END` run from a
     test and Langfuse only. This decides whether `langgraph` arrives now.
  2. **State type:** one Pydantic model or a TypedDict. LangGraph's fan-out
     in step 2.2 merges worker results through a reducer
     (`Annotated[list, operator.add]`), which works with both but reads
     differently.
  3. **The brief's fields and limits:** how many query terms per language,
     whether a brief may name several channels, the time filter's form
     (absolute dates, "since", or a relative window), and how a brief maps to
     the existing `SearchQuery` so step 2.2 has nothing to translate.
  4. **"Simple gets 1 task":** decided by the model alone (prompted), or also
     checked (for example, a test set of simple and breadth questions with the
     expected brief counts).
  5. **An invalid plan:** retry once with the validation errors, fall back to
     one brief built from the question, or stop the run as partial.
  6. **Loose channel matching** (`PROGRESS.md`: the query `zdf` returned a
     `ZDF-tivi` hit): whether the planner's channel filter means an exact
     channel, and whether the planner or the worker enforces it.
  7. **The cost and token tally:** whether this step starts it (the planner's
     call is the first cost) or step 2.4 adds it.

## Assumptions I made

- The type is feature: new behaviour with design questions.
- `review_tier: reviewed`: the planner ships a model prompt
  (`src/mediathek/prompts/**`), and its query terms go to an external system
  in the next step.
- No `blocked_by`: §4 and §5 are merged, and nothing else in flight is a
  prerequisite.
- The eval set's holdout questions stay out of the planner prompt's examples
  and of any test that tunes the planner (`OUTLINE.md` → "Things to keep
  straight").
