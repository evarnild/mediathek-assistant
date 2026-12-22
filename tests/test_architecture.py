"""The layer table (docs/architecture.md principles 1 and 2) and its import checker.

The table lives here, once. A module imports only from its own layer or below; the core
imports no I/O library and does not read the environment. Every module under src/mediathek
must be listed by its top-level name; a module in a subfolder takes the layer of its
subpackage (`prompts.planner` sits wherever `prompts` does), so the table has no dotted keys.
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
    "search": CORE,
    "answering": CORE,
    "spend": CORE,
    "run_stats": CORE,
    "api": ADAPTER,
    "tracing": ADAPTER,
    "config": ADAPTER,
    "evalset": ADAPTER,
    "nodes": AGENT,
    "graph": AGENT,
    "baseline": AGENT,
    "synthesis": AGENT,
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
    """The layer of a dotted module name: that of its top-level module or subpackage."""
    return LAYERS.get(name.split(".")[0])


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


def _module_files(root: Path) -> list[Path]:
    return sorted(root.rglob("*.py"))


def _dotted(path: Path, root: Path) -> str:
    return ".".join(path.relative_to(root).with_suffix("").parts)


def test_real_tree_is_clean() -> None:
    files = _module_files(SRC)
    # Guard: an empty or misplaced walk would make the check below pass vacuously.
    assert {"__init__", "cli", "config", "tracing"} <= {_dotted(p, SRC) for p in files}
    problems: list[str] = []
    for path in files:
        problems.extend(check_imports(_dotted(path, SRC), path.read_text(encoding="utf-8")))
    assert problems == []


def test_every_module_is_listed() -> None:
    unlisted = [_dotted(p, SRC) for p in _module_files(SRC) if _layer_of(_dotted(p, SRC)) is None]
    assert unlisted == []


def test_layer_table_has_top_level_names_only() -> None:
    assert [key for key in LAYERS if "." in key] == []


def test_module_walk_reaches_subfolders(tmp_path: Path) -> None:
    (tmp_path / "prompts").mkdir()
    (tmp_path / "prompts" / "planner.py").write_text("", encoding="utf-8")
    (tmp_path / "cli.py").write_text("", encoding="utf-8")
    assert [_dotted(p, tmp_path) for p in _module_files(tmp_path)] == ["cli", "prompts.planner"]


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
        ("state", "x = settings.environ\n"),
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


def test_nested_module_takes_its_subpackage_layer(nested_table: None) -> None:
    assert check_imports("prompts.planner", "from pydantic import BaseModel\n") == []
    assert check_imports("prompts.planner", "import httpx\n") != []
    assert check_imports("prompts.sub.deep", "import os\nos.environ\n") != []
    assert check_imports("prompts.__init__", "import httpx\n") != []
    assert check_imports("prompts.__init__", "from . import planner\n") == []


def test_unlisted_nested_module_fails(nested_table: None) -> None:
    assert check_imports("adapters.other", "import json\n") == [
        "adapters.other: not in the layer table"
    ]
    assert check_imports("state", "from mediathek.lonely.planner import x\n") != []


def test_every_import_form_of_a_subpackage_module_is_layered(nested_table: None) -> None:
    assert check_imports("api", "from mediathek.prompts import planner\n") == []
    assert check_imports("api", "import mediathek.prompts.planner\n") == []
    assert check_imports("api", "from mediathek.prompts.planner import P\n") == []
    assert check_imports("state", "from mediathek.prompts import planner\n") == []
    assert check_imports("prompts.planner", "from .writer import W\n") == []
    assert check_imports("prompts.planner", "from . import writer\n") == []
    assert check_imports("prompts.x", "from . import y\n") == []
    assert check_imports("prompts.planner", "from .. import graph\n") != []
    assert check_imports("prompts.x", "from ..graph import G\n") != []


def test_higher_subpackage_is_flagged_from_a_lower_layer(
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    monkeypatch.setitem(LAYERS, "prompts", AGENT)
    assert check_imports("graph", "from mediathek.prompts import planner\n") == []
    assert check_imports("api", "from mediathek.prompts import planner\n") != []
    assert check_imports("api", "import mediathek.prompts.planner\n") != []
    assert check_imports("api", "from mediathek.prompts.planner import P\n") != []
    assert check_imports("state", "from . import prompts\n") != []
    assert check_imports("prompts.planner", "from ..api import fetch\n") == []
    assert check_imports("prompts.planner", "from ..cli import main\n") != []
