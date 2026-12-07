"""The layer table (docs/architecture.md principles 1 and 2) and its import checker.

The table lives here, once. A module imports only from its own layer or below; the core
imports no I/O library. Every module under src/mediathek must be listed.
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

# The core is pure: no I/O or model library, and no settings.
CORE_FORBIDDEN = (
    "httpx",
    "langfuse",
    "langchain",
    "langchain_core",
    "langchain_anthropic",
    "langgraph",
    "anthropic",
    "pydantic_settings",
    "requests",
    "dotenv",
)
CORE_FORBIDDEN_MODULES = ("config",)


def _imported(module_name: str, tree: ast.AST) -> tuple[set[str], set[str]]:
    """Return (external top-level names, mediathek modules) that the module imports."""
    external: set[str] = set()
    internal: set[str] = set()

    def add(dotted: str) -> None:
        parts = dotted.split(".")
        if parts[0] == PACKAGE:
            if len(parts) > 1:
                internal.add(parts[1])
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
            elif node.module:
                internal.add(node.module.split(".")[0])
            else:
                internal.update(alias.name for alias in node.names)
    external.discard("")
    internal.discard(module_name)
    return external, internal


def check_imports(module_name: str, source: str) -> list[str]:
    """Return the layer violations of one module's source."""
    if module_name not in LAYERS:
        return [f"{module_name}: not in the layer table"]
    layer = LAYERS[module_name]
    external, internal = _imported(module_name, ast.parse(source))
    problems: list[str] = []
    for name in sorted(internal):
        if name not in LAYERS:
            problems.append(f"{module_name}: imports unlisted module {name}")
        elif LAYERS[name] > layer:
            problems.append(f"{module_name}: imports {name} from a higher layer")
        elif layer == CORE and name in CORE_FORBIDDEN_MODULES:
            problems.append(f"{module_name}: core imports {name}")
    if layer == CORE:
        problems.extend(
            f"{module_name}: core imports {name}" for name in sorted(external & set(CORE_FORBIDDEN))
        )
    return problems


def _module_files() -> list[Path]:
    return sorted(SRC.rglob("*.py"))


def test_real_tree_is_clean() -> None:
    problems: list[str] = []
    for path in _module_files():
        if path.parent == SRC:
            problems.extend(check_imports(path.stem, path.read_text(encoding="utf-8")))
    assert problems == []


def test_every_module_is_listed() -> None:
    top_level = {path.stem for path in _module_files() if path.parent == SRC}
    assert top_level <= set(LAYERS)


@pytest.mark.parametrize(
    ("module", "source"),
    [
        ("api", "from mediathek import graph\n"),
        ("api", "from mediathek.graph import build\n"),
        ("api", "from . import graph\n"),
        ("api", "from .graph import build\n"),
        ("state", "import httpx\n"),
        ("subtitles", "from langchain_core.messages import AIMessage\n"),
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
        ("api", "import httpx\nfrom mediathek.state import Run\n"),
        ("graph", "from mediathek.api import fetch\nimport langgraph\n"),
        ("cli", "from mediathek.graph import build\n"),
    ],
)
def test_checker_accepts_allowed_imports(module: str, source: str) -> None:
    assert check_imports(module, source) == []
