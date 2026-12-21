<!-- generated-by: mediathek-assistant/build-plan@0.3.0 -->
# §21 plan — The tagger's training scripts fail on current library releases

Intent: [intent.md](intent.md)

Approved before any code exists. If the plan turns out wrong mid-execution,
stop, fix the plan, and re-approve — don't push through.

## Goal

Make `experiments/tagger/train.py` run on the library set that trained §6's
student on Colab, with no environment workarounds. Pin that set in
`requirements.txt`. Fix `fit` so it doesn't hit the MLflow file-store refusal
or the Hub-kernel download. Fix `predict` so it hands `generate` the token ids
and loads the base model with `dtype=` and without Hub kernels. Document that
`fit` needs about 16 GB of GPU memory. Then the owner's saved adapter yields
`student_predictions.jsonl` (200 lines) with no retraining, and §6 can go on to
steps 8 and 9.

## Risks

- **Fakes that agree with the code, not with the library.** §6's `train.py`
  passed its fake-library test and failed on the real one (finding 4). So
  the new fakes must model the real 5.x return type: `apply_chat_template(...,
  return_tensors="pt")` returns a mapping with `input_ids` and
  `attention_mask`, not a tensor. The test asserts what `generate` receives,
  not merely that `predict` ran.
- **A test that passes whatever the code does.** The env-var fix is checked by
  reading `os.environ` *inside* the fake `set_tracking_uri` / `set_experiment`,
  at the moment MLflow would read it, not after `fit` returns. The test starts
  with the variable absent (`monkeypatch.delenv(..., raising=False)`) and must
  not leak it into later tests.
- **Changing the recorded training run.** The intent (owner: "T4 or bigger is
  enough") keeps `fit`'s float32 load, batch 8 × accumulation 2, fp16 AMP and
  LoRA settings. The only change to the model load is `use_kernels=False`. The
  existing adapter came from a run where Hub kernels were off
  (`USE_HUB_KERNELS=NO`) too, so the code now matches the recorded run.
- **Pinning torch breaks Colab.** `requirements.txt:6` says: "pick the build
  the notebook image ships; do not reinstall on Colab". A `torch==` line would
  make pip replace Colab's CUDA build. So torch leaves the package lines and
  becomes a comment, and every remaining line is pinned.
- **Pass 9's footgun class** (provider libraries changing per model or
  version) is this same bug class for ML libraries. No sampling parameter is
  touched: `generate` keeps `max_new_tokens=100, do_sample=False`.
- **Stale line citations.** All are re-read below at `e2e002b`.
- **No lint cap** exists yet. The size budget covers `src/**/*.py` and
  `scripts/**/*.mjs` only, not `experiments/`.

## Verified against the codebase

Re-read on `main` at `e2e002b`.

- `experiments/tagger/train.py:41-42` — `_lib(name)` imports the heavy
  libraries lazily; tests monkeypatch it.
- `experiments/tagger/train.py:48-49` —
  `mlflow.set_tracking_uri(f"file:{args.mlruns.resolve()}")`, then
  `mlflow.set_experiment("tagger-distillation")`: finding 1 raises here.
- `experiments/tagger/train.py:59-72` — `trl.SFTConfig(...)` with
  `per_device_train_batch_size=8`, `gradient_accumulation_steps=2`, `fp16=True`,
  `assistant_only_loss=False`, and
  `model_init_kwargs={"revision": args.revision},  # the base weights, not just the tokenizer`
  (line 70): findings 2 and 3 go through this dict.
- `experiments/tagger/train.py:86-93` — `trl.SFTTrainer(model=args.model, ...)`:
  TRL loads the model from the name with `model_init_kwargs`.
- `experiments/tagger/train.py:101-103` —
  `transformers.AutoModelForCausalLM.from_pretrained(args.model, revision=args.revision, torch_dtype=torch.float16, device_map="auto")`.
- `experiments/tagger/train.py:104` —
  `peft.PeftModel.from_pretrained(base, str(args.adapter))`: the saved adapter is
  loaded unchanged.
- `experiments/tagger/train.py:108-118` — `apply_chat_template(...,
  add_generation_prompt=True, return_tensors="pt").to(model.device)`, then
  `model.generate(prompt, max_new_tokens=100, do_sample=False)`, then
  `tokenizer.decode(out[0][prompt.shape[-1] :], skip_special_tokens=True)`:
  finding 4.
- `experiments/tagger/requirements.txt:4` — "Pin exact versions when the owner
  first runs it (record them in notes/distillation.md)."; `:5-12` — eight
  unpinned lines, `torch` among them with the "do not reinstall on Colab"
  comment.
- `experiments/tagger/README.md:32-33` — "`requirements.txt` is unpinned on
  purpose for now: at the first GPU run, `pip freeze` the eight packages there
  and record the versions in `notes/distillation.md`."
- `experiments/tagger/README.md:22-23` — steps 6 and 7, "on a notebook GPU",
  "**GPU** (free T4 first)".
- `experiments/tagger/HANDOVER.md:85-99` — "Steps 6–7 on the notebook", with
  "`pip freeze` the eight packages in `requirements.txt`".
- `tests/test_tagger_experiment.py:877-946` —
  `test_fit_applies_the_revision_to_the_base_model`, the fake-library pattern.
  Line 937 asserts `seen["config"]["model_init_kwargs"] == {"revision": "abc123"}`.
- `tests/test_tagger_experiment.py:12` — `from experiments.tagger import ...
  train`; `labelled(n)` builds synthetic records.
- The installed libraries (the owner's laptop environment
  `C:\Users\eric\.venvs\tagger`, the same versions as Colab):
  - transformers 5.27.1 `modeling_utils.py:4423-4424`: `elif use_kernels is None: use_kernels = True`.
    An explicit `use_kernels=False` stays False, and `set_use_kernels` only
    kernelizes `if use_kernels:` (`:3890`).
  - `tokenization_utils_base.py:3058`: `apply_chat_template(..., return_dict: bool = True)`.
  - mlflow 3.18.1 `store/tracking/file_store.py:253`:
    `if not MLFLOW_ALLOW_FILE_STORE.get():`. That's an environment variable read
    when the store is built, so setting it in the process before
    `set_tracking_uri`/`set_experiment` works.
  - anthropic: `uv run --offline --with anthropic` resolves `2.18.0`, the
    version the paid label run used (§12 cites the same SDK 2.18.0).
- `npm run verify` on `e2e002b`: green, 961 passed.

## Where this goes

- **Modules touched:** `experiments/tagger/train.py`,
  `experiments/tagger/requirements.txt`, `experiments/tagger/README.md`,
  `experiments/tagger/HANDOVER.md`, `tests/test_tagger_experiment.py`.
- **New modules:** none.
- **Why there:** §6's containment rule. The experiment's code lives in
  `experiments/tagger/`, outside `src/mediathek/`'s layers (which
  `docs/architecture.md` and `tests/test_architecture.py` govern; neither
  mentions `experiments/`). Its tests stay in the one existing test file.
  Nothing in `src/` changes.
- **Budget lines:** none. No file in the budget's scope changes.

## Subtasks

1. **Failing-first test, then the `predict` fix.** Add
   `test_predict_passes_token_ids_to_generate` (see Tests) and watch it fail on
   `main`'s code. Then in `predict`:
   - load the base with `dtype=torch.float16, use_kernels=False` (drop
     `torch_dtype`);
   - build `inputs = tokenizer.apply_chat_template(..., add_generation_prompt=True, return_tensors="pt", return_dict=True).to(model.device)`;
   - call `model.generate(**inputs, max_new_tokens=100, do_sample=False)`;
   - decode `out[0][inputs["input_ids"].shape[-1] :]`.

   Commit.
2. **`fit`: MLflow file store and Hub kernels.** Extend the fit test first (see
   Tests). Then in `fit`:
   - `os.environ.setdefault("MLFLOW_ALLOW_FILE_STORE", "true")` before
     `set_tracking_uri`, with a one-line comment saying why: mlflow ≥ 3.18
     refuses the file store unless opted in, and the store keeps the Colab
     `mlruns/` readable;
   - `model_init_kwargs={"revision": args.revision, "use_kernels": False}`, with
     a comment saying why: transformers 5 otherwise downloads and runs Hub
     kernels, which need triton.

   Leave the rest of `SFTConfig` unchanged. Commit.
3. **Pin `requirements.txt`.**
   - Pin `anthropic==2.18.0`, `transformers==5.27.1`, `peft==0.22.0`,
     `trl==1.20.0`, `datasets==5.2.0`, `accelerate==1.16.0`, `mlflow==3.18.1`.
   - Turn `torch` into a comment: use the image's build on Colab; on another
     machine install a CUDA build of torch first (the laptop ran
     `2.14.1+cu126`); record the Colab version in `notes/distillation.md` (amended after review round 1, finding 4; ratified by the owner after round 2: "yes").
   - Replace line 4's "Pin exact versions when …" with what the pins are:
     anthropic at the paid label run's version, the other six at the set that trained §6's student on Colab (2026-12-16, and the saved adapter's run on 2026-12-21; amended after review round 1, owner: "3: as proposed"; finding 5, ratified by the owner after round 2: "yes").
   - Add `test_tagger_requirements_are_pinned`. Commit.
4. **Docs.**
   - `README.md`:
     - replace "unpinned on purpose for now …" with the pinned set and the
       torch note;
     - in steps 6–7, say `fit` needs a GPU with about 16 GB (a T4 or bigger)
       because the student loads in float32 (owner: "T4 or bigger is
       enough"), while `predict` loads in float16 and fits smaller GPUs;
     - say no environment variables are needed.
   - `HANDOVER.md` "Steps 6–7 on the notebook":
     - the same GPU line;
     - "`pip freeze` the seven pinned packages and Colab's torch";
     - keep the trained adapter zipped and downloaded before the session
       ends, since a reset lost one (the 2026-12-16 run).

   Commit.
5. Set `status: in-review` in `metadata.yml`, append the `## Progress` entry,
   and commit.

Each subtask ends with `npm run verify` green.

## Tests

All in `tests/test_tagger_experiment.py`, with fake libraries via
`monkeypatch.setattr(train, "_lib", ...)`. Nothing loads torch, transformers,
peft, trl or mlflow, and no network is used.

- **Failing first: `test_predict_passes_token_ids_to_generate`.**
  - **Fakes:**
    - The fake tokenizer's `apply_chat_template` returns a `dict` subclass with
      `input_ids` and `attention_mask` and a `.to(device)` that returns itself,
      as transformers 5.x does. It also records the kwargs it got.
    - `input_ids` is a small fake with `.shape == (1, 3)`.
    - `generate(**kw)` records `kw` and returns `[[1, 2, 3, 7, 8]]`.
    - `decode(ids, skip_special_tokens)` returns a string built from `ids`.
    - The fake `AutoModelForCausalLM.from_pretrained` records its kwargs.
    - Two synthetic holdout records are written to a tmp `splits/holdout.jsonl`.
  - **Asserts:**
    - `generate` got `input_ids` and `attention_mask` as keywords and no
      positional dict, with `max_new_tokens=100` and `do_sample=False`;
    - `decode` got only the new tokens (`[7, 8]`), so the prompt slice uses
      `input_ids`' length;
    - the out file has one line per holdout record, with `id`, `raw` and
      `latency_s`;
    - the base load got `revision`, `dtype` (the fake float16 sentinel),
      `use_kernels=False` and `device_map="auto"`, and no `torch_dtype`.
  - **Today it fails:** `predict` passes the dict positionally, and the fake
    `generate` taking only `**kw` rejects it. It also fails on `.shape` of
    the dict.
- **`test_fit_applies_the_revision_to_the_base_model`, extended.**
  - Line 937 becomes
    `{"revision": "abc123", "use_kernels": False}`. That's an intended change,
    not a weaker assert: it is still an exact match.
  - The fake `set_tracking_uri` and `set_experiment` record
    `os.environ.get("MLFLOW_ALLOW_FILE_STORE")` when called. The test starts
    with it deleted (`monkeypatch.delenv(..., raising=False)`) and asserts
    `"true"` was seen by both.
  - A second case sets it to `"false"` first and asserts `fit` leaves it alone
    (`setdefault`).
  - Use `monkeypatch.setenv`/`delenv` so pytest restores the variable after the
    test.
- **`test_tagger_requirements_are_pinned`.**
  - Every non-comment, non-blank line of `experiments/tagger/requirements.txt`
    matches `^[A-Za-z0-9_.-]+==[0-9][^\s#]*` (an optional `# comment` after it).
  - The pinned names are exactly the seven above.
  - No line installs `torch`.
- **Mutants that must die** (the reviewer and the coordinator re-check these):
  - **M1:** `predict` back to `model.generate(inputs, …)` (positional) → the
    predict test fails.
  - **M2:** the decode slice uses `0` or drops `inputs["input_ids"].shape[-1]`
    → the predict test fails (decode sees the prompt ids).
  - **M3:** drop `use_kernels=False` from the `predict` load → the predict test
    fails.
  - **M4:** `torch_dtype=` instead of `dtype=` → the predict test fails.
  - **M5:** drop `"use_kernels": False` from `model_init_kwargs` → the fit test
    fails.
  - **M6:** delete the `setdefault` line, or move it after `set_experiment` →
    the fit test fails (the fake sees `None` at call time).
  - **M7:** `os.environ["MLFLOW_ALLOW_FILE_STORE"] = "true"` instead of
    `setdefault` → the `"false"` case fails.
  - **M8:** unpin one line (`peft`) → the requirements test fails.
  - **M9:** add a `torch` line → the requirements test fails.
  - **M10:** `max_new_tokens=100` → `50` → the predict test fails.

## Validation

- `npm run verify` green.
- `npm run check:intent` PASS.
- **Live check: owed** by rule 3, a real install of third-party libraries that
  only a run can show. The owner runs it on a GPU, either one:
  - **Colab T4 (fresh runtime):**
    1. upload a new bundle (the coordinator makes it from the reviewed branch:
       `experiments/` and `data/tagger/splits/`) and `tagger-adapter.zip`;
    2. unzip both;
    3. run `pip install -r experiments/tagger/requirements.txt` with no
       `%env` lines;
    4. run `python -m experiments.tagger.train predict --revision 989aa7980e4cf806f80c7fef2b1adb7bc71aa306`.

    You should see no `liger-kernels` or `kernels` download, no traceback,
    and `wc -l data/tagger/student_predictions.jsonl` → `200`. Note
    `pip show torch` for the notes.
  - **Or the laptop (6 GB, float16 predict):** the same `predict` command from
    the repo root, with `C:\Users\eric\.venvs\tagger` reinstalled from the
    pinned `requirements.txt` and the adapter unzipped into `data/tagger/`.
  - **Optional fit smoke** (only on a T4; it would write a new adapter, so
    point it elsewhere): `… train fit --revision <same> --epochs 1 --adapter
    /content/fit-smoke --mlruns /content/mlruns-smoke`. Stop the cell after the
    first `'loss'` line: it shows findings 1 and 2 are gone. Never run it with
    the default `--adapter` while the real adapter sits there.

## Assumptions I made

- **`anthropic==2.18.0`.** The version uv resolved for the paid label run.
  `label.py` is not changed, so the pin only records what ran.
- **The MLflow fix is the opt-out, not sqlite.** That's the intent's default,
  so the Colab `mlruns/` stays readable. `setdefault` lets an owner who sets
  the variable themselves win.
- **`use_kernels=False` in code, not `USE_HUB_KERNELS=NO`.** It's explicit
  per load and doesn't change the process environment for other libraries.
  transformers 5.27.1 honours it (`modeling_utils.py:4423-4424`).
- **`return_dict=True` is passed explicitly** though it's the 5.x default.
  That keeps the call correct if the default changes, and in 4.x, where the
  default was False.
- **`attention_mask` now reaches `generate`.** Before, no prediction was ever
  written, so no earlier output changes. With one unpadded prompt, the mask
  is all ones.
- **No change to `fit`'s training settings,** per the owner's GPU decision.
  So `train_runtime` and the losses of a future T4 run should match the
  recorded ones.
- **The live check doubles as §6's step 7.** Its `student_predictions.jsonl`
  is the file `evaluate` reads next.

## Progress

<!-- The implementer appends here, one entry per phase: date, commits, what
shipped, test counts, anything that diverged from the plan. Nothing above
this line is the implementer's to edit. -->

### 2026-12-21: subtasks 1-5

Commits: d3d4080 (predict), 47dedde (fit), d63ed1f (pins and test), ff1c947
(docs), plus the status commit. Shipped as planned. `test_predict_passes_token_ids_to_generate`
failed first on the old code (the fake `generate` rejected the positional
mapping), then passed. The fit test is parametrized over the env var absent and
preset to `"false"`; `test_tagger_requirements_are_pinned` is new. The full
suite went 961 to 964 passed. Mutants M1-M10 (plus M2b, M6b variants) all
killed by the predict, fit or requirements test as planned. Divergence: none in
behaviour; `import contextlib`, `os` and `re` were added to the test file.

### 2026-12-21: review round 1 rework

Commit: see `git log` (docs only, one commit: "§21: rework review round 1
(docs)"). No code or test change. Findings: 1 fixed (README drops the "6 GB
laptop GPU ran it"); 2 fixed (the `mlflow ui` command carries
`MLFLOW_ALLOW_FILE_STORE=true`, with the PowerShell form first, in README and
HANDOVER; "no environment variables" is scoped to `train fit` and
`train predict`); 3 fixed as decided (requirements.txt names both runs,
2026-12-16 and the saved adapter's 2026-12-21; HANDOVER keeps 2026-12-16 as
the lost one); 4 fixed (torch note is the imperative "Record Colab's torch
version in notes/distillation.md"); 5 fixed (anthropic is pinned to the paid
label run's 2.18.0, the other six to the Colab set, in requirements.txt and
README); 6 unchanged by decision (the float16 line stays; the live check
settles it); 7 unchanged by decision (requirements test untouched).
