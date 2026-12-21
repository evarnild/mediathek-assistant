<!-- generated-by: mediathek-assistant/konmari@0.1.0 -->
# §21 KonMari record

outcome: nothing to tidy
base: fa693225c7f10f7d6225ec572d42617e65aed8ac

## Tidied
- none

## Looked at and left
- `train.py`: `use_kernels: False` shows up twice, once in `fit`'s `SFTConfig(model_init_kwargs=...)` and once in `predict`'s `from_pretrained(...)`. These are two calls with different reasons to change (training load vs inference load, float32 vs float16), so they are not duplicates under principle 5. A shared constant would only hide which load each one configures. The two comments explain the same cause, but they sit at the two places a reader looks.
- `train.py`: `os.environ.setdefault("MLFLOW_ALLOW_FILE_STORE", "true")` is a single line used once, just before MLflow reads the variable. It is not dead and has no other copy.
- `tests/test_tagger_experiment.py`, fakes: the new predict test and the existing fit test both build a `fakes` dict and patch `train._lib`. They fake different libraries (torch/peft `PeftModel`/`AutoModelForCausalLM` vs datasets/trl/mlflow/`LoraConfig`), and each records into its own `seen`. The only shared part is the one-line `monkeypatch.setattr(train, "_lib", lambda name: fakes[name])`, and a helper for it would add indirection without removing logic. The two tests also share the in-function `import argparse` and the `seen` dict pattern, so they already match each other.
- `tests/test_tagger_experiment.py`, requirements test: `line.strip()` is computed three times in the comprehension, and `assert "torch" not in names` is implied by the set-equality assertion before it. Changing either would touch assertion code (the redundant assert is an assertion), so both stay. The `Path(__file__).parent.parent` path is its only use in the file; no module-level constant exists to reuse.
- `README.md`, `requirements.txt` header and `HANDOVER.md` all describe the pins and the torch rule. Each is the document its reader opens at that step (the step table, the install file, the notebook handover), and the matching earlier §6 text was spread the same way. Merging them into one home is a documentation restructure beyond this fix (below).

## Proposed refactor intents
- Optional, small: the tagger docs repeat the dependency story (pins, torch, MLflow file store) in `experiments/tagger/README.md`, `experiments/tagger/HANDOVER.md` and the `requirements.txt` header. A `refactor` (or `adjustment`) could make `requirements.txt` the one home (principle 4) and have the other two point to it.
