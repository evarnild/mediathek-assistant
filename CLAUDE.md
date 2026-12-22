# CLAUDE.md

This file provides guidance to Claude Code (claude.ai/code) when working with
code in this repository.

## Project overview

mediathek-assistant: A multi-agent LangGraph prototype that answers editorial research questions about public-broadcaster Mediathek content with a sourced overview, measured against a single-agent baseline.

The repository holds the AI-native SDLC kit (from ai-sdlc-kit, first built
for heraklios) and the Python product under `src/mediathek/`. The confirmed
stack is Python 3.12 with uv, LangGraph, langchain-anthropic, Pydantic,
httpx, pytest, langgraph-checkpoint-sqlite and Langfuse. `pyproject.toml`
installs only what the code already imports (today pydantic,
pydantic-settings, langfuse, langchain-core, httpx, langchain-anthropic, pyyaml, langgraph; dev: ruff, mypy, pytest, types-pyyaml). The
rest arrives with the intent that first imports it.

**Every session starts by reading `OUTLINE.md` and `PROGRESS.md`.**

## Commands

```
npm run setup:worktree  # uv sync --locked: the Python environment (spawn runs it in a new worktree)
npm run verify        # THE check before a change is done: kit tests, ruff check, ruff format --check, mypy, pytest
uv run mediathek ask "<question>"   # the CLI: ask answers with the single-agent baseline, plan shows the planner's search briefs, research adds one parallel search worker per brief with its condensed result, subtitle readers and a sourced answer (all need ANTHROPIC_API_KEY, and all print the run's cost); uv run mediathek config shows the settings
npm run check:intent  # does this branch's change match its intent? (intents/README.md)
npm run size:baseline  # measure the size budget; --write rewrites scripts/size-baseline.json (a shrinking change runs it)
npm run sdlc:scan     # the evidence behind docs/sdlc-grid.md
npm run whoami        # who this clone is: <handle>@<computer> (maintainers.yml + git config mediathek-assistant.computer); -- --hash prints this clone's line to add
npm run queue         # the intent queue, generated from metadata.yml (--next-id, --json); nobody edits it
npm run inbox         # everything that waits on a maintainer, ranked, with the words that move it (--json)
npm run hold -- <id>  # take an intent over (its holder, on main and on its branch); -- --check only reports (intents/README.md, "The holder")
npm run push-branch -- <id>  # push the intent's own branch to origin: never forced, never main, never another branch; the one push an agent may make
npm run spawn -- <id> # parallel session for an intent (see "Parallel sessions")
npm run sessions      # what every worktree/session is doing (--json for data, --log for the event tail)
npm run deliver -- <id>  # merge a reviewed intent, bookkeep, push, remove worktree and branch (the /deliver skill)
npm run test:kit      # node --test over scripts/*.test.mjs
```

The kit needs Node ≥ 22 and nothing else: no `npm install`. The Python side
needs `uv` on the PATH (it provides Python 3.12 itself). `verify` stays
**one** command; without `uv` it fails rather than skipping the Python steps.

## How work flows

`sdlc.md` is the step-by-step version for the owner: intent → spec → plan →
build → review → merge, and what each type requires. If it disagrees with the
rules below or with `intents/README.md` and `REVIEW-POLICY.md`, those win.

- The queue is generated, never hand-kept: `npm run queue` lists every
  intent with its status (from its branch while unmerged, else `main`).
  `OVERVIEW.md` is the short, owner-edited snapshot. Each work item's detail
  lives in `intents/<id>-<slug>/`: intent, spec (features), plan, review
  report, metadata. Read `intents/README.md` for the types, the gates and
  branch naming (`feat/2-…`, `fix/2-…`).
- No code before the plan's gate is recorded in `metadata.yml`.
- `/intent` drafts an intent, `/spec` a feature's spec, `/build-plan` a
  plan, `/review` runs `REVIEW-POLICY.md` and writes `review.md`,
  `/live-check` runs an owed live check with a fresh agent, `/grid`
  refreshes `docs/sdlc-grid.md`, `/spawn` and `/sessions` run parallel work
  (below), `/konmari <id>` tidies a reviewed change before the live check,
  `/drain` (coordinator only) runs `/auto`'s steps for every intent that can
  move, and `/deliver <id>` merges a reviewed intent when a maintainer asks
  (`REVIEW-POLICY.md` → "Merging").
- The `mediathek-assistant-implementer` agent builds an approved plan, and the
  `mediathek-assistant-reviewer` agent does the adversarial passes for `/review`, and the
  `mediathek-assistant-live-checker` agent runs an owed live check.
- `/auto <id>` (coordinator only) carries one accepted intent through the
  steps above: spec (a feature stops once, for the maintainer's `spec_accepted`),
  plan, spawn, implement, review, and rework, for at most three review
  rounds. The maintainer's `/auto <id>` is a request to record that intent's
  `plan_approved` and nothing else (`intents/README.md` → "Who edits what").
  It stops for the maintainer's questions, a "Needs decision:" finding, an
  `escalate` verdict whose report says `diff-read: needed` (the maintainer reads
  the diff; the next `/auto <id>` goes on), a spec or plan amendment, running out of rounds, the live check, a
  CRITICAL finding, any red it cannot trace, a re-check mismatch or a live check mismatch, a plan that exists unapproved, an open `blocked_by`
  blocker or a broken record (before it spawns), a ship dry-run that
  is blocked, a worktree held by another session, a fourth open session or an
  agent error, and ends at "ready:
  `/deliver <id>`"; it never ships, and never records `spec_accepted` or
  `live_checked` without the maintainer's yes; the `/auto` authorisation covers neither. A stop shows in `npm run sessions` as `auto · r<n> · <reason>`.
  A maintainer's `/drain` (or `/drain <id> …`) message is the same request for each intent whose `intent_accepted` is recorded and which is not merged at that message (narrowed to the ids the message names, if any): `auto_authorized` and `plan_approved`, that run only, recorded as `# <who>: "<the message>"`. An intent accepted later needs a new `/drain`. `/drain` (`.claude/skills/drain/SKILL.md`, coordinator only) runs `/auto`'s steps for every intent that can move, at most three runs and one heavy step at a time, and ends with `npm run inbox`: every stop that waits on a maintainer, with the words that move it. It leaves out an intent another person holds.
- An agent records a gate (`metadata.yml`) only on a maintainer's request in
  the current conversation, as `YYYY-MM-DDTHH:MMZ by-agent <handle>@<computer>`
  (the person is `npm run whoami`, never taken from a message); a subagent never
  does (`intents/README.md` → "Who edits what"). Old `YYYY-MM-DD` and
  `YYYY-MM-DD by-agent` values stay valid. Each intent has a `holder:` on
  `main`; `/spawn` and `/auto` refuse one another person holds (`npm run hold`).
- Merges into `main` are local. An agent merges, pushes, deletes a branch
  or removes a worktree only when a maintainer explicitly asks for that action
  in the current conversation, never on its own initiative, and only after
  the preconditions in `REVIEW-POLICY.md` → "Merging". One exception:
  an agent may push the intent's own branch through `npm run push-branch -- <id>`
  (never forced, never `main`, never another branch, never a raw `git push`).
  Three callers push, nobody else: `npm run spawn` once the worktree exists; the
  coordinator after each commit it makes on an intent branch (`/auto`'s run
  start, round starts, `review.md`, stops and the ship stop; `/review`'s and
  `/live-check`'s commits; the end of `/konmari`); and the implementer after
  each `## Progress` commit and its `in-review` commit. The reviewer, live
  checker and KonMari agents push nothing. A `rejected` or `refused` push stops
  the caller; `origin not reached` and `skipped` (no remote named `origin`) do
  not.
- **Never `git checkout` a branch in the main checkout.** It belongs to the
  coordinator session. Implementers and reviewers work in their own
  worktrees.
- A change owes a **live check** when `REVIEW-POLICY.md` → "Live checks"
  says so. A fresh `mediathek-assistant-live-checker` agent runs the steps
  (`/live-check <id>`, which `/auto` calls) and records evidence on a private
  page; a maintainer approves it. `live_checked: <stamp>` means "I read the
  live-check result, did the owner-only steps, and approve it", and is
  recorded, by that maintainer or by an agent on their request, before the
  merge. The agent's run is the check's evidence; the maintainer's approval
  is the gate.

## Parallel sessions

Several intents can run at once, each in its own worktree with its own
Claude Code session. One session, in the main checkout, is the
**coordinator**.

```
npm run spawn -- <id>           # worktree ../mediathek-assistant-wt/<id>-<slug> on the intent's branch,
                                # npm run setup:worktree if defined, port 5200+(id mod 100), CLAUDE.local.md brief
npm run spawn -- <id> --remove  # after merge; refuses if unmerged, dirty or holding a link
npm run sessions                # every worktree: status, gates, ±main, dirty, session state
npm run sessions -- --log 30    # the raw event tail
```

- **State lives in three places, each with one owner.** Intent status and
  gates are in `metadata.yml` on the intent's branch; `npm run sessions`
  reads it from each worktree. Git facts (ahead/behind, uncommitted files)
  come from git. What each session is doing is in
  `.git/mediathek-assistant-sessions.jsonl`, written by the hooks in
  `.claude/settings.json` on start, prompt, turn end, notification and end.
  That file is never committed, and no agent writes to it by hand. It holds
  **no prompt text**: a prompt is logged by its length only. Events are
  filed under the session's project directory, so a session that `cd`s into
  another worktree still shows as itself. A permission prompt or question
  shows as `needs you`. Claude Code's idle "waiting for your input"
  reminder shows as `idle`, but never hides a prompt still waiting on you:
  only your next prompt, the turn ending or the session ending clears it.
- **Branches are pushed while in progress.** An intent's own branch is on
  `origin` after spawn and after each coordinator write and implementer phase
  (`npm run push-branch -- <id>`, above). `npm run queue` and `npm run sessions`
  run `git fetch --prune origin` first (15 s cap; `--no-fetch` skips) and read
  `origin/<b>` beside the local branch: each intent shows its holder, `here` or
  `elsewhere`, and `unpushed`, `behind origin`, `diverged` or `stale`; the other
  computer's intents appear as `elsewhere` rows with no session detail. `/spawn`,
  `/auto` and `push-branch` refuse an intent held
  elsewhere (`npm run hold -- <id>` takes it over, through the branch).
  `npm run deliver` also deletes `origin/<b>`.
- **Only the coordinator** runs `/spawn`, `/sessions`, `/review`,
  `/live-check`, `/auto` and `/drain`, and sends "main moved, rebase" notices. A maintainer merges (or
  asks the coordinator to, per "Merging"), one branch at a time, running
  `npm run verify` on `main` after each merge.
- **A spawned session** works only on its branch and its intent. Its
  `CLAUDE.local.md` (gitignored, written by spawn) says which intent, branch
  and port it has. It never edits the queue (it is generated), never
  merges, and sets `status: in-review` when done.
- **`/spawn` launches the implementer itself** when `metadata.yml` already
  records the gate the type needs (`plan_approved` for feature/fix/refactor,
  `intent_accepted` for adjustment/experiment): a background
  `mediathek-assistant-implementer` agent working in the worktree. With a gate missing
  it hands over instead. On completion the coordinator reports and offers
  `/review`; outside an `/auto <id>` run (`.claude/skills/auto/SKILL.md`) it
  never runs it unprompted, and it never records a gate or merges.
- **A launched implementer is not a session in `npm run sessions`.** Hooks
  run per session and file events under `CLAUDE_PROJECT_DIR`, so the
  implementer files none under the worktree (its row shows `no events`) and
  the coordinator's row reflects only the coordinator's own session.
  Progress shows in the worktree's `status`, `dirty` and `ahead` columns
  (the implementer commits early), and `in-review` means it finished.
- Who the maintainers are is `maintainers.yml`; this clone's person is
  `npm run whoami`. Keep it to about three intent sessions (or launched implementers) at
  once. Merges and reviews are serial, so more sessions mostly add rebases.
- Spawned worktrees live outside the repo on purpose, so the project's
  tools never pick up a nested checkout. Each worktree installs its own
  dependencies: `npm run setup:worktree` (`uv sync --locked`) installs them, and
  spawn runs it.

## Architecture

The principles, how each is checked and the recorded exceptions are in
`docs/architecture.md`; this section is the module map.

Python package `src/mediathek/`, in four layers (a module imports only its own
layer or below; `tests/test_architecture.py` holds the table and enforces it,
and a new module must be added to it):

| Layer | Modules | Job |
| --- | --- | --- |
| core (pure) | `state`, `subtitles`, `search`, `answering`, `spend`, `run_stats` | typed state, subtitle parsing, the MediathekViewWeb query, hit and result models, request building, response parsing and cache key, and the reading list, quote check and model-free answers, the spend tally, lines and cost, and each command's run stats; no I/O, no model or HTTP library, no `config` |
| adapters (I/O) | `api`, `tracing`, `config`, `evalset` | MediathekViewWeb client (HTTP, disk cache, one request per second, retries), Langfuse callbacks, the one typed `Settings`, the eval question set loader; I/O libraries `httpx`, `langfuse`, `langchain_core` (callback types for tracing), `pydantic_settings`, `yaml` |
| agents | `nodes`, `synthesis`, `graph`, `baseline` | the multi-agent graph and the single-agent baseline |
| entry | `cli` | the `mediathek` command; wires and presents only |

Today only `config`, `tracing`, `search`, `api`, `subtitles`, `state`, `baseline`, `evalset`, `nodes`, `answering`, `synthesis`, `graph`, `spend`, `run_stats` and `cli` exist; the rest arrive with the
outline's steps.

- **Pure vs I/O.** Logic that can be a pure function lives in the core and is
  tested without I/O. Model calls, HTTP, Langfuse and the filesystem sit in
  adapters. Tests fake or record them; nothing in the suite touches the
  network.
- **One home per value.** Every limit, model name and credential lives in
  `config.py` (`MEDIATHEK_*` variables, provider keys under their own names,
  `.env` gitignored, `.env.example` documents them). Prompts live only in
  `src/mediathek/prompts/`.
- **Tracing** is `tracing.run_callbacks(settings)`: no callbacks unless both
  Langfuse keys are set. `tracing_enabled` is the one rule for that. Its
  `ReadableRuns` mixin shapes what a span carries, and `trace_problem` says when a
  trace could not be sent.
- **Tests** isolate the environment (`tests/conftest.py`): no developer
  `.env` or key reaches them.
- **Kit bookkeeping.** `CORE_CODE` (`scripts/intent-check-lib.mjs`) is
  `state, subtitles, search, answering, api, nodes, graph, baseline, synthesis, spend, run_stats` and `prompts/`. The size
  budget covers `src/**/*.py` and `scripts/**/*.mjs`. Runtime paths that owe
  a live check, and the Reviewed-tier paths, are in `REVIEW-POLICY.md`.
- `PROGRESS.md` holds the working notes the kit has no place for;
  `docs/specs/README.md` indexes the specs, which live in
  `intents/<id>-*/spec.md`.

## Conventions that already apply

- Model calls and external APIs are faked or recorded in tests, never called
  live from the suite.
- No secret, token or real user data is committed, including in fixtures
  and logs.
- No new dependency arrives without a line in the intent's `plan.md` saying
  why.
