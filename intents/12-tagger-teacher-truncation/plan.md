<!-- generated-by: mediathek-assistant/build-plan@0.3.0 -->
# §12 plan — The tagger's teacher spends its output cap on something other than text

Intent: [intent.md](intent.md)

Approved before any code exists. If the plan turns out wrong mid-execution,
stop, fix the plan, and re-approve — don't push through.

## Goal

The teacher call records what came back (`stop_reason`, content block types),
asks the model not to think where the model allows that, and the run tells a
cut-off reply apart from a schema failure: cut-off items are retried on a
rerun, real schema failures are not, and every token still counts against the
cumulative budget.

## What the non-text output is (settled from the API reference, confirmed live)

The claude-api reference (cached 2026-11-03, "Thinking & Effort"):
- **Claude Haiku 5.5:** adaptive thinking is **on by default** when `thinking`
  is omitted; `{type: "disabled"}` is accepted at effort `high` or below (its
  default effort is `medium`). Thinking `display` defaults to `"omitted"`, so a
  thinking block arrives with empty text but its tokens are billed as output.
- **Claude Sonnet 5.5** (`model_strong`): thinking on by default;
  `{type: "disabled"}` returns a 400; thinking is turned off with
  `{type: "between_tools"}` (accepted at effort `high` or below; its default is
  `high`), with no other field.
- **Claude Opus 5.5 and Fable/Mythos:** thinking can't be turned off.

That matches the probe exactly: 8 replies used the whole 120-token cap on an
(empty-looking) thinking block and never reached text. The live check confirms
it on the fixed script, whose records now carry the block types.

## Risks

- **A wrong off-switch fails only live.** The script calls the `anthropic` SDK
  2.18.0 directly, which validates nothing locally. The table below is the only
  place that names a form; a model without an entry is refused before any paid
  call (no silent default). The live check runs both teachers.
- **Retrying the wrong items** would bias the labels (sampling until the schema
  passes). Only cut-off replies are retried; the test pins that a complete
  invalid reply is not.
- **Double counting / lost history.** Retried items keep their old dropped line;
  the budget sums every line, old and new (it already does: `label_run`,
  `label.py:80-82`). `done` must exclude only retryable dropped ids.
- **Encoding on Windows:** write files as UTF-8 (a cp1252 write broke a §11
  commit). CRLF endings preserved.
- **Stale line citations:** re-read before building.

## Verified against the codebase

Re-read on `main` at `6e9e08d`.

- `experiments/tagger/label.py:38` — `MAX_OUTPUT_TOKENS = 120`.
- `experiments/tagger/label.py:43-47` — `Reply(text, input_tokens,
  output_tokens)`, frozen dataclass.
- `experiments/tagger/label.py:60-121` — `label_run`: `earlier = labels +
  dropped`, `done = {ids}` (`:80-81`), `used` sums both files' tokens (`:82`);
  a failed parse appends `{**meta, "raw": reply.text}` to the dropped file
  (`:104-107`); report keys `labelled`, `dropped_schema_failures`,
  `skipped_already_done`, `tokens_used`, `stopped` (`:114-122`).
- `experiments/tagger/label.py:124-142` — `anthropic_teacher(model)`:
  `client.messages.create(model=…, max_tokens=MAX_OUTPUT_TOKENS, system=…,
  messages=…)`, text joined from `type == "text"` blocks, no `thinking`, no
  `stop_reason` read.
- `experiments/tagger/label.py:206-235` — `main`; `run --model` defaults to
  `Settings().model_strong` (`:214`, `:229`).
- `tests/test_tagger_experiment.py:77-84` — `fake_teacher(replies, tokens)`
  returns `label.Reply(text, *tokens)`; `:87` drop test; `:109` budget and
  resume test; `:125` budget smaller than one call.

## Where this goes

- **Modules touched:** `experiments/tagger/label.py`,
  `experiments/tagger/README.md` (the step-3 row and open point 2: a cut-off
  is retried, the budget counts it), `tests/test_tagger_experiment.py`.
- **New modules:** none.
- **Why there:** experiment code, contained in `experiments/tagger/`; no
  product module changes.
- **Budget lines:** none.

## Subtasks

1. **Failing tests first** in `tests/test_tagger_experiment.py`
   (`fake_teacher` gains optional `stop_reason` and `blocks`):
   - a reply with no text and `stop_reason="max_tokens"` is appended to the
     dropped file with `stop_reason`, `blocks` (e.g. `["thinking"]`) and
     `cut_off: true`, counted in a new report key `cut_off`, not in
     `dropped_schema_failures`;
   - a complete reply (`end_turn`) that fails the schema is counted in
     `dropped_schema_failures` with `cut_off: false`;
   - labelled records carry `stop_reason` and `blocks`;
   - a rerun retries the cut-off item and a **legacy** dropped line (no
     `stop_reason`, empty `raw`, `output_tokens == 120`), and skips the
     schema-failure item; the old lines stay; `tokens_used` includes the first
     attempts' tokens;
   - the thinking settings: `thinking_off("claude-haiku-5-5") ==
     {"type": "disabled"}`, `thinking_off("claude-sonnet-5-5") ==
     {"type": "between_tools"}`, and an unknown model (e.g.
     `claude-opus-5-5`) raises a clear error **before** any call (via `main`
     with `run --model claude-opus-5-5`: exit non-zero, no teacher built);
   - the request: `anthropic_teacher` with a fake client object (no network)
     sends `thinking` from the table, `max_tokens=120`, and no `temperature`,
     `top_p` or `top_k`; it returns `stop_reason` and the block types.
   Commit them failing, saying so.
2. **The fix** in `label.py`:
   - `Reply` gains `stop_reason: str | None = None` and `blocks: tuple[str, ...]
     = ()`.
   - `THINKING_OFF = {"claude-haiku-5-5": {"type": "disabled"},
     "claude-sonnet-5-5": {"type": "between_tools"}}` with a comment citing
     the API reference's thinking table and why (thinking fills the 120-token
     cap); `thinking_off(model)` matches exact names and raises
     `ValueError("no known way to turn thinking off for <model>; …")`.
   - `anthropic_teacher(model)` calls `thinking_off(model)` when built (so
     `main` fails before any call), passes `thinking=…`, returns `stop_reason`
     and block types. The client is injectable for the test (a keyword
     argument defaulting to the real one).
   - `label_run`: a reply is **cut off** when `stop_reason == "max_tokens"`;
     records carry `stop_reason`, `blocks`, `cut_off`; the report has
     `cut_off`; `done` excludes dropped ids whose latest line is cut off
     (`cut_off` true, or legacy: no `stop_reason`, empty `raw`,
     `output_tokens >= max_output_tokens`); `used` still sums every line.
   `npm run verify` green, checking the exit code directly.
3. **README** (`experiments/tagger/README.md`): step 3's row and open point 2
   say what a cut-off is, that it is retried on a rerun, that its tokens count,
   and that the teacher must be a model in `THINKING_OFF`. `HANDOVER.md`'s
   step 3 note likewise (one line).
4. **Bookkeeping:** Progress entry, `status: in-review`.

## Tests

| Behaviour | Test | Mutant it kills |
| --- | --- | --- |
| cut-off told apart | the max_tokens fake reply | `cut_off` always false; counted as schema failure |
| schema failure not retried | the end_turn invalid reply, rerun skips it | `done` excluding every dropped id |
| cut-off retried, history kept | the rerun test | `done` unchanged (no retry); old line removed |
| legacy line retried | the legacy dropped line | legacy rule removed; `>=` vs `>` on the cap |
| budget counts every attempt | `tokens_used` after the rerun | `used` summing only the latest line per id |
| thinking off per model | `thinking_off` cases; request has `thinking` | wrong form for a model; `thinking` not sent |
| unknown model refused before a call | `main` with `claude-opus-5-5` | silent default (no thinking param) |
| recorded fields | labelled and dropped records | `stop_reason`/`blocks` not written |
| no sampling params | the request test | `temperature=0` added |

## Validation

- `npm run verify` green; `npm run check:intent` PASS.
- Live check (owed: real-model behaviour), by the owner in the §12 worktree
  with `ANTHROPIC_API_KEY` set, on a **fresh** data dir copy or the existing
  `data/tagger/` (the retry rule handles the probe's lines):
  1. `uv run python -m experiments.tagger.label run --token-budget <current
     tokens_used + 20000> --model claude-haiku-5-5` — no 400; every new record
     has `blocks` without `thinking` (or with it and text after it) and
     `stop_reason` `end_turn`; the probe's 8 cut-off items are retried; pass
     rate well above 38 %.
  2. The same with `--model claude-sonnet-5-5` on a few items (a small budget
     increment) — no 400 for `between_tools`; text replies.
  3. `--model claude-opus-5-5` — refused before any call, with the message.

## Assumptions I made

- The thinking facts come from the claude-api reference, not a live call; the
  live check is the proof. If either off-switch is refused live, the plan's
  table is wrong: stop and re-plan (fallback: keep thinking on with effort
  `low` and a larger cap).
- Turning thinking off is right for a short classification teacher: the
  experiment measures distillation of the labels, and thinking would add cost
  per item. The teacher prompt is unchanged.
- The exact-name table is the one home for the rule; dated or aliased names
  are not expected (the script's `--model` takes the plain ids).
- `HANDOVER.md` gets a one-line update because the experiment session reads
  it.

## Progress

<!-- The implementer appends here, one entry per phase: date, commits, what
shipped, test counts, anything that diverged from the plan. Nothing above
this line is the implementer's to edit. -->

### 2026-12-09 — build (implementer)

Commits: f04c1e4 (tests, red on purpose), then the fix, the README/HANDOVER lines and
a test for repeated cut-offs (hashes in `git log`). Shipped: `Reply.stop_reason`/`blocks`;
`THINKING_OFF` and `thinking_off()`; `anthropic_teacher(model, *, client=None)` sends
`thinking`, refuses an unknown model when built (before any call); `label_run` records
`stop_reason`, `blocks`, `cut_off`, reports `cut_off`, retries cut-off and legacy lines
(latest dropped line per id decides), keeps old lines, counts every line's tokens.
Tests: 73 in test_tagger_experiment.py, 658 in the suite (verify green).
Mutants (11): all killed (cut_off false, done keeps all dropped, no retry, legacy rule
removed, `>=` to `>`, wrong Haiku form, thinking not sent, silent default, fields
unwritten, temperature added); `used` summing only the latest line per id first survived,
so `test_repeated_cut_offs_all_count_and_the_latest_line_decides` was added and kills it.
Divergences: `main` with an unknown model raises ValueError (message names the model)
rather than returning a non-zero code; the existing teacher test now uses claude-haiku-5-5.

### 2026-12-09 — review round 1 rework (implementer)

Tests only, no change to label.py. Added `test_a_valid_label_at_max_tokens_is_labelled_not_cut_off`
(kills M14) and `test_a_legacy_line_with_text_at_the_cap_is_not_retried` (kills M20). Both mutants
applied and restored by copy: each killed by its test. Suite 660 tests.
