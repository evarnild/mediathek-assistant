# Handover: run the tagger distillation experiment (§6)

For a Claude Code session that helps the owner run the experiment end to end.
Written 2026-12-09 by the coordinator session. Read this file, then
`experiments/tagger/README.md`, then `notes/distillation.md`, before running
anything.

## What this is

§6 built a throwaway experiment, merged on `main` (737ccd1). It distils a
small programme tagger from a frontier teacher. The teacher labels Mediathek
descriptions with 1–3 of 12 topics and one of 8 genres, a ~1.5B student is
LoRA-tuned on those labels, and the two are compared: per-label F1, cost and
latency.

The code is tested on fixtures only. **None of the full paid, networked or GPU
steps has run.** The owner ran §6's live check on a tiny probe: 2 requests, an
8,000-token label run and a blind hand check. That data lived in a worktree
that has since been removed, so start fresh here.

The goal of this session is a filled-in `notes/distillation.md`: setup,
per-label F1, cost and latency, three honest sentences, and a few short quoted
examples.

## Where to work

- **The main checkout,** `C:/Users/eric/src/mediathek-assistant`, from the
  repo root. Every output goes under `data/tagger/`, which is gitignored.
- **Another Claude Code session coordinates in this same checkout,** and
  commits intents and reviews on `main`. So:
  - never `git checkout`, switch branches, rebase, reset, stash or pull;
  - never edit anything under `intents/`, `src/`, `tests/`, `scripts/`,
    `.claude/` or the experiment's code;
  - commit only `notes/distillation.md`, once, at the end (see "Finish").
- `.env` at the repo root must hold `ANTHROPIC_API_KEY` for step 3. Never
  print it, log it, or write it anywhere.

## The owner decides, before the step that needs it

Ask; don't assume. These are the README's three open points:

1. **Before step 2: MediathekViewWeb usage.** It publishes no terms. Either
   the owner asks the MediathekView project first, or treats about 80 cached
   requests at one per second as light use. `--max-requests` caps the run
   either way.
2. **Before step 3: the teacher token budget.** The default of 2,000,000 is
   probably short; the README estimates about 2.7M for about 2,000
   descriptions. A reply cut off at the 120-token cap is retried on a rerun and its tokens
   count; the teacher must be `claude-haiku-5-5` or `claude-sonnet-5-5` (thinking is sent off).
   - Do a small paid probe first, `--token-budget 20000`, and read the real
     `input_tokens` per call.
   - Then compute the full budget with the owner: calls × (input + up to 120
     output tokens).
   - Look up the current price of the teacher model (`model_strong` in
     `src/mediathek/config.py`, today `claude-sonnet-5-5`) from Anthropic's
     pricing page. Don't quote a price from memory.
   - The owner names the budget. `label run --model claude-haiku-5-5` is the
     cheaper teacher, if the owner prefers it; that changes the experiment, so
     record it in the notes.
3. **Before step 6: the GPU.** The free Colab or Kaggle T4 comes first. A
   rented GPU needs a spending cap the owner names: `train.py` has no spend
   control.

## Run order

All from the repo root. Paths are the scripts' defaults under `data/tagger/`.

| # | Command | Kind | Check before going on |
| - | ------- | ---- | --------------------- |
| 1 | `uv run python -m experiments.tagger.pull --dry-run --max-requests 80` | free | 80 planned `channel=… terms=…` lines, and no `data/tagger/` created |
| 2 | `uv run python -m experiments.tagger.pull --max-requests 80` | **networked**, about 80 s | the report's `added` (target about 2,000); rows have descriptions of 80–1,500 characters and no video URL |
| 3a | `uv run python -m experiments.tagger.label run --token-budget 20000` | **paid**, a few cents | real `input_tokens` per call; the schema-pass rate; no temperature error |
| 3b | `uv run python -m experiments.tagger.label run --token-budget <owner's N>` | **paid** | `label_report.json`: labelled, dropped, `stopped`, `tokens_used`. A rerun resumes and never re-labels an item; the budget counts across reruns |
| 4 | `uv run python -m experiments.tagger.split` | free | train / validation / holdout sizes; the holdout is 200 by default, with series kept apart |
| 5 | `uv run python -m experiments.tagger.label sample`, then the owner fills the sheet, then `uv run python -m experiments.tagger.label score-sheet` | owner's hand work | the sheet has no teacher labels; `teacher_error_rate` is printed and `gold.jsonl` is written |
| 6 | check the Hugging Face hub (below), then on the notebook: `python -m experiments.tagger.train fit --revision <commit hash>` | **GPU** | the MLflow run `lora-sft` exists; the loss falls |
| 7 | on the notebook: `python -m experiments.tagger.train predict --revision <same hash>` | **GPU** | `student_predictions.jsonl` has one line per holdout item |
| 8 | `uv run python -m experiments.tagger.evaluate --teacher-usd-per-m-input <p> --teacher-usd-per-m-output <p> --student-usd-per-gpu-hour <p>` | free | `data/tagger/results/results.md` |
| 9 | fill `notes/distillation.md` from `results.md` | owner, with help | every "(to fill)" replaced |

**Step 5 is blind.** Neither the owner nor this session opens `labels.jsonl`,
or shows a teacher label, while the sheet is being filled. Help with the
mechanics only: the file, the format `a|b` for topics, one genre per row.

**Before step 6:** look on the Hugging Face hub for an Apache-2.0 instruct
model around 1B that is newer than `Qwen/Qwen2.5-1.5B-Instruct`. Bring the
owner the candidates; the owner picks. Record the model and its commit hash.

**Steps 6–7 on the notebook:**
- install `experiments/tagger/requirements.txt` there, not in this repo's
  environment (pinned versions; `train fit` and `train predict` need no environment
  variables);
- `fit` needs a GPU with about 16 GB (a T4 or bigger), because the student
  loads in float32; `predict` loads in float16 and fits smaller GPUs;
- upload `experiments/` and `data/tagger/splits/`;
- afterwards, copy `adapter/`, `student_predictions.jsonl` and `mlruns/` back
  into `data/tagger/`; zip and download the trained adapter before the session
  ends, since a runtime reset lost one (the 2026-12-16 run);
- `pip freeze` the seven pinned packages and Colab's torch, and keep the
  versions for the notes.

You can look at the runs with
`MLFLOW_ALLOW_FILE_STORE=true mlflow ui --backend-store-uri data/tagger/mlruns`
(in PowerShell set `$env:MLFLOW_ALLOW_FILE_STORE="true"` first).

## Rules

- **Facts only.** Don't invent results, numbers or examples. Every number in
  the notes comes from a file under `data/tagger/` or a command's output.
  Quote descriptions only briefly.
- **The dataset is not published.** Nothing under `data/` is committed,
  pasted into a public place, or uploaded anywhere but the owner's notebook.
- **A script that fails or misbehaves is a finding, not something to patch
  here.** Stop, show the owner the command and its output, and tell them to
  take it to the coordinator session, which turns it into a fix intent. Don't
  edit the experiment's code.
- **Spend:** never raise `--token-budget` or start a paid or GPU step without
  the owner's go for that step.
- **Prototype on public film-list data**, not ZDF data or a ZDF system. The
  notes say so already; keep it.

## Finish

1. Fill `notes/distillation.md`:
   - **Setup:** the teacher and the date, the student model and revision, the
     LoRA settings, the GPU, the data counts, the split manifest hash, the
     hand check and the package versions;
   - the per-label table, and the cost and latency table;
   - the three sentences, written with the owner in the owner's words;
   - a few short quoted examples.
2. Show the owner the diff. On their yes, commit only that file:
   `git add notes/distillation.md`, then
   `git commit -m "notes: distillation results (owner's runs, §6)"`, with the
   session's attribution trailers.
3. Don't push. Tell the owner to ask the coordinator session to push, and
   whether the student is worth plugging into the search worker (the
   backlog's optional item, a future intent).
