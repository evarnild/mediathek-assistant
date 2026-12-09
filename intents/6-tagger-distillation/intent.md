<!-- generated-by: mediathek-assistant/intent@0.3.0 -->
# §6 — Distil a programme tagger: a small student model against its frontier teacher

**Type:** experiment
**Originator:** me (owner)
**Source:** `docs/backlog.md` → "Distil a tagger for the Mediathek
assistant" (added 2026-12-07; checklist and open points quoted below);
`OUTLINE.md` → "Why this project exists" (round-2 topic "small-model
fine-tuning")

## Problem

The interview round the project prepares for probes "small-model
fine-tuning" (`OUTLINE.md`). The owner has no student-versus-teacher
comparison of their own to talk from: no number for how close a small
distilled model gets to a frontier model on a real task, what it costs, or
where it fails.

The backlog names the task: "distil a small programme tagger from a
frontier model, using MediathekViewWeb descriptions. You then have a real
student-versus-teacher comparison of your own, and the tagger can plug into
the Mediathek assistant."

Its precondition, "only after the assistant's session 1, so the API client
and cache already exist. That means §2 (the client) is merged", holds: §2
was merged on 2026-12-08 (a4476e6).

## Outcome

- **A labelled set** of about 2,000 programme descriptions across channels
  and genres:
  - a small taxonomy (10–15 topics plus genre);
  - labels from a frontier teacher with a JSON schema, keeping only outputs
    that pass it;
  - 50 hand-checked by the owner, with the teacher's error rate noted;
  - split by series into train, validation and a frozen 200-item holdout.
- **A trained student:** a LoRA adapter on a current small open instruct
  model (about 1B parameters), trained with TRL and PEFT and tracked in
  MLflow.
- **An honest comparison** in `notes/distillation.md`:
  - per-label F1 for student and teacher on the holdout;
  - the cost per 1,000 descriptions;
  - the latency;
  - three sentences on how close the student got, what it cost and where it
    failed.

  Someone else can rerun the evaluation from the recorded split and model
  versions and get the same F1.

## Constraints

- **Contained.** This is a throwaway probe. The code lives under
  `experiments/tagger/`, outside `src/mediathek/`, on branch
  `exp/6-tagger-distillation`, and is never merged into core code as-is.
  Plugging the student into the search worker (the backlog's optional last
  item) is a later feature intent, not this one.
- **The data.** Descriptions are public film-list data.
  - The pulled descriptions, the labels and the splits live under the
    gitignored `data/tagger/`. `OUTLINE.md` says "don't publish the
    dataset".
  - Nothing from them is committed, except aggregate numbers and a handful
    of short, quoted examples in the notes.
  - No personal data.
- **MediathekViewWeb.** The pull goes only through the cached `api.py`
  client, at one request per second, with no videos.
  - The site publishes no usage terms (`PROGRESS.md`). An open item says to
    ask the MediathekView project "before the eval runs of steps 3.3-3.4".
  - About 2,000 descriptions is about 40–80 paged requests at the client's
    page size. The owner decides before the pull whether that needs the
    project's answer first (open point 1).
- **Cost.**
  - The teacher run has a hard token budget the owner sets before it
    starts. The labelling script stops at the budget and reports partial
    results.
  - GPU time: a free notebook GPU first. A rented GPU only with a spend cap
    the owner names.
- **Autonomy.**
  - Agents may write the scripts and run them on fixtures.
  - The paid teacher run, the MediathekViewWeb pull and any GPU training run
    happen only when the owner starts them or explicitly asks for each one.
  - The 50 hand checks are the owner's.
- **Honesty.** The labels come from a model and the owner's checks. The
  result is a prototype on public film-list data, not ZDF data or a ZDF
  system (`OUTLINE.md` → "Things to keep straight").
- **New dependencies** (TRL, PEFT, MLflow, transformers and a torch build)
  go into a separate dependency group or an `experiments/tagger`
  requirements file. The product's `pyproject.toml` dependencies stay as
  they are, and `npm run verify` does not install or import them.
- **The teacher prompt** lives with the experiment, as
  `experiments/tagger/prompts/teacher.md`. It is Reviewed by meaning (a
  model prompt), not by the `src/mediathek/prompts/**` path.
- **Out of scope:**
  - integrating with the assistant;
  - serving the student;
  - tagging beyond the descriptions (no subtitles, no video);
  - publishing the dataset or the adapter.

## Type-specific questions

### Experiment
- **Question:** On MediathekViewWeb programme descriptions, how close does
  a LoRA-tuned ~1B open model get to a frontier teacher's tagging, measured
  as per-label F1 on a frozen, series-split holdout? At what cost per 1,000
  descriptions and what latency? Which labels does it fail on?
- **Containment:**
  - scripts and the teacher prompt in `experiments/tagger/` on branch
    `exp/6-tagger-distillation`;
  - data, labels, splits, MLflow runs and the adapter under gitignored
    `data/tagger/`;
  - heavy dependencies isolated from the product's;
  - no import from or into `src/mediathek/` except the `api.py` client
    for the pull;
  - training on an external notebook GPU, with only the notebook or script
    committed.
- **What happens to the result:**
  - `notes/distillation.md` (three honest sentences plus the table) is the
    durable record and is committed.
  - If the student is good enough, a later feature intent plugs it into the
    search worker, with fallback to the teacher.
  - The rest is thrown away or stays local.

## Assumptions I made

- **Type: experiment, not feature.** The backlog allows either. It becomes
  a feature only "if it plugs into the search worker", which is out of
  scope here. The core of the work is a model comparison, the README's own
  example of an experiment.
- **Review tier: `reviewed`.** It ships a model prompt (the teacher) and
  sends text to an external model without a human in between. Both are in
  REVIEW-POLICY's "by meaning" list.
- **No `blocked_by`.**
  - §2 is merged.
  - §4 (the baseline) isn't needed. The teacher calls can use
    `langchain-anthropic` once §4 merges, or the `anthropic` SDK directly
    in the experiment's own dependency group.
  - §5 (the eval questions) is unrelated.
- **The teacher is `model_strong` from `config.py`** unless the owner names
  another.
- **The token budget is not yet set.** As a starting point to confirm: about
  2,000 descriptions × (about 600 prompt + about 150 output tokens) ≈
  1.5M tokens, so a cap of 2M tokens.
- **The student model is chosen at build time** from current ~1B open
  instruct models with a licence that allows this use. The choice and
  version are recorded in the notes.
- **MLflow runs locally** (a file store under `data/tagger/mlruns`). No
  hosted tracking server.
- **Gitignored `data/` already covers `data/tagger/`** (`.gitignore`
  lists `data/`).
- **Open points carried from the backlog,** for the owner to settle before
  the paid or networked steps, not before the scripts are written:
  1. ask the MediathekView project first, or treat ~40–80 cached requests
     at 1/s as light use;
  2. the teacher's token budget (above);
  3. the GPU and its spend cap.
