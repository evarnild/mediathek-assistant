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
| 3 | Label with the teacher | `pip install anthropic`, set `ANTHROPIC_API_KEY`, then `uv run python -m experiments.tagger.label run --token-budget 2000000` | **PAID** (teacher defaults to `model_strong` in `config.py`; rerun resumes) |
| 4 | Split by series | `uv run python -m experiments.tagger.split` | free, local |
| 5 | Hand-check sheet (50 items of the holdout) | `uv run python -m experiments.tagger.label sample`, fill the `correct` column (y/n; `fixed_topics` as `a\|b`, `fixed_genre` when n), then `... label score-sheet` | **owner's hand work**; free |
| 6 | Train the LoRA adapter | `python -m experiments.tagger.train fit --revision <model commit hash>` on a notebook GPU | **GPU** (free T4 first) |
| 7 | Student predictions on the holdout | `python -m experiments.tagger.train predict --revision <same hash>` | **GPU** |
| 8 | Score and write the table | `uv run python -m experiments.tagger.evaluate --teacher-usd-per-m-input <p> --teacher-usd-per-m-output <p> --student-usd-per-gpu-hour <p>` | free, local |
| 9 | Fill `notes/distillation.md` | quote `data/tagger/results/results.md`; write the three sentences | owner |

Steps 6 and 7: install `experiments/tagger/requirements.txt` on the notebook (not in this
repo's environment) and upload `experiments/` and `data/tagger/splits/`. Copy
`adapter/`, `student_predictions.jsonl` and `mlruns/` back into `data/tagger/`. MLflow is a
local file store (`data/tagger/mlruns`, view with `mlflow ui --backend-store-uri
data/tagger/mlruns`). Pin the package versions you ran in the notes so the evaluation can
be rerun.

Step 8 needs the prices as arguments because none is hard-coded: take them from the
Anthropic price page on the day, and the GPU hourly rate (0 for a free notebook).

## Open points for the owner (from the intent; settle before steps 2, 3, 6)

1. **MediathekView project first?** Ask them, or treat about 80 cached requests at 1/s as
   light use. `pull.py` stops at `--max-requests`, so it can be capped.
2. **Teacher token budget.** The default is 2,000,000 tokens (about 2,000 x (600 + 150)
   is 1.5M). `label run` refuses a call whose estimated size would pass the budget, and
   writes a partial result plus `data/tagger/label_report.json`. Change `--token-budget`.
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
- **Query terms bias the sample** toward those themes (the service has no "random" query).
  Mitigated by 10 terms x 8 channels and a cap of 8 items per series; say so in the notes.
- **Descriptions** shorter than 80 characters are dropped at pull time (nothing to tag);
  longer than 1,500 are truncated. Duplicates are dropped by id and by normalised text.
- **Hand check sample** is drawn from the holdout (seeded), so those 50 gold labels can score
  both teacher and student. If `splits/holdout.jsonl` does not exist it falls back to all labels.
- **How the teacher is scored:** it cannot be scored against its own labels, so teacher F1 is
  against the hand-checked subset only (about 50 items: noisy, say so); student F1 is reported
  against the teacher's labels on the full holdout and against the hand check on the subset.
- **Budget** is enforced by estimate (3 characters per token plus the output cap) before each
  call; real tokens are recorded per item. Prompt caching is not used.
- **Teacher defaults** to `Settings().model_strong` (imported only inside `label run`, the one
  use of `config` besides the pull's client). Temperature 0. Calls are sequential, so the
  recorded latency is per call without queueing.
- **Student cost** is `latency x GPU hourly rate` at batch size 1; the free notebook rate of 0
  makes it 0, so also quote the rented-GPU rate if you want a fair figure.
- **Tests and tooling:** `experiments/` is in ruff and mypy, and `pythonpath = ["."]` lets
  the tests import `experiments.tagger`. The heavy libraries are imported by name at run time
  only, so they are never needed by `npm run verify`.
