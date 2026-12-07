<!-- generated-by: mediathek-assistant/build-plan@0.3.0 -->
# §1 plan — Confirm the Python/LangGraph stack and build the project skeleton

Intent: [intent.md](intent.md) · Spec: [spec.md](spec.md)

Approved before any code exists. If the plan turns out wrong mid-execution,
stop, fix the plan, and re-approve — don't push through.

## Goal

This change turns the kit-only repository into a uv-managed Python 3.12
project named `mediathek`. It adds:

- typed configuration;
- a Langfuse tracing hook that is off without keys;
- a stub CLI;
- an import-layer test.

After it, `npm run verify` checks the Python code with ruff, mypy strict and
pytest, alongside the kit's own tests. It also does the kit bookkeeping §1
owes: `CORE_CODE`, the size budget, the live-check and Reviewed paths, and
the `CLAUDE.md` and `docs/architecture.md` sections. And it creates
`PROGRESS.md` and the `docs/specs/` index as spec B24 and B25 define them.
The spec's AC1–AC13 are the finish line.

## Risks

- **Pass 9 lists no repository footguns yet** (`REVIEW-POLICY.md:180`, "This
  list starts empty").
- **The developer's `.env` or environment leaks into tests.** pydantic-settings
  reads `.env` and the process environment by default, so a test could pass
  only on a machine with no keys, or with keys. Mitigation: an autouse fixture
  in `tests/conftest.py` does two things:
  - it deletes every `MEDIATHEK_*`, `ANTHROPIC_*` and `LANGFUSE_*` variable;
  - it `chdir`s to `tmp_path`.

  AC9 then re-runs the suite with junk keys set.
- **Tests that pass whatever the code does.** Three places need care:
  - A tracing test that never checks what the handler was given passes
    even if the wrong host is passed. So AC6 asserts the fake's call
    arguments.
  - An architecture test that only runs on the real tree passes even if
    the checker is empty. So AC8 runs the checker on failing fixtures.
  - A verify chain that swallows exit codes stays green when a step fails.
    AC2 is checked by mutation in review.
- **The Langfuse API may have drifted.** The LangChain handler's import path
  and constructor have changed between Langfuse major versions (credentials
  moved from the handler to the client). Mitigation: subtask 3 reads the
  installed package's own docstrings and signature. It doesn't trust
  memory. It keeps construction in one function, `_make_handler`, which the
  test replaces.
- **mypy strict meets untyped third-party packages.** If `langfuse` or
  another package lacks `py.typed`, a per-module `ignore_missing_imports`
  override is allowed, named in Progress. A `# type: ignore` in `src/` is
  not: it is a guardrail change, Reviewed by path (`REVIEW-POLICY.md:30`).
- **Windows and npm.** `npm run` uses `cmd.exe` here, so the verify chain
  must use only `&&`, with no POSIX-only syntax. Line endings: Git warns
  `LF will be replaced by CRLF`, so `ruff format --check` must not trip on
  that. Pin `line-ending = "lf"` only if it does, and note it.
- **Kit tests break when `CORE_CODE` narrows.** Tests at
  `scripts/intent-check-lib.test.mjs:124` and `:163` rely on
  `src/core/*.ts` being core. They must move to core paths under the new
  rule. Their meaning stays the same, and no assertion is weakened.
- **Stale line citations.** The lines below were read at `198dac7`. Re-check
  them before editing.

## Verified against the codebase

Re-read on `main` at `198dac7`.

- `package.json:17` — `"verify": "npm run test:kit"`.
- `package.json:5-18` — no `setup:worktree` script.
- `scripts/spawn-intent.mjs:74` — `const SETUP_COMMAND = 'npm run setup:worktree --if-present';`
- `scripts/intent-check-lib.mjs:145-147` — the comment "§1 narrows
  CORE_CODE to the modules whose mistakes cost most".
- `scripts/intent-check-lib.mjs:154` — `export const CORE_CODE = [/^src\//];`
- `scripts/intent-check-lib.mjs:157` — `const isCoreCode = (p) => CORE_CODE.some((re) => re.test(p)) && !isTest(p);`
- `scripts/intent-check-lib.mjs:308-329` — core code drives the adjustment
  route and the "Core code … changed with no test change" route.
- `scripts/intent-check-lib.test.mjs:124` — `src/core/config.ts`, expected
  to route an adjustment as core code.
- `scripts/intent-check-lib.test.mjs:157-166` — `src/core/triage.ts`, a
  feature that changed core code without a test.
- `scripts/intent-check-lib.test.mjs:381-382` — `src/core/router.py` with
  test-file variants, expecting no routes.
- `scripts/size-budget-lib.mjs:8` — `export const LIMIT = 500;`
- `scripts/size-budget-lib.mjs:24-27` — the comment "§1 narrows BUDGETED to
  the stack's source files".
- `scripts/size-budget-lib.mjs:30` — the multi-language `BUDGETED`.
- `scripts/size-budget-lib.mjs:33` — `BUDGET_EXCLUDE`, with no `.venv`
  entry.
- `scripts/size-budget-lib.test.mjs:24` — `isBudgeted` is expected true for
  `src/engine/combat.ts`, `server/saveApi.ts`,
  `tools/orchestrator/orchestrator.mjs`, `src/x.js` and `app/main.go`. All
  of these stop being budgeted under B19.
- `scripts/size-baseline.json` — `{}`. No budgeted file is over 500 lines,
  and the largest `.mjs` that isn't a test is under 500.
- `REVIEW-POLICY.md:30` — the Reviewed row, including "**and, by meaning
  until §1 names the paths:** …".
- `REVIEW-POLICY.md:77-79` — rule 1: "§1 adds the product's entry points,
  UI and integration adapters; until then this rule names nothing".
- `docs/architecture.md:15-19` — "principles 1 and 2 are placeholders until
  then".
- `docs/architecture.md:23-28` — principles 1 and 2 with `<§1: …>`
  placeholders.
- `CLAUDE.md:12-13` — "intended stack … confirmed by §1). Until §1 merges,
  there is no product code".
- `CLAUDE.md:29` — "§1 extends `verify` …".
- `CLAUDE.md:136` — "§1 defines `npm run setup:worktree`".
- `CLAUDE.md:144` — `None yet. §1 writes this section`.
- `OVERVIEW.md:16-26` — Snapshot and Next, both naming §1 as pending.
- `.gitignore` — `node_modules/`, `dist/`, `*.log`, `.claude/worktrees/`,
  `.claude/settings.local.json` and `CLAUDE.local.md`. It has no Python
  entries and no `.env`.
- Machine: `uv 0.13.10`, Python 3.14.0 installed, no 3.12. uv provides 3.12
  (B1).

## Where this goes

- **Modules touched:**
  - `package.json`;
  - `.gitignore`;
  - `scripts/intent-check-lib.mjs` and its test;
  - `scripts/size-budget-lib.mjs` and its test;
  - `scripts/size-baseline.json` (rewritten);
  - `REVIEW-POLICY.md`;
  - `docs/architecture.md`;
  - `CLAUDE.md`;
  - `OVERVIEW.md`.
- **New modules:**
  - `src/mediathek/__init__.py`: the package; exposes `__version__` from
    the installed metadata.
  - `src/mediathek/config.py` (adapter layer): the one typed `Settings`
    object, loaded from the environment and `.env`, with every limit and
    model name (B4–B7).
  - `src/mediathek/tracing.py` (adapter layer): returns the LangChain
    callbacks for a run, either none or one Langfuse handler (B8, B9).
  - `src/mediathek/cli.py` (entry layer): the `mediathek` command with
    `ask` (stub) and `config` (B10, B11).
  - `tests/conftest.py`: the isolation fixture (B17).
  - `tests/test_config.py`, `tests/test_tracing.py` and `tests/test_cli.py`.
  - `tests/test_architecture.py`: the layer table and the import checker
    (B12, B13).
- **New files that aren't modules:**
  - `pyproject.toml`, `uv.lock` and `.python-version`;
  - `.env.example`;
  - `PROGRESS.md`;
  - `docs/specs/README.md`.
- **Why there:**
  - Settings live in one module (principle 4: one home for every number and
    model name).
  - Tracing is its own adapter, because it is I/O to an external system and
    is a live-check path.
  - `cli.py` only wires and presents (principle 3).
  - The layer table lives once, in the test that enforces it (B13). That
    makes principles 1 and 2 *Enforced* without a new dependency.
- **Budget lines:** none. No budgeted file is near 500 lines.

## Subtasks

Each step ends with `npm run verify` green and a commit (`§1: …`).

### 1. The Python project and the verify chain (B1–B3, B15, B16, B23)

- `uv init`-style `pyproject.toml`:
  - project `mediathek-assistant`, version `0.1.0`;
  - `requires-python = ">=3.12,<3.13"`;
  - build backend `uv_build`, package `src/mediathek`;
  - script `mediathek = "mediathek.cli:main"`.
- `.python-version` holding `3.12`.
- `src/mediathek/__init__.py` with `__version__` from
  `importlib.metadata.version("mediathek-assistant")`.
- `tests/test_version.py` asserting that `__version__` equals `"0.1.0"`, so
  that pytest has a test.
- Dependencies (each with its reason; see "Dependencies" below):
  - `uv add pydantic pydantic-settings`;
  - `uv add --dev ruff mypy pytest`.
- `pyproject.toml` tool sections:
  - `[tool.ruff]`: `target-version = "py312"`, `line-length = 100`,
    `src = ["src", "tests"]`, and
    `lint.select = ["E", "F", "W", "I", "B", "UP", "SIM", "RUF"]`.
  - `[tool.mypy]`: `strict = true`, `files = ["src", "tests"]`,
    `plugins = ["pydantic.mypy"]`.
  - `[tool.pytest.ini_options]`: `testpaths = ["tests"]`.
- `package.json` scripts:
  - `"setup:worktree": "uv sync --locked"`;
  - `"verify:py": "uv run ruff check && uv run ruff format --check && uv run mypy && uv run pytest"`;
  - `"verify": "npm run test:kit && npm run verify:py"`.
- `.gitignore` adds `.env`, `.venv/`, `data/`, `__pycache__/`,
  `.pytest_cache/`, `.mypy_cache/` and `.ruff_cache/`.
- `uv sync`, then commit `uv.lock`.

### 2. Configuration (B4–B7)

- `config.py`: `class Settings(BaseSettings)` with
  `SettingsConfigDict(env_prefix="MEDIATHEK_", env_file=".env", extra="ignore")`.
- Fields:

  | Field | Type and default | Constraint or notes |
  | --- | --- | --- |
  | `model_strong` | `claude-sonnet-5-5` | |
  | `model_cheap` | `claude-haiku-5-5` | |
  | `max_workers` | int, `5` | `1 ≤ n ≤ 5` |
  | `max_verifier_loops` | int, `2` | `1 ≤ n ≤ 2` |
  | `run_token_budget` | int, `200_000` | `> 0` |
  | `http_timeout_s` | float, `20.0` | `> 0` |
  | `user_agent` | str | default built from `__version__` |
  | `cache_dir` | `Path("data/cache")` | |
  | `anthropic_api_key` | `SecretStr \| None` | `validation_alias="ANTHROPIC_API_KEY"` |
  | `langfuse_public_key` | `SecretStr \| None` | alias `LANGFUSE_PUBLIC_KEY` |
  | `langfuse_secret_key` | `SecretStr \| None` | alias `LANGFUSE_SECRET_KEY` |
  | `langfuse_host` | str, `https://cloud.langfuse.com` | alias `LANGFUSE_HOST` |

- Use the `Field` constraints (`ge`, `le`, `gt`), so that pydantic's error
  carries the field name.
- Code comments carry the spec's two interpretations:
  - the model fields: current IDs, overridable, the owner's Sonnet choice;
  - the dependency note at the top of `pyproject.toml`.
- A `load_settings()` helper returns `Settings()`. Tests build `Settings`
  directly.
- `tests/test_config.py` covers AC3, AC4 and AC5 (the `repr`/`str` part).

### 3. Tracing (B8, B9)

- `uv add langfuse`, plus the LangChain package that
  `langfuse.langchain.CallbackHandler` needs at import time, if any. Probably
  `langchain-core`: confirm with a bare import in the venv, and record the
  result in Progress.
- `tracing.py` has two functions:
  - `run_callbacks(settings: Settings) -> list[BaseCallbackHandler]`
    returns `[]` unless both keys are set. Otherwise it returns
    `[_make_handler(settings)]`.
  - `_make_handler` builds the handler for the **installed** Langfuse
    version. Read its signature first. If credentials go on a `Langfuse`
    client, construct the client with `public_key`, `secret_key` and `host`
    taken from the settings (`get_secret_value()` only here), then the
    handler.
- No network call at construction (B9). Langfuse's exporter sends in the
  background and only logs failures. Confirm from the installed docstrings
  and note it.
- `tests/test_tracing.py` covers AC6 with `monkeypatch` on
  `mediathek.tracing._make_handler`, and separately on the Langfuse class
  it constructs, so that the host and keys passed are asserted.

### 4. The CLI (B10, B11)

- `cli.py`: `main(argv: list[str] | None = None) -> int` with `argparse`
  and two subcommands.
  - `ask QUESTION`: writes the exact B10 line to stderr and returns `2`.
  - `config`: loads the settings. On `ValidationError` it prints
    `invalid setting <field>: <msg>` for each error to stderr and returns
    `1`. Otherwise it prints `name: value` lines. Secrets show as
    `set`/`unset`, and the line `tracing: on`/`off` reuses
    `run_callbacks`'s rule. That rule must be one function in `tracing.py`,
    `tracing_enabled(settings) -> bool`, which `run_callbacks` uses too
    (principle 5).
- The console-script entry calls `sys.exit(main())`.
- `tests/test_cli.py` covers AC5 (the CLI part) and AC7, in-process with
  `capsys`.

### 5. The architecture test (B12–B14)

- `tests/test_architecture.py` holds one table: module → layer for
  `config`, `tracing`, `cli`, plus the future
  `state, subtitles, api, nodes, graph, baseline` from B12. It also holds:
  - the forbidden-library list for the core;
  - `check_imports(module_name, source) -> list[str]`, which uses `ast` and
    handles `import x`, `from x import y` and `from . import y` /
    `from .x import y` relative to `mediathek`.
- Test cases:
  - the real tree has no violations;
  - every `.py` under `src/mediathek/` (except `__init__`) is in the table;
  - fixture strings fail for an upward import (`api` importing `graph`), a
    core import of `httpx`, and an unlisted module name. `__init__` is
    treated as core.
- Lifting the table into a helper module is out of scope: the table lives
  once, in the test.

### 6. Kit narrowing (B18, B19, AC10)

- `CORE_CODE` in `scripts/intent-check-lib.mjs` becomes
  `[/^src\/mediathek\/(state|subtitles|api|nodes|graph|baseline)\.py$/, /^src\/mediathek\/prompts\//]`.
  Update the comment above it to say why these modules (agent logic,
  untrusted text, external-API citizen rules), and that the files are
  named before they exist.
- `scripts/intent-check-lib.test.mjs`:
  - Move the core-path fixtures at `:124` and `:157-166` to
    `src/mediathek/graph.py` / `src/mediathek/nodes.py`, with the same
    expectations.
  - The test-file variants at `:381-382` keep `src/core/router.py` (that
    test is about recognising tests, not core).
  - Add cases: `src/mediathek/cli.py` is not core (an adjustment touching
    it doesn't route on core code), and `src/mediathek/graph.py` is core.
- `BUDGETED` in `scripts/size-budget-lib.mjs` becomes
  `[/^src\/.+\.py$/, /^scripts\/.+\.mjs$/]`. `BUDGET_EXCLUDE` adds
  `/(^|\/)\.venv\//`.
- `scripts/size-budget-lib.test.mjs:24`: keep `scripts/deliver.mjs` and
  `src/pkg/agent.py`, and add `src/mediathek/x.py`. Move
  `src/engine/combat.ts`, `server/saveApi.ts`,
  `tools/orchestrator/orchestrator.mjs`, `src/x.js` and `app/main.go` to the
  "does not budget" list, with the reason "not the stack's sources". Add
  `.venv/x.py`, which is excluded.
- Run `npm run size:baseline -- --write` and commit the result (expected
  `{}`).

### 7. Documents (B14, B20–B25)

- `docs/architecture.md`:
  - Principles 1 and 2 get B12's table and say "*Enforced* by
    `tests/test_architecture.py`".
  - Replace the "placeholders until then" paragraph with one line saying
    where the table lives.
- `REVIEW-POLICY.md`:
  - Rule 1 (`:77-79`) lists the B20 paths.
  - The Reviewed row (`:30`) replaces "by meaning until §1 names the paths:"
    with B21's paths, and keeps the "by meaning" clause as a backstop.
- `CLAUDE.md` (B22):
  - "Project overview": the confirmed stack.
  - "Commands": add `npm run setup:worktree` and `uv run mediathek …`.
  - "Architecture": the module map and layers, the pure/I/O boundary,
    `prompts/` as the one home for prompts, and "read `outline.md` and
    `PROGRESS.md` at the start of a session".
  - Remove the "Until §1 merges" sentences (`:12-13`, `:29`, `:136`,
    `:144`).
- `OVERVIEW.md`: rewrite the Snapshot and Next. Next becomes outline step
  1.1 (`api.py`) as the next intent.
- `PROGRESS.md` (B24): the outline's seven fields, with a header line
  saying status and gates live in `npm run queue`. Values:
  - `mode: SDLC (default)`;
  - `current step: 0 (§1 skeleton)`;
  - `last session: 2026-12-07 — §1 stack and skeleton`;
  - `results so far: none yet`;
  - `decisions`: the stack, Sonnet 5.5 strong and Haiku 5.5 cheap, the
    token budget, the layer test;
  - `open questions`: the Langfuse host (cloud or self-hosted);
  - `next: 1.1 api.py`.
- `docs/specs/README.md` (B25): a header (index only, specs live in
  `intents/<id>-*/spec.md`) and a table of outline steps 1.1–1.4, 2.1–2.4
  and 3.1–3.5. Each row says "not started", except a row "0 Skeleton → §1"
  linking to `../../intents/1-stack-and-skeleton/spec.md`.
- `.env.example` (B23): every setting with placeholder values and a comment
  each.
  - Credentials stay empty: `ANTHROPIC_API_KEY=`.
  - `MEDIATHEK_*` values are commented out with their defaults.

### Dependencies

Pinned as compatible ranges in `pyproject.toml`, exact in `uv.lock`.

- `pydantic`: typed models and validation; the base of the settings and
  later the state.
- `pydantic-settings`: typed `.env` and environment loading with secret
  types (B4, B7). It replaces hand-rolled `python-dotenv` parsing.
- `langfuse`: the tracing hook the owner chose (B8).
- The LangChain package that `langfuse.langchain` needs to import (expected
  `langchain-core`): the callback base type that `run_callbacks` returns,
  and the interface the graph will pass it to.
- Dev `ruff`: lint and format check (B15).
- Dev `mypy`: strict type check (B15).
- Dev `pytest`: the test runner (B15).

## Tests

| Rule | Test | What fails if it is mutated |
| --- | --- | --- |
| B5 defaults | `test_config.py::test_defaults` | asserts every default, including both model IDs |
| B4 precedence | `test_config.py::test_env_beats_dotenv` | writes `.env` with `MEDIATHEK_MAX_WORKERS=4` in `tmp_path`, sets the env to `3`, asserts `3`; a second case with no env asserts `4`, so `.env` loading is proven too |
| B6 | `test_config.py::test_invalid` (parametrised) | covers `max_workers` 0 and 6, loops 0 and 3, timeout 0, budget −1; asserts the field name appears in the error |
| B6 upper bounds | the cases 6 and 3 above | they fail if `le` is dropped |
| B7 | `test_config.py::test_secret_not_shown` | asserts a sentinel key value is in neither `repr(settings)` nor `str(settings)` |
| B8 | `test_tracing.py` | no keys → `[]`; public only → `[]`; secret only → `[]`; both → exactly the fake handler, built from settings whose host and keys equal the configured ones |
| B8/B10 shared rule | `test_cli.py::test_config_tracing_on` | with both keys, the output shows `tracing: on` |
| B10 `ask` | `test_cli.py::test_ask_stub` | return value `2`; stderr contains the exact line; stdout is empty |
| B10 `config` | `test_cli.py::test_config_output` | the `tracing: off` line, `anthropic_api_key: unset`, and with a sentinel key set, `set` and no sentinel anywhere in the output |
| B11 | `test_cli.py::test_config_invalid` | with `MEDIATHEK_MAX_WORKERS=9`: return `1`, stderr names `max_workers`, no `Traceback` |
| B12/B13 | `test_architecture.py` | the real tree is clean; the three failing fixtures each produce a violation; an unlisted file fails |
| B17 | `conftest.py` autouse fixture | coordinator re-check AC9: run pytest with junk `ANTHROPIC_API_KEY`/`LANGFUSE_*` set and a `.env` holding junk at the repo root (removed afterwards) |
| B18/B19 | kit tests (subtask 6) | `src/mediathek/graph.py` is core, `src/mediathek/cli.py` is not; `src/mediathek/x.py` is budgeted, `.venv/x.py` is not |
| B15 chain | review mutation (AC2) | a lint error, an unformatted line, a type error and a failing test each make `npm run verify` exit non-zero |

No test calls a model, Langfuse or the network.

## Validation

- `npm run verify` is green, and its output shows all five steps.
- `npm run check:intent` passes on `feat/1-stack-and-skeleton`.
- A fresh worktree runs `npm run setup:worktree`, then `npm run verify`
  (AC1).
- AC9: pytest is green with junk credentials set.
- AC12: `git check-ignore .env .venv data/cache/x` prints all three.
- **Live check: owed** (B20, which names `cli.py` and `tracing.py`). The
  owner runs AC13:
  1. In the worktree, with no `.env`: `uv run mediathek config`. Expect
     `tracing: off` and every key `unset`.
  2. Copy `.env.example` to `.env` and fill in the real Langfuse keys (and
     the host if self-hosted). Run `uv run mediathek config` again. Expect
     `tracing: on` and the keys shown as `set`, with no key value anywhere.
  3. Run `uv run mediathek ask "Hitzewelle"`. Expect the not-implemented
     line and exit code 2.
  4. Delete `.env` or keep it. It is gitignored either way: check with
     `git status`.

## Assumptions I made

- **The Langfuse handler's construction is found from the installed
  package.** The spec fixes its behaviour (B8, B9), not its API.
- **`max_verifier_loops` has a lower bound of 1.** The spec's "a
  non-positive limit … raises" makes 0 invalid.
- **`langfuse_host` defaults to the Langfuse cloud URL.** The owner hasn't
  chosen between cloud and self-hosted. `PROGRESS.md` lists it as an open
  question.
- **The `ask` stub returns rather than exits,** so the tests run in-process.
  The console script turns the return value into the exit code.
- **The kit test at `:381-382` keeps its `src/core/` paths.** It is about
  which files count as tests, not about what counts as core code.

## Progress

<!-- The implementer appends here, one entry per phase: date, commits, what
shipped, test counts, anything that diverged from the plan. Nothing above
this line is the implementer's to edit. -->

### 2026-12-07 — all seven subtasks (implementer)

Commits: `e802d24` project and verify chain; `8c18911` settings; tracing,
CLI, architecture test and kit-narrowing commits (see `git log`); the
documents commit last. Python tests: 38 (config 11, tracing 5, cli 4,
architecture 17, version 1); kit tests: 375 (all green).

Langfuse, read from the installed package (langfuse with `py.typed`, no
mypy override needed): `langfuse.langchain.CallbackHandler` is
`LangchainCallbackHandler(*, public_key=None, trace_context=None)`; it takes
no secret key or host, and calls `get_client(public_key=...)`. Credentials
belong on `langfuse.Langfuse(public_key, secret_key, base_url|host, ...)`,
which registers itself as the singleton for its public key. So `_make_handler`
builds the `Langfuse` client first, then the handler by public key. The SDK
exports spans in a background thread (no network at construction) and logs
failures as warnings. Importing `langfuse.langchain` needs `langchain-core>=1`
(added; v1.9.2 installed). Dependencies added: pydantic, pydantic-settings,
langfuse, langchain-core; dev ruff, mypy, pytest.

Divergences:
- The client is built with `base_url=` rather than `host=`: in the SDK
  `LANGFUSE_BASE_URL` in the environment beats `host`, which would silently
  override the configured host. The test asserts the arguments.
- Added a validator: a blank credential (`KEY=` copied from `.env.example`)
  is unset, otherwise tracing would turn on with empty keys. Test added.
- `OVERVIEW.md` is not edited (the implementer rules forbid it); the plan's
  Snapshot/Next rewrite is left to the coordinator.
- Per-commit checks for subtasks 2 to 5 ran `npm run verify:py` (the kit
  tests are untouched there); the full `npm run verify` ran for 1, 6 and 7.
- Kit tests moved off `src/` assumptions: `scripts/deliver.test.mjs` used
  `src/x18.txt` as a core file; it now uses `src/mediathek/graph.py` and
  `nodes.py`. Size-budget fixtures changed from `.ts` to `.py`.
- `ruff format` needed no `line-ending` pin.

### Round 1 rework (2026-12-07)

Commits: `9c456f3` (code and tests), `730dd28` (docs). Tests: Python 56
(architecture 31, cli 5, config 13, tracing 6, version 1), kit 375, all green.

What each finding became:
- 1 (prefix): `langchain*`/`langgraph*` match by prefix in
  `tests/test_architecture.py`; fixtures `langchain_openai`, `langgraph_sdk`,
  `langchain_community.chat_models`. Killed by `test_checker_flags_violations`.
- 2 (K4-K7): the kit test loops over the six modules plus `prompts/`; mutants
  dropping `state`, `subtitles`, `api` or `baseline` each fail it.
- 4: README states the stack, uv, `setup:worktree`, `uv run mediathek ask|config`.
- 5 (P3): `test_unrelated_dotenv_key_is_ignored`.
- 6 (P24): `test_whitespace_environment_credential_is_unset` and
  `test_whitespace_secret_key_means_tracing_off`.
- 7 (P4): `populate_by_name` removed.
- 8 (C11): `test_no_command_is_usage_error`.
- 9 (nested): the checker takes dotted names, resolves a module by its own
  entry or nearest listed package, and resolves relative imports by package;
  `test_real_tree_is_clean` and `test_every_module_is_listed` walk all
  subfolders; nested fixtures patch the table with `monkeypatch.setitem`, so
  the real table stays in the test only.
- 10 (os.environ): `os.environ/getenv/putenv` attributes and
  `from os import ...` flagged in the core; fixtures, plus an accept case for
  a non-core module and for `os.path` in the core.
- 11: `langchain_core` in the adapters row of `docs/architecture.md` and
  `CLAUDE.md`; principle 1 also states the prefix and environment rules.
- 12, 13: `REVIEW-POLICY.md` lines 45 and 77 amended.
- 14 (dead code): `CORE_FORBIDDEN_MODULES` removed; a core import of `config`
  is already a higher-layer violation, still covered by its fixture.
- 19: `tests/conftest.py` also clears `LANGSMITH_*` and `LANGCHAIN_*`.

Mutants rerun by copy-and-restore, all killed: K4-K7, P3, P24, C11, prefix off,
os attribute off, `from os import` off, nested-prefix lookup off.

Divergence: the new tracing test for whitespace keys is an addition to B7's
config test, both kept.

### 2026-12-07: review round 2 rework

Commit: 0974554 (code, tests, docs). Python tests 59 (architecture 34, cli 5,
config 13, tracing 6, version 1); kit tests 375 unchanged; `npm run verify` green.

- 1: `_module_files(root)` and `_dotted(path, root)` take a root;
  `test_module_walk_reaches_subfolders` builds `prompts/planner.py` and `cli.py`
  in `tmp_path` and expects `["cli", "prompts.planner"]`. Kills `rglob` to `glob`
  and `_dotted` to `path.stem`.
- 4, 5 (owner: spec B13 as amended): the layer table holds top-level names only;
  `_layer_of` is now `LAYERS.get(name.split(".")[0])`, so the nearest-package
  search and dotted-entry lookup are gone. `test_layer_table_has_top_level_names_only`
  rejects any dotted key. Fixtures with `prompts` patched in cover every import
  form (`from mediathek.prompts import planner`, `import mediathek.prompts.planner`,
  `from .writer import W`, `from ..graph import G`, `from . import y`,
  `prompts.__init__`), and a second fixture with `prompts` at the agent layer
  flags each form from a lower layer.
- 2 (AR9): `from .writer import W` in `prompts.planner` asserted clean.
- 3 (AR18): accept case `("state", "x = settings.environ\n")`.
- 6: `package.json` description reworded.
- 7: one sentence in `docs/architecture.md` principle 1 (denylist plus
  syntactic `os` check; aliased or dynamic imports not caught).

Mutants (single replace, restored by copy), all KILLED: rglob to glob and
`_dotted` to stem (`test_module_walk_reaches_subfolders`); `_layer_of` full name
or last part, package empty, `from . import` base dropped
(`test_nested_module_takes_its_subpackage_layer`); `from .x` base dropped, level
ignored (`test_every_import_form_of_a_subpackage_module_is_layered`); `id == "os"`
to `!= ""` (accept case); prefix off, `> layer` shifted, unlisted unreported,
unlisted as core, `os.` attribute off, `from os import` off, dunder `__init__`
mapping. Dotted-key test: adding `"prompts.x": CORE` to LAYERS fails it. One
equivalent mutant: `parts[1:]` to `parts[1]` in `add` (the layer depends on the
first part only; the full dotted name only improves messages).
Divergence: none.

### 2026-12-07: review round 3 rework

Commit: see `git log` (one `§1:` commit). Python tests 59 (unchanged count;
architecture 34), kit tests 375; `npm run verify` green.

- 1 (W4, W5): `test_real_tree_is_clean` collects `_module_files(SRC)` once and
  asserts `{"__init__", "cli", "config", "tracing"}` is a subset of the dotted
  names found, before checking imports. Both mutants (`"srcx"` in `SRC`;
  `_module_files(SRC / "none")`) now fail that test: KILLED, restored by copy
  and byte-identical.
- Nit: the long line in `docs/architecture.md` principle 1 is wrapped.
Divergence: none.
