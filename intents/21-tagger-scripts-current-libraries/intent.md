<!-- generated-by: mediathek-assistant/intent@0.3.0 -->
# §21 — The tagger's training scripts fail on current library releases

**Type:** fix
**Originator:** the owner, running §6's GPU steps (6 and 7 of
`experiments/tagger/HANDOVER.md`), with the coordinator session reading the logs
**Source:** the owner's runs on 2026-12-15 (laptop, RTX 3060 Laptop GPU, 6 GB),
2026-12-16 and 2026-12-21 (Colab, Tesla T4, 16 GB); owner: "take the four
findings to the coordinator as a fix intent"

## Problem

`experiments/tagger/requirements.txt` pins nothing. It says so itself:
"Pin exact versions when the owner first runs it (record them in
notes/distillation.md)." The first real GPU run installed the current releases
(torch 2.14.1+cu126 on the laptop, Colab's own torch there; transformers 5.27.1,
peft 0.22.0, trl 1.20.0, datasets 5.2.0, accelerate 1.16.0, mlflow 3.18.1), and
`experiments/tagger/train.py`, written against older defaults and tested only with
fake libraries, failed four times:

1. **MLflow refuses the file store.** `fit` calls
   `mlflow.set_tracking_uri(f"file:{args.mlruns.resolve()}")`, then
   `mlflow.set_experiment("tagger-distillation")` (`train.py:48-49`), which raises:
   "MlflowException: The filesystem tracking backend (e.g., './mlruns') is in
   maintenance mode … set `MLFLOW_ALLOW_FILE_STORE=true` to opt out of this
   exception." The run stopped before loading anything. Worked around by setting
   that variable on the command line.
2. **transformers downloads and runs Hub kernels by default.** In
   transformers 5.27.1 `from_pretrained` sets `use_kernels = True` when it isn't
   given (`modeling_utils.py:4423-4424`; `_kernels_enabled()` reads
   `USE_HUB_KERNELS`, default `"YES"`). It fetched
   `kernels-community/liger-kernels` from the Hugging Face hub and imported it;
   the import failed at `import triton` ("ModuleNotFoundError: No module named
   'triton'"), which isn't installed on Windows. Besides the crash, this means a
   model load fetches and runs code from a repo other than the model's, which the
   experiment never asked for. Worked around with `USE_HUB_KERNELS=NO`.
3. **The student loads in float32 and doesn't fit a 6 GB GPU.** `fit` hands the
   model name to `trl.SFTTrainer` with `model_init_kwargs={"revision": …}`
   (`train.py:70`) and no dtype. trl 1.20.0's `create_model_from_path` then uses
   `dtype = kwargs.get("dtype", "float32")` and `device_map="auto"`. The 1.5B
   student in float32 is about 6.2 GB, so on the laptop parts went to the CPU
   ("Some parameters are on the meta device because they were offloaded to the
   cpu") and the first backward failed: "RuntimeError: Function MmBackward0
   returned an invalid gradient at index 1 - expected device meta but got
   cuda:0". On the T4 the same code trained: 258 steps in 37 min, eval_loss
   0.5646 / 0.5598 / 0.5657 after epochs 1 / 2 / 3.
4. **`predict` passes a dictionary to `generate`.** `predict` builds the input
   with `tokenizer.apply_chat_template(…, add_generation_prompt=True,
   return_tensors="pt").to(model.device)` and calls
   `model.generate(prompt, max_new_tokens=100, do_sample=False)`
   (`train.py:108-115`). In transformers 5.x that call returns a `BatchEncoding`,
   not a tensor, so `generate` fails at `batch_size = inputs_tensor.shape[0]`
   with `KeyError: 'shape'` → `AttributeError`. No prediction was written. The
   same load logs "`torch_dtype` is deprecated! Use `dtype` instead!"
   (`train.py:102`).

The result: §6's student is trained (the owner saved the adapter from Colab), but
no `student_predictions.jsonl` exists, so `evaluate` (step 8) and the notes
(step 9) are blocked. And nobody can rerun the GPU steps from the repo as it stands
without finding the same workarounds.

## Outcome

- `experiments/tagger/requirements.txt` pins an exact version of every package
  the GPU steps use, the set that ran on Colab, and says which torch it was
  checked with. A test fails if a line there is unpinned.
- `train.py fit` and `predict`, run from the repo with no extra environment
  variables, don't hit findings 1, 2 and 4. On a T4 that holds for a fresh
  `fit` as well as for `predict`; on a 6 GB GPU it holds for `predict`. No model
  load fetches Hub kernels.
- The README and the handover say plainly that `fit` needs a GPU with about
  16 GB (a T4 or bigger), and why (the float32 load). Making `fit` run on a
  6 GB GPU is out of scope (owner, 2026-12-21: "T4 or bigger is enough").
- `predict --revision 989aa7980e4cf806f80c7fef2b1adb7bc71aa306` with the adapter
  the owner saved from Colab writes `student_predictions.jsonl` with 200 lines,
  **without retraining**. The adapter's format and the `fit` settings that
  produced it stay readable by the fixed code.
- `HANDOVER.md` and `README.md` say what the fix changed: no environment
  workarounds needed, and the versions to install.

## Constraints

- **Containment.** The change stays in `experiments/tagger/` (code,
  `requirements.txt`, `README.md`, `HANDOVER.md`) and its tests in
  `tests/test_tagger_experiment.py`. No product code changes. `pyproject.toml`
  and `npm run verify` still don't install or import the heavy libraries:
  `train.py` keeps importing them inside the functions (`_lib`), and the tests
  keep faking them.
- **No retraining is required.** The fixed `predict` must load the existing
  adapter (PEFT LoRA, r=16, alpha=32, all linear layers) on the same base and
  revision. If the fix changes how `fit` trains (dtype, batch size, checkpointing),
  the default must still reproduce the recorded run's settings, or the notes must
  say the adapter came from the earlier settings.
- **Data.** Nothing under `data/tagger/` is committed or used as a fixture. Tests
  use the existing synthetic records (`labelled(n)`).
- **Cost and autonomy.** Agents write code and run it on fakes only. Any GPU run,
  including the live check, is the owner's, on Colab or the laptop, under §6's
  rules ("any GPU training run happen[s] only when the owner starts them or
  explicitly asks for each one").
- **No new dependency.** Pinning versions in `requirements.txt` is not a new
  package. Choosing a different MLflow backend (sqlite) is a design choice for
  the plan, not a new dependency.
- **Out of scope:** changing the training recipe for quality (epochs, learning
  rate, `assistant_only_loss`), changing the student model, `evaluate.py`'s
  scoring, and the notes themselves.

## Type-specific questions

### Fix
- **What broke:** expected: `train fit` and `train predict`, as the README and
  the handover give them, train and then predict the 200 holdout items.
  Observed: the four failures above, in that order. Each workaround exposed the
  next. `predict` has no environment workaround.
- **Since when:** since §6 (bb2ce55, "tagger distillation experiment scripts,
  tests and notes skeleton (not run)"): the lines in question were written then,
  against unpinned packages, and never ran on real libraries. The trigger is
  library releases newer than the code: mlflow's file-store refusal,
  transformers 5's default Hub kernels and `apply_chat_template` return type, and
  trl's float32 default.
- **Impact:** only the owner, running the experiment. No user of the product is
  affected, and no data leaked. Finding 2 did fetch a community kernel repo and
  start importing it on the owner's laptop, stopped by the missing `triton`. The
  experiment is blocked at step 7: no student predictions, so no F1, no notes.
  The laptop and Colab runs cost no money (free GPU); about 40 minutes of the
  owner's Colab time went on a retrain after a session reset.
- **Reproduction:** in a fresh environment with the versions above:
  `python -m experiments.tagger.train fit --revision 989aa7980e4cf806f80c7fef2b1adb7bc71aa306`
  fails with finding 1; adding `MLFLOW_ALLOW_FILE_STORE=true` fails with finding 2
  (on Windows without triton); adding `USE_HUB_KERNELS=NO` trains on a T4 but
  fails with finding 3 on a 6 GB GPU; then `… train predict --revision <same>`
  fails with finding 4 everywhere.
- **The test that will fail first:** in `tests/test_tagger_experiment.py`, with
  fake libraries in the style of `test_fit_applies_the_revision_to_the_base_model`:
  a new `test_predict_passes_token_ids_to_generate`. Its fake tokenizer's
  `apply_chat_template` returns a dict-like `BatchEncoding` (`input_ids`,
  `attention_mask`), and the test asserts that `generate` receives the token ids
  (not the dict) and that one line per holdout record is written. It fails today
  because `predict` passes the whole return value. Next to it: the fit test
  asserts Hub kernels are off in the model load and the file store is allowed,
  and a requirements test asserts every line is pinned with `==`.

## Assumptions I made

- **Type: fix, not refactor or adjustment.** The scripts don't do what §6's README
  says they do, so something is broken. It is more than 5 files or 60 lines once
  tests and docs count, so not an adjustment.
- **`follows_up: 6`.** The faulty lines came in with §6 (bb2ce55). The trigger is
  newer library releases, but the cause is §6's unpinned requirements and its
  untested real-library calls.
- **Review tier left to the path table.** `experiments/tagger/` isn't in
  `REVIEW-POLICY.md`'s Reviewed paths, and the change ships no prompt and sends
  no new text out. Turning off Hub kernels *reduces* remote code. If the owner
  counts the kernel download as "credential or external" territory, raise it to
  `reviewed`.
- **Pins: the Colab set,** with torch left to the image (as `requirements.txt`
  already says: "pick the build the notebook image ships; do not reinstall on
  Colab"), noting the torch version it was checked with. Older versions that
  avoid the four failures altogether (for example transformers 4.x) are not the
  choice, because the trained adapter came from the 5.x set.
- **How each finding is fixed is the plan's to choose.** Likely: set the MLflow
  opt-out (or move to sqlite) and turn off Hub kernels inside `train.py` rather
  than in the shell; read `input_ids` from `apply_chat_template`, and use
  `dtype=` not `torch_dtype=`.
- **Finding 3, settled by the owner:** "T4 or bigger is enough" (2026-12-21).
  `fit` keeps its float32 load and its batch settings, so the recorded T4 run
  stays reproducible. The fix only documents the GPU requirement; no `--dtype`
  option, gradient checkpointing or smaller batch.
- **MLflow backend.** Keeping the file store (with the opt-out) keeps the Colab
  `mlruns/` the owner downloaded readable. Moving to sqlite would need
  `mlflow migrate-filestore` for that run. My default is to keep the file store.
- **The existing fit test changes.** It asserts
  `model_init_kwargs == {"revision": "abc123"}` exactly, so it will be updated to
  the new kwargs. That is an intended change, not a weakened test.
- **No `blocked_by`.** Nothing unmerged is needed. §6 is merged (737ccd1).
