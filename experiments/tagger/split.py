"""Split the labelled set by series into train, validation and a frozen holdout.

Series key: the hit's `topic` field (the programme or show name, e.g. a series title),
casefolded. Every item of one series goes to one split, so the student never sees the
holdout's series. Deterministic: series are ordered by sha256(seed + key).
"""

import argparse
import hashlib
import json
import sys
from collections import defaultdict
from pathlib import Path
from typing import Any

from .taxonomy import read_jsonl, write_jsonl

DATA_DIR = Path("data/tagger")
SERIES_KEY = "series (MediathekViewWeb `topic`), casefolded"


def series_key(record: dict[str, Any]) -> str:
    return str(record["series"]).casefold().strip()


def _order(key: str, seed: int) -> str:
    return hashlib.sha256(f"{seed}:{key}".encode()).hexdigest()


def _take(
    groups: list[tuple[str, list[dict[str, Any]]]], size: int
) -> tuple[list[dict[str, Any]], list[tuple[str, list[dict[str, Any]]]]]:
    """Whole groups, in order, that fit under `size`: exactly `size` items or an error."""
    taken: list[dict[str, Any]] = []
    rest: list[tuple[str, list[dict[str, Any]]]] = []
    for key, items in groups:
        if len(taken) + len(items) <= size:
            taken.extend(items)
        else:
            rest.append((key, items))
    if len(taken) != size:
        raise ValueError(f"cannot fill {size} items from whole series (got {len(taken)})")
    return taken, rest


def split_records(
    records: list[dict[str, Any]], *, seed: int, holdout_size: int = 200, val_fraction: float = 0.1
) -> dict[str, list[dict[str, Any]]]:
    """train / validation / holdout with no series in two splits; the holdout is exact."""
    by_series: dict[str, list[dict[str, Any]]] = defaultdict(list)
    for record in sorted(records, key=lambda r: str(r["id"])):
        by_series[series_key(record)].append(record)
    groups = sorted(by_series.items(), key=lambda kv: _order(kv[0], seed))
    holdout, rest = _take(groups, holdout_size)
    val_size = round((len(records) - holdout_size) * val_fraction)
    # Validation may overshoot by less than one series; take whole series until reached.
    validation: list[dict[str, Any]] = []
    train: list[dict[str, Any]] = []
    for _key, items in rest:
        (validation if len(validation) < val_size else train).extend(items)
    return {"train": train, "validation": validation, "holdout": holdout}


def file_hash(path: Path) -> str:
    return hashlib.sha256(path.read_bytes()).hexdigest()


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--labels", type=Path, default=DATA_DIR / "labels.jsonl")
    parser.add_argument("--out-dir", type=Path, default=DATA_DIR / "splits")
    parser.add_argument("--seed", type=int, default=6)
    parser.add_argument("--holdout-size", type=int, default=200)
    args = parser.parse_args(argv)

    records = read_jsonl(args.labels)
    splits = split_records(records, seed=args.seed, holdout_size=args.holdout_size)
    files: dict[str, Any] = {}
    for name, rows in splits.items():
        path = args.out_dir / f"{name}.jsonl"
        write_jsonl(path, rows)
        files[name] = {
            "file": path.name,
            "items": len(rows),
            "series": len({series_key(r) for r in rows}),
            "sha256": file_hash(path),
            "ids_sha256": hashlib.sha256(
                "\n".join(sorted(r["id"] for r in rows)).encode()
            ).hexdigest(),
        }
    manifest = {
        "seed": args.seed,
        "series_key": SERIES_KEY,
        "source": str(args.labels),
        "source_sha256": file_hash(args.labels),
        "splits": files,
    }
    (args.out_dir / "manifest.json").write_text(
        json.dumps(manifest, indent=2, sort_keys=True) + "\n", encoding="utf-8"
    )
    print(json.dumps(manifest, indent=2))
    return 0


if __name__ == "__main__":
    sys.exit(main())
