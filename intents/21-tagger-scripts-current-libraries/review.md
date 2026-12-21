<!-- generated-by: mediathek-assistant/review@0.3.0 -->
# §21 review — The tagger's training scripts fail on current library releases

verdict: attest
tier: attested
reviewed-commit: 8b1d60ce5fa3d3697a515051a4272670702b3acd
round: 3
sampled: no
run: auto
live-check: owed

Tier: set by the path table. `experiments/tagger/**`, `tests/**` and
`intents/**` are not Reviewed paths, `review_tier:` is empty, and there is no
CRITICAL or HIGH finding.

Order before merge: the owner runs the live check, `live_checked:` is
recorded, then `/deliver 21`.

## Passes
| # | Pass | Result |
| --- | --- | --- |
| 1 | Intent and plan match | pass (round-2 finding 1 resolved by the owner's ratification) |
| 2 | Type check | pass (FAIL only on the owed live check, which is the owner's to clear) |
| 3 | Behaviour against the reproduction | pass (on fakes; code unchanged since 3b4f8a2; no real-library run) |
| 4 | Tests prove the behaviour | pass (9 mutants re-run, 8 killed; Mv survives, accepted under round-1 finding 7) |
| 5 | Conventions | pass |
| 6 | Numbers in prose | pass |
| 7 | Documentation | pass (README and HANDOVER unchanged since a177f90) |
| 8 | Guardrails and hygiene | pass (no new dependency, only pins; no secret or data) |
| 9 | Repository-specific footguns | pass (`max_new_tokens=100, do_sample=False` unchanged) |
| 10 | Architecture | pass (`experiments/` is outside the layer table; `src/` untouched) |

## Type check
```
> mediathek-assistant@0.0.0 check:intent
> node scripts/check-intent.mjs

type-check: FAIL (intent 21, fix)
  error: A live check is owed and not recorded. Do the steps in intents/21-tagger-scripts-current-libraries/review.md → ## Live check, then set live_checked: <date> in intents/21-tagger-scripts-current-libraries/metadata.yml.
  note:  5 file(s), 190 line(s) changed outside intents/.
```
The only error is the owed live check: the review skill's step-1 exception.

## Findings
None.

Round 2's nits are not findings; none misleads a reader. They are the Progress
wording "PowerShell form first", the reflowed README lines, the overlap at
README.md:42, and "the eight" in `notes/distillation.md:15` (out of scope).

### Round-2 finding 1: resolution
**LOW** `plan.md:146-148`, where b28ded2 amended the plan without the owner's
word, is **resolved**:
- The owner replied "yes /auto 21" to the question "Do you ratify the two
  plan amendments for findings 4 and 5 in commit b28ded2".
- Commit 9d2f7ee records the ratification as annotations on exactly those two
  lines, with the amended text unchanged.
- The docs from a177f90 match the ratified wording.

### Scope since round 2
`git diff --stat cf53074..HEAD` touches only `plan.md` (two annotation lines),
`metadata.yml` (auto bookkeeping) and `review.md`. No code, test, script or doc
file changed.

### Mutants (reviewer, round 3)
Each was applied by a one-match byte replace with a copy backup, after checking
that `git diff --quiet` returned 1. The full suite ran, then the file was
restored by copy. `git status --short` was empty at the end.

| Mutant | File:line | Change | Result |
| --- | --- | --- | --- |
| M1 | train.py:126 | `model.generate(inputs,` | killed: `test_predict_passes_token_ids_to_generate` |
| M5 | train.py:75 | `model_init_kwargs={"revision": args.revision}` | killed: fit test `[None-true]` and `[false-false]` |
| M6 | train.py:50 | `setdefault(...)` → `pass` | killed: fit test `[None-true]` |
| M7 | train.py:50 | `os.environ[...] = "true"` | killed: fit test `[false-false]` |
| M3 | train.py:110 | comment out `use_kernels=False` | killed: predict test |
| M2 | train.py:128 | `out[0][0:]` | killed: predict test |
| M4 | train.py:109 | `torch_dtype=torch.float16` | killed: predict test |
| M8 | requirements.txt:11 | `peft==0.22.0` → `peft` | killed: `test_tagger_requirements_are_pinned` |
| Mv | requirements.txt:10 | `transformers==5.27.1` → `5.27.0` | survived: accepted (owner "7: accept") |

## Not checked
- **Real-library behaviour,** carried from rounds 1 and 2. These rest on fakes
  and a source read:
  - transformers 5.27.1 skipping Hub kernels with `use_kernels=False`;
  - `apply_chat_template(..., return_dict=True)` with the real Qwen tokenizer,
    through `.to()` and `generate(**inputs)`;
  - PEFT loading the saved adapter on the fp16 base;
  - 200 output lines.
- **Whether `pip install -r requirements.txt` resolves on Colab** next to the
  image's torch.
- **That the pins equal the Colab set** (taken on trust).
- **The `MLFLOW_ALLOW_FILE_STORE=true mlflow ui …` command, and its PowerShell
  form,** never run.
- **"`train fit` and `train predict` need no environment variables":** proven
  on fakes only.
- **"predict fits smaller GPUs":** inferred, and kept by the owner ("6: keep").
- **Round-1 mutants not re-run this round:** M1b, M2b, M6b, Md, Mr, Ms, M9, Mn
  and M10. The code and tests are unchanged since they were killed.
- **The installed mlflow and transformers source** was not re-read this round;
  it is cited from rounds 1 and 2.

## Live check
- **owed:** rule 3. A real install of the pinned set, and the real-library
  behaviour in the first Not-checked item.
- **steps (Colab T4, fresh runtime):**
  1. Upload a bundle made from the reviewed branch (`experiments/` and
     `data/tagger/splits/`) and `tagger-adapter.zip`. Unzip both, so the
     adapter is at `data/tagger/adapter/`.
  2. Run `pip install -r experiments/tagger/requirements.txt` with no `%env`
     lines.
  3. Run `python -m experiments.tagger.train predict --revision 989aa7980e4cf806f80c7fef2b1adb7bc71aa306`.
  4. Run `wc -l data/tagger/student_predictions.jsonl` and `pip show torch`.
- **or on the laptop (6 GB, which also settles round-1 finding 6):**
  1. Reinstall `C:\Users\eric\.venvs\tagger` from the pinned `requirements.txt`
     (torch stays).
  2. Unzip the adapter into `data/tagger/`.
  3. From the repo root, with neither `USE_HUB_KERNELS` nor
     `MLFLOW_ALLOW_FILE_STORE` set, run the same `predict` command.
- **optional fit smoke (T4 only):** `… train fit --revision <same> --epochs 1
  --adapter /content/fit-smoke --mlruns /content/mlruns-smoke`. Stop it after
  the first `'loss'` line. Never run it with the default `--adapter`.
- **optional `mlflow ui` (laptop):** `$env:MLFLOW_ALLOW_FILE_STORE="true"`, then
  `mlflow ui --backend-store-uri data/tagger/mlruns`.
- **you should see:**
  - no `kernels-community/liger-kernels` download;
  - no `torch_dtype is deprecated` warning;
  - no traceback;
  - `200` lines;
  - for the fit smoke, no MLflow "maintenance mode" exception;
  - for `mlflow ui`, the `tagger-distillation` experiment listed.

## Verified myself vs. taken on trust
- **Coordinator, re-run:** scope checks at 8b1d60c.
  - `git diff --stat cf53074..HEAD` touches only metadata.yml, plan.md and
    review.md.
  - `git diff --stat 3b4f8a2..HEAD -- experiments/tagger/train.py tests/ src/ scripts/`
    is empty.
- **Coordinator, re-run:** `npm run verify`: exit 0, 964 passed. This matches
  the reviewer.
- **Coordinator, re-run:** `npm run check:intent`: FAIL only on the owed live
  check. This matches the reviewer.
- **Coordinator, re-run:** each mutant was applied with a one-match byte
  replace, the full suite run, and the file restored by copy. `git status
  --short` was clean at the end. All three match the reviewer:
  - M6 (`setdefault` → `pass`): 1 failed, 963 passed. **Killed.**
  - M8 (`peft==0.22.0` → `peft`): 1 failed, 963 passed. **Killed.**
  - Mv (`transformers==5.27.0`): 964 passed. **Survived**, accepted.
- **Reviewer:**
  - 9 mutants run (above);
  - `npm run sdlc:scan -- --sample-due auto --exclude 21` → `nth attested auto
    change = 4, every 3, sampled: no`;
  - `main` untouched at ccaea7a, and no remote head for §21;
  - a secrets grep of the diff found nothing.
- **Taken on trust:** the run history and dates, that the laptop venv equals
  Colab's versions, anthropic 2.18.0 as the label run's version, and the library
  source citations from rounds 1 and 2.

## KonMari check
- **outcome:** `nothing to tidy` (`konmari.md`, base `fa69322`). The only
  commit is 4d37a3c, "§21: konmari record", which adds `konmari.md` alone. There
  are no tidy-up commits, so nothing needs reverting.
- **Coordinator, re-run:** `git diff --stat fa69322..HEAD` shows only
  `konmari.md` (+18). No code, test or doc file moved.
- **Coordinator, re-run:** `npm run verify`: exit 0, 964 passed. The test count
  is unchanged from round 3, and no lint warning appeared.
- **Coordinator, re-run:** `npm run check:intent`: FAIL only on the owed live
  check, the same as round 3.
- **Mutants:** none re-applied. The tidy-up changed no target file, so every
  mutant round 3 recorded as killed stays killed.
- **Size baseline:** untouched; no budgeted file changed.
- **Reviewer's read:** not delegated. The coordinator read the KonMari commits
  itself: there is one, and it adds only the record. It changes no test
  assertion, adds no dependency or lint suppression, and goes beyond no reach.
- **Proposed (by KonMari, not acted on):** a small refactor intent to make
  `requirements.txt` the one home for the dependency story, with the README and
  HANDOVER pointing to it (principle 4).

# Round 2 (history)

- verdict: rework
- tier: attested
- reviewed-commit: cf5307478712054552c9b3b3d9be3e9a7c1fb395
- round: 2
- sampled: no
- run: auto
- live-check: owed

Tier: set by the path table. `experiments/tagger/**` and `tests/**` are not
Reviewed paths, `review_tier:` is empty, and no CRITICAL or HIGH finding raises
it. If the owner ratifies finding 1, nothing else is open, and the verdict
would be `attest` with the live check still owed.

### Passes
| # | Pass | Result |
| --- | --- | --- |
| 1 | Intent and plan match | findings (1) |
| 2 | Type check | pass (FAIL only on the owed live check, which is the owner's to clear) |
| 3 | Behaviour against the reproduction | pass (on fakes, plus a read of the installed library source; no real run) |
| 4 | Tests prove the behaviour | pass (Mv survives, accepted by the owner under round-1 finding 7) |
| 5 | Conventions | pass |
| 6 | Numbers in prose | pass |
| 7 | Documentation | pass |
| 8 | Guardrails and hygiene | pass |
| 9 | Repository-specific footguns | pass (`max_new_tokens=100, do_sample=False` unchanged) |
| 10 | Architecture | pass |

### Type check
```
> mediathek-assistant@0.0.0 check:intent
> node scripts/check-intent.mjs

type-check: FAIL (intent 21, fix)
  error: A live check is owed and not recorded. Do the steps in intents/21-tagger-scripts-current-libraries/review.md → ## Live check, then set live_checked: <date> in intents/21-tagger-scripts-current-libraries/metadata.yml.
  note:  5 file(s), 190 line(s) changed outside intents/.
```
The only error is the owed live check: the review skill's step-1 exception, not
a rework reason.

### Findings
1. **LOW** `intents/21-tagger-scripts-current-libraries/plan.md:146-148` — the
   plan was changed above its Progress marker without the owner's word.
   - Commit b28ded2 rewrote two lines of plan subtask 3 for round-1 findings 4
     and 5:
     - "the Colab version is recorded" became "record the Colab version";
     - "the set that trained §6's student" became "anthropic at the paid label
       run's version, the other six at …".
   - The owner's reply ("3: as proposed, 6: keep, 7: accept") covers finding 3,
     amended in 9f153b2, and nothing else.
   - `.claude/skills/auto/SKILL.md` says a fix that edits `plan.md` above its
     Progress marker is an amendment, "any amendment is the owner's".
   - So round 1 misclassified findings 4 and 5 as "Needs rework:", and the
     coordinator acted on that misclassification.
   - The amended text is correct, and the docs in a177f90 match it. Only the
     authorisation is missing.

   Needs decision: the owner ratifies b28ded2's two amendments, or they are
   reverted. Reverting means reverting a177f90's fixes for round-1 findings 4
   and 5 too, which brings back two inaccurate doc lines. No code or test is
   affected either way.

Nits, not findings:
- The Progress entry says "with the PowerShell form first"; the docs give the
  POSIX form inline and the PowerShell form in a parenthesis.
- README.md:33, :36 and :41-42 are reflowed past the file's usual width.
- README.md:42 "Pin the package versions you ran in the notes" overlaps with
  the pins that now exist.
- `notes/distillation.md:15` still says "the eight" (out of scope).

### Round-1 findings: resolutions
1. **MEDIUM, "a 6 GB laptop GPU ran it":** fixed in a177f90. README.md:23
   reads "(loads in float16: fits smaller GPUs)".
2. **MEDIUM, `mlflow ui` and the file store:** fixed in a177f90.
   - README.md:41-42 and HANDOVER.md:103-104 give
     `MLFLOW_ALLOW_FILE_STORE=true mlflow ui …` plus the PowerShell form.
   - "No environment variables" now covers only `train fit` and
     `train predict`.
   - The command itself was never run (see Not checked).
3. **MEDIUM, the dates:** fixed as decided ("3: as proposed"). requirements.txt:4-5
   reads "(2026-12-16, and the saved adapter's run on 2026-12-21)", and
   HANDOVER.md:98 keeps the 2026-12-16 run as the lost one. The plan amendment
   is 9f153b2, citing the owner.
4. **LOW, torch "is recorded":** fixed in a177f90. The plan amendment behind it
   is round 2's finding 1.
5. **LOW, anthropic and Colab:** fixed in a177f90, in requirements.txt:4 and
   README.md:32-33. The plan amendment behind it is round 2's finding 1.
6. **LOW, "fits smaller GPUs" is inferred:** kept ("6: keep"). The live check's
   laptop option settles it.
7. **LOW, the requirements test checks no versions:** accepted ("7: accept").
   Mv still survives.

### Mutants (reviewer, round 2)
`git diff 3b4f8a2..HEAD -- experiments/tagger/train.py tests/` is empty, so
code and tests are unchanged. a177f90 touched only comment lines of
`requirements.txt`; the pins are now at lines 9-15.

Each mutant was applied by a byte-level replace that asserts exactly one match,
with a copy backup and `git diff --quiet` non-zero first. The full suite ran,
and each file was restored by copy. `git status --short` was clean.

| Mutant | File:line | Change | Result |
| --- | --- | --- | --- |
| M1 | train.py:126 | `model.generate(inputs, …)` | killed: `test_predict_passes_token_ids_to_generate` |
| M2 | train.py:128 | `out[0][0:]` | killed: predict test |
| M3 | train.py:110 | drop `use_kernels=False` | killed: predict test |
| M4 | train.py:109 | `torch_dtype=` | killed: predict test |
| M5 | train.py:75 | `model_init_kwargs={"revision": args.revision}` | killed: fit test `[None-true]` and `[false-false]` |
| M6 | train.py:50 | `setdefault(...)` → `pass` | killed: fit test `[None-true]` |
| M7 | train.py:50 | `os.environ[...] = "true"` | killed: fit test `[false-false]` |
| M10 | train.py:126 | `max_new_tokens=50` | killed: predict test |
| M8 | requirements.txt:11 | `peft==0.22.0` → `peft` | killed: requirements test |
| Mv | requirements.txt:10 | `transformers==5.27.1` → `5.27.0` | survived: accepted (round-1 finding 7) |

### Not checked
- **Real-library behaviour,** carried from round 1. These rest on fakes and a
  source read:
  - transformers 5.27.1 skipping Hub kernels with `use_kernels=False`;
  - `apply_chat_template(..., return_dict=True)` with the real Qwen tokenizer,
    through `.to()` and `generate(**inputs)`;
  - PEFT loading the saved adapter on the fp16 base;
  - 200 output lines.
- **Whether `pip install -r requirements.txt` resolves on Colab** next to the
  image's torch.
- **That the pins equal the Colab set** (taken on trust).
- **The `MLFLOW_ALLOW_FILE_STORE=true mlflow ui …` command, and its PowerShell
  form,** never run: source read only.
- **"`train fit` and `train predict` need no environment variables",** proven on
  fakes only.
- **"predict fits smaller GPUs",** inferred and kept by the owner.
- **Round-1 mutants not re-run this round:** M1b, M2b, M6b, Md, Mr, Ms, M9 and
  Mn. The code and tests are unchanged.

### Live check
- **owed:** rule 3. A real install of the pinned set, and the real-library
  behaviour in the first Not-checked item.
- **steps (Colab T4, fresh runtime):**
  1. Upload a bundle made from the reviewed branch (`experiments/` and
     `data/tagger/splits/`) and `tagger-adapter.zip`. Unzip both, so the
     adapter is at `data/tagger/adapter/`.
  2. Run `pip install -r experiments/tagger/requirements.txt` with no `%env`
     lines.
  3. Run `python -m experiments.tagger.train predict --revision 989aa7980e4cf806f80c7fef2b1adb7bc71aa306`.
  4. Run `wc -l data/tagger/student_predictions.jsonl` and `pip show torch`.
- **or on the laptop (6 GB, which also settles round-1 finding 6):**
  1. Reinstall `C:\Users\eric\.venvs\tagger` from the pinned `requirements.txt`
     (torch stays).
  2. Unzip the adapter into `data/tagger/`.
  3. From the repo root, with neither `USE_HUB_KERNELS` nor
     `MLFLOW_ALLOW_FILE_STORE` set, run the same `predict` command.
- **optional fit smoke (T4 only):** `… train fit --revision <same> --epochs 1
  --adapter /content/fit-smoke --mlruns /content/mlruns-smoke`. Stop it after
  the first `'loss'` line. Never run it with the default `--adapter`.
- **optional `mlflow ui` (laptop):** `$env:MLFLOW_ALLOW_FILE_STORE="true"`, then
  `mlflow ui --backend-store-uri data/tagger/mlruns`, then open the printed URL.
- **you should see:**
  - no `kernels-community/liger-kernels` download;
  - no `torch_dtype is deprecated` warning;
  - no traceback;
  - `200` lines;
  - for the fit smoke, no MLflow "maintenance mode" exception;
  - for `mlflow ui`, the `tagger-distillation` experiment listed.

### Verified myself vs. taken on trust
- **Coordinator, re-run:** `git diff --stat 3b4f8a2..HEAD -- experiments/tagger/train.py tests/`
  is empty, so code and tests are unchanged since round 1.
- **Coordinator, re-run:** `npm run verify` at cf53074: exit 0, 964 passed. This
  matches the reviewer and the implementer.
- **Coordinator, re-run:** `npm run check:intent`: exit 1, failing only on the
  owed live check (output above). This matches the reviewer.
- **Coordinator, re-run:** each mutant was applied with a one-match byte
  replace, the full suite run, and the file restored by copy. `git status
  --short` was clean at the end. All three match the reviewer:
  - M1 (`model.generate(inputs`): 1 failed, 963 passed. **Killed.**
  - M5 (drop `"use_kernels": False`): 2 failed, 962 passed. **Killed**, by both
    fit cases.
  - Mv (`transformers==5.27.0`): 964 passed. **Survived**, accepted.
- **Reviewer:**
  - commits 9f153b2, b28ded2, a177f90 and cf53074 read in full;
  - 10 mutants counted (above);
  - the installed mlflow 3.18.1 source read (`environment_variables.py:2054`,
    `store/tracking/file_store.py:253`,
    `store/model_registry/file_store.py:136`, `cli/__init__.py:610-785`);
  - `npm run sdlc:scan -- --sample-due auto --exclude 21` → `sampled: no`;
  - `main` untouched at ccaea7a, and no remote head for §21.
- **Taken on trust:** the run history and dates, that the laptop venv equals
  Colab's versions, and anthropic 2.18.0 as the label run's version.
- **Rework resolutions:** a177f90 was docs-only, so no mutant was expected to
  change result, and none did.

# Round 1 (history)

- verdict: rework
- tier: attested
- reviewed-commit: 3b4f8a2a3830d61a3a105211505d79c088e693a0
- round: 1
- sampled: no
- run: auto
- live-check: owed

Tier: set by the path table. `experiments/tagger/**` and `tests/**` are not
Reviewed paths, `review_tier:` is empty, and no CRITICAL or HIGH finding raises
it.

### Passes
| # | Pass | Result |
| --- | --- | --- |
| 1 | Intent and plan match | pass |
| 2 | Type check | pass |
| 3 | Behaviour against the reproduction | pass (on fakes, plus a read of the installed library source; no real run) |
| 4 | Tests prove the behaviour | findings (1) |
| 5 | Conventions | pass |
| 6 | Numbers in prose | findings (2) |
| 7 | Documentation | findings (4) |
| 8 | Guardrails and hygiene | pass |
| 9 | Repository-specific footguns | pass |
| 10 | Architecture | pass |

Notes on the passing passes:
- **Pass 1:** the diff covers plan subtasks 1–5 and nothing outside
  `experiments/tagger/`, the test file and the intent folder.
- **Pass 8:** no new dependency (only pins), no secret, and no data fixture.
- **Pass 9:** `max_new_tokens` and `do_sample` are unchanged, and mutants on
  both were killed.
- **Pass 10:** `experiments/` is outside the layer table, and `src/` is
  untouched.

### Type check
```
> mediathek-assistant@0.0.0 check:intent
> node scripts/check-intent.mjs

type-check: PASS (intent 21, fix)
  note:  5 file(s), 181 line(s) changed outside intents/.
```

### Findings
Pass 6 has findings 3 and 5. Pass 7 has findings 1, 2, 4 and 6. Pass 4 has
finding 7.

1. **MEDIUM** `experiments/tagger/README.md:23` — step 7 says `predict` "(loads
   in float16: fits smaller GPUs, a 6 GB laptop GPU ran it)". No GPU has run
   `predict` successfully. On the laptop only `fit` was attempted, and it
   failed with finding 3. On the T4, `predict` failed with finding 4.
   Needs rework: drop ", a 6 GB laptop GPU ran it". That is plan subtask 4's
   wording: "`predict` loads in float16 and fits smaller GPUs".
2. **MEDIUM** `experiments/tagger/README.md:35,41-42`,
   `experiments/tagger/HANDOVER.md:91,102` — the docs say "No environment
   variables are needed", but the documented `mlflow ui --backend-store-uri
   data/tagger/mlruns` hits the same file-store refusal (finding 1 of the
   intent).
   - mlflow 3.18.1 `ui` → `server` (`mlflow/cli/__init__.py:70`), which calls
     `initialize_backend_stores` (`:730`), which builds a `FileStore`.
   - `FileStore.__init__` raises unless `MLFLOW_ALLOW_FILE_STORE` is set
     (`store/tracking/file_store.py:253`).
   - This comes from reading the source; `mlflow ui` was not run.

   Needs rework: write the command as `MLFLOW_ALLOW_FILE_STORE=true mlflow ui
   --backend-store-uri data/tagger/mlruns` (PowerShell:
   `$env:MLFLOW_ALLOW_FILE_STORE="true"` first). Scope "no environment
   variables" to `train fit` and `train predict`.
3. **MEDIUM** `experiments/tagger/requirements.txt:4`,
   `experiments/tagger/HANDOVER.md:97` — the dates disagree with each other.
   - requirements.txt: "the set that trained §6's student on Colab
     (2026-12-16)".
   - HANDOVER.md: "a runtime reset lost one (the 2026-12-16 run)".
   - Both dates come from the approved plan's subtasks 3 and 4.
   - *Coordinator's note, from this conversation:* the 2026-12-16 run trained
     but its runtime was reset before anything was downloaded. On 2026-12-21
     the owner retrained with the same pins, and saved `tagger-adapter.zip`
     from that run. So the pins trained on both days, and the saved adapter is
     from 2026-12-21.

   Needs decision: the fix amends plan.md's subtask text, which is the
   owner's. Proposed: requirements.txt says "the set that trained §6's student
   on Colab (2026-12-16, and the saved adapter's run on 2026-12-21)", and
   HANDOVER.md keeps "the 2026-12-16 run" as the lost one.
4. **LOW** `experiments/tagger/requirements.txt:6-7` — "Colab's torch version
   is recorded in notes/distillation.md". It isn't yet: `notes/distillation.md:15`
   is still a placeholder.
   Needs rework: "record Colab's torch version in notes/distillation.md", the
   imperative README.md:35 already uses.
5. **LOW** `experiments/tagger/README.md:32-33`,
   `experiments/tagger/requirements.txt:4` — the docs say the seven packages,
   anthropic included, are "the set that trained the student on Colab".
   anthropic never ran on Colab; the plan pins it to the paid label run's
   version.
   Needs rework: say anthropic is pinned to the label run's version (2.18.0),
   and the other six to the Colab training set.
6. **LOW** `experiments/tagger/README.md:23`, `experiments/tagger/HANDOVER.md:93`
   — "predict loads in float16 and fits smaller GPUs" is an inference (about
   3.1 GB of fp16 weights), not an observation. The plan prescribes this
   wording.
   Needs decision: keep it and let the live check (laptop option) confirm it,
   or soften it to "should fit".
7. **LOW** `tests/test_tagger_experiment.py:1041-1054` — the requirements test
   checks the pin form and the set of names, not the versions. The mutant
   `transformers==5.27.1` → `5.27.0` survives the full suite. The plan
   specified this test, and asserting exact versions would make it a change
   detector.
   Needs decision: accept the survivor, with the live check's real `pip install`
   as the proof (the reviewer's suggestion), or assert the exact version map.

Nit: `notes/distillation.md:15` still says "the eight". The notes are out of
scope here.

### Mutants (reviewer, round 1)
Each was run against the full suite (`uv run pytest -q -x`), applied through a
copy backup with `git diff --quiet` non-zero first, and restored by copy.
`git status --short` was clean at the end.

| Mutant | File:line | Change | Result |
| --- | --- | --- | --- |
| M6 | train.py:50 | delete `os.environ.setdefault(...)` | killed: fit test `[None-true]` |
| M6b | train.py:50-52 | `setdefault` after `set_experiment` | killed: fit test `[None-true]` |
| M7 | train.py:50 | `os.environ[...] = "true"` | killed: fit test `[false-false]` |
| M5 | train.py:75 | `model_init_kwargs={"revision": args.revision}` | killed: fit test |
| M4 | train.py:109 | `torch_dtype=torch.float16` | killed: predict test |
| M3 | train.py:110 | drop `use_kernels=False` | killed: predict test |
| Md | train.py:111 | drop `device_map="auto"` | killed: predict test |
| Mr | train.py:122 | drop `return_dict=True` | killed: predict test |
| M1 | train.py:126 | `model.generate(inputs, ...)` | killed: predict test |
| M1b | train.py:126 | `generate(input_ids=inputs["input_ids"], ...)` | killed: predict test |
| M2 | train.py:128 | `out[0][0:]` | killed: predict test |
| M2b | train.py:128 | `out[0][len(inputs) :]` | killed: predict test |
| M10 | train.py:126 | `max_new_tokens=50` | killed: predict test |
| Ms | train.py:126 | `do_sample=True` | killed: predict test |
| M8 | requirements.txt | `peft==0.22.0` → `peft` | killed: requirements test |
| M9 | requirements.txt | add `torch==2.14.1` | killed: requirements test |
| Mn | requirements.txt | delete `mlflow==3.18.1` | killed: requirements test |
| Mv | requirements.txt:9 | `transformers==5.27.1` → `5.27.0` | **survived** (finding 7) |

The reviewer cited Mv at line 8; the `transformers` pin is at line 9 (line 8 is
`anthropic`). Same mutant, same result; only the line number was off.

### Not checked
- **Real-library behaviour.** No GPU, network or heavy-library run was allowed,
  so these rest on the installed source in `C:\Users\eric\.venvs\tagger` (the
  same six versions):
  - transformers 5.27.1 skipping Hub kernels with `use_kernels=False`
    (`modeling_utils.py:4225`, `:4423-4424`);
  - `apply_chat_template(..., return_dict=True)` giving a `BatchEncoding` that
    `.to()` and `generate(**inputs)` accept on the real Qwen tokenizer;
  - PEFT loading the saved adapter on the fp16 base;
  - 200 output lines.
- **That the pins are the Colab set.** The laptop venv matches six of them, and
  anthropic isn't installed there. That Colab matched comes from the plan and
  this conversation's pasted runs.
- **Whether `pip install -r requirements.txt` resolves on Colab** against the
  image's torch and the other preinstalled packages.
- **`fit` on a real T4 after the fix.**
- **`mlflow ui` against `data/tagger/mlruns`.** Finding 2 rests on the source
  only.
- **The model-registry `FileStore`** (`mlflow/store/model_registry/file_store.py:136`)
  has the same guard. The process-wide `setdefault` covers it; this was not
  exercised.

### Live check
- **owed:** rule 3. A real install, and the real-library behaviour in the first
  Not-checked item.
- **steps (Colab T4, fresh runtime):**
  1. Upload a bundle made from the reviewed branch (`experiments/` and
     `data/tagger/splits/`) and `tagger-adapter.zip`. Unzip both, so the
     adapter is at `data/tagger/adapter/`.
  2. Run `pip install -r experiments/tagger/requirements.txt` with no `%env`
     lines.
  3. Run `python -m experiments.tagger.train predict --revision 989aa7980e4cf806f80c7fef2b1adb7bc71aa306`.
  4. Run `wc -l data/tagger/student_predictions.jsonl` and `pip show torch`.
- **or on the laptop (6 GB):**
  1. Reinstall `C:\Users\eric\.venvs\tagger` from the pinned
     `requirements.txt` (torch stays).
  2. Unzip the adapter into `data/tagger/`.
  3. Run the same `predict` command from the repo root, with neither
     `USE_HUB_KERNELS` nor `MLFLOW_ALLOW_FILE_STORE` set.

  This also settles finding 6.
- **optional fit smoke (T4 only):** `python -m experiments.tagger.train fit
  --revision 989aa7980e4cf806f80c7fef2b1adb7bc71aa306 --epochs 1 --adapter
  /content/fit-smoke --mlruns /content/mlruns-smoke`. Stop it after the first
  `'loss'` line. Never run it with the default `--adapter`.
- **you should see:**
  - no `kernels-community/liger-kernels` download;
  - no `torch_dtype is deprecated` warning;
  - no traceback;
  - `200` lines;
  - for the fit smoke, no MLflow "maintenance mode" exception.

### Verified myself vs. taken on trust
- **Coordinator, re-run:** `npm run verify` in the worktree at 3b4f8a2: exit 0,
  964 passed. This matches the reviewer and the implementer's Progress entry.
- **Coordinator, re-run:** `npm run check:intent`: PASS, exit 0 (output above),
  the same as the reviewer's.
- **Coordinator, re-run:** surviving mutant Mv, `requirements.txt:9`
  `transformers==5.27.1` → `5.27.0`. I applied it by copy backup and confirmed
  `git diff --quiet` exited 1. Full suite: 964 passed, so it **survived**,
  matching the reviewer. Restored by copy; `git status --short` clean.
  - My first attempt used line 8, the reviewer's citation. It changed nothing
    (line 8 is `anthropic`), so it doesn't count. The text-matched rerun above
    is the result.
- **Coordinator, re-run:** checked the doc lines findings 1–4 cite. README.md:23
  carries "a 6 GB laptop GPU ran it", README.md:35 "No environment variables are
  needed", README.md:41 and HANDOVER.md:102 the `mlflow ui` command,
  HANDOVER.md:97 "the 2026-12-16 run", and requirements.txt:4-7 the date and
  "is recorded".
- **Reviewer:**
  - `git diff main...HEAD` read in full;
  - 18 mutants, 17 killed and 1 survived;
  - `npm run sdlc:scan -- --sample-due auto --exclude 21` → `sampled: no`;
  - the installed library source read at the lines cited;
  - main untouched, and no remote branch for §21.
- **Taken on trust:**
  - that the laptop venv versions equal Colab's;
  - anthropic 2.18.0 as the label run's version (`uv run --offline --with
    anthropic` resolved it at plan time);
  - the run history in the intent and this conversation;
  - that the predict test failed on the old code. The implementer reported it,
    and mutant M1, the old positional call, kills it.
- **Rework resolutions:** none yet, this is round 1. No rework is expected to
  kill a mutant, because findings 1, 2, 4 and 5 are documentation. If the owner
  picks the exact-version map under finding 7, the coordinator re-runs Mv.
