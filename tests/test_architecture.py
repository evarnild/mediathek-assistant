"""The layer table (docs/architecture.md principles 1 and 2) and its import checker.

The table lives here, once. A module imports only from its own layer or below; the core
imports no I/O library and does not read the environment. Every module under src/mediathek
must be listed: top-level ones by name, nested ones by dotted path below `mediathek`
(`prompts.planner`) or through a listed subpackage (`prompts`) whose modules share a layer.
"""

import ast
from pathlib import Path

import pytest

PACKAGE = "mediathek"
SRC = Path(__file__).resolve().parent.parent / "src" / PACKAGE

CORE, ADAPTER, AGENT, ENTRY = 0, 1, 2, 3

LAYERS: dict[str, int] = {
    "__init__": CORE,
    "state": CORE,
    "subtitles": CORE,
    "api": ADAPTER,
    "tracing": ADAPTER,
    "config": ADAPTER,
    "nodes": AGENT,
    "graph": AGENT,
    "baseline": AGENT,
    "cli": ENTRY,
}

# The core is pure: no I/O or model library, no settings, no environment.
CORE_FORBIDDEN = (
    "httpx",
    "langfuse",
    "anthropic",
    "pydantic_settings",
    "requests",
    "dotenv",
)
# Matched by name prefix, so langchain_openai and langgraph_sdk are forbidden too.
CORE_FORBIDDEN_PREFIXES = ("langchain", "langgraph")
OS_ENVIRONMENT = ("environ", "getenv", "putenv")


def _layer_of(name: str) -> int | None:
    """The layer of a dotted module name: its own entry, else its nearest listed package."""
    parts = name.split(".")
    for end in range(len(parts), 0, -1):
        key = ".".join(parts[:end])
        if key in LAYERS:
            return LAYERS[key]
    return None


def _imported(module_name: str, tree: ast.AST) -> tuple[set[str], set[str]]:
    """Return (external top-level names, mediathek dotted modules) that the module imports."""
    external: set[str] = set()
    internal: set[str] = set()
    package = module_name.split(".")[:-1]

    def add(dotted: str) -> None:
        parts = dotted.split(".")
        if parts[0] == PACKAGE:
            if len(parts) > 1:
                internal.add(".".join(parts[1:]))
        else:
            external.add(parts[0])

    for node in ast.walk(tree):
        if isinstance(node, ast.Import):
            for alias in node.names:
                add(alias.name)
        elif isinstance(node, ast.ImportFrom):
            if node.level == 0:
                add(node.module or "")
                if node.module == PACKAGE:
                    # `from mediathek import x`: a module, unless a dunder like __version__
                    # (which lives in the package's __init__, a core module).
                    internal.update(
                        "__init__" if alias.name.startswith("__") else alias.name
                        for alias in node.names
                    )
            else:
                base = package[: len(package) - (node.level - 1)]
                if node.module:
                    internal.add(".".join([*base, *node.module.split(".")]))
                else:
                    internal.update(".".join([*base, alias.name]) for alias in node.names)
    external.discard("")
    internal.discard(module_name)
    return external, internal


def _environment_reads(tree: ast.AST) -> list[str]:
    """The `os.environ`-style uses in a module: attribute access and `from os import ...`."""
    found: list[str] = []
    for node in ast.walk(tree):
        if (
            isinstance(node, ast.Attribute)
            and isinstance(node.value, ast.Name)
            and node.value.id == "os"
            and node.attr in OS_ENVIRONMENT
        ):
            found.append(f"os.{node.attr}")
        elif isinstance(node, ast.ImportFrom) and node.level == 0 and node.module == "os":
            found.extend(f"os.{alias.name}" for alias in node.names if alias.name in OS_ENVIRONMENT)
    return found


def _forbidden_in_core(name: str) -> bool:
    return name in CORE_FORBIDDEN or name.startswith(CORE_FORBIDDEN_PREFIXES)


def check_imports(module_name: str, source: str) -> list[str]:
    """Return the layer violations of one module's source (name is dotted below mediathek)."""
    layer = _layer_of(module_name)
    if layer is None:
        return [f"{module_name}: not in the layer table"]
    tree = ast.parse(source)
    external, internal = _imported(module_name, tree)
    problems: list[str] = []
    for name in sorted(internal):
        other = _layer_of(name)
        if other is None:
            problems.append(f"{module_name}: imports unlisted module {name}")
        elif other > layer:
            problems.append(f"{module_name}: imports {name} from a higher layer")
    if layer == CORE:
        problems.extend(
            f"{module_name}: core imports {name}"
            for name in sorted(external)
            if _forbidden_in_core(name)
        )
        problems.extend(
            f"{module_name}: core reads {use}" for use in sorted(set(_environment_reads(tree)))
        )
    return problems


def _module_files() -> list[Path]:
    return sorted(SRC.rglob("*.py"))


def _dotted(path: Path) -> str:
    return ".".join(path.relative_to(SRC).with_suffix("").parts)


def test_real_tree_is_clean() -> None:
    problems: list[str] = []
    for path in _module_files():
        problems.extend(check_imports(_dotted(path), path.read_text(encoding="utf-8")))
    assert problems == []


def test_every_module_is_listed() -> None:
    assert [_dotted(p) for p in _module_files() if _layer_of(_dotted(p)) is None] == []


@pytest.mark.parametrize(
    ("module", "source"),
    [
        ("api", "from mediathek import graph\n"),
        ("api", "from mediathek.graph import build\n"),
        ("api", "from . import graph\n"),
        ("api", "from .graph import build\n"),
        ("state", "import httpx\n"),
        ("subtitles", "from langchain_core.messages import AIMessage\n"),
        ("state", "import langchain_openai\n"),
        ("subtitles", "from langgraph_sdk import x\n"),
        ("state", "import langchain_community.chat_models\n"),
        ("state", "import os\nkey = os.environ['X']\n"),
        ("subtitles", "import os\nkey = os.getenv('X')\n"),
        ("state", "import os\nos.putenv('X', '1')\n"),
        ("state", "from os import environ\n"),
        ("state", "from os import path, getenv\n"),
        ("state", "from mediathek.config import Settings\n"),
        ("state", "from mediathek.api import fetch\n"),
        ("mystery", "import json\n"),
        ("api", "import mediathek.cli\n"),
    ],
)
def test_checker_flags_violations(module: str, source: str) -> None:
    assert check_imports(module, source) != []


@pytest.mark.parametrize(
    ("module", "source"),
    [
        ("__init__", "from importlib.metadata import version\n"),
        ("state", "from pydantic import BaseModel\nfrom . import subtitles\n"),
        ("state", "import os\nfrom os import path\nos.path.join('a')\n"),
        ("api", "import httpx\nfrom mediathek.state import Run\n"),
        ("api", "import os\nkey = os.environ['X']\n"),
        ("graph", "from mediathek.api import fetch\nimport langgraph\n"),
        ("cli", "from mediathek.graph import build\n"),
    ],
)
def test_checker_accepts_allowed_imports(module: str, source: str) -> None:
    assert check_imports(module, source) == []


@pytest.fixture
def nested_table(monkeypatch: pytest.MonkeyPatch) -> None:
    monkeypatch.setitem(LAYERS, "prompts", CORE)
    monkeypatch.setitem(LAYERS, "adapters.http", ADAPTER)


def test_nested_module_is_found_by_its_subpackage(nested_table: None) -> None:
    assert check_imports("prompts.planner", "from pydantic import BaseModel\n") == []
    assert check_imports("prompts.planner", "import httpx\n") != []
    assert check_imports("prompts.sub.deep", "import os\nos.environ\n") != []


def test_nested_module_is_found_by_dotted_path(nested_table: None) -> None:
    assert check_imports("adapters.http", "import httpx\n") == []
    assert check_imports("adapters.http", "from mediathek import graph\n") != []


def test_unlisted_nested_module_fails(nested_table: None) -> None:
    assert check_imports("adapters.other", "import json\n") == [
        "adapters.other: not in the layer table"
    ]
    assert check_imports("lonely.planner", "import json\n") != []


def test_nested_imports_are_layered(nested_table: None) -> None:
    assert check_imports("api", "from mediathek.adapters.http import get\n") == []
    assert check_imports("state", "from mediathek.adapters.http import get\n") != []
    assert check_imports("state", "from mediathek.adapters.unlisted import x\n") != []
    assert check_imports("api", "from mediathek.prompts.planner import P\n") == []
    assert check_imports("prompts.planner", "from . import writer\n") == []
    assert check_imports("prompts.planner", "from .. import graph\n") != []
    assert check_imports("adapters.http", "from .. import state\n") == []
    assert check_imports("adapters.http", "from ..graph import build\n") != []
