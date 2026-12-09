"""The eval question set: typed models and a strict loader for `evals/*.yaml`.

An adapter (it reads a file), in the package so that the judge (3.3) and `run_eval.py` (3.4)
can import it without path tricks. The data files live in `evals/`, outside the package.
Nothing here calls a model or the network.
"""

import re
from collections import Counter
from datetime import date, datetime
from pathlib import Path
from typing import Annotated, Any, Literal

import yaml
from pydantic import (
    BaseModel,
    BeforeValidator,
    ConfigDict,
    Field,
    StrictBool,
    StringConstraints,
    ValidationError,
    field_validator,
)

# The limits of spec B1-B3, one home each.
QUESTION_COUNT = 20
KIND_COUNTS = {"simple": 7, "breadth": 7, "tricky": 6}
HOLDOUT_COUNTS = {"simple": 2, "breadth": 2, "tricky": 1}
HOLDOUT_TOTAL = 5
ENGLISH_MIN, ENGLISH_MAX = 4, 6
QUESTION_MIN, QUESTION_MAX = 10, 300
CRITERIA_MIN, CRITERIA_MAX = 2, 6
CRITERION_MAX = 200
# `c` ids are for candidates.yaml (B5); the committed set's q01-q20 order is pinned by
# test_the_committed_set_is_valid.
ID_PATTERN = r"^[qc](0[1-9]|1[0-9]|20)$"

_ISO_DATE = re.compile(r"^\d{4}-\d{2}-\d{2}$")
_APPROVED = re.compile(r"^(\d{4}-\d{2}-\d{2})( by-agent)?$")


class EvalSetError(Exception):
    """The file is unreadable or invalid. `problems` lists each as `<question or field>: <why>`."""

    def __init__(self, problems: list[str]) -> None:
        self.problems = problems
        super().__init__("; ".join(problems))


def _not_a_datetime(value: Any) -> None:
    """A YAML `2025-01-31 10:00` loads as a datetime, which is also a `date`."""
    if isinstance(value, datetime):
        raise ValueError("expected a date, not a date and time")


def _iso_date(value: Any) -> Any:
    """A parsed date, or an ISO `YYYY-MM-DD` string. Not a datetime, a number or other text."""
    _not_a_datetime(value)
    if isinstance(value, date):
        return value
    if isinstance(value, str) and _ISO_DATE.match(value.strip()):
        return value.strip()
    raise ValueError("expected an ISO date (YYYY-MM-DD)")


def _not_bool_or_float(value: Any) -> Any:
    """`version: true` and `version: 1.0` are not the integer 1."""
    if isinstance(value, bool | float):
        raise ValueError("expected the integer 1")
    return value


IsoDate = Annotated[date, BeforeValidator(_iso_date)]


def _approved(value: Any) -> str | None:
    """Empty, or `YYYY-MM-DD` optionally followed by ` by-agent` (spec B1)."""
    if value is None or (isinstance(value, str) and not value.strip()):
        return None
    _not_a_datetime(value)
    if isinstance(value, date):
        return value.isoformat()
    match = _APPROVED.match(value.strip()) if isinstance(value, str) else None
    if match is None:
        raise ValueError("expected empty, or an ISO date optionally followed by ' by-agent'")
    try:
        date.fromisoformat(match.group(1))
    except ValueError:
        raise ValueError("not a real date") from None
    return str(value.strip())


class Scope(BaseModel):
    """What the question itself restricts (spec B2)."""

    model_config = ConfigDict(frozen=True, extra="forbid")

    channel: str | None = None
    since: IsoDate | None = None


Criterion = Annotated[str, StringConstraints(min_length=1, max_length=CRITERION_MAX)]


class EvalQuestion(BaseModel):
    """One question and its checkable criteria.

    `must_contain` is the outline's "notes on what a good answer must contain", read as a list
    of properties the judge (3.3) can score one by one. They never name a hit, URL or title.
    """

    model_config = ConfigDict(frozen=True, extra="forbid")

    id: Annotated[str, StringConstraints(pattern=ID_PATTERN)]
    kind: Literal["simple", "breadth", "tricky"]
    language: Literal["de", "en"]
    question: Annotated[str, StringConstraints(min_length=QUESTION_MIN, max_length=QUESTION_MAX)]
    holdout: StrictBool
    must_contain: Annotated[
        tuple[Criterion, ...], Field(min_length=CRITERIA_MIN, max_length=CRITERIA_MAX)
    ]
    scope: Scope | None = None
    why: str | None = None

    @field_validator("question")
    @classmethod
    def _one_line(cls, value: str) -> str:
        if "\n" in value or "\r" in value:
            raise ValueError("must be one line")
        return value


class EvalSet(BaseModel):
    """The whole set. `as_of` anchors "latest" and "recent" in the questions."""

    model_config = ConfigDict(frozen=True, extra="forbid")

    version: Annotated[Literal[1], BeforeValidator(_not_bool_or_float)]
    as_of: IsoDate
    approved: Annotated[str | None, BeforeValidator(_approved)] = None
    questions: tuple[EvalQuestion, ...]

    def holdout(self) -> tuple[EvalQuestion, ...]:
        """The questions kept out of any tuning, in file order. Report on these separately."""
        return tuple(q for q in self.questions if q.holdout)

    def tuning(self) -> tuple[EvalQuestion, ...]:
        """All the other questions, in file order."""
        return tuple(q for q in self.questions if not q.holdout)


def _format(label: str, error: ValidationError) -> list[str]:
    out = []
    for item in error.errors():
        field = ".".join(str(part) for part in item["loc"])
        out.append(f"{label}: {field}: {item['msg']}" if field else f"{label}: {item['msg']}")
    return out


def _read(path: Path) -> Any:
    try:
        raw = path.read_bytes()
    except OSError as exc:
        raise EvalSetError([f"{path.name}: cannot read the file ({exc.strerror or exc})"]) from exc
    try:
        text = raw.decode("utf-8")
    except UnicodeDecodeError as exc:
        raise EvalSetError([f"{path.name}: not valid UTF-8 ({exc.reason})"]) from exc
    try:
        return yaml.safe_load(text)
    except (yaml.YAMLError, ValueError, RecursionError) as exc:
        reason = str(exc).replace("\n", " ")
        raise EvalSetError([f"{path.name}: not valid YAML ({reason})"]) from exc


def _mix_problems(questions: tuple[EvalQuestion, ...]) -> list[str]:
    """The B3 rules, each its own check."""
    problems = []
    if len(questions) != QUESTION_COUNT:
        problems.append(f"questions: expected {QUESTION_COUNT}, found {len(questions)}")
    kinds = Counter[str](q.kind for q in questions)
    for kind, want in KIND_COUNTS.items():
        if kinds[kind] != want:
            problems.append(f"kind: expected {want} {kind}, found {kinds[kind]}")
    holdouts = [q for q in questions if q.holdout]
    if len(holdouts) != HOLDOUT_TOTAL:
        problems.append(f"holdout: expected {HOLDOUT_TOTAL}, found {len(holdouts)}")
    split = Counter[str](q.kind for q in holdouts)
    for kind, want in HOLDOUT_COUNTS.items():
        if split[kind] != want:
            problems.append(f"holdout split: expected {want} {kind}, found {split[kind]}")
    english = sum(q.language == "en" for q in questions)
    if not ENGLISH_MIN <= english <= ENGLISH_MAX:
        problems.append(
            f"language: expected {ENGLISH_MIN} to {ENGLISH_MAX} English questions, found {english}"
        )
    return problems


def load_eval_set(path: str | Path, *, strict: bool = True) -> EvalSet:
    """Read, parse (`yaml.safe_load` only) and validate an eval set file.

    `strict=True` also enforces the mix of spec B3; `strict=False` checks the per-question
    schema only (for `candidates.yaml`). Every problem is raised together as `EvalSetError`.
    """
    path = Path(path)
    data = _read(path)
    if not isinstance(data, dict):
        raise EvalSetError([f"{path.name}: expected a mapping at the top level"])
    problems: list[str] = []
    raw_questions = data.get("questions")
    if not isinstance(raw_questions, list):
        problems.append("questions: expected a list")
        raw_questions = []
    questions: list[EvalQuestion] = []
    seen: set[str] = set()
    for number, raw in enumerate(raw_questions, start=1):
        label = f"question {number}"
        if isinstance(raw, dict) and isinstance(raw.get("id"), str):
            label = raw["id"]
        if not isinstance(raw, dict):
            problems.append(f"{label}: expected a mapping")
            continue
        try:
            question = EvalQuestion.model_validate(raw)
        except ValidationError as exc:
            problems.extend(_format(label, exc))
            continue
        if question.id in seen:
            problems.append(f"{question.id}: duplicate id")
            continue
        seen.add(question.id)
        questions.append(question)
    try:
        result = EvalSet.model_validate({**data, "questions": questions})
    except ValidationError as exc:
        problems.extend(_header_problems(exc))
        result = None
    if strict and not problems:
        problems.extend(_mix_problems(tuple(questions)))
    if problems or result is None:
        raise EvalSetError(problems)
    return result


def _header_problems(error: ValidationError) -> list[str]:
    return [f"{'.'.join(str(p) for p in item['loc'])}: {item['msg']}" for item in error.errors()]
