"""LoRA-tune the student on the teacher's labels, then predict the holdout. GPU step.

Written for a free notebook GPU (Colab or Kaggle T4): upload this package and the
`data/tagger/splits/` folder, `pip install -r experiments/tagger/requirements.txt`, then

  python -m experiments.tagger.train fit --revision <model commit hash>
  python -m experiments.tagger.train predict --revision <same hash>

The heavy libraries are imported inside the functions, so the repo's tests never load them.
`build_messages` is the pure part and is tested.
"""

import argparse
import importlib
import json
import os
import sys
import time
from pathlib import Path
from typing import Any

from .taxonomy import DATA_DIR, read_jsonl, render_input, render_prompt, write_jsonl

# Apache-2.0, ungated, multilingual (German). 1.5B parameters: the nearest ungated, permissive
# "about 1B" instruct model. See README.md, "Assumptions".
STUDENT_MODEL = "Qwen/Qwen2.5-1.5B-Instruct"
STUDENT_LICENCE = "Apache-2.0"


def build_messages(record: dict[str, Any], *, with_answer: bool) -> list[dict[str, str]]:
    """The chat for one record: instruction, programme, and (for training) the teacher's JSON."""
    messages = [
        {"role": "system", "content": render_prompt("student.md")},
        {"role": "user", "content": render_input(record)},
    ]
    if with_answer:
        answer = json.dumps(record["labels"], ensure_ascii=False, sort_keys=True)
        messages.append({"role": "assistant", "content": answer})
    return messages


def _lib(name: str) -> Any:
    return importlib.import_module(name)


def fit(args: argparse.Namespace) -> None:
    datasets, peft, trl, mlflow = _lib("datasets"), _lib("peft"), _lib("trl"), _lib("mlflow")
    transformers = _lib("transformers")
    # mlflow >= 3.18 refuses the file store unless opted in; it keeps the Colab mlruns/ readable
    os.environ.setdefault("MLFLOW_ALLOW_FILE_STORE", "true")
    mlflow.set_tracking_uri(f"file:{args.mlruns.resolve()}")
    mlflow.set_experiment("tagger-distillation")
    manifest = json.loads((args.splits / "manifest.json").read_text(encoding="utf-8"))

    def to_dataset(name: str) -> Any:
        rows = read_jsonl(args.splits / f"{name}.jsonl")
        return datasets.Dataset.from_list(
            [{"messages": build_messages(r, with_answer=True)} for r in rows]
        )

    tokenizer = transformers.AutoTokenizer.from_pretrained(args.model, revision=args.revision)
    config = trl.SFTConfig(
        output_dir=str(args.adapter),
        num_train_epochs=args.epochs,
        per_device_train_batch_size=8,
        gradient_accumulation_steps=2,
        learning_rate=args.lr,
        eval_strategy="epoch",
        logging_steps=10,
        seed=args.seed,
        fp16=True,
        assistant_only_loss=False,
        # revision: the base weights, not just the tokenizer. use_kernels off: transformers 5
        # otherwise downloads and runs Hub kernels, which need triton.
        model_init_kwargs={"revision": args.revision, "use_kernels": False},
        report_to=["mlflow"],
    )
    lora = peft.LoraConfig(
        r=16, lora_alpha=32, lora_dropout=0.05, task_type="CAUSAL_LM", target_modules="all-linear"
    )
    with mlflow.start_run(run_name="lora-sft"):
        mlflow.log_params(
            {
                "base_model": args.model,
                "revision": args.revision,
                "licence": STUDENT_LICENCE,
                "seed": args.seed,
                "split_manifest": json.dumps(manifest["splits"], sort_keys=True),
            }
        )
        trainer = trl.SFTTrainer(
            model=args.model,
            args=config,
            train_dataset=to_dataset("train"),
            eval_dataset=to_dataset("validation"),
            processing_class=tokenizer,
            peft_config=lora,
        )
        trainer.train()
        trainer.save_model(str(args.adapter))


def predict(args: argparse.Namespace) -> None:
    torch, peft, transformers = _lib("torch"), _lib("peft"), _lib("transformers")
    tokenizer = transformers.AutoTokenizer.from_pretrained(args.model, revision=args.revision)
    base = transformers.AutoModelForCausalLM.from_pretrained(
        args.model,
        revision=args.revision,
        dtype=torch.float16,
        use_kernels=False,  # transformers 5 otherwise fetches and runs Hub kernels (need triton)
        device_map="auto",
    )
    model = peft.PeftModel.from_pretrained(base, str(args.adapter))
    model.eval()
    rows: list[dict[str, Any]] = []
    for record in read_jsonl(args.splits / "holdout.jsonl"):
        # transformers 5.x returns a mapping (input_ids, attention_mask), not a tensor
        inputs = tokenizer.apply_chat_template(
            build_messages(record, with_answer=False),
            add_generation_prompt=True,
            return_tensors="pt",
            return_dict=True,
        ).to(model.device)
        started = time.perf_counter()
        with torch.no_grad():
            out = model.generate(**inputs, max_new_tokens=100, do_sample=False)
        latency = time.perf_counter() - started
        raw = tokenizer.decode(out[0][inputs["input_ids"].shape[-1] :], skip_special_tokens=True)
        rows.append({"id": record["id"], "raw": raw, "latency_s": round(latency, 4)})
    write_jsonl(args.out, rows)


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("cmd", choices=["fit", "predict"])
    parser.add_argument("--model", default=STUDENT_MODEL)
    parser.add_argument("--revision", required=True, help="the model's commit hash; recorded")
    parser.add_argument("--splits", type=Path, default=DATA_DIR / "splits")
    parser.add_argument("--adapter", type=Path, default=DATA_DIR / "adapter")
    parser.add_argument("--mlruns", type=Path, default=DATA_DIR / "mlruns")
    parser.add_argument("--out", type=Path, default=DATA_DIR / "student_predictions.jsonl")
    parser.add_argument("--epochs", type=int, default=3)
    parser.add_argument("--lr", type=float, default=2e-4)
    parser.add_argument("--seed", type=int, default=6)
    args = parser.parse_args(argv)
    (fit if args.cmd == "fit" else predict)(args)
    return 0


if __name__ == "__main__":
    sys.exit(main())
