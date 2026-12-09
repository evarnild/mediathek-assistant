"""The eval set loader (spec §5 B1-B8, AC1-AC8) and the committed files it guards.

Each rule has its own negative fixture, so removing one check fails one test. The committed
files are found from `__file__`: conftest chdirs every test into tmp_path.
"""

import copy
import re
from collections import Counter
from datetime import date
from pathlib import Path
from typing import Any

import pytest
import yaml

from mediathek.evalset import EvalSet, EvalSetError, load_eval_set

EVALS = Path(__file__).resolve().parents[1] / "evals"

KINDS = ["simple"] * 7 + ["breadth"] * 7 + ["tricky"] * 6
# Holdout 2/2/1, positions within each kind; English: 5 questions.
HOLDOUT_IDX = {0, 1, 7, 8, 14}
EN_IDX = {2, 3, 9, 10, 15}


def make_question(i: int) -> dict[str, Any]:
    return {
        "id": f"q{i + 1:02d}",
        "kind": KINDS[i],
        "language": "en" if i in EN_IDX else "de",
        "question": f"A perfectly fine question number {i + 1}?",
        "holdout": i in HOLDOUT_IDX,
        "must_contain": ["Names at least two formats.", "Gives a date for each item."],
    }


def make_set() -> dict[str, Any]:
    return {
        "version": 1,
        "as_of": "2026-12-09",
        "approved": None,
        "questions": [make_question(i) for i in range(20)],
    }


def write(tmp_path: Path, data: dict[str, Any], name: str = "set.yaml") -> Path:
    path = tmp_path / name
    path.write_text(yaml.safe_dump(data, allow_unicode=True, sort_keys=False), encoding="utf-8")
    return path


def errors_of(tmp_path: Path, data: dict[str, Any], *, strict: bool = True) -> list[str]:
    with pytest.raises(EvalSetError) as info:
        load_eval_set(write(tmp_path, data), strict=strict)
    return info.value.problems


def test_a_valid_set_loads(tmp_path: Path) -> None:
    result = load_eval_set(write(tmp_path, make_set()))
    assert len(result.questions) == 20
    assert result.as_of == date(2026, 12, 9)
    assert result.approved is None


# --- B2: one rule per fixture -------------------------------------------------------------


def with_question(index: int, **changes: Any) -> dict[str, Any]:
    data = make_set()
    data["questions"][index].update(changes)
    return data


@pytest.mark.parametrize("field", ["id", "kind", "language", "question", "holdout", "must_contain"])
def test_a_missing_field_is_named(tmp_path: Path, field: str) -> None:
    data = make_set()
    del data["questions"][4][field]
    problems = errors_of(tmp_path, data)
    expected = "q05" if field != "id" else "question 5"
    assert any(p.startswith(f"{expected}: {field}:") for p in problems), problems


def test_an_unknown_key_is_rejected(tmp_path: Path) -> None:
    problems = errors_of(tmp_path, with_question(2, bogus=1))
    assert any(p.startswith("q03: bogus:") for p in problems), problems


def test_an_unknown_header_key_is_rejected(tmp_path: Path) -> None:
    data = make_set()
    data["extra"] = 1
    assert any(p.startswith("extra:") for p in errors_of(tmp_path, data))


def test_an_unknown_scope_key_is_rejected(tmp_path: Path) -> None:
    problems = errors_of(tmp_path, with_question(2, scope={"bogus": 1}))
    assert any(p.startswith("q03: scope.bogus:") for p in problems), problems


@pytest.mark.parametrize(
    ("field", "value"),
    [
        ("kind", "medium"),
        ("language", "fr"),
        ("id", "q21"),
        ("id", "x01"),
        ("id", "q00"),
        ("id", "xq05"),
        ("id", "q050"),
        ("holdout", "yes"),
        ("holdout", 1),
        ("question", "x" * 9),
        ("question", "x" * 301),
        ("question", "first line here\nsecond line here"),
        ("question", "first line here\rsecond line here"),
        ("must_contain", ["only one criterion"]),
        ("must_contain", [f"criterion {n}" for n in range(7)]),
        ("must_contain", ["fine one", "x" * 201]),
        ("must_contain", ["fine one", ""]),
        ("must_contain", ["fine one", 3]),
        ("scope", {"since": "2025-13-01"}),
        ("scope", {"since": "yesterday"}),
        ("scope", {"since": 20250101}),
    ],
)
def test_each_schema_rule_is_rejected(tmp_path: Path, field: str, value: Any) -> None:
    data = with_question(4, **{field: value})
    qid = "q05" if field != "id" else None
    problems = errors_of(tmp_path, data)
    assert any(f"{field}" in p and (qid is None or p.startswith(f"{qid}: ")) for p in problems), (
        problems
    )


@pytest.mark.parametrize(
    ("field", "value"),
    [
        ("question", "x" * 10),
        ("question", "x" * 300),
        ("must_contain", ["a", "b"]),
        ("must_contain", [f"c{n}" for n in range(6)]),
        ("must_contain", ["a", "x" * 200]),
        ("scope", {"since": "2025-01-31", "channel": "ZDF"}),
        ("scope", {"since": date(2025, 1, 31)}),
        ("scope", {}),
        ("why", "Tests the thing."),
    ],
)
def test_the_boundaries_pass(tmp_path: Path, field: str, value: Any) -> None:
    data = with_question(4, **{field: value})
    load_eval_set(write(tmp_path, data))


def test_a_duplicate_id_is_named(tmp_path: Path) -> None:
    problems = errors_of(tmp_path, with_question(5, id="q01"))
    assert any(p.startswith("q01:") and "duplicate" in p for p in problems), problems


def test_every_problem_is_listed(tmp_path: Path) -> None:
    data = with_question(1, kind="medium")
    data["questions"][3]["language"] = "fr"
    problems = errors_of(tmp_path, data)
    assert any(p.startswith("q02: kind:") for p in problems)
    assert any(p.startswith("q04: language:") for p in problems)


def test_a_question_that_is_not_a_mapping(tmp_path: Path) -> None:
    data = make_set()
    data["questions"][0] = "just a string"
    assert any(p.startswith("question 1:") for p in errors_of(tmp_path, data))


# --- B3: the mix, strict only -------------------------------------------------------------


def drop_last(data: dict[str, Any]) -> None:
    data["questions"].pop()


def eight_simple(data: dict[str, Any]) -> None:
    data["questions"][12]["kind"] = "simple"  # 8/6/6, a non-holdout one


def swap_holdout(data: dict[str, Any], *, off: int, on: int) -> None:
    data["questions"][off]["holdout"] = False
    data["questions"][on]["holdout"] = True


def four_holdouts(data: dict[str, Any]) -> None:
    data["questions"][0]["holdout"] = False


def six_holdouts(data: dict[str, Any]) -> None:
    data["questions"][2]["holdout"] = True


def split_311(data: dict[str, Any]) -> None:
    swap_holdout(data, off=7, on=2)  # simple 3, breadth 1, tricky 1


def three_english(data: dict[str, Any]) -> None:
    data["questions"][2]["language"] = "de"
    data["questions"][3]["language"] = "de"


def seven_english(data: dict[str, Any]) -> None:
    data["questions"][0]["language"] = "en"
    data["questions"][1]["language"] = "en"


MIX_CASES = {
    "19 questions": (drop_last, "20"),
    "8 simple": (eight_simple, "simple"),
    "4 holdouts": (four_holdouts, "holdout"),
    "6 holdouts": (six_holdouts, "holdout"),
    "split 3/1/1": (split_311, "holdout"),
    "3 english": (three_english, "english"),
    "7 english": (seven_english, "english"),
}


@pytest.mark.parametrize("case", list(MIX_CASES))
def test_a_broken_mix_fails_strictly_and_passes_loosely(tmp_path: Path, case: str) -> None:
    mutate, word = MIX_CASES[case]
    data = make_set()
    mutate(data)
    problems = errors_of(tmp_path, data)
    assert any(word in p.lower() for p in problems), problems
    result = load_eval_set(write(tmp_path, data), strict=False)
    assert len(result.questions) == len(data["questions"])


def test_21_questions_fail_strictly_and_pass_loosely(tmp_path: Path) -> None:
    data = make_set()
    extra = copy.deepcopy(data["questions"][0])
    extra["id"] = "c01"
    data["questions"].append(extra)
    assert any("20" in p for p in errors_of(tmp_path, data))
    assert len(load_eval_set(write(tmp_path, data), strict=False).questions) == 21


def test_only_the_split_check_catches_311(tmp_path: Path) -> None:
    data = make_set()
    split_311(data)
    assert sum(q["holdout"] for q in data["questions"]) == 5
    assert Counter(q["kind"] for q in data["questions"]) == {
        "simple": 7,
        "breadth": 7,
        "tricky": 6,
    }
    assert any("split" in p for p in errors_of(tmp_path, data))


@pytest.mark.parametrize("count", [4, 6])
def test_the_english_boundaries_pass_strictly(tmp_path: Path, count: int) -> None:
    data = make_set()
    for i in range(20):
        data["questions"][i]["language"] = "en" if i < count else "de"
    load_eval_set(write(tmp_path, data))


# --- B1: the header -----------------------------------------------------------------------


def test_dates_may_be_parsed_or_strings(tmp_path: Path) -> None:
    data = make_set()
    data["as_of"] = date(2026, 12, 9)
    data["approved"] = date(2026, 12, 10)
    result = load_eval_set(write(tmp_path, data))
    assert result.as_of == date(2026, 12, 9)
    assert result.approved == "2026-12-10"
    data["approved"] = "2026-12-10"
    assert load_eval_set(write(tmp_path, data)).approved == "2026-12-10"


def test_unquoted_yaml_dates_load(tmp_path: Path) -> None:
    text = yaml.safe_dump(make_set(), sort_keys=False)
    text = text.replace("as_of: '2026-12-09'", "as_of: 2026-12-09")
    text = text.replace("approved: null", "approved: 2026-12-10 by-agent")
    path = tmp_path / "s.yaml"
    path.write_text(text, encoding="utf-8")
    result = load_eval_set(path)
    assert result.as_of == date(2026, 12, 9)
    assert result.approved == "2026-12-10 by-agent"


def test_an_empty_approved_is_none(tmp_path: Path) -> None:
    data = make_set()
    data["approved"] = ""
    assert load_eval_set(write(tmp_path, data)).approved is None
    del data["approved"]
    assert load_eval_set(write(tmp_path, data)).approved is None


@pytest.mark.parametrize("value", ["tomorrow", "2026-13-01", "2026-12-10 by-owner", 5, True])
def test_a_bad_approved_is_rejected(tmp_path: Path, value: Any) -> None:
    data = make_set()
    data["approved"] = value
    assert any(p.startswith("approved:") for p in errors_of(tmp_path, data))


def test_a_bad_version_or_as_of_is_rejected(tmp_path: Path) -> None:
    data = make_set()
    for bad in (2, True, 1.0):
        data["version"] = bad
        assert any(p.startswith("version:") for p in errors_of(tmp_path, data)), bad
    data = make_set()
    data["as_of"] = "soon"
    assert any(p.startswith("as_of:") for p in errors_of(tmp_path, data))
    data = make_set()
    del data["as_of"]
    assert any(p.startswith("as_of:") for p in errors_of(tmp_path, data))


def test_a_file_that_is_not_a_mapping(tmp_path: Path) -> None:
    path = tmp_path / "list.yaml"
    path.write_text("- a\n- b\n", encoding="utf-8")
    with pytest.raises(EvalSetError) as info:
        load_eval_set(path)
    assert info.value.problems


def test_questions_must_be_a_list(tmp_path: Path) -> None:
    data = make_set()
    data["questions"] = "none"
    problems = errors_of(tmp_path, data, strict=False)
    assert any("expected a list" in p for p in problems), problems


# --- AC7, AC8: files that are not YAML ----------------------------------------------------


def test_a_yaml_syntax_error(tmp_path: Path) -> None:
    path = tmp_path / "bad.yaml"
    path.write_text("a: [unclosed\n", encoding="utf-8")
    with pytest.raises(EvalSetError):
        load_eval_set(path)


def test_non_utf8_bytes(tmp_path: Path) -> None:
    path = tmp_path / "bad.yaml"
    path.write_bytes(b"\xff\xfe")
    with pytest.raises(EvalSetError, match="UTF-8"):
        load_eval_set(path)


def test_a_missing_file(tmp_path: Path) -> None:
    with pytest.raises(EvalSetError):
        load_eval_set(tmp_path / "nope.yaml")


def test_a_directory_is_not_a_file(tmp_path: Path) -> None:
    with pytest.raises(EvalSetError):
        load_eval_set(tmp_path)


def test_yaml_tags_are_never_run(tmp_path: Path) -> None:
    marker = tmp_path / "ran"
    path = tmp_path / "evil.yaml"
    path.write_text(f"x: !!python/object/apply:os.mkdir [{marker.as_posix()}]\n", encoding="utf-8")
    with pytest.raises(EvalSetError):
        load_eval_set(path)
    assert not marker.exists()


# --- AC6: the views -----------------------------------------------------------------------


def test_holdout_and_tuning_views(tmp_path: Path) -> None:
    result = load_eval_set(write(tmp_path, make_set()))
    holdout, tuning = result.holdout(), result.tuning()
    assert [q.id for q in holdout] == ["q01", "q02", "q08", "q09", "q15"]
    assert len(tuning) == 15
    assert not {q.id for q in holdout} & {q.id for q in tuning}
    ids = [q.id for q in tuning]
    assert ids == sorted(ids)
    assert all(q.holdout for q in holdout)
    assert not any(q.holdout for q in tuning)


def test_models_are_frozen(tmp_path: Path) -> None:
    result = load_eval_set(write(tmp_path, make_set()))
    with pytest.raises(ValueError, match="frozen"):
        result.questions[0].kind = "tricky"  # type: ignore[misc]


# --- AC1, AC2, AC5: the committed files ---------------------------------------------------


def committed() -> EvalSet:
    return load_eval_set(EVALS / "questions.yaml")


def test_the_committed_set_is_valid() -> None:
    result = committed()
    questions = result.questions
    assert len(questions) == 20
    assert Counter(q.kind for q in questions) == {"simple": 7, "breadth": 7, "tricky": 6}
    assert Counter(q.kind for q in result.holdout()) == {"simple": 2, "breadth": 2, "tricky": 1}
    assert 4 <= sum(q.language == "en" for q in questions) <= 6
    assert [q.id for q in questions] == [f"q{n:02d}" for n in range(1, 21)]


def test_the_candidates_are_valid_and_distinct() -> None:
    candidates = load_eval_set(EVALS / "candidates.yaml", strict=False).questions
    assert 8 <= len(candidates) <= 12
    assert all(c.id.startswith("c") for c in candidates)
    chosen = committed().questions
    assert not {c.id for c in candidates} & {q.id for q in chosen}
    assert not {c.question for c in candidates} & {q.question for q in chosen}


HIT_ID_LIKE = re.compile(r"[A-Za-z0-9+/=]{20,}")


@pytest.mark.parametrize("name", ["questions.yaml", "candidates.yaml"])
def test_criteria_name_no_link_or_hit_id(name: str) -> None:
    result = load_eval_set(EVALS / name, strict=name == "questions.yaml")
    for q in result.questions:
        for text in [*q.must_contain, q.question, q.why or ""]:
            assert "http" not in text.lower(), (q.id, text)
            assert "www." not in text.lower(), (q.id, text)
            assert not HIT_ID_LIKE.search(text), (q.id, text)


def test_every_tricky_question_has_enough_criteria() -> None:
    # The criterion on the difficulty itself is the owner's to judge (B4, AC10).
    for q in committed().questions:
        if q.kind == "tricky":
            assert len(q.must_contain) >= 3, q.id


@pytest.mark.parametrize(
    "line",
    [
        "as_of: 2025-01-31T00:00:00",
        'as_of: "2025-01-31T00:00:00"',
        'as_of: "1735603200"',
        "as_of: 2026-12-09 00:00:00",
        "as_of: 2026-02-30",
        "approved: 2026-12-10 10:00:00",
        "approved: 2026-02-30",
        "approved: 20261210",
    ],
)
def test_bad_header_dates_in_raw_yaml(tmp_path: Path, line: str) -> None:
    key = line.split(":")[0]
    text = yaml.safe_dump(make_set(), sort_keys=False)
    text = re.sub(rf"^{key}:.*$", line, text, flags=re.M)
    path = tmp_path / "raw.yaml"
    path.write_text(text, encoding="utf-8")
    with pytest.raises(EvalSetError):
        load_eval_set(path)


@pytest.mark.parametrize("since", ["2025-13-01", "86400", "2025-02-30"])
def test_bad_since_in_raw_yaml(tmp_path: Path, since: str) -> None:
    text = yaml.safe_dump(make_set(), sort_keys=False)
    marker = "  holdout: true\n"
    text = text.replace(marker, marker + f"  scope:\n    since: {since}\n", 1)
    path = tmp_path / "raw.yaml"
    path.write_text(text, encoding="utf-8")
    with pytest.raises(EvalSetError):
        load_eval_set(path)


def test_deeply_nested_input_is_an_eval_set_error(tmp_path: Path) -> None:
    path = tmp_path / "deep.yaml"
    path.write_text("x: " + "[" * 2000 + "]" * 2000 + "\n", encoding="utf-8")
    with pytest.raises(EvalSetError):
        load_eval_set(path)


def test_a_python_tuple_tag_is_rejected(tmp_path: Path) -> None:
    # Otherwise a valid set: only a non-safe loader would accept the tag (and build a tuple).
    data = make_set()
    data["questions"][0]["must_contain"] = "@@"
    text = yaml.safe_dump(data, sort_keys=False).replace(
        "must_contain: '@@'", "must_contain: !!python/tuple [first one, second one]", 1
    )
    assert "!!python/tuple" in text
    path = tmp_path / "tuple.yaml"
    path.write_text(text, encoding="utf-8")
    with pytest.raises(EvalSetError):
        load_eval_set(path)
