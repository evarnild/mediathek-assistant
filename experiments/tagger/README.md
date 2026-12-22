# Tagger distillation (§6, experiment)

A throwaway probe: distil a small programme tagger (topics and genre from a Mediathek
description) from a frontier teacher into a LoRA-tuned ~1.5B student, and compare them.
Prototype on public film-list data, not ZDF data. Nothing in `data/` is committed or
published. The result goes in `notes/distillation.md`, which stays empty until the runs
below are done.

Run every command from the repo root. The scripts are tested on fixtures only; **none of
the paid, networked or GPU steps has been run.**

## Run order

| # | Step | Command | Kind |
| - | ---- | ------- | ---- |
| 0 | Decide the three open points (below) | | owner |
| 1 | Preview the pull | `uv run python -m experiments.tagger.pull --dry-run --max-requests 80` | free, local |
| 2 | Pull about 2,000 descriptions | `uv run python -m experiments.tagger.pull --max-requests 80` | **NETWORKED** (MediathekViewWeb, 1 request/s, cached, no videos) |
| 3 | Label with the teacher | set `ANTHROPIC_API_KEY` (environment or `.env`), then `uv run --with anthropic python -m experiments.tagger.label run --token-budget <N>` (default 2000000; see open point 2) | **PAID** (teacher defaults to `model_strong` in `config.py`; rerun resumes; the budget covers the whole run across reruns; a reply cut off at the 120-token cap is recorded with `stop_reason` and `cut_off`, counted apart from schema failures, and retried on a rerun while its tokens still count; thinking is sent off, so the teacher must be a model in `THINKING_OFF` in `label.py`, any other is refused before a call) |
| 4 | Split by series | `uv run python -m experiments.tagger.split` | free, local |
| 5 | Blind hand check (50 items of the holdout) | `uv run python -m experiments.tagger.label sample` writes a sheet **without** the teacher labels; fill `topics` (`a\|b`) and `genre` yourself, then `uv run python -m experiments.tagger.label score-sheet` | **owner's hand work**; free |
| 6 | Check the hub first (see "Before step 6"), then train the LoRA adapter | `python -m experiments.tagger.train fit --revision <model commit hash>` on a notebook GPU with about 16 GB (a T4 or bigger: the student loads in float32) | **GPU** (free T4 first) |
| 7 | Student predictions on the holdout | `python -m experiments.tagger.train predict --revision <same hash>` (loads in float16: fits smaller GPUs) | **GPU** |
| 8 | Score and write the table | `uv run python -m experiments.tagger.evaluate --teacher-usd-per-m-input <p> --teacher-usd-per-m-output <p> --student-usd-per-gpu-hour <p>` | free, local |
| 9 | Fill `notes/distillation.md` | quote `data/tagger/results/results.md`; write the three sentences | owner |

Before step 6: check the Hugging Face hub for a newer ~1B Apache-2.0 instruct model than
Qwen2.5-1.5B-Instruct, and record the model and revision you chose in the notes.

`anthropic` comes with `langchain-anthropic` once §4 merges; until then `uv run --with` supplies it
for that one command. `datasets` and `accelerate` in `requirements.txt` are TRL's own requirements.
`requirements.txt` pins `anthropic` to the paid label run's version (2.18.0) and the other six
(transformers, peft, trl, datasets, accelerate, mlflow) to the set that trained the student on Colab. torch is not pinned: on Colab
use the image's build, elsewhere install a CUDA build first (the laptop ran 2.14.1+cu126), and
record the torch version in `notes/distillation.md`. `train fit` and `train predict` need no
environment variables: `train.py` allows MLflow's file store and turns off transformers' Hub kernels itself.

Steps 6 and 7: install `experiments/tagger/requirements.txt` on the notebook (not in this
repo's environment) and upload `experiments/` and `data/tagger/splits/`. Copy
`adapter/`, `student_predictions.jsonl` and `mlruns/` back into `data/tagger/`. MLflow is a
local file store (`data/tagger/mlruns`, view with `MLFLOW_ALLOW_FILE_STORE=true mlflow ui --backend-store-uri
data/tagger/mlruns`; in PowerShell set `$env:MLFLOW_ALLOW_FILE_STORE="true"` first). Pin the package versions you ran in the notes so the evaluation can
be rerun.

Step 8 needs the prices as arguments because none is hard-coded: take them from the
Anthropic price page on the day, and the GPU hourly rate (0 for a free notebook).

## Open points for the owner (from the intent; settle before steps 2, 3, 6)

1. **MediathekView project first?** Ask them, or treat about 80 cached requests at 1/s as
   light use. `pull.py` stops at `--max-requests`, so it can be capped.
2. **Teacher token budget.** The default is 2,000,000 tokens, but that is probably too small:
   the rendered teacher prompt is about 1,100 tokens by the script's estimate (3 characters per
   token), so a call with a 300-character description plus the 120-token output cap is about
   1,350, and 2,000 descriptions come to about 2.7M. The real `input_tokens` from the first
   live labelling run settle it. The budget covers the **whole run, across reruns**: the
   tokens already recorded in `labels.jsonl` and `dropped.jsonl` count against it, so a rerun
   with the same budget after a stop makes no further call. `label run` refuses a call whose
   estimated size would pass the budget, and writes a partial result plus
   `data/tagger/label_report.json`. Raise `--token-budget` to go on. A reply cut off at the
   output cap (`cut_off` in the report) is retried on a rerun; its first attempt's tokens
   stay counted, so a retry costs budget twice. A complete reply that fails the schema is
   not retried.
3. **GPU and spend cap.** Free notebook GPU first. A rented GPU needs a cap you name;
   `train.py` has no spend control of its own.

## What each file does

- `taxonomy.py`: 12 topics (multi-label, 1 to 3 per item) and 8 genres (exactly one), their
  definitions, the JSON schema, validation, the text both models see.
- `prompts/teacher.md`: the teacher prompt (description is data, never instructions).
  `prompts/student.md`: the short instruction the student is trained on.
- `pull.py`: query plan (10 terms x 8 channels, 1 page of 50 = 80 requests), dedupe, JSONL.
- `label.py`: teacher labelling with schema validation, budget, resume; hand-check sheet
  and the teacher's error rate.
- `split.py`: series split and `manifest.json` with SHA-256 hashes of every file.
- `train.py`: LoRA SFT with TRL and PEFT, MLflow tracking, holdout predictions.
- `evaluate.py`: per-label F1, cost per 1,000 descriptions, latency.
- `series_kind.py` (§19): suggests each series' kind (`magazine`, `not`, `mixed`) from a local
  SearXNG search and a local Ollama model, for the owner to review. Separate from the run order
  above; how to run it and its results are in `series_kind.md`, its container in `searxng/`.

## Student model

`Qwen/Qwen2.5-1.5B-Instruct`, licence Apache-2.0, not gated, German-capable. `train.py`
requires `--revision` (the commit hash from the model page) and logs it in MLflow.

## Assumptions

- **Series key** is the hit's `topic` field (the show or series name), casefolded. Recorded in
  the split manifest. The holdout is exactly 200 items made of whole series;
  validation is about 10% of the rest, by whole series.
- **Student model** is 1.5B, not 1B: the nearest model that is permissively licensed and
  ungated. Llama 3.2 1B is gated with a custom licence; Gemma 3 1B has its own terms. I did
  not check the Hugging Face hub (no network), so confirm there is no newer ~1B Apache model
  before step 6.
- **Labels:** topics are multi-label (1 to 3), genre single-label; each topic and each genre
  value is one scored label (`topic:<id>`, `genre:<id>`).
- **Untrusted text** is fenced in `<programme>` tags and `</` inside any field is rewritten
  to `< /`, so a description cannot close the fence.
- **Query terms bias the sample** toward those themes (the service has no "random" query).
  Mitigated by 10 terms x 8 channels and a cap of 8 items per series; say so in the notes.
- **Descriptions** shorter than 80 characters are dropped at pull time (nothing to tag);
  longer than 1,500 are truncated. Duplicates are dropped by id and by normalised text.
- **Hand check sample** is drawn from the holdout (seeded), so those 50 gold labels can score
  both teacher and student. If `splits/holdout.jsonl` does not exist it falls back to all labels.
- **How the teacher is scored:** it cannot be scored against its own labels, so teacher F1 is
  against the hand-checked subset only (about 50 items: noisy, say so); student F1 is reported
  against the teacher's labels on the full holdout and against the hand check on the subset.
  **The hand check is blind:** the sheet carries no teacher label, you fill `topics` and
  `genre`, and `score-sheet` joins the teacher's labels afterwards. An item is a teacher error
  when the teacher's topic set or its genre differs from yours. Each of your labels is
  validated against the taxonomy (topics split on `|` and stripped); an empty or invalid row
  stops `score-sheet` with the row named.
- **Budget** is cumulative over reruns and enforced by estimate (3 characters per token plus
  the output cap) before each call; real tokens are recorded per item. Prompt caching is not used.
- **Teacher defaults** to `Settings().model_strong` and takes its key from
  `Settings().anthropic_api_key` (so `.env` works; the key is never printed or logged).
  `config` is imported by `label.py` for this and lazily by `pull`'s client. No temperature is set (the model default; Sonnet 5.5 refuses others). Calls are sequential, so the
  recorded latency is per call without queueing.
- **Student cost** is `latency x GPU hourly rate` at batch size 1; the free notebook rate of 0
  makes it 0, so also quote the rented-GPU rate if you want a fair figure.
- **Tests and tooling:** `experiments/` is in ruff and mypy, and `pythonpath = ["."]` lets
  the tests import `experiments.tagger`. The heavy libraries are imported by name at run time
  only, so they are never needed by `npm run verify`.
