<!-- generated-by: mediathek-assistant/spec@0.3.0 -->
# §1 spec — Confirm the Python/LangGraph stack and build the project skeleton

Accepted intent: [intent.md](intent.md)

Written against `main` at `bbc6237`.

The spec decides **what** gets built. It points at existing sources rather
than repeating them, and records the decisions that have no other home.

## Sources that apply

| Source | What it settles |
| --- | --- |
| `outline.md` → "Stack" | "Python 3.12 with uv, `langgraph`, `langchain-anthropic` (or another provider), `pydantic`, `httpx`, `pytest`, `langgraph-checkpoint-sqlite`, `langfuse`." "Keep the model choice in config." "**Secrets** go in `.env`, never committed." |
| `outline.md` → "Stack", models | "a strong model for planner, synthesiser and verifier, and a cheap fast model for the workers. Take the current model names from the provider's documentation; don't hard-code outdated ones." |
| `outline.md` → "Stack", tracing | "Langfuse … using the LangChain callback handler, with one trace per run." |
| `outline.md` → "Layout" | `CLAUDE.md, PROGRESS.md, pyproject.toml, .env.example`, `docs/specs/`, `src/mediathek/` with `api.py`, `subtitles.py`, `state.py, nodes.py, graph.py, baseline.py, config.py`, `cli.py`, `evals/`, `tests/`, `notes/` |
| `outline.md` → "PROGRESS.md format" | the seven fields `mode`, `current step`, `last session`, `results so far`, `decisions`, `open questions`, `next` |
| `outline.md` → "Architecture", Limits | "at most 5 workers; at most 2 verifier loops; a token or cost budget per run; timeouts on HTTP calls." |
| `outline.md` → "Data source" | "a descriptive User-Agent without personal data"; cache in `data/cache/` |
| `CLAUDE.md` → "Conventions that already apply" | "Model calls and external APIs are faked or recorded in tests, never called live from the suite." "No secret, token or real user data is committed." "No new dependency arrives without a line in the intent's `plan.md` saying why." |
| `CLAUDE.md` → "Commands" | "§1 extends `verify` with the product's build, lint and tests, whatever the stack is. Keep it **one** command." |
| `CLAUDE.md` → "Architecture" | the five things §1 does: narrow `CORE_CODE`; fill in `docs/architecture.md` and narrow `BUDGETED`/`BUDGET_EXCLUDE`, then `npm run size:baseline -- --write`; name the live-check paths; name the "by meaning" paths; define `npm run setup:worktree` |
| `docs/architecture.md` | principles 1 and 2 are placeholders ("<§1: the folders holding the domain logic …>"); principle 4 "A rule, a number or a prompt has one home"; principle 12 "A new layer, boundary or exception goes in this file" |
| `REVIEW-POLICY.md` → "Live checks" | rule 1: "§1 adds the product's entry points, UI and integration adapters; until then this rule names nothing" |
| `REVIEW-POLICY.md` → "Tiers" | Reviewed "by meaning until §1 names the paths: model prompts and agent instructions the product ships, anything that sends text to a user or an external system without a human in between, credential handling, and storage or logging of users' personal data" |
| `scripts/intent-check-lib.mjs` | `export const CORE_CODE = [/^src\//];` with "§1 narrows CORE_CODE to the modules whose mistakes cost most" |
| `scripts/size-budget-lib.mjs` | `BUDGETED` covers many languages and folders; "§1 narrows BUDGETED to the stack's source files" |
| `scripts/spawn-intent.mjs` | `const SETUP_COMMAND = 'npm run setup:worktree --if-present';` |
| intent → owner's answers | keep both `PROGRESS.md` and `docs/specs/`; verify runs ruff, mypy strict and pytest; the skeleton wires Langfuse in, switched off when there are no keys |

## Behaviour

### The Python project

- **B1.** The project is a uv project. Its `pyproject.toml` names
  `mediathek` as a package from `src/mediathek/`, with
  `requires-python = ">=3.12,<3.13"`. A `.python-version` file says `3.12`,
  so `uv` provides the interpreter itself. Nothing is installed
  system-wide. `uv.lock` is committed.
- **B2.** The runtime dependencies are only the ones §1's own code imports:
  `pydantic`, `pydantic-settings`, `langfuse`, and whatever langfuse's
  LangChain callback needs to import. The dev dependencies are `ruff`,
  `mypy` and `pytest`. Each one has a line in `plan.md` saying why. The
  rest of the confirmed stack is recorded in `CLAUDE.md` and arrives with
  the intent that first imports it. Those are `langgraph`,
  `langchain-anthropic`, `httpx` and `langgraph-checkpoint-sqlite`.
- **B3.** `npm run setup:worktree` runs `uv sync --locked`. It is the command
  `npm run spawn` already calls.

### Configuration (`src/mediathek/config.py`)

- **B4.** `config.py` has one typed settings object that reads from
  environment variables and from a `.env` file in the working directory.
  An environment variable wins over `.env`. The project's own settings use
  the prefix `MEDIATHEK_`. Provider credentials keep the providers'
  standard names: `ANTHROPIC_API_KEY`, `LANGFUSE_PUBLIC_KEY`,
  `LANGFUSE_SECRET_KEY` and `LANGFUSE_HOST`.
- **B5.** The settings and their defaults:

  | Setting | Default |
  | --- | --- |
  | strong model (planner, synthesiser, verifier) | `claude-sonnet-5-5` (the owner's choice, 2026-12-07: "use sonnet 5.5 for the planner for now") |
  | cheap model (workers) | `claude-haiku-5-5` |
  | `max_workers` | `5` |
  | `max_verifier_loops` | `2` |
  | run token budget | `200000` |
  | HTTP timeout | `20` seconds |
  | HTTP User-Agent | `mediathek-assistant/<version> (research prototype)` |
  | cache directory | `data/cache` |

  `config.py` is the only place these values live (principle 4).
- **B6.** Settings are validated when they load. A non-positive limit, or
  `max_workers` above 5, raises an error that names the setting. So does
  `max_verifier_loops` above 2 or a non-positive timeout.
- **B7.** Credentials are optional when the settings load. A missing
  `ANTHROPIC_API_KEY` fails only where a model is called, which is not in
  §1. Credentials are secret types. Their `repr` and `str` never show the
  value, and nothing in the package logs or prints them. A credential that
  is empty or only whitespace counts as unset, so a `KEY=` line copied
  from `.env.example` leaves tracing off. *(Amended in round 1, by the
  owner's decision of 2026-12-07.)*

### Tracing (`src/mediathek/tracing.py`)

- **B8.** `tracing.py` has one function that the graph and the baseline
  will call. It returns the LangChain callbacks for one run.
  - If either Langfuse key is missing, tracing is off and it returns an
    empty list.
  - If both keys are set, it returns a list with one Langfuse LangChain
    callback handler, built from the settings.
- **B9.** Building the handler makes no network call when the run starts.
  If Langfuse can't be reached later, that never fails a run. The handler
  only logs a warning.

### The command line (`src/mediathek/cli.py`)

- **B10.** `uv run mediathek` is the entry point and has two subcommands:
  - `ask "<question>"` prints `not implemented yet: the assistant arrives
    with the later intents` to stderr and exits with code 2.
  - `config` prints the effective settings, one per line. Each credential
    shows as `set` or `unset`, never its value. Tracing shows as `on` or
    `off`, as B8 decides it.
- **B11.** Invalid settings (B6) make `mediathek config` print the
  validation error and exit with code 1. There is no stack trace.

### Layers and their check

- **B12.** The modules of `src/mediathek/` fall into four layers. A module
  imports only from its own layer or the layers below it. Every layer may
  import `config`, except the core.

  | Layer | Modules | May import |
  | --- | --- | --- |
  | core (pure) | `state`, `subtitles` | stdlib, `pydantic`, other core modules |
  | adapters (I/O) | `api`, `tracing`, `config` | the core, and I/O libraries (`httpx`, `langfuse`, `pydantic_settings`), plus `langchain_core` for the callback types `tracing` returns |
  | agents | `nodes`, `graph`, `baseline` | the core, the adapters, LangGraph and LangChain |
  | entry | `cli` | anything |

  The core never imports `httpx`, `langfuse`, `langchain*`, `langgraph*`,
  `anthropic` or `os.environ`-reading helpers. `langchain*` and
  `langgraph*` match by name prefix, so `langchain_openai` and
  `langgraph_sdk` are forbidden too. *(Amended in round 1, by the owner's
  decision of 2026-12-07: the prefix wording, and `langchain_core` in the
  adapters row.)*
- **B13.** An architecture test, `tests/test_architecture.py`, reads every
  module under `src/mediathek/` with `ast`. It fails when:
  - a module imports from a layer above its own;
  - a core module imports one of the libraries B12 forbids;
  - a module isn't in the layer table at all;
  - a core module reads the environment: `os.environ`, `os.getenv`,
    `os.putenv`, or `from os import environ, getenv`.

  Modules in subfolders are checked too. A module in a subfolder is
  listed through its subpackage: the table names the whole subpackage
  (`prompts`), and all its modules, `__init__` included, sit in that one
  layer. The table holds top-level names only. A dotted entry such as
  `prompts.planner` is rejected by the test, so a subpackage and a module
  inside it can't be listed in different layers. Any import of a
  subpackage module, whether `from mediathek.prompts import planner`,
  `from .writer import W` or `from ..graph import G`, resolves to that
  subpackage's layer. *(Amended in round 1, then narrowed in round 2 by the
  owner's decision of 2026-12-07: listing by subpackage only.)*

  So every new module has to be placed in the table, which lives once in
  the test. The test also proves its own rules fire, on a fixture of a
  forbidden import. Principles 1 and 2 thus become *Enforced*.
- **B14.** `docs/architecture.md` fills in principles 1 and 2 with B12's
  table, and marks them *Enforced* by `tests/test_architecture.py`.

### One verify command

- **B15.** `npm run verify` runs these steps in order and stops at the
  first that fails:
  1. the kit's tests;
  2. `uv run ruff check`;
  3. `uv run ruff format --check`;
  4. `uv run mypy` (strict, on `src/` and `tests/`);
  5. `uv run pytest`.

  Without `uv` on the PATH, verify fails with the shell's "not found"
  error. It does not skip the Python checks.
- **B16.** The ruff and mypy settings live in `pyproject.toml`, together
  with a ruff rule set that the plan names. From then on they are the "lint
  guardrails" that `REVIEW-POLICY.md` → Reviewed already lists.
- **B17.** The suite runs with no network and no credentials. Running it
  with `ANTHROPIC_API_KEY` and the `LANGFUSE_*` keys unset, or with them
  set to junk, changes no result. Tests set their environment explicitly,
  and they don't read the developer's `.env`.

### Kit bookkeeping

- **B18.** `CORE_CODE` in `scripts/intent-check-lib.mjs` is narrowed to:
  - `src/mediathek/state.py`, `subtitles.py`, `api.py`, `nodes.py`,
    `graph.py`, `baseline.py`;
  - `src/mediathek/prompts/**`.

  This is the agent logic, the handling of untrusted text, and the
  external-API citizen rules. `config.py`, `tracing.py` and `cli.py` are
  not core. The kit's own tests are updated wherever they assumed
  `src/**` is core.
- **B19.** `BUDGETED` in `scripts/size-budget-lib.mjs` is narrowed to
  `src/**/*.py` and the kit's `scripts/**/*.mjs`. `BUDGET_EXCLUDE` also
  excludes `.venv/`. `npm run size:baseline -- --write` is run, and
  `scripts/size-baseline.json` is committed with the result.
- **B20.** `REVIEW-POLICY.md` → "Live checks" rule 1 names the runtime
  paths: `src/mediathek/cli.py`, `api.py`, `tracing.py`, `graph.py`,
  `nodes.py` and `baseline.py`.
- **B21.** `REVIEW-POLICY.md` → Reviewed replaces "by meaning until §1
  names the paths" with paths:
  - prompts and agent instructions: `src/mediathek/prompts/**`, and the
    judge's rubric in `evals/judge.py`;
  - text sent to an external system without a human in between:
    `src/mediathek/api.py` (queries to MediathekViewWeb) and
    `src/mediathek/tracing.py` (questions and answers to Langfuse);
  - credential handling: `src/mediathek/config.py`, `.env.example`;
  - personal data: none is stored. A change that starts storing personal
    data is Reviewed, and adds its paths here.

  The "by meaning" clause stays as a backstop for anything the paths miss.
- **B22.** `CLAUDE.md`:
  - "Project overview" states the confirmed stack.
  - "Commands" lists `npm run setup:worktree` and `uv run mediathek`.
  - "Architecture" gives the module map (B12), the pure/I/O boundary, and
    the rule that prompts live in `src/mediathek/prompts/`. It also adds a
    line telling every session to read `outline.md` and `PROGRESS.md`
    first.
  - The "Until §1 merges …" sentences are removed. `OVERVIEW.md`'s snapshot
    and "Next" are updated the same way.
- **B23.** `.gitignore` adds:
  - `.env`, `.venv/`, `data/`;
  - `__pycache__/`, `.pytest_cache/`, `.mypy_cache/`, `.ruff_cache/`.

  `.env.example` lists every setting from B4 and B5, with placeholder
  values and a one-line comment each.

### `PROGRESS.md` and `docs/specs/`, next to the kit

- **B24.** `PROGRESS.md` at the repository root uses `outline.md`'s seven
  fields. It holds only what the kit has no place for: the working mode,
  the outline step the work is on (`current step: 1.1 (§2)`, the outline's
  session and sub-step with the intent id), what the last session did,
  measured results, design decisions and their reasons, open questions,
  and the next step. It never holds an intent's status or gates, which
  stay in `metadata.yml` and `npm run queue`. Its first version records
  `mode: SDLC (default)`, `results so far: none yet` and `next: 1.1 api.py`.
- **B25.** `docs/specs/README.md` is an index, not a second copy. It lists
  each outline step (1.1, 1.2, …, 3.5) with a link to the spec or intent of
  the § that builds it, or "not started". A spec's text lives only in
  `intents/<id>-*/spec.md`. `docs/specs/` holds nothing else. Everything
  the outline expects to find in `docs/specs/<step>.md` is reached through
  this index.

## Interpretations

- **"Confirmed by §1" (`OVERVIEW.md`) and the dependency rule
  (`CLAUDE.md`).** Read together, §1 *confirms* the whole stack in writing
  but *installs* only what its code imports (B2). The reason: a dependency
  with no import can't be justified "in the plan, saying why" in the way
  that rule means. Code comment site: the dependency list in
  `pyproject.toml`.
- **"Keep both" (the owner's answer) against principle 4, "one source of
  truth".** `docs/specs/` is kept as the place the outline points to, but
  as an index into the kit's spec files (B25). `PROGRESS.md` is kept, but
  without status or gates (B24). Comment site: the header of
  `docs/specs/README.md` and the top of `PROGRESS.md`.
- **"Don't hard-code outdated [model names]" (`outline.md`).** The defaults
  in B5 are current model IDs, Claude 5 family, as of 2026-12. They live
  in `config.py` only and can be overridden by `MEDIATHEK_*` variables.
  That is "in config", not hard-coded in a node. Comment site: the two
  model fields.
- **"Integration adapters" (`REVIEW-POLICY.md` rule 1).** `tracing.py`
  counts as one, because it sends data to Langfuse. Comment site: none.
  This one is written down in `REVIEW-POLICY.md` itself.
- **Live-check and core paths for modules that don't exist yet.** B18, B20
  and B21 name files that later intents create, so the first intent to
  create each one meets the rule. Comment site: next to `CORE_CODE`.

## Acceptance criteria

- **AC1** (B1, B3, B15). On a fresh clone, `npm run setup:worktree` and
  then `npm run verify` pass, and verify ran the five steps of B15.
  Proof: the coordinator's re-check in a spawned worktree; the review
  quotes the output.
- **AC2** (B15). Each Python step fails verify when it is red. Proof:
  mutation during review, one at a time:
  - a lint error;
  - an unformatted line;
  - a type error;
  - a failing test.
- **AC3** (B4, B5). With no environment, the settings equal B5's defaults.
  With `MEDIATHEK_MAX_WORKERS=3` set both in the environment and in a
  temporary `.env` to another value, the environment wins. Proof:
  `tests/test_config.py`.
- **AC4** (B6). Each invalid value raises an error that names the setting:
  - `max_workers` 0 or 6;
  - `max_verifier_loops` 3;
  - a timeout of 0;
  - a budget of −1.

  Proof: `tests/test_config.py`, parametrised.
- **AC5** (B7, B10). A secret's `repr`/`str` and `mediathek config` don't
  contain the secret's value. `mediathek config` shows it as `set`. Proof:
  `tests/test_config.py` and `tests/test_cli.py`.
- **AC6** (B8). The tracing callbacks are:
  - an empty list with no keys, or with one key only;
  - one handler with both keys, built with the configured host.

  Proof: `tests/test_tracing.py`. The handler class is replaced by a fake,
  so no Langfuse client is created and there is no network.
- **AC7** (B10, B11). For `mediathek ask "x"`, the test checks stderr and
  exit code 2. For `mediathek config`, it checks the tracing `off` line.
  With an invalid setting, it checks exit code 1 and no traceback. Proof:
  `tests/test_cli.py`, calling the entry function in-process.
- **AC8** (B12, B13). The architecture test passes on the tree. It fails on
  each of these:
  - a core module importing `httpx`;
  - an adapter importing an agent module;
  - an unlisted module.

  Proof: `tests/test_architecture.py`, against fixture sources.
- **AC9** (B17). The suite gives the same results with junk credentials in
  the environment and a `.env` present in the working directory. Proof: the
  coordinator's re-check runs pytest with junk `ANTHROPIC_API_KEY` and
  `LANGFUSE_*` keys set.
- **AC10** (B18, B19). `npm run test:kit` passes with the narrowed
  `CORE_CODE` and `BUDGETED`. New kit test cases show three things:
  - `src/mediathek/cli.py` is not core and `src/mediathek/graph.py` is;
  - `src/mediathek/x.py` is budgeted;
  - `.venv/x.py` is not.

  Proof: `scripts/intent-check-lib.test.mjs` and
  `scripts/size-budget-lib.test.mjs`.
- **AC11** (B14, B20–B25). The documents say what B14 and B20–B25 require.
  Proof: the review's reading pass, against this spec's B-list.
- **AC12** (B23). `git check-ignore .env .venv data/cache/x` names all
  three paths, and `.env.example` contains no value that looks like a key.
  Proof: the review runs the command and reads the file.
- **AC13** (live check, owner). On the owner's machine:
  - `uv run mediathek config` shows tracing `off` with no keys.
  - With the owner's real Langfuse keys in `.env`, it shows `on` and the
    keys as `set`, never their values.
  - `uv run mediathek ask "Hitzewelle"` prints the not-implemented line.

  Proof: the owner's live check (REVIEW-POLICY rule 1: `cli.py` and
  `tracing.py`).

## Non-functional

- **Boundaries:**
  - Configuration lives in `config.py`.
  - Tracing wiring lives in `tracing.py`.
  - Process wiring lives in `cli.py`.
  - There is no domain logic yet.
  - The layer rule is B12, enforced by B13.
- **Data:**
  - No personal data.
  - `.env` holds the owner's own credentials. It is gitignored and never
    printed.
  - `data/` is gitignored ahead of the cache that §2+ writes.
- **Model use:** none in §1. No prompt and no model call. B7 makes a missing
  key fail only where a model is first called.
- **Autonomy:**
  - The implementer builds on `feat/1-stack-and-skeleton`.
  - Nothing reaches an external system from the suite.
  - The only outbound path the code has is Langfuse, which is off without
    keys.

## Out of scope

- The MediathekViewWeb client, subtitles, state, nodes, graph, baseline and
  evals. Those are the outline's steps 1.1 onward, each its own intent.
- Installing `langgraph`, `langchain-anthropic`, `httpx` and
  `langgraph-checkpoint-sqlite` (B2).
- A Langfuse server or account, and CI.
- One trace per run. That needs a run, and the graph and baseline intents
  will use B8's callbacks.
- A model factory module, which comes with the first model call.

## Assumptions I made

- **The strong model's default is Sonnet 5.5, `claude-sonnet-5-5`.** You
  said "use sonnet 5.5 for the planner for now" when you accepted the spec.
  I applied that to the whole strong role (planner, synthesiser, verifier),
  because B5 has one setting for the role and the spec has no setting per
  node. Opus 5.5 is one environment variable away. The workers keep Haiku
  5.5, `claude-haiku-5-5`.
- **The run budget is in tokens (200000), not money.** Token counts come
  straight from the API, but a money figure needs a price table that would
  drift. A cost tally can come with the graph intent.
- **I didn't ask how "keep both" works out (B24, B25).** I decided it so
  the run needn't stop twice: `docs/specs/` is an index, and `PROGRESS.md`
  holds no status. If you want full spec files in `docs/specs/`, say so
  before accepting. Bear in mind they would duplicate `spec.md`, and
  `check:intent` needs `spec.md` in the intent folder.
- **The layer table (B12) is the outline's flat layout,** with no
  sub-packages. Prompts get their own folder, `src/mediathek/prompts/`, so
  B21 and principle 4 have one path to point at.
- **The architecture check is a pytest test using `ast`,** not
  import-linter. That adds no dependency.
- **The `ask` exit code is 2 and the invalid-config exit code is 1.** Both
  are arbitrary but distinct.
- **`pydantic-settings` is a dependency.** It gives typed `.env` loading
  and secret types, rather than hand-rolling them on `python-dotenv`.
- **The User-Agent string has no contact address.** "Without personal
  data" rules out an e-mail address. The API intent can revisit whether a
  project URL belongs there.
