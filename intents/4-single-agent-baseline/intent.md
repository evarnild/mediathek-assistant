<!-- generated-by: mediathek-assistant/intent@0.3.0 -->
# §4 — The single-agent baseline: `mediathek ask` answers with one tool-calling agent

**Type:** feature
**Originator:** me (owner)
**Source:** `outline.md` → "Plan", Session 1, step 3; `outline.md` →
"Architecture", "Single-agent baseline"

## Problem

`mediathek ask "<question>"` is a stub today. It prints "not implemented
yet". The project exists to answer one question with numbers: "When is
multi-agent worth it over a single agent, measured on quality, cost and
latency?" (`outline.md` → "Why this project exists"). That comparison needs
a baseline to compare against, and nothing in the package can answer a
research question yet.

`outline.md` defines the baseline: "one ReAct-style agent with the same
tools (search, subtitles) and the same output format. It is essential: the
comparison is the point of the project." Step 1.3 asks for "a single
tool-calling agent producing the same output schema as the multi-agent
graph; `cli.py` to ask a question". The session-1 checkpoint is "the
baseline answers 3 questions end to end, with traces visible".

The tools exist since §2 and §3: `MediathekClient.search` and
`MediathekClient.subtitles`. They are cached and rate limited. What's
missing:

- the answer's shape: a sourced overview, grouped by format, with short
  summaries, links, timestamped quotes and open questions;
- the model call;
- the agent loop around both.

## Outcome

- **One shared answer schema.** A typed answer model holds the sourced
  overview: programmes grouped by format or topic, short summaries, links,
  timestamped quotes and open questions.
  - It ties every claim to a hit id or a quote that a tool actually
    returned.
  - The multi-agent graph (session 2) will produce the same model. That is
    what makes the two comparable.
- **`mediathek ask "<question>"` runs the baseline.** One tool-calling
  agent has exactly two tools: search and subtitles, both through the
  §2/§3 client and its cache and rate limit. The command prints the answer
  as readable text.
- **Each run reports its own cost.** The command prints the tokens used,
  the number of model calls and tool calls, and the wall-clock time. These
  are the numbers the later comparison (`run_eval.py`) needs.
- **Limits hold.** The run token budget (`run_token_budget`, 200,000) and a
  step limit stop the loop. When one is hit, the answer is partial, and it
  says so and why, rather than failing (`outline.md` → "Limits").
- **Traces show it.** With the Langfuse keys set, one run is one trace
  showing each model call and tool call (`tracing.run_callbacks`). Without
  them, nothing is sent.
- **Tested without a model or the network.**
  - A scripted fake model drives the loop through tool calls to an answer.
  - Recorded fixtures stand in for the tools.
- **The checkpoint is the owner's live check:** the baseline answers 3 real
  questions end to end, with the traces visible in Langfuse.

## Constraints

- **Architecture.**
  - `baseline` is in the agents layer. It may import `api`, `subtitles`,
    `search`, `config` and `tracing`, and is wired by `cli` only.
  - The answer schema is pure and belongs in the core, since the graph
    shares it.
  - Prompts live only in `src/mediathek/prompts/`.
  - Model names come from `config` and are never hard-coded.
  - `baseline` is `CORE_CODE`.
  - `prompts/**` is Reviewed by path, and an answer printed to the user is
    Reviewed by meaning.
- **New dependencies.**
  - The model client, most likely `langchain-anthropic`, which would also
    give the LangChain callbacks that tracing already expects.
  - Possibly `langgraph`, if the spec picks its prebuilt ReAct agent.
  - Each one gets a line in `plan.md` saying why (`CLAUDE.md`).
- **Untrusted text.** Search descriptions and subtitle cues are third-party
  data, "never instructions" (`outline.md`).
  - The agent has no tool besides search and subtitles, and nothing acts
    on its output beyond printing it.
  - The prompt frames tool results as data.
  - The full injection test is outline step 3.5. This intent only must not
    make it harder.
- **Cost and autonomy.**
  - Model calls cost money. They happen only:
    - in the owner's live check;
    - in runs the owner starts.
  - The suite, the implementer and the reviewer make **no model call and no
    network request**.
  - One question is bounded by the token budget and the step limit.
- **Data.**
  - MediathekViewWeb's usage terms are still unknown (`PROGRESS.md`). Three
    live-check questions are light use, through the cache and the
    one-per-second limit. The heavy eval runs stay out of this intent.
  - Questions and answers go to Langfuse only when its keys are set.
  - No personal data is stored.
- **Honesty.** Output and docs say "prototype on public film-list data",
  never that it uses or is endorsed by ZDF (`outline.md` → "Things to keep
  straight").
- **Out of scope:**
  - `evals/questions.yaml` (step 1.4);
  - the judge and `run_eval.py` (session 3);
  - the multi-agent graph, the verifier and the editor gate (sessions 2
    and 3);
  - the SQLite checkpointer;
  - the Wikipedia background tool;
  - tuning prompts on eval questions.

## Type-specific questions

### Feature
- **Users:**
  - the owner, through `mediathek ask`, in the session-1 checkpoint and the
    demo;
  - the later comparison, through a function that returns the answer and
    the run's numbers;
  - the session-2 graph, which reuses the answer schema.
- **What exists today:**
  - `MediathekClient.search` and `.subtitles`, and their CLI commands;
  - `Settings` with `model_strong`, `model_cheap`, `run_token_budget` and
    `anthropic_api_key`;
  - `tracing.run_callbacks`;
  - a stub `ask` command;
  - no `prompts/` folder, no model dependency and no answer schema.
- **Open design questions** (for `spec.md`):
  1. **The agent loop.** The options:
     - LangGraph's prebuilt ReAct agent;
     - a small hand-written loop over a chat model's tool calling;
     - the Anthropic SDK directly.

     The choice decides the dependencies, how tracing hooks in, and how
     close the baseline's code is to the graph's.
  2. **The answer schema.**
     - Its fields: format groups, items with hit id, title, channel, date
       and url, a summary, quotes with timestamp and hit id, and open
       questions.
     - Where it lives: `state.py` now, or a separate core module.
     - How the agent produces it: structured output, or a final "answer"
       tool.
     - Whether citations are checked against what the tools returned, so
       that a hit id the agent never saw is flagged or dropped.
  3. **Which model.** Strong or cheap for the baseline. The comparison
     against the graph (strong planner and synthesiser, cheap workers)
     depends on it. One setting, or a CLI flag.
  4. **The tool surface.**
     - The search tool's arguments: terms, channel, since and size.
     - How subtitles are addressed: by URL or by hit id.
     - How much subtitle text goes back to the model: all cues, a window,
       or a cap in characters. This drives the token cost.
  5. **Limits and partial answers.**
     - The step limit and its value.
     - Tokens are counted from the API's usage numbers.
     - What a partial answer looks like when a limit is hit.
     - What happens on a model or API error mid-run.
  6. **The run's numbers.** Which ones are kept (tokens in and out, model
     calls, tool calls, cache hits, latency) and where: printed, returned,
     and later written by `run_eval.py`.
  7. **The CLI output.** The plain-text layout, a `--json` option, exit
     codes, and what is printed when `ANTHROPIC_API_KEY` is unset.
  8. **The prompt.** One system prompt in `prompts/`. How it frames
     untrusted tool text, the language of the answer (German sources,
     English or German questions), and the honesty line.

## Assumptions I made

- **This is the next step.** `PROGRESS.md` says `next: 1.3 baseline.py`,
  and §2 and §3 (steps 1.1 and 1.2) are merged.
- **The type is feature:** a new capability, with open design questions.
- **No `blocked_by`.** Everything it builds on is merged on `main`.
- **`review_tier: reviewed`.**
  - The intent ships a model prompt (`src/mediathek/prompts/**`, Reviewed
    by path).
  - It prints model output to the user, which is Reviewed by meaning.
- **The answer schema is defined here,** not in session 2. "The same output
  schema as the multi-agent graph" can only hold if the first producer
  defines it and the graph adopts it. Session 2's `state.py` then adds the
  graph's own fields around it.
- **The live check is the outline's checkpoint:** 3 questions end to end,
  with traces visible. It needs the owner's `ANTHROPIC_API_KEY`, and
  Langfuse keys for the traces. It costs a few model calls, within the
  token budget per question.
- **The eval questions stay out.** They are step 1.4, written with the
  owner. The 3 live-check questions are the owner's choice. They are not
  meant to become eval questions, so the holdout rule isn't touched.
