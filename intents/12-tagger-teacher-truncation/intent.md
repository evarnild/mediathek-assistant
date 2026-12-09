<!-- generated-by: mediathek-assistant/intent@0.3.0 -->
# §12 — The tagger's teacher spends its output cap on something other than text

**Type:** fix
**Originator:** the owner, running the tagger experiment's paid probe (step 3a)
**Source:** the owner's report: "Tagger step 3a with --model claude-haiku-5-5: 8 of
13 teacher calls return no text block and use exactly the 120-token output cap, so
they are dropped as schema failures (38% pass rate). label.py doesn't record
stop_reason or content block types." The owner asked the fix to record
`stop_reason`, to find out what the non-text output is (likely thinking) and turn
it off or allow for it, and to decide whether a rerun retries items in
`dropped.jsonl`.

## Problem

`experiments/tagger/label.py`'s `anthropic_teacher` (`:128-141`) calls
`client.messages.create(model=…, max_tokens=MAX_OUTPUT_TOKENS (120), system=…,
messages=…)` and keeps only the `text` blocks. With `claude-haiku-5-5` as the
teacher, 8 of 13 replies had **no text block at all** and used exactly 120 output
tokens: the reply was cut at the cap before any text, so `parse_label("")` fails
and the item is "dropped as a schema failure". The pass rate is 38 %.

The likely cause is a non-text block filling the cap first, most plausibly a
thinking block: recent models think by default (langchain-anthropic's docs list
adaptive thinking as the default on Sonnet 5 / Opus 5 families; whether Haiku 5.5
does is unverified). The script can't tell, because it records neither the
reply's `stop_reason` nor its content block types.

Two consequences beyond the pass rate:
- **The dropped count is wrong in kind.** A cut-off reply is not the teacher
  disagreeing with the schema, so `dropped_schema_failures` and the teacher's
  measured quality are misleading.
- **The budget is burned on it.** The budget counts every recorded call across
  reruns (`label_run`, `:80-82`), and a rerun skips every id in `dropped.jsonl`
  (`:81`, `done`). The probe has already spent 19,179 tokens, mostly on these
  failures; those items can never be labelled without deleting files by hand.

## Outcome

- Every labelled and dropped record carries the reply's `stop_reason` and the
  types of its content blocks.
- The non-text output is identified on a real call and handled: either turned
  off in the request, or allowed for (a cap that leaves room for it, with only
  text parsed). On the owner's re-probe with `claude-haiku-5-5` (and the default
  `model_strong`), no reply is cut at the cap without text, and the pass rate
  reflects the teacher's answers, not truncation.
- A rerun retries an item that was dropped because its reply was **cut off**
  (`stop_reason` `max_tokens`, or a legacy record with no text), and does not
  retry an item whose complete reply failed the schema. Every call's tokens,
  retried or not, still count toward the cumulative budget.
- The run report separates "cut off" from "schema failure".

## Decision: what a rerun retries

The owner asked the fix to decide.
- **Retry truncations, once per rerun; keep real schema failures dropped.** A
  cut-off reply says nothing about the item, so the item is still unlabelled. A
  complete reply that breaks the schema is the teacher's answer: retrying it is
  sampling until it passes, which would bias the labels and the teacher's error
  rate.
- **The spent tokens stay counted.** The budget is "the whole run, across
  reruns" (§6's rule, `README.md` open point 2); the probe's 19,179 tokens were
  really spent. The owner raises `--token-budget` to go on.
- **Legacy records** (the probe's, written before `stop_reason` existed): a
  dropped record with empty `raw` and `output_tokens` equal to the cap counts as
  cut off and is retried.
- `dropped.jsonl` keeps the history: a retried item's old line stays, and the new
  outcome is appended (to the labels, or as a new dropped line).

## Constraints

- **Containment:** the change stays in `experiments/tagger/` and its tests; no
  product code changes. Experiment rules apply (`intents/README.md`): throwaway
  code, but the budget and the data rules hold.
- **No sampling parameters** (`REVIEW-POLICY.md` pass 9; §6's teacher fix
  4758448 removed `temperature`). If thinking is turned off, it is done only in a
  form the model accepts: langchain-anthropic 1.9.0 refuses `thinking: disabled`
  for some recent models (`chat_models.py:2082-2124`, the §7 finding), and this
  script calls the `anthropic` SDK 2.18.0 directly, which validates nothing
  locally, so a refused setting fails only live.
- **Cost:** the owner's re-probe is a few cents; the full labelling run stays
  the owner's call with the budget the owner names.
- **Data:** nothing under `data/` is committed; tests use fakes and fixtures
  only, no network, no real model.

## Type-specific questions

### Fix
- **What broke:** `anthropic_teacher` caps output at 120 tokens and keeps only
  text blocks; with `claude-haiku-5-5`, 8 of 13 replies hit the cap with no text.
  `label_run` records those as schema failures and never retries them.
- **Since when:** §6 (the teacher call and the 120-token cap, `label.py:38`,
  `:133-139`). It shows only live; §6's live check ran 2 requests and an
  8,000-token probe on the default teacher.
- **Impact:** 62 % of paid teacher calls wasted on the probe; the experiment's
  teacher numbers would be wrong; a rerun cannot recover the items. No data
  leaked; nothing wrong reached a user.
- **Reproduction:**
  - Live (the owner's): step 3a, `uv run python -m experiments.tagger.label run
    --token-budget 20000 --model claude-haiku-5-5`, reading `dropped.jsonl`:
    empty `raw`, `output_tokens` 120.
  - Offline: a fake teacher reply with no text and `output_tokens` equal to the
    cap goes to `dropped.jsonl` as a schema failure, and a second `label_run`
    skips it.
- **The test that will fail first:** in `tests/test_tagger_experiment.py`, next
  to `test_label_run_drops_failures_and_counts` (`:87`):
  - a fake reply with `stop_reason="max_tokens"` and no text is recorded with its
    `stop_reason` and counted as cut off, not as a schema failure;
  - a rerun retries it (and a legacy dropped line with empty `raw` at the cap),
    but not an item whose complete reply failed the schema;
  - the cumulative budget still counts the first attempt's tokens.

## Assumptions I made

- `follows_up: 6`: the teacher call and the cap arrived with §6.
- **The non-text block is most likely thinking.** The first build step is a
  one-call live probe by the owner that prints `stop_reason` and the block types
  (the fix adds that recording, so the probe is the fixed script itself, or a
  tiny diagnostic the plan names). How to handle it (turn it off, or raise the
  cap and keep only text) is the plan's choice once that is known; if the model
  refuses the off switch, the cap is raised instead.
- Review tier from the path table: `experiments/**` and `tests/**`. The teacher
  prompt is unchanged.
- The live check is owed (a real-model behaviour only a live run shows): the
  owner's re-probe on both teachers.
