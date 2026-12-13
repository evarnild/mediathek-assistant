<!-- generated-by: mediathek-assistant/spec@0.3.0 -->
# §17 spec — Tracing per node and a cost tally the comparison can use

Accepted intent: [intent.md](intent.md)

Written against `main` at `57b0e00`. §15 (subtitle reader and synthesiser) is
not merged yet, and this spec cites its spec, not its code. Building waits for
§15 (`blocked_by: 15`).

## Sources that apply

| Source | What it settles |
| --- | --- |
| `OUTLINE.md` → "Plan", Session 2, step 4 | "Langfuse tracing per node, and a cost tally in state." Checkpoint: "the graph answers the same 3 questions. In the trace, Eric can point to the plan, the parallel workers and the condensed results." |
| `OUTLINE.md` → Session 3, step 4 | The comparison measures "cost per question; latency; number of steps", baseline against graph. |
| `OUTLINE.md` → "Architecture" → Limits | "a token or cost budget per run". |
| `intents/8-graph-state-and-planner/spec.md` | B11: one `mediathek-graph` trace per run, the question as its input. I6: the tally "is added to, not owned". I7: the question is user text sent to Langfuse. |
| `intents/9-search-workers/spec.md` | B9, B10: each worker adds its calls and tokens to `tally`, and its update holds only `worker_results` and `tally`. B13: the `research` stats line. |
| `intents/15-subtitle-reader-and-synthesiser/spec.md` | B4: one cheap-model call per reader. B8: a reader's update is `quotes`, `reader_gaps`, `quotes_unsupported`, `tally`. B9: the synthesiser's one strong-model call. B15: its update is `answer`, `tally`. B17: the `research` output. |
| `intents/4-single-agent-baseline/spec.md` | `RunStats` (`baseline.py:62`): "What one run cost, for the later comparison with the multi-agent graph." |
| `src/mediathek/state.py:322-328` | `Tally`: `model_calls`, `input_tokens`, `output_tokens`. Its docstring says "Cost in money is computed from tokens at report time, not stored." B4 below keeps that rule. |
| `PROGRESS.md` | "Run budget is in tokens (200000), not money: token counts come from the API, a price table would drift." The budget stays in tokens. |
| The owner's answers, 2026-12-13 (this spec's question round) | Money now: "A price per million input/output tokens per model in config.py (overridable by env), and a cost line in the output". The baseline gets the same breakdown in §17. When the trace can't be sent, "one line on stderr says the trace was not sent, with the host". |
| Claude API model table (claude-api reference, cached 2026-11-03) | `claude-sonnet-5-5` $2.00 / $10.00 and `claude-haiku-5-5` $0.10 / $0.50 per million input / output tokens. Haiku's price holds "for prompts up to 100K tokens ($0.50 / $2.50 beyond)". |
| `src/mediathek/tracing.py` | Tracing is on only with both keys. The handler is LangChain's Langfuse `CallbackHandler`, and the docstring says "a failure there is only logged as a warning". |

## Behaviour

**Spend**

- **B1. A spend line per node and model.** Each node that calls a model
  returns, with its `tally` increment, one spend line:
  - `node`: `planner`, `search_worker`, `subtitle_reader` or `synthesiser`;
  - `position`: the brief or hit position for a worker or reader, else none;
  - `model`: the model id it called;
  - `model_calls`, `input_tokens`, `output_tokens`: the same counts it adds to
    `tally` (§8 I6);
  - `seconds`: the node's own elapsed time, measured around its whole body.

  A node that makes no model call returns a line with zero calls. That covers
  a worker without hits (§9 B6), a spent budget, and the synthesiser with no
  hits (§15 B13). A failed call still counts as a call, as the tally does
  today.
- **B2. The state field.** `GraphState.spend` is a tuple of spend lines,
  merged by concatenation: added to, owned by no node, like `tally` (§8 I6).
  The sums of `model_calls`, `input_tokens` and `output_tokens` over `spend`
  always equal `tally`. `tally` keeps its job: the budget check.
- **B3. Prices.** `config.py` holds one price per model:
  - `model_prices`, a mapping from model id to (USD per million input tokens,
    USD per million output tokens);
  - defaults `claude-sonnet-5-5: (2.00, 10.00)` and `claude-haiku-5-5:
    (0.10, 0.50)`, in a comment dated to the price table they came from;
  - overridable with `MEDIATHEK_MODEL_PRICES` (JSON);
  - every price ≥ 0, validated as the other settings are.
- **B4. Cost, at report time (pure).** A pure function takes spend lines and
  the prices and returns the cost in USD per line and in total, computed as
  `input_tokens × in / 1e6 + output_tokens × out / 1e6`. A line whose model
  has no price has an unknown cost (`None`), and so does the total. The
  output then says which model is unpriced. Cost is never stored in state.
- **B5. Per-node summary (pure).** A pure function groups the spend lines by
  (`node`, `model`) in graph order (planner, search_worker, subtitle_reader,
  synthesiser). For each group it gives:
  - the count of instances;
  - the summed calls and tokens;
  - the cost;
  - `seconds`: the longest instance, since parallel instances overlap, so the
    longest is the wall time.

**Output**

- **B6. `mediathek research`.**
  - After §15 B17's blocks and before the stats line, a `Spend:` block with one
    row per B5 group: `<node> ×<n>  <model>  <calls> calls  <in>+<out> tokens
    <s> s  $<cost>`. `×<n>` appears only when n > 1, and the cost has 4
    decimals, or `?` when unknown.
  - The stats line gains ` · $<total>` at its end, or ` · $? (no price for
    <model>)`.
  - `--json`: `stats` gains `cost_usd` (a number or null) and `spend` (the
    groups, with `node`, `model`, `instances`, `model_calls`, `input_tokens`,
    `output_tokens`, `seconds`, `cost_usd` and `lines`). `lines` holds each
    instance's own spend line, in position order, with `position`,
    `model_calls`, `input_tokens`, `output_tokens`, `seconds` and `cost_usd`
    (amended 2026-12-13, owner's decision "17B": I1 asked for the instance
    lines in `--json`, and B6 had only the groups).
  - Existing keys and lines keep their wording.
- **B7. `mediathek plan`.** The same, for its one planner group: the stats
  line's cost suffix, and `cost_usd` and `spend` in `--json`.
- **B8. The baseline (`mediathek ask`).**
  - `RunStats` gains `spend`: one group, node `baseline`, the run's model, and
    its calls, tokens and latency. It also gains `cost_usd`, priced by B4.
  - `ask`'s stats line gains the same cost suffix, and `--json` the two fields.
  - A failed run (`BaselineError` with stats) reports them the same way.

**Tracing**

- **B9. One trace, readable.** With tracing on, a run gives one trace named
  `mediathek-graph` (§8 B11):
  - **input:** the question;
  - **output:** the final answer when there is one (§15), otherwise the plan
    and the condensed worker results;
  - **metadata:** `{"command": "research" | "plan"}`;
  - **child spans** named by node (`planner`, `search_worker`,
    `subtitle_reader`, `synthesiser`). Each worker and reader span carries
    metadata `position` and its brief's `goal`; each model call nests inside
    its node, under the model's name;
  - **each node span's output** is its update as readable JSON: the plan, a
    condensed worker result, a reader's quotes, the answer. Never Python
    reprs.

  The parallel workers, and likewise the readers, have overlapping start and
  end times.
- **B10. The baseline's trace.** `ask` traces as today, plus metadata
  `{"command": "ask"}`.
- **B11. A trace that wasn't sent.** With both keys set, if the run's trace
  could not be delivered, the command prints one line on stderr after its
  output: `trace not sent: Langfuse at <host> <reason>`. The reason is
  `could not be reached` or `rejected the keys`. Its exit code is unchanged,
  and no traceback is printed. Delivery can't be confirmed when the host is
  unreachable or the export fails, so the line is printed then too. With
  tracing off (no keys), nothing is printed, as today.
- **B12. Langfuse in the README.** A short section on running a local
  Langfuse, for someone who has never done it:
  - where the compose file comes from (Langfuse's own self-hosting docs);
  - `LANGFUSE_HOST=http://localhost:3000`;
  - the keys come from the project's Settings → API Keys;
  - after resetting a Langfuse database, create new keys;
  - B11's line is the sign that something is wrong.

## Interpretations

- **I1. "Per node."** A node is a graph node. Parallel instances (workers,
  readers) are summed into one row (B5), and each instance's own line stays in
  `spend` and in `--json`. The verifier and the editor's review are added by
  their own steps.
- **I2. "Latency" per node.** A node's `seconds` is measured inside it, so for
  parallel nodes the row shows the longest instance (wall time), not the sum.
  The run's total latency stays the stats line's existing figure, measured
  around the whole run.
- **I3. "A cost tally in state."** The state holds the tally's raw material:
  spend lines with tokens per model. Money is computed from it at report time
  (B4). That keeps `state.py`'s rule ("Cost in money is computed from tokens at
  report time, not stored") and PROGRESS.md's concern about drifting prices: a
  changed price reprices an old run's record, not its tokens.
- **I4. Haiku's 100K tier.** Prices are per model, at the ≤100K-prompt rate.
  The project's cheap calls are a few thousand tokens (§9 B6, §15 B4's 12,000
  characters), far below 100K, so one price is enough. B3's comment says so.
- **I5. "Readable in the UI."** Readable means a node's output shows as named
  JSON fields (the plan's briefs, a worker's hits with `why`, quotes with
  timestamps, the answer's text), not a Python object repr or an opaque blob.
  Whether Langfuse shows it that way is judged in the live check.
- **I6. "Could not be delivered".** The plan picks the mechanism from what the
  installed Langfuse SDK reports: a flush result, the exporter's failure, or a
  health check of the host before the run. A health check sends nothing but a
  request to the host the trace already goes to.

## Acceptance criteria

- **AC1** (B1, B2). For every node, a faked run's `spend` holds one line per
  instance with the node, position, model and counts. The sums over `spend`
  equal `tally`, including a failed call, a worker without hits, and a spent
  budget. *(Tests: `tests/test_nodes.py`, `tests/test_graph.py`.)*
- **AC2** (B3). The defaults hold the two prices. `MEDIATHEK_MODEL_PRICES`
  overrides them. A negative price or malformed JSON is a settings error with
  the variable named. *(Test: `tests/test_config.py`.)*
- **AC3** (B4, B5). Pure tests:
  - a known line gives its exact cost;
  - an unpriced model gives `None` and names the model;
  - groups come in graph order with instances counted, tokens summed, seconds
    the maximum and cost summed.

  *(Tests: the module's own test file.)*
- **AC4** (B6, B7). On a faked run, `research` and `plan` print the `Spend:`
  block and the cost suffix exactly, and `--json` carries `cost_usd` and
  `spend` with the existing keys unchanged, each group with its instance
  `lines` (two workers give one `search_worker` group with two lines); an
  unpriced model prints `$?`.
  *(Test: `tests/test_cli.py`.)*
- **AC5** (B8). A faked baseline run's `RunStats` carries the `baseline`
  group and the cost. `ask`'s line and `--json` show them, and so does a
  failed run's stats. *(Tests: `tests/test_baseline.py`, `tests/test_cli.py`.)*
- **AC6** (B9, B10). With a fake callback handler recording runs, a faked
  graph run shows:
  - the root run named `mediathek-graph`, with the question as input and the
    `command` metadata;
  - child runs named by node, worker and reader runs with `position` and
    `goal` metadata;
  - node outputs that serialise as JSON.

  *(Test: `tests/test_graph.py` or `tests/test_tracing.py`.)*
- **AC7** (B11). With keys set and the delivery faked as failing (unreachable,
  then rejected), each command prints exactly the B11 line on stderr, exits as
  it would without tracing, and prints no traceback. With no keys, nothing is
  printed. *(Tests: `tests/test_tracing.py`, `tests/test_cli.py`.)*
- **AC8** (B12). The README section exists and names the four points
  (manual check in review).
- **AC9** (the outline's checkpoint; live check, by the owner). With a local
  Langfuse running and the keys loaded, `research` on three questions:
  1. "Welche ZDF-Sendungen gibt es über das Bienensterben?"
  2. "Welche Dokumentationen und Reportagen gibt es über Leuchttürme an der
     Nord- und Ostsee?"
  3. "Gibt es Beiträge über die Restaurierung der Gorch Fock?"

  For each run:
  - the `Spend:` block's totals match the stats line;
  - the cost is plausible against the token counts, and in the Langfuse UI the
    owner can point to the plan, the overlapping workers with their condensed
    results, the readers' quotes and the answer;
  - then, with the Langfuse containers stopped, one run prints the B11 line
    and still exits 0.

## Non-functional

- **Boundaries:**
  - spend lines, cost and grouping are pure, in core. `state.py` is at 489 of
    500 lines, so they go in a new core module, with `GraphState` gaining only
    the `spend` field;
  - prices are in `config.py`;
  - the Langfuse delivery check is in `tracing.py`;
  - presenting is in `cli.py`;
  - `baseline.py` is at 494 lines, so its change may need a budget line in the
    plan.
- **Data:** the trace carries what §8 I7, §9 and §15 already send to
  Langfuse, now as JSON: the question, the plan, condensed results, quotes and
  the answer. No key, no personal data, and nothing about the user's machine
  beyond the host in B11's local message.
- **Model use:** no new model call. Counts come from the replies'
  `usage_metadata`, as today.
- **Autonomy:** unchanged. B11 informs and does not retry.

## Out of scope

- A budget in money: `run_token_budget` stays in tokens.
- The comparison itself (3.4), the verifier (3.1) and the editor's review
  (3.2).
- Prompt-cache pricing: the project sends no `cache_control`.
- Langfuse's own cost tracking: Langfuse can price generations itself.
  Whether its numbers match B4's is noted in the live check, not built on.
- Changing `tracing_enabled`'s rule.

## Assumptions I made

- **The spend line is new, rather than per-model fields on `Tally`.** A line
  per instance keeps §8 I6 (each node returns only its own increment), gives
  the per-node breakdown and the per-model split at once, and leaves `Tally`
  and its budget checks untouched.
- **Prices keyed by model id, not by role.** A user who changes
  `MEDIATHEK_MODEL_CHEAP` then gets `$?` instead of a wrong price.
- **USD,** because the provider's table is in USD. No currency conversion.
- **The third checkpoint question** (Gorch Fock) is mine. It is a narrow
  lookup, so the checkpoint has one simple question beside the two breadth
  questions from §9's live check.
- **B11's line goes on stderr,** so `--json` on stdout stays valid JSON.
