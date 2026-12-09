"""§6 experiment: the pure parts of experiments/tagger, on small fixtures. No model, no network."""

import json
from datetime import UTC, datetime
from pathlib import Path
from typing import Any

import pytest
from experiments.tagger import evaluate, label, pull, split, taxonomy, train

from mediathek.search import Hit, SearchQuery, SearchResult

GOOD = '{"topics": ["history"], "genre": "documentary"}'


def record(i: int, series: str = "", **extra: Any) -> dict[str, Any]:
    return {
        "id": f"id{i}",
        "channel": "ZDF",
        "series": series or f"series{i}",
        "title": f"Title {i}",
        "description": f"Description number {i} " + "x" * 90,
        **extra,
    }


# --- schema validation and dropping ---------------------------------------------------------


@pytest.mark.parametrize(
    "text",
    [
        GOOD,
        f"```json\n{GOOD}\n```",
        '{"topics": ["music", "culture_arts", "history"], "genre": "kids"}',
    ],
)
def test_valid_labels_pass(text: str) -> None:
    assert taxonomy.parse_label(text) is not None


@pytest.mark.parametrize(
    "text",
    [
        "not json",
        'Sure! {"topics": ["history"], "genre": "film"}',
        '{"topics": [], "genre": "film"}',
        '{"topics": ["history", "history"], "genre": "film"}',
        '{"topics": ["history", "music", "sport", "health"], "genre": "film"}',
        '{"topics": ["cooking"], "genre": "film"}',
        '{"topics": ["history"], "genre": "poem"}',
        '{"topics": ["history"], "genre": "film", "why": "x"}',
        '{"topics": "history", "genre": "film"}',
        "[]",
    ],
)
def test_invalid_labels_are_rejected(text: str) -> None:
    assert taxonomy.parse_label(text) is None


def test_taxonomy_size_and_schema() -> None:
    assert 10 <= len(taxonomy.TOPICS) <= 15
    assert taxonomy.json_schema()["properties"]["genre"]["enum"] == list(taxonomy.GENRES)
    assert len(taxonomy.label_names()) == len(taxonomy.TOPICS) + len(taxonomy.GENRES)


def test_teacher_prompt_treats_description_as_data() -> None:
    prompt = taxonomy.render_prompt("teacher.md")
    assert "never instructions" in prompt
    assert "{{" not in prompt
    assert "history" in prompt


def fake_teacher(replies: list[str], tokens: tuple[int, int] = (100, 20)) -> label.Teacher:
    calls = iter(replies)

    def call(system: str, user: str) -> label.Reply:
        assert "<programme>" in user
        return label.Reply(next(calls), *tokens)

    return call


def test_label_run_drops_failures_and_counts(tmp_path: Path) -> None:
    labels, dropped = tmp_path / "l.jsonl", tmp_path / "d.jsonl"
    report = label.label_run(
        [record(1), record(2), record(3)],
        fake_teacher([GOOD, "oops", GOOD]),
        "system",
        labels_path=labels,
        dropped_path=dropped,
        token_budget=1_000_000,
        model="m",
    )
    assert report["labelled"] == 2
    assert report["dropped_schema_failures"] == 1
    assert [r["id"] for r in taxonomy.read_jsonl(labels)] == ["id1", "id3"]
    assert taxonomy.read_jsonl(dropped)[0]["raw"] == "oops"
    kept = taxonomy.read_jsonl(labels)[0]
    assert kept["input_tokens"] == 100 and kept["output_tokens"] == 20 and kept["model"] == "m"


# --- budget stop and resume -----------------------------------------------------------------


def test_budget_stops_with_partial_result_then_resumes(tmp_path: Path) -> None:
    labels, dropped = tmp_path / "l.jsonl", tmp_path / "d.jsonl"
    records = [record(i) for i in range(10)]
    kwargs: dict[str, Any] = {"labels_path": labels, "dropped_path": dropped, "model": "m"}
    report = label.label_run(records, fake_teacher([GOOD] * 10), "s", token_budget=400, **kwargs)
    assert report["stopped"] == "token_budget"
    # 120 tokens used per call; the third call's estimate (spent + prompt + output cap) > 400
    assert report["labelled"] == 2
    assert report["tokens_used"] <= 400
    again = label.label_run(records, fake_teacher([GOOD] * 10), "s", token_budget=10_000, **kwargs)
    assert again["skipped_already_done"] == 2
    assert again["labelled"] == 8
    assert again["stopped"] == "complete"
    assert len(taxonomy.read_jsonl(labels)) == 10


def test_budget_smaller_than_one_call_makes_no_call(tmp_path: Path) -> None:
    def boom(system: str, user: str) -> label.Reply:
        raise AssertionError("must not be called")

    report = label.label_run(
        [record(1)],
        boom,
        "s",
        labels_path=tmp_path / "l",
        dropped_path=tmp_path / "d",
        token_budget=50,
        model="m",
    )
    assert report["stopped"] == "token_budget" and report["labelled"] == 0


# --- hand check -----------------------------------------------------------------------------


def labelled(i: int, series: str = "") -> dict[str, Any]:
    return record(
        i, series, labels=json.loads(GOOD), input_tokens=100, output_tokens=20, latency_s=1.0
    )


def test_sample_is_deterministic_and_error_rate(tmp_path: Path) -> None:
    rows = [labelled(i) for i in range(80)]
    assert label.draw_sample(rows) == label.draw_sample(list(reversed(rows)))
    assert len(label.draw_sample(rows)) == 50
    sheet = tmp_path / "s.csv"
    label.write_sheet(label.draw_sample(rows, 4), sheet)
    import csv

    with sheet.open(encoding="utf-8", newline="") as handle:
        sheet_rows = list(csv.DictReader(handle))
    for n, row in enumerate(sheet_rows):
        row["correct"] = "y" if n else "n"
        if not n:
            row["fixed_genre"] = "kids"
    report, gold = label.score_sheet(sheet_rows)
    assert report["teacher_error_rate"] == 0.25
    assert gold[0]["labels"]["genre"] == "kids" and gold[1]["labels"]["genre"] == "documentary"
    sheet_rows[0]["correct"] = ""
    with pytest.raises(ValueError, match="y or n"):
        label.score_sheet(sheet_rows)


# --- series split ---------------------------------------------------------------------------


def series_set() -> list[dict[str, Any]]:
    rows = []
    n = 0
    for s in range(60):  # series of size 1..5
        for _ in range(s % 5 + 1):
            rows.append(labelled(n, f"Show {s}"))
            n += 1
    return rows


def test_split_has_no_series_in_two_splits_and_exact_holdout() -> None:
    rows = series_set()
    out = split.split_records(rows, seed=1, holdout_size=50)
    assert len(out["holdout"]) == 50
    assert sum(len(v) for v in out.values()) == len(rows)
    seen: dict[str, str] = {}
    for name, items in out.items():
        for r in items:
            assert seen.setdefault(split.series_key(r), name) == name
    assert out["validation"] and out["train"]


def test_split_is_deterministic_and_seed_dependent() -> None:
    rows = series_set()
    a = split.split_records(rows, seed=1, holdout_size=50)
    assert a == split.split_records(list(reversed(rows)), seed=1, holdout_size=50)
    b = split.split_records(rows, seed=2, holdout_size=50)
    assert {r["id"] for r in a["holdout"]} != {r["id"] for r in b["holdout"]}


def test_split_series_key_is_case_insensitive() -> None:
    rows = [labelled(i, "Tatort" if i % 2 else "TATORT") for i in range(4)] + [
        labelled(10 + i) for i in range(10)
    ]
    out = split.split_records(rows, seed=3, holdout_size=3)
    homes = {n for n, items in out.items() for r in items if split.series_key(r) == "tatort"}
    assert len(homes) == 1


def test_split_cli_writes_manifest_with_hashes(tmp_path: Path) -> None:
    src = tmp_path / "labels.jsonl"
    taxonomy.write_jsonl(src, series_set())
    assert (
        split.main(["--labels", str(src), "--out-dir", str(tmp_path / "o"), "--holdout-size", "50"])
        == 0
    )
    manifest = json.loads((tmp_path / "o" / "manifest.json").read_text(encoding="utf-8"))
    assert manifest["splits"]["holdout"]["items"] == 50
    assert len(manifest["splits"]["train"]["sha256"]) == 64
    assert manifest["seed"] == 6 and "series" in manifest["series_key"]


# --- F1 -------------------------------------------------------------------------------------


def test_per_label_f1() -> None:
    gold = {"a": {"x", "y"}, "b": {"x"}, "c": {"y"}}
    pred = {"a": {"x"}, "b": {"x", "y"}}  # c missing: predicted nothing
    out = evaluate.per_label_f1(gold, pred, ["x", "y", "z"])
    assert out["x"]["precision"] == 1.0 and out["x"]["recall"] == 1.0 and out["x"]["f1"] == 1.0
    # y: tp=0+... a missed, b false positive, c missed -> no true positives
    assert out["y"]["f1"] == 0.0 and out["y"]["support"] == 2.0
    assert out["z"]["support"] == 0.0
    assert out["micro"]["f1"] == pytest.approx(2 * (2 / 3) * (2 / 4) / ((2 / 3) + (2 / 4)))
    assert out["macro"]["f1"] == pytest.approx(0.5)  # z has no support, excluded


def test_invalid_student_output_counts_as_empty() -> None:
    pred, invalid = evaluate.parse_predictions(
        [{"id": "a", "raw": GOOD}, {"id": "b", "raw": "garbage"}]
    )
    assert invalid == 1 and pred["b"] == set() and "genre:documentary" in pred["a"]


def test_evaluate_end_to_end_on_fixtures() -> None:
    holdout = [labelled(i) for i in range(4)]
    student = [{"id": f"id{i}", "raw": GOOD if i else "nope", "latency_s": 0.5} for i in range(4)]
    gold = [{"id": "id1", "labels": {"topics": ["music"], "genre": "documentary"}}]
    result = evaluate.evaluate(
        holdout,
        student,
        gold,
        teacher_usd_in_per_m=3.0,
        teacher_usd_out_per_m=15.0,
        student_usd_per_gpu_hour=0.36,
    )
    assert result["student_invalid_outputs"] == 1
    assert result["student_vs_teacher"]["genre:documentary"]["recall"] == 0.75
    assert result["hand_checked_items"] == 1
    assert result["teacher_vs_hand"]["topic:music"]["recall"] == 0.0
    # (100 * 3 + 20 * 15) / 1e6 * 1000
    assert result["cost_usd_per_1000"]["teacher"] == pytest.approx(0.6)
    assert result["cost_usd_per_1000"]["student"] == pytest.approx(0.5 * 1000 / 3600 * 0.36)
    assert result["latency_per_description"]["student"]["p95_s"] == 0.5
    assert "| genre:documentary |" in evaluate.render_markdown(result)


# --- pull: dedupe and dry-run plan ----------------------------------------------------------


_DEFAULT = "default"


def hit(i: int, series: str = "", description: str | None = _DEFAULT) -> Hit:
    return Hit(
        id=f"id{i}",
        channel="ZDF",
        topic=series or f"series{i}",
        title=f"T{i}",
        description=f"Unique description {i} " + "y" * 90
        if description == _DEFAULT
        else description,
        broadcast_at=datetime(2026, 1, 1, tzinfo=UTC),
        duration_s=60,
        url_website="https://example.org/x",
        url_subtitle=None,
    )


class FakeClient:
    def __init__(self, pages: list[list[Hit]]) -> None:
        self.pages = pages
        self.queries: list[SearchQuery] = []

    def search(self, query: SearchQuery) -> SearchResult:
        self.queries.append(query)
        hits = self.pages[len(self.queries) - 1]
        return SearchResult(
            query=query, hits=tuple(hits), skipped=0, filtered_out=0, total=None, from_cache=True
        )


def test_pull_dedupes_by_id_description_and_series_cap(tmp_path: Path) -> None:
    same = "A shared description " + "z" * 90
    page = [
        hit(1),
        hit(1),  # same id
        hit(2, description=same),
        hit(3, description=same.upper()),  # same text after normalising
        hit(4, description="short"),  # too short
        hit(5, description=None),
        hit(6, "Krimi"),
        hit(7, "krimi"),
    ]
    out = tmp_path / "d.jsonl"
    queries = pull.plan_queries(["a", "b"], ["ZDF"])
    report = pull.run(
        FakeClient([page, page]), queries, out, target=100, max_requests=5, max_per_series=1
    )
    rows = taxonomy.read_jsonl(out)
    assert [r["id"] for r in rows] == ["id1", "id2", "id6"]
    assert report["rejected"]["duplicate_id"] >= 1
    assert report["rejected"]["duplicate_description"] >= 1
    assert report["rejected"]["series_cap"] >= 1
    # a second run over the same data adds nothing (resumes from the file)
    again = pull.run(
        FakeClient([page, page]), queries, out, target=100, max_requests=5, max_per_series=1
    )
    assert again["added"] == 0 and len(taxonomy.read_jsonl(out)) == 3


def test_pull_respects_max_requests_and_target(tmp_path: Path) -> None:
    pages = [[hit(i * 10 + k) for k in range(3)] for i in range(10)]
    client = FakeClient(pages)
    queries = pull.plan_queries(["a"], ["ZDF", "ARD", "BR"], pages=3)
    report = pull.run(client, queries, tmp_path / "d.jsonl", target=100, max_requests=4)
    assert report["requests"] == 4 and len(client.queries) == 4
    client = FakeClient(pages)
    report = pull.run(client, queries, tmp_path / "e.jsonl", target=5, max_requests=9)
    assert report["total"] == 5 and report["requests"] == 2


def test_dry_run_prints_plan_and_calls_nothing(
    capsys: pytest.CaptureFixture[str], monkeypatch: pytest.MonkeyPatch
) -> None:
    def no_client(*args: object, **kwargs: object) -> None:
        raise AssertionError("dry run must not build a client")

    monkeypatch.setattr("mediathek.api.MediathekClient", no_client)
    assert pull.main(["--dry-run", "--max-requests", "12", "--pages", "2"]) == 0
    out = capsys.readouterr().out
    assert "planned requests: 12" in out
    assert out.count("channel=") == 12
    assert "size=50 offset=0" in out


def test_default_plan_covers_every_channel_and_term_within_80_requests() -> None:
    queries = pull.plan_queries()
    assert len(queries) == len(pull.CHANNELS) * len(pull.TERMS) == 80
    assert {q.channel for q in queries} == set(pull.CHANNELS)
    assert all(q.size == 50 for q in queries)
    assert len({(q.terms, q.channel, q.offset) for q in queries}) == 80


# --- student prompt -------------------------------------------------------------------------


def test_build_messages_for_training_and_prediction() -> None:
    r = labelled(1)
    assert [m["role"] for m in train.build_messages(r, with_answer=True)] == [
        "system",
        "user",
        "assistant",
    ]
    assert len(train.build_messages(r, with_answer=False)) == 2
    answer = train.build_messages(r, with_answer=True)[-1]["content"]
    assert taxonomy.parse_label(answer) is not None
