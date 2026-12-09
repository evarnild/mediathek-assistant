"""Per-label F1 for student and teacher on the frozen holdout, plus cost and latency.

Local and free: reads files, calls no model. How each number is scored:

- student vs teacher: the student's holdout predictions against the teacher's labels, on the
  whole holdout. This is distillation fidelity (how well it copies the teacher).
- teacher vs hand check, student vs hand check: both against the owner's hand-checked labels
  (`gold.jsonl`), on the holdout items that were hand-checked. The teacher cannot be scored
  against its own labels, so this subset is the only teacher score.
- A student output that fails the schema counts as an empty prediction (every label missed)
  and is reported as an invalid count.
"""

import argparse
import json
import math
import sys
from pathlib import Path
from typing import Any

from .taxonomy import DATA_DIR, label_names, parse_label, read_jsonl


def per_label_f1(
    gold: dict[str, set[str]], pred: dict[str, set[str]], labels: list[str]
) -> dict[str, dict[str, float]]:
    """Precision, recall, F1 and support per label, plus `micro` and `macro` rows.

    Items are the gold ids; a missing prediction is empty. F1 is 0 when a label has no true
    positives (a label with no support and no predictions also scores 0 and is excluded from
    the macro average, as is its precision and recall).
    """
    out: dict[str, dict[str, float]] = {}
    tp_all = fp_all = fn_all = 0
    present: list[dict[str, float]] = []  # labels with tp + fp + fn > 0 enter the macro mean
    for label in labels:
        tp = fp = fn = 0
        for item, truth in gold.items():
            guess = pred.get(item, set())
            tp += label in truth and label in guess
            fp += label not in truth and label in guess
            fn += label in truth and label not in guess
        out[label] = _scores(tp, fp, fn)
        out[label]["support"] = float(tp + fn)
        if tp + fp + fn > 0:
            present.append(out[label])
        tp_all, fp_all, fn_all = tp_all + tp, fp_all + fp, fn_all + fn
    micro = _scores(tp_all, fp_all, fn_all)
    out["micro"] = {**micro, "support": float(tp_all + fn_all)}
    out["macro"] = {
        key: sum(v[key] for v in present) / len(present) if present else 0.0
        for key in ("precision", "recall", "f1")
    }
    out["macro"]["support"] = float(tp_all + fn_all)
    return out


def _scores(tp: int, fp: int, fn: int) -> dict[str, float]:
    precision = tp / (tp + fp) if tp + fp else 0.0
    recall = tp / (tp + fn) if tp + fn else 0.0
    f1 = 2 * precision * recall / (precision + recall) if precision + recall else 0.0
    return {"precision": precision, "recall": recall, "f1": f1}


def parse_predictions(rows: list[dict[str, Any]]) -> tuple[dict[str, set[str]], int]:
    """Label sets per id from raw model outputs, and how many outputs failed the schema."""
    pred: dict[str, set[str]] = {}
    invalid = 0
    for row in rows:
        label = parse_label(str(row.get("raw", "")))
        if label is None:
            invalid += 1
            pred[row["id"]] = set()
        else:
            pred[row["id"]] = label.names()
    return pred, invalid


def latency_stats(values: list[float]) -> dict[str, float]:
    if not values:
        return {"mean_s": 0.0, "p95_s": 0.0}
    ordered = sorted(values)
    p95 = ordered[max(0, math.ceil(0.95 * len(ordered)) - 1)]
    return {"mean_s": sum(values) / len(values), "p95_s": p95}


def teacher_cost_per_1000(
    rows: list[dict[str, Any]], usd_in_per_m: float, usd_out_per_m: float
) -> float:
    """Dollars per 1,000 descriptions from the recorded tokens and the prices given."""
    if not rows:
        return 0.0
    tokens_in = sum(r["input_tokens"] for r in rows) / len(rows)
    tokens_out = sum(r["output_tokens"] for r in rows) / len(rows)
    return float((tokens_in * usd_in_per_m + tokens_out * usd_out_per_m) * 1000 / 1_000_000)


def student_cost_per_1000(latencies: list[float], usd_per_gpu_hour: float) -> float:
    """Dollars per 1,000 descriptions at batch size 1 on the GPU the latency was measured on."""
    if not latencies:
        return 0.0
    return sum(latencies) / len(latencies) * 1000 / 3600 * usd_per_gpu_hour


def table(title: str, scores: dict[str, dict[str, float]]) -> str:
    lines = [
        f"### {title}",
        "",
        "| label | support | precision | recall | F1 |",
        "| --- | ---: | ---: | ---: | ---: |",
    ]
    for name, s in scores.items():
        cells = (int(s["support"]), s["precision"], s["recall"], s["f1"])
        lines.append(f"| {name} | {cells[0]} | {cells[1]:.2f} | {cells[2]:.2f} | {cells[3]:.2f} |")
    return "\n".join(lines)


def evaluate(
    holdout: list[dict[str, Any]],
    student_rows: list[dict[str, Any]],
    gold_rows: list[dict[str, Any]],
    *,
    teacher_usd_in_per_m: float,
    teacher_usd_out_per_m: float,
    student_usd_per_gpu_hour: float,
) -> dict[str, Any]:
    labels = label_names()
    teacher_labels = {
        r["id"]: (parse_label(json.dumps(r["labels"])) or _bad(r["id"])).names() for r in holdout
    }
    student, invalid = parse_predictions(student_rows)
    student = {i: s for i, s in student.items() if i in teacher_labels}
    missing = len(teacher_labels) - len(student)
    result: dict[str, Any] = {
        "holdout_items": len(holdout),
        "student_missing_predictions": missing,
        "student_invalid_outputs": invalid,
        "student_vs_teacher": per_label_f1(teacher_labels, student, labels),
    }
    gold = {
        g["id"]: (parse_label(json.dumps(g["labels"])) or _bad(g["id"])).names()
        for g in gold_rows
        if g["id"] in teacher_labels
    }
    if gold:
        result["hand_checked_items"] = len(gold)
        result["teacher_vs_hand"] = per_label_f1(gold, {i: teacher_labels[i] for i in gold}, labels)
        result["student_vs_hand"] = per_label_f1(
            gold, {i: student.get(i, set()) for i in gold}, labels
        )
    student_latencies = [float(r["latency_s"]) for r in student_rows if r["id"] in teacher_labels]
    teacher_latencies = [float(r["latency_s"]) for r in holdout]
    result["cost_usd_per_1000"] = {
        "teacher": teacher_cost_per_1000(holdout, teacher_usd_in_per_m, teacher_usd_out_per_m),
        "student": student_cost_per_1000(student_latencies, student_usd_per_gpu_hour),
        "prices_used": {
            "teacher_usd_per_m_input": teacher_usd_in_per_m,
            "teacher_usd_per_m_output": teacher_usd_out_per_m,
            "student_usd_per_gpu_hour": student_usd_per_gpu_hour,
        },
    }
    result["latency_per_description"] = {
        "teacher": latency_stats(teacher_latencies),
        "student": latency_stats(student_latencies),
    }
    return result


def _bad(item: str) -> Any:
    raise ValueError(f"item {item}: stored labels break the schema")


def _row(name: str, usd: float, lat: dict[str, float]) -> str:
    return f"| {name} | {usd:.3f} | {lat['mean_s']:.2f} | {lat['p95_s']:.2f} |"


def render_markdown(result: dict[str, Any]) -> str:
    parts = [
        f"Holdout items: {result['holdout_items']}; student invalid outputs: "
        f"{result['student_invalid_outputs']}; missing predictions: "
        f"{result['student_missing_predictions']}.",
        table("Student vs teacher labels (whole holdout)", result["student_vs_teacher"]),
    ]
    if "teacher_vs_hand" in result:
        n = result["hand_checked_items"]
        parts.append(table(f"Teacher vs hand check ({n} items)", result["teacher_vs_hand"]))
        parts.append(table(f"Student vs hand check ({n} items)", result["student_vs_hand"]))
    cost, lat = result["cost_usd_per_1000"], result["latency_per_description"]
    parts.append(
        "| | cost per 1,000 descriptions (USD) | latency mean (s) | latency p95 (s) |\n"
        "| --- | ---: | ---: | ---: |\n"
        + _row("teacher", cost["teacher"], lat["teacher"])
        + "\n"
        + _row("student", cost["student"], lat["student"])
    )
    return "\n\n".join(parts) + "\n"


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--holdout", type=Path, default=DATA_DIR / "splits" / "holdout.jsonl")
    parser.add_argument("--student", type=Path, default=DATA_DIR / "student_predictions.jsonl")
    parser.add_argument("--gold", type=Path, default=DATA_DIR / "gold.jsonl")
    parser.add_argument("--out-dir", type=Path, default=DATA_DIR / "results")
    parser.add_argument("--teacher-usd-per-m-input", type=float, required=True)
    parser.add_argument("--teacher-usd-per-m-output", type=float, required=True)
    parser.add_argument("--student-usd-per-gpu-hour", type=float, default=0.0)
    args = parser.parse_args(argv)

    result = evaluate(
        read_jsonl(args.holdout),
        read_jsonl(args.student),
        read_jsonl(args.gold),
        teacher_usd_in_per_m=args.teacher_usd_per_m_input,
        teacher_usd_out_per_m=args.teacher_usd_per_m_output,
        student_usd_per_gpu_hour=args.student_usd_per_gpu_hour,
    )
    args.out_dir.mkdir(parents=True, exist_ok=True)
    (args.out_dir / "results.json").write_text(
        json.dumps(result, indent=2) + "\n", encoding="utf-8"
    )
    markdown = render_markdown(result)
    (args.out_dir / "results.md").write_text(markdown, encoding="utf-8")
    print(markdown)
    return 0


if __name__ == "__main__":
    sys.exit(main())
