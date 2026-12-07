<!-- generated-by: mediathek-assistant/intent@0.3.0 -->
# §1 — Stack and skeleton

**Type:** feature
**Originator:** me (owner)
**Source:** `OVERVIEW.md` → "Next"; `outline.md` → "Stack", "Layout"

## Problem

The repository holds only the SDLC kit. There is no product code, so no
intent can be built yet. `CLAUDE.md` says: "The product's stack and
architecture are **§1's decision** … Until §1 merges, there is no product
code, and no section below describes any."

Several things wait on that decision:

- `npm run verify` checks only the kit (`"verify": "npm run test:kit"`), so
  it would say nothing about Python code.
- `CORE_CODE` and the size budget are still language-neutral
  (`scripts/intent-check-lib.mjs`: "The stack is not chosen yet (§1 decides
  it), so these are deliberately language-neutral").
- `docs/architecture.md` principles 1 and 2 are placeholders.
- `REVIEW-POLICY.md` → "Live checks", rule 1 "names nothing" until §1 adds
  the product's runtime paths. The Reviewed tier's "by meaning" list has no
  paths either.
- A fresh worktree has no way to install Python dependencies.

`outline.md` has a working way for each session: a `PROGRESS.md` read at the
start, and specs in `docs/specs/`. Nothing in the repository holds that yet.

## Outcome

- **Stack confirmed.** The stack is Python 3.12 with uv, `langgraph`,
  `langchain-anthropic`, `pydantic`, `httpx`, `pytest`,
  `langgraph-checkpoint-sqlite` and `langfuse` (`outline.md` → "Stack").
  It is recorded in `CLAUDE.md` and `OVERVIEW.md`.
- **Skeleton in place.** It follows `outline.md` → "Layout":
  - a `pyproject.toml` and `uv.lock`;
  - a `src/mediathek/` package with `config.py` (settings from `.env`:
    model names per role, run budgets) and a `cli.py` entry point that says
    "not implemented yet";
  - a tracing helper that attaches the Langfuse LangChain callback, and
    does nothing when no Langfuse keys are set;
  - `.env.example` with no real values, and `.env` gitignored;
  - `tests/` with tests for config and tracing that need no network and no
    keys.
- **One check covers everything.** `npm run verify` runs, in order:
  - the kit's tests;
  - `ruff check` and `ruff format --check`;
  - `mypy --strict` on `src/`;
  - `pytest`.

  All of it runs through `uv run`. It passes on a fresh clone after
  `npm run setup:worktree` (which runs `uv sync`), and fails if any of these
  steps fails.
- **Kit bookkeeping done:**
  - `CLAUDE.md` → "Architecture" has the module map;
  - `docs/architecture.md` names the layers, and says how principles 1 and
    2 are enforced or judged;
  - `CORE_CODE`, `BUDGETED` and `BUDGET_EXCLUDE` are narrowed to the Python
    sources, and the size baseline is rewritten;
  - `REVIEW-POLICY.md` names the paths that owe a live check, and the paths
    behind the Reviewed tier's "by meaning" list;
  - `PROGRESS.md` exists in `outline.md`'s format, and `docs/specs/` exists.

## Constraints

- **The suite makes no network calls.** "Model calls and external APIs are
  faked or recorded in tests, never called live from the suite"
  (`CLAUDE.md`). Neither verify nor the tests may need an API key or a
  running Langfuse.
- **No secrets are committed.** `.env` stays out of git, and
  `.env.example` has placeholders only. The User-Agent and the config
  defaults hold no personal data.
- **No product behaviour yet.** There is no MediathekViewWeb client, no
  graph and no baseline. Those are the outline's Session 1–3 steps, each
  its own intent. Every dependency added gets a line in `plan.md` saying why
  (`CLAUDE.md` → "Conventions").
- **Models.** Model names come from config, are taken from the provider's
  current documentation, and are not hard-coded in code
  (`outline.md` → "Stack").
- **Python 3.12 has to come from uv.** The machine has Python 3.14 and no
  3.12, and `uv` 0.13.10 is installed. `uv python install` or
  `requires-python` provides 3.12. Nothing is installed system-wide.
- **Keep one verify command** (`CLAUDE.md` → "Commands").
- **What the agent may do.** It builds on its own branch. Gates, merge and
  push stay with the owner.
- **Out of scope:**
  - a Langfuse server (self-hosted or cloud account);
  - CI;
  - eval files.

## Type-specific questions

### Feature
- **Users:**
  - the owner, who will demo the prototype and explain it;
  - the implementer and reviewer agents that build the later intents on
    this skeleton.
- **What exists today:**
  - the SDLC kit;
  - `outline.md`, the handover brief.

  There is no Python code.
- **Open design questions** (for `spec.md` to settle):
  1. **`PROGRESS.md` and `docs/specs/` next to the kit.** The owner chose to
     keep both. The spec decides:
     - what `PROGRESS.md` holds that the queue and `metadata.yml` don't
       already hold (mode, results so far, decisions, open questions), so
       that no status is kept in two places (`docs/architecture.md`,
       principle 4);
     - whether `docs/specs/<step>.md` is a copy of, a link to, or replaced
       by `intents/<id>-*/spec.md`.
  2. **Layers in `src/mediathek/`.** Which modules are pure, for example
     `subtitles.py` parsing and the state models. Which are I/O: `api.py`,
     model calls, tracing, the checkpointer. Which import rule enforces the
     boundary: a ruff rule, an import-linter contract, or a test.
  3. **What `CORE_CODE` names.** Likely `state.py`, `nodes.py`, `graph.py`
     and the verifier logic, once they exist.
  4. **Which paths owe a live check.** Likely `cli.py`, `api.py`,
     `graph.py`, `baseline.py` and the tracing helper.
  5. **Which paths count as Reviewed by meaning.** Prompts, config and
     credential handling. This prototype has no end-user personal data.
  6. **The config shape.** pydantic-settings or plain Pydantic plus
     `python-dotenv`. The names of the model roles: strong (planner,
     synthesiser, verifier) and cheap (workers).
  7. **How verify calls uv.** One `npm run verify:py` script chained after
     `test:kit`, or a Python task runner. And what happens when `uv` is
     missing: fail loudly or skip.

## Assumptions I made

- **§1 is this intent's id.** `npm run queue -- --next-id` printed `2`,
  because the `OVERVIEW.md` snapshot already says "confirmed by §1". The kit
  itself reserves §1 for the stack (`intents/README.md`: "§1 is the stack
  decision"). Nothing else uses id 1.
- **The type is feature,** because it carries design questions: the
  layers, the config shape and the process files.
- **This intent includes the tracing helper,** because you chose "Also wire
  Langfuse". It is built and tested off (no keys). Seeing a trace in a real
  Langfuse waits until the baseline exists.
- **ruff, mypy strict and pytest** are the checks, per your answer. They
  are dev dependencies, so they also need their line in `plan.md`.
- **`langgraph-checkpoint-sqlite` is in the confirmed stack**
  (`outline.md` lists it). The plan adds it only when the checkpointer
  intent needs it.
- **The review tier is raised to `reviewed`.** The change touches
  `scripts/intent-check-lib.mjs` and `REVIEW-POLICY.md` (both Reviewed by
  path), and credential handling (`.env`) is Reviewed by meaning.
- **`outline.md` stays as it is,** apart from what the spec decides for
  question 1.
