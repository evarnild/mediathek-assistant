"""The fixture caps (spec B15), the recorder's isolation (B16) and the no-network guard (AC12)."""

import ast
import json
from pathlib import Path
from typing import Any

import pytest

TESTS = Path(__file__).parent
FIXTURES = TESTS / "fixtures" / "mediathekviewweb"


def fixture_files() -> list[Path]:
    return sorted(FIXTURES.glob("*.json"))


def _keys(node: Any) -> list[str]:
    if isinstance(node, dict):
        return [*node, *(key for value in node.values() for key in _keys(value))]
    if isinstance(node, list):
        return [key for value in node for key in _keys(value)]
    return []


def test_at_most_five_fixture_files() -> None:
    assert 2 <= len(fixture_files()) <= 5


@pytest.mark.parametrize("path", fixture_files(), ids=lambda p: p.name)
def test_fixture_caps(path: Path) -> None:
    text = path.read_text(encoding="utf-8")
    document = json.loads(text)
    assert set(document) == {"request", "response"}
    assert "url_video" not in text
    assert not [key for key in _keys(document) if key.startswith("url_video")]
    result = (document["response"] or {}).get("result") or {}
    hits = result.get("results", [])
    assert len(hits) <= 3
    for hit in hits:
        assert len(hit.get("description") or "") <= 300


def test_fixtures_cover_hits_and_none() -> None:
    counts = {
        path.name: len(
            ((json.loads(path.read_text(encoding="utf-8")))["response"]["result"] or {}).get(
                "results", []
            )
        )
        for path in fixture_files()
        if path.name not in {"service_error.json", "malformed.json"}
    }
    assert any(count > 0 for count in counts.values())
    assert any(count == 0 for count in counts.values())


def test_every_hand_written_fixture_is_marked_in_the_readme() -> None:
    readme = (FIXTURES / "README.md").read_text(encoding="utf-8")
    for name in ("service_error.json", "malformed.json", "incomplete_hit.json"):
        assert name in readme


def test_no_test_imports_the_recorder() -> None:
    offenders: list[str] = []
    for path in sorted(TESTS.glob("*.py")):
        for node in ast.walk(ast.parse(path.read_text(encoding="utf-8"))):
            if isinstance(node, ast.Import):
                names = [alias.name for alias in node.names]
            elif isinstance(node, ast.ImportFrom):
                names = [node.module or "", *(alias.name for alias in node.names)]
            else:
                continue
            if any(name.split(".")[0] == "tools" or "record_fixtures" in name for name in names):
                offenders.append(f"{path.name}:{node.lineno}")
    assert offenders == []


def test_every_test_client_has_a_mock_transport() -> None:
    """AC12: a MediathekClient built in a test without a transport could reach the network."""
    built = 0
    offenders: list[str] = []
    for path in sorted(TESTS.glob("*.py")):
        for node in ast.walk(ast.parse(path.read_text(encoding="utf-8"))):
            if isinstance(node, ast.Call) and (
                (isinstance(node.func, ast.Name) and node.func.id == "MediathekClient")
                or (isinstance(node.func, ast.Attribute) and node.func.attr == "MediathekClient")
            ):
                built += 1
                if not any(keyword.arg == "transport" for keyword in node.keywords):
                    offenders.append(f"{path.name}:{node.lineno}")
    assert built >= 2  # guard: the scan must see the clients it is checking
    assert offenders == []
