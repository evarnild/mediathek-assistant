"""Label descriptions with the teacher model; sample for hand check; score the hand check.

`run` (the paid step) needs ANTHROPIC_API_KEY (environment or `.env`, read through
`config.Settings`) and the `anthropic` package, e.g. via `uv run --with anthropic`.
Everything else here is local and free.

  uv run --with anthropic python -m experiments.tagger.label run --token-budget 2000000
  python -m experiments.tagger.label sample
  python -m experiments.tagger.label score-sheet
"""

import argparse
import csv
import hashlib
import importlib
import json
import random
import sys
import time
from collections.abc import Callable, Iterable
from dataclasses import dataclass
from pathlib import Path
from typing import Any

from mediathek.config import Settings

from .taxonomy import (
    DATA_DIR,
    append_jsonl,
    parse_label,
    read_jsonl,
    render_input,
    render_prompt,
    write_jsonl,
)

DEFAULT_TOKEN_BUDGET = 2_000_000
MAX_OUTPUT_TOKENS = 120
SAMPLE_SIZE = 50
SAMPLE_SEED = 6


@dataclass(frozen=True)
class Reply:
    text: str
    input_tokens: int
    output_tokens: int
    stop_reason: str | None = None
    blocks: tuple[str, ...] = ()


# How to ask each teacher model not to think. With thinking on (the default for these models) the
# reply can spend the whole 120-token cap on a thinking block and never reach text (the §6 probe:
# 8 replies stopped with `max_tokens` and empty text). From the claude-api reference's "Thinking &
# Effort" table: Haiku 5.5 accepts `disabled`; Sonnet 5.5 rejects it (400) and takes
# `between_tools`; Opus 5.5 cannot turn thinking off. A model not listed is refused, never guessed.
THINKING_OFF: dict[str, dict[str, str]] = {
    "claude-haiku-5-5": {"type": "disabled"},
    "claude-sonnet-5-5": {"type": "between_tools"},
}


def thinking_off(model: str) -> dict[str, str]:
    """The `thinking` request setting that turns thinking off for `model`, or ValueError."""
    if model not in THINKING_OFF:
        raise ValueError(
            f"no known way to turn thinking off for {model}; teachers that work: "
            f"{', '.join(sorted(THINKING_OFF))} (add the model to THINKING_OFF once its API "
            "reference says how)"
        )
    return dict(THINKING_OFF[model])


def is_cut_off(line: dict[str, Any], max_output_tokens: int) -> bool:
    """Whether a dropped line is a reply cut off at the output cap, not a schema failure.

    New lines say so (`cut_off`). A legacy line (written before `stop_reason` existed) is cut off
    when it has no text and used the whole cap.
    """
    if "cut_off" in line:
        return bool(line["cut_off"])
    return (
        "stop_reason" not in line
        and not line.get("raw")
        and int(line.get("output_tokens", 0)) >= max_output_tokens
    )


# A teacher is anything that turns (system prompt, user text) into a Reply. The real one wraps
# the Anthropic SDK; tests pass a fake.
Teacher = Callable[[str, str], Reply]


def estimate_tokens(*texts: str) -> int:
    """A deliberately high guess (3 characters per token) used to stay under the budget."""
    return sum(len(t) for t in texts) // 3 + 1


def label_run(
    records: Iterable[dict[str, Any]],
    teacher: Teacher,
    system: str,
    *,
    labels_path: Path,
    dropped_path: Path,
    token_budget: int,
    model: str,
    max_output_tokens: int = MAX_OUTPUT_TOKENS,
) -> dict[str, Any]:
    """Label records the files do not already hold; stop before a call that could pass the budget.

    The budget is cumulative over the whole run, across reruns: `used` starts at the tokens
    already recorded in the labels and dropped files. A call is made only when tokens used so
    far plus its estimated prompt plus the output cap fit in the budget, so the budget holds
    (the estimate is high; real usage is recorded).
    Outputs that fail the schema go to `dropped_path` and are counted, never kept as labels.
    A reply cut off at the output cap (`stop_reason` max_tokens) is dropped too but counted as
    `cut_off`, not as a schema failure, and is retried on a rerun (its old line stays and its
    tokens still count); a complete reply that fails the schema is never retried.
    Resumable: ids in either file are skipped, except ids whose latest dropped line is cut off.
    """
    kept = read_jsonl(labels_path)
    earlier_dropped = read_jsonl(dropped_path)
    earlier = kept + earlier_dropped
    latest = {r["id"]: r for r in earlier_dropped}  # the last line per id wins
    retry = {i for i, r in latest.items() if is_cut_off(r, max_output_tokens)}
    done = {r["id"] for r in kept} | (set(latest) - retry)
    used = sum(int(r.get("input_tokens", 0)) + int(r.get("output_tokens", 0)) for r in earlier)
    labelled = dropped = cut_off = skipped = 0
    stopped = "complete"
    for record in records:
        if record["id"] in done:
            skipped += 1
            continue
        user = render_input(record)
        if used + estimate_tokens(system, user) + max_output_tokens > token_budget:
            stopped = "token_budget"
            break
        started = time.perf_counter()
        reply = teacher(system, user)
        latency = time.perf_counter() - started
        used += reply.input_tokens + reply.output_tokens
        label = parse_label(reply.text)
        was_cut = label is None and reply.stop_reason == "max_tokens"
        meta = {
            "id": record["id"],
            "model": model,
            "input_tokens": reply.input_tokens,
            "output_tokens": reply.output_tokens,
            "latency_s": round(latency, 4),
            "stop_reason": reply.stop_reason,
            "blocks": list(reply.blocks),
            "cut_off": was_cut,
        }
        if was_cut:
            cut_off += 1
            append_jsonl(dropped_path, {**meta, "raw": reply.text})
        elif label is None:
            dropped += 1
            append_jsonl(dropped_path, {**meta, "raw": reply.text})
        else:
            labelled += 1
            append_jsonl(
                labels_path,
                {**record, "labels": label.as_json(), **meta},
            )
    return {
        "model": model,
        "labelled": labelled,
        "dropped_schema_failures": dropped,
        "cut_off": cut_off,
        "skipped_already_done": skipped,
        "tokens_used": used,
        "token_budget": token_budget,
        "stopped": stopped,
        "prompt_sha256": hashlib.sha256(system.encode()).hexdigest(),
    }


def anthropic_teacher(model: str, *, client: Any = None) -> Teacher:
    """The real teacher (paid). Imported lazily so nothing else needs the SDK.

    Refuses a model without a known thinking switch before any call. `client` is for tests.
    """
    thinking = thinking_off(model)
    if client is None:
        anthropic = importlib.import_module("anthropic")
        key = Settings().anthropic_api_key  # `.env` works too; never printed or logged
        client = anthropic.Anthropic(api_key=key.get_secret_value() if key else None)

    def call(system: str, user: str) -> Reply:
        message = client.messages.create(
            model=model,
            max_tokens=MAX_OUTPUT_TOKENS,
            thinking=thinking,
            system=system,
            messages=[{"role": "user", "content": user}],
        )
        types_ = tuple(str(getattr(b, "type", "")) for b in message.content)
        text = "".join(b.text for b in message.content if getattr(b, "type", "") == "text")
        return Reply(
            text,
            message.usage.input_tokens,
            message.usage.output_tokens,
            getattr(message, "stop_reason", None),
            types_,
        )

    return call


# --- the hand check -------------------------------------------------------------------------

# Blind: the sheet carries no teacher label. The owner fills `topics` (a|b) and `genre`.
SHEET_FIELDS = ["id", "channel", "series", "title", "description", "topics", "genre"]


def draw_sample(
    records: list[dict[str, Any]], n: int = SAMPLE_SIZE, seed: int = SAMPLE_SEED
) -> list[dict[str, Any]]:
    """n records chosen by a seeded shuffle of the ids (deterministic)."""
    ordered = sorted(records, key=lambda r: str(r["id"]))
    return random.Random(seed).sample(ordered, min(n, len(ordered)))


def write_sheet(records: list[dict[str, Any]], path: Path) -> None:
    """The blind sheet: description fields and empty `topics` and `genre` columns."""
    path.parent.mkdir(parents=True, exist_ok=True)
    with path.open("w", encoding="utf-8", newline="") as handle:
        writer = csv.DictWriter(handle, fieldnames=SHEET_FIELDS)
        writer.writeheader()
        for r in records:
            row = {k: r[k] for k in SHEET_FIELDS if k not in {"topics", "genre"}}
            writer.writerow({**row, "topics": "", "genre": ""})


def score_sheet(
    rows: list[dict[str, str]], teacher: dict[str, dict[str, Any]]
) -> tuple[dict[str, Any], list[dict[str, Any]]]:
    """The teacher's error rate and the owner's gold labels from a filled-in blind sheet.

    `teacher` maps id to the teacher's stored label. The owner's `topics` (a|b, each stripped)
    and `genre` are validated against the taxonomy; an empty, invalid or unknown row raises
    ValueError naming it. An item is a teacher error when the teacher's topic set or its genre
    differs from the owner's.
    """
    gold: list[dict[str, Any]] = []
    wrong = 0
    for number, row in enumerate(rows, start=2):  # the header is line 1
        where = f"row {number} (id {row.get('id', '?')})"
        if row["id"] not in teacher:
            raise ValueError(f"{where}: no teacher label for this id")
        topics = [t.strip() for t in (row.get("topics") or "").split("|")]
        parsed = parse_label(
            json.dumps({"topics": topics, "genre": (row.get("genre") or "").strip()})
        )
        if parsed is None:
            raise ValueError(f"{where}: empty or outside the taxonomy")
        theirs = teacher[row["id"]]
        wrong += set(theirs["topics"]) != set(parsed.topics) or theirs["genre"] != parsed.genre
        gold.append({"id": row["id"], "labels": parsed.as_json()})
    n = len(rows)
    return {
        "checked": n,
        "teacher_wrong": wrong,
        "teacher_error_rate": wrong / n if n else None,
    }, gold


# --- command line ----------------------------------------------------------------------------


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(description=__doc__)
    sub = parser.add_subparsers(dest="cmd", required=True)
    run = sub.add_parser("run", help="label with the teacher (PAID)")
    run.add_argument("--input", type=Path, default=DATA_DIR / "descriptions.jsonl")
    run.add_argument("--labels", type=Path, default=DATA_DIR / "labels.jsonl")
    run.add_argument("--dropped", type=Path, default=DATA_DIR / "dropped.jsonl")
    run.add_argument("--token-budget", type=int, default=DEFAULT_TOKEN_BUDGET)
    run.add_argument("--model", default=None, help="default: model_strong from config.py")
    sample = sub.add_parser("sample", help="write the blind 50-item sheet for the hand check")
    sample.add_argument("--source", type=Path, default=None, help="default: holdout, else labels")
    sample.add_argument("--out", type=Path, default=DATA_DIR / "handcheck.csv")
    score = sub.add_parser(
        "score-sheet", help="teacher error rate and gold from the filled-in blind sheet"
    )
    score.add_argument("--labels", type=Path, default=DATA_DIR / "labels.jsonl")
    score.add_argument("--sheet", type=Path, default=DATA_DIR / "handcheck.csv")
    score.add_argument("--gold-out", type=Path, default=DATA_DIR / "gold.jsonl")
    args = parser.parse_args(argv)

    if args.cmd == "run":
        model = args.model
        if model is None:
            model = Settings().model_strong
        report = label_run(
            read_jsonl(args.input),
            anthropic_teacher(model),
            render_prompt("teacher.md"),
            labels_path=args.labels,
            dropped_path=args.dropped,
            token_budget=args.token_budget,
            model=model,
        )
        report_path = args.labels.with_name("label_report.json")
        report_path.write_text(json.dumps(report, indent=2) + "\n", encoding="utf-8")
        print(json.dumps(report, indent=2))
    elif args.cmd == "sample":
        source = args.source or (
            DATA_DIR / "splits" / "holdout.jsonl"
            if (DATA_DIR / "splits" / "holdout.jsonl").exists()
            else DATA_DIR / "labels.jsonl"
        )
        write_sheet(draw_sample(read_jsonl(source)), args.out)
        print(
            f"wrote {args.out} from {source}: fill `topics` (a|b) and `genre` for every row, "
            "then run score-sheet"
        )
    else:
        with args.sheet.open(encoding="utf-8", newline="") as handle:
            teacher = {r["id"]: r["labels"] for r in read_jsonl(args.labels)}
            report, gold = score_sheet(list(csv.DictReader(handle)), teacher)
        write_jsonl(args.gold_out, gold)
        print(json.dumps(report, indent=2))
    return 0


if __name__ == "__main__":
    sys.exit(main())
