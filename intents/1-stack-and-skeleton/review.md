<!-- generated-by: mediathek-assistant/review@0.3.0 -->
# §1 review: Confirm the Python/LangGraph stack and build the project skeleton

verdict: rework
tier: reviewed
reviewed-commit: d12e8244fd06bab777a98dbdfaf539484baa9279
round: 1
sampled: no
run: auto
live-check: owed

**Bottom line:** the skeleton works and most of the spec is met. Verify is
green on the worktree and on a fresh clone, and AC2 holds: each of the four
injected faults made `npm run verify` exit 1. The verdict is still rework,
for three reasons:

- the architecture test misses the `langchain*` / `langgraph*` subpackages
  that spec B12 forbids in the core;
- four of the six `CORE_CODE` modules can be deleted with every kit test
  still green;
- `README.md` is stale, and `OVERVIEW.md` was not updated, as B22 requires.

Several findings are "Needs decision", so the auto run stops for the owner.

**Tier, and what set it:** Reviewed. The path table puts these files at
Reviewed: `REVIEW-POLICY.md`, `scripts/intent-check-lib.mjs`,
`src/mediathek/config.py`, `.env.example` and `src/mediathek/tracing.py`.
`metadata.yml` (`review_tier: reviewed`) confirms it, and so do the two HIGH
findings.

## Passes

| # | Pass | Result |
| --- | --- | --- |
| 1 | Intent and plan match | findings (3): `OVERVIEW.md` not edited (B22 / subtask 7); unplanned blank-credential validator; unplanned `populate_by_name=True` |
| 2 | Type check | pass (PASS) |
| 3 | Behaviour against the spec | findings (3): B12/B13 prefix rule; B13 nested modules; B22 OVERVIEW. AC1–AC12 otherwise met |
| 4 | Tests prove the behaviour | findings (4): survivors K4–K7, P3, P4, P24 and C11 (A3 is dead code) |
| 5 | Conventions | pass |
| 6 | Numbers in prose | pass |
| 7 | Documentation | findings (2): `README.md` stale; `REVIEW-POLICY.md:45` stale |
| 8 | Guardrails and hygiene | pass |
| 9 | Repository-specific footguns | pass (the list is empty) |
| 10 | Architecture | findings (1): the adapters row doesn't list `langchain_core`, which `tracing` imports |

**What was checked for each acceptance criterion:**

- **AC1:** a fresh clone, then `npm run setup:worktree` (exit 0) and
  `npm run verify` (exit 0), with all five steps.
- **AC2:** four injected faults (table below).
- **AC3 to AC7:** read the code and tests, and mutation-checked them.
- **AC8:** the checker passes on the tree and fails on the three named
  fixtures, but see the prefix finding.
- **AC9:** junk credentials and a junk `.env` gave 38 passed.
- **AC10:** the new cases exist and pass, but four modules are unpinned.
- **AC11:** see the documentation findings.
- **AC12:** `git check-ignore -v` names all three paths (`.gitignore:15-17`),
  and `.env.example` has no uncommented values.

## Type check

```
> mediathek-assistant@0.0.0 check:intent
> node scripts/check-intent.mjs

type-check: PASS (intent 1, feature)
  note:  27 file(s), 1817 line(s) changed outside intents/.
exit: 0
```

## Findings

1. **HIGH** `tests/test_architecture.py:31-42,98`: the core's
   forbidden-library check matches exact top-level names only.
   - `check_imports("state", …)` returns `[]` for each of
     `import langchain_openai`, `import langchain_community` and
     `from langgraph_sdk import x`.
   - B12 and `docs/architecture.md` say the core never imports
     `langchain*` / `langgraph*`, and mark that *Enforced*.
   - **Needs rework:** match `langchain` and `langgraph` by prefix, and add
     fixture cases such as `("state", "import langchain_openai\n")` and
     `("subtitles", "from langgraph_sdk import x\n")` to
     `test_checker_flags_violations`.
2. **HIGH** `scripts/intent-check-lib.test.mjs` ("knows which mediathek
   modules are core code"): four of B18's six core modules are unproven.
   - Mutants K4 (drop `state`), K5 (`subtitles`), K6 (`api`) and K7
     (`baseline`) each survive the full kit suite.
   - **Needs rework:** loop the test over all six modules (`state`,
     `subtitles`, `api`, `nodes`, `graph`, `baseline`) plus `prompts/…`,
     each expected to be core.
3. **MEDIUM** `OVERVIEW.md:16-26`: B22 and plan subtask 7 require the
   Snapshot and Next to be rewritten.
   - They still say "There is no product code yet … confirmed by §1" and
     "Start it with `/intent --feature`".
   - The implementer was right not to edit them:
     `.claude/agents/mediathek-assistant-implementer.md:33` forbids it, and
     `OVERVIEW.md` calls itself owner-edited.
   - **Needs decision:** either the owner edits `OVERVIEW.md` on the branch
     (or asks the coordinator to) before the merge, or B22 and subtask 7
     drop the `OVERVIEW.md` line.
4. **MEDIUM** `README.md:7-8,18` is stale.
   - It still says "So far the repository holds only the process kit. What
     gets built, and with which stack, is decided by §1" and "The kit needs
     Node ≥ 22 and nothing else".
   - It mentions neither `uv` nor `npm run setup:worktree` nor
     `uv run mediathek`. Pass 7 requires `README.md` to document new
     behaviour.
   - **Needs rework:** replace the stale sentences with the confirmed stack,
     add `uv` as a prerequisite, and list `npm run setup:worktree` and
     `uv run mediathek ask|config`.
5. **MEDIUM** `src/mediathek/config.py:18` (`extra="ignore"`): mutant P3
   (`extra="forbid"`) survives.
   - With `forbid`, any unrelated line in `.env`, such as
     `LANGFUSE_BASE_URL`, would make `mediathek config` fail.
   - **Needs rework:** add a test whose `.env` contains an unrelated key and
     assert that `load_settings()` succeeds.
6. **LOW** `src/mediathek/config.py:47-56`: the blank-credential validator
   is outside the plan and spec.
   - The rule is sensible: `KEY=` copied from `.env.example` would otherwise
     turn tracing on with empty keys.
   - But mutant P24 (`not value.strip()` → `not value`) survives. Dotenv
     strips the test's `"LANGFUSE_SECRET_KEY= "` before the validator sees
     it.
   - **Needs decision:** keep the rule and record it in the spec (B7/B8:
     "blank means unset"), or drop it. If kept, add a whitespace-only
     environment-variable case (`monkeypatch.setenv("LANGFUSE_SECRET_KEY", " ")`).
7. **LOW** `src/mediathek/config.py:19`: `populate_by_name=True` is not in
   the plan's `SettingsConfigDict`, nothing uses it, and mutant P4
   survives. **Needs rework:** remove it.
8. **LOW** `src/mediathek/cli.py:38`: `required=True` is unproven (mutant
   C11 survives). Without it, `mediathek` alone would no longer give a usage error (the reviewer saw it
   fall through to `config`). **Needs rework:** add
   `test_no_command_is_usage_error`, asserting `SystemExit` with code 2 for
   `main([])`.
9. **LOW** `tests/test_architecture.py:110,116`: only top-level files are
   checked, or required to be in the table.
   - B13 says "every module under `src/mediathek/`", so a future
     `src/mediathek/prompts/x.py` escapes both checks.
   - **Needs decision:** how nested modules are named in the table (for
     example by dotted path), or whether the layout must stay flat.
10. **LOW** `tests/test_architecture.py`: B12 also forbids
    "`os.environ`-reading helpers" in the core, but `import os` followed by
    `os.environ[...]` passes the checker. **Needs decision:** either forbid
    `os.environ` / `os.getenv` in the core with an `ast` attribute check, or
    narrow B12's wording.
11. **LOW** the adapters row of `docs/architecture.md` (and `CLAUDE.md`)
    lists `httpx`, `langfuse` and `pydantic_settings`, but `tracing.py`
    imports `langchain_core`, which B8 requires. Nothing fails, because only
    the core's libraries are enforced. **Needs decision:** add
    `langchain_core` (callback types) to the adapters row, which departs
    from the spec's B12 table.
12. **LOW** `REVIEW-POLICY.md:45`: "Until §1 adds the product's test suite,
    only the kit itself (`scripts/`) meets this" goes stale on merge.
    **Needs decision:** the rewording, which is a policy statement on a
    Reviewed path.
13. **LOW** `REVIEW-POLICY.md:77`: "listed here. the product's runtime
    paths" needs a capital "The". Worth a look.
14. **LOW** `tests/test_architecture.py:94`: the `CORE_FORBIDDEN_MODULES`
    branch is dead code, because `config` is already a higher layer than
    the core (mutant A3 survives harmlessly). Worth a look.
15. **LOW** `src/mediathek/tracing.py:38-43`: the `base_url=` divergence is
    correct.
    - Langfuse 5.3.0 resolves the host in this order: `base_url`, then the
      `LANGFUSE_BASE_URL` environment variable, then `host`, then
      `LANGFUSE_HOST`.
    - Side effect: an owner who sets only `LANGFUSE_BASE_URL` gets the cloud
      default. `mediathek config` does show `langfuse_host`.
    - Worth a look.
16. **LOW**, process: the implementer ran
    `git checkout -q scripts/size-baseline.json`, which breaks its safety
    rules. It had no content effect: the file is unchanged from `main`, and
    `npm run size:baseline` prints `{}`. Worth a look.
17. **LOW** `package.json` `verify:py`: `ruff format --check` also covers 31
    Markdown files (for example `.claude/skills/*/SKILL.md`), so a Markdown
    edit with an unformatted Python fence would fail verify. Worth a look.
18. **LOW** B9's wording says "only logs a warning", but in an offline probe
    the OTel exporter logged at ERROR ("Failed to export spans batch…"). The
    run itself was unaffected. Worth a look.
19. **LOW** `tests/conftest.py:10` doesn't clear `LANGSMITH_*` /
    `LANGCHAIN_*`. `langchain-core` pulls in `langsmith`. There is no effect
    yet, but it matters once the graph intents land. Worth a look.

**Do the tests prove the behaviour?** For the Python modules, mostly: 52 of
56 Python mutants were killed. They don't in three places:

- the kit's `CORE_CODE` list, where four modules are unpinned;
- the core-library prefix rule, which is wrong, not just unproven;
- `extra="ignore"`, `populate_by_name`, `.strip()` and `required=True`.

The AC2 runs prove the verify chain. But no kit test reads `package.json`, so
only review protects the chain against later edits.

### Mutants

Each mutant was applied by an exact, single-occurrence replace and restored
by copy.

**Python mutants**, run against `npm run verify:py`.

`src/mediathek/config.py`:

| Mutant | Change | Result |
| --- | --- | --- |
| P1 | prefix `MEDIATHEK_` → `MEDIA_` | KILLED |
| P2 | `env_file=None` | KILLED |
| P3 | `extra="forbid"` | **SURVIVED** |
| P4 | `populate_by_name=False` | **SURVIVED** |
| P5 | `model_strong` default changed | KILLED |
| P6 | `model_cheap` default changed | KILLED |
| P7 | workers `ge=0` | KILLED |
| P8 | workers `le=6` | KILLED |
| P9 | workers default 4 | KILLED |
| P10 | loops `ge=0` | KILLED |
| P11 | loops `le=3` | KILLED |
| P12 | budget `ge=-1` | KILLED |
| P13 | budget default changed | KILLED |
| P14 | timeout `ge=0` | KILLED |
| P15 | timeout default changed | KILLED |
| P16 | user agent changed | KILLED |
| P17 | cache dir changed | KILLED |
| P18b | Anthropic key alias misspelt | KILLED |
| P19b, P20b | Langfuse key aliases misspelt | KILLED |
| P21 | host alias → `LANGFUSE_BASE_URL` | KILLED |
| P22 | host default changed | KILLED |
| P23 | validator made a no-op | KILLED |
| P24 | `.strip()` removed | **SURVIVED** |
| P25 | `SecretStr` → `str` | KILLED (mypy) |
| P26 | `load_settings` ignores `.env` | KILLED |

`src/mediathek/tracing.py`:

| Mutant | Change | Result |
| --- | --- | --- |
| T1 | `and` → `or` | KILLED |
| T2 | `base_url` → `host` | KILLED |
| T3 | secret key = public key | KILLED |
| T4 | handler built without the key | KILLED |
| T5, T5b | `Langfuse(...)` client dropped | KILLED (lint/type only) |
| T6 | callbacks always `[]` | KILLED |
| T7 | condition negated | KILLED |

`src/mediathek/cli.py`:

| Mutant | Change | Result |
| --- | --- | --- |
| C1 | credential suffix `_api_key` | KILLED |
| C2 | credentials always `set` | KILLED |
| C3 | `on`/`off` swapped | KILLED |
| C4b | error re-raised | KILLED |
| C5b | field name dropped from the error | KILLED |
| C6 | invalid settings return 0 | KILLED |
| C7 | invalid-settings message to stdout | KILLED |
| C8 | `ask` returns 0 | KILLED |
| C9 | `ask` message to stdout | KILLED |
| C10 | `ask` text changed | KILLED |
| C11 | `required=False` | **SURVIVED** |
| C12 | `config` returns 3 | KILLED |

Other Python mutants:

| Mutant | Where | Change | Result |
| --- | --- | --- | --- |
| I1b | `src/mediathek/__init__.py` | version `0.2.0` | KILLED |
| F1 | `tests/conftest.py` | no `chdir` | KILLED |
| A1 | `tests/test_architecture.py` | higher-layer check off | KILLED |
| A2 | `tests/test_architecture.py` | core-library check off | KILLED |
| A3 | `tests/test_architecture.py` | `CORE_FORBIDDEN_MODULES` branch off | SURVIVED (dead code) |
| A4 | `tests/test_architecture.py` | unlisted-module check off | KILLED |
| A5 | `tests/test_architecture.py` | relative `from .x` ignored | KILLED |

**Kit mutants.** The reviewer ran K1–K6 against the full `npm run test:kit`,
and K7–K12 against their own test files only (memory pressure). The
coordinator re-ran K4–K7 against the full suite.

| Mutant | Change | Result |
| --- | --- | --- |
| K1 | `CORE_CODE` back to `/^src\//` | KILLED |
| K2 | `prompts/` regex dropped | KILLED |
| K3 | `graph` dropped | KILLED |
| K4 | `state` dropped | **SURVIVED** |
| K5 | `subtitles` dropped | **SURVIVED** |
| K6 | `api` dropped | **SURVIVED** |
| K7 | `baseline` dropped | **SURVIVED** |
| K8 | `nodes` dropped | KILLED |
| K9 | `BUDGETED` back to multi-language | KILLED |
| K10 | `scripts` regex dropped | KILLED |
| K11 | `src` regex dropped | KILLED |
| K12 | `\.venv` dropped from `BUDGET_EXCLUDE` | KILLED |

**Verify chain (AC2).** Each fault was injected into a full `npm run verify`:

| Fault injected | Exit | Where it stopped |
| --- | --- | --- |
| Lint: unused `import os` | 1 | ruff check |
| Unformatted line | 1 | ruff format |
| Type error in `cli.py` | 1 | mypy |
| Failing test | 1 | pytest: "1 failed, 37 passed" |

Without `uv` on the PATH, `npm run verify:py` exits 1 ("'uv' is not
recognized…").

**Mutants a rework is expected to kill:**

- K4–K7, at `scripts/intent-check-lib.mjs:156`;
- P3, at `config.py:18`;
- P4, at `config.py:19` (the line is removed instead);
- P24, at `config.py:53` (if the rule is kept);
- C11, at `cli.py:38`;
- new: a core module importing `langchain_openai` or `langgraph_sdk`.

## Not checked

- **A real Langfuse round trip:** real keys, a trace arriving, and a
  reachable host. No live external call was made. This is live-check rule 3.
- **B9 only partly:** it was probed offline, against an unreachable loopback
  host with junk keys.
  - The handler built in 1.18s, and a run returned its result.
  - `flush()` returned after 4.11s with an ERROR log and no exception.
  - Not tried: a 401 from a reachable server, or a long-running process.
- **The Python mutants** ran against `verify:py` only, since the kit tests
  can't import Python.
- **AC1's fresh clone** was served from the local uv cache. A cold PyPI
  install and Linux/macOS were not tried; Windows only.
- **Imports that arrive transitively or dynamically** (`importlib`) are not
  caught by the static checker.
- **`sampled:`** was not computed, because the verdict is not attest.
- **The full `uv.lock`** (979 lines) was not audited beyond its package
  names.

## Live check

**Owed** under rule 1 (`src/mediathek/cli.py` is an entry point and
`src/mediathek/tracing.py` an integration adapter) and under rule 3 (the
real-key Langfuse display, AC13). Do it after the rework lands, in the
worktree `C:/Users/eric/src/mediathek-assistant-wt/1-stack-and-skeleton`:

1. Make sure there is no `.env`. Run `uv run mediathek config`.
   - You should see `tracing: off`, and `anthropic_api_key`,
     `langfuse_public_key` and `langfuse_secret_key` all `unset`.
2. Run `cp .env.example .env`. Fill in your real `LANGFUSE_PUBLIC_KEY` and
   `LANGFUSE_SECRET_KEY`. If you self-host, set `LANGFUSE_HOST`, because
   `LANGFUSE_BASE_URL` is not read. Run `uv run mediathek config` again.
   - You should see `tracing: on`, both keys as `set`, your host on the
     `langfuse_host:` line, and no key value anywhere in the output.
3. Run `uv run mediathek ask "Hitzewelle"`, then `echo $?`.
   - You should see `not implemented yet: the assistant arrives with the
     later intents`, and exit code 2.
4. Run `git status --short`.
   - `.env` must not appear.

No trace is expected in Langfuse yet: nothing makes a run until the baseline
intent.

## Verified myself vs. taken on trust

Verified myself:

- **Reviewer:** `HEAD` is `d12e824` on `feat/1-stack-and-skeleton`.
- **Reviewer:** `npm run verify` exits 0, with 375 kit tests, ruff, ruff
  format (41 files), mypy (10 files) and 38 pytest tests.
- **Reviewer:** `npm run check:intent` gives PASS, exit 0.
- **Reviewer:** AC1 on a fresh clone, then `npm run setup:worktree` and
  `npm run verify`, both exit 0.
- **Reviewer:** AC2, with four injected faults, each exit 1.
- **Reviewer:** B15 without `uv`, exit 1.
- **Reviewer:** AC9, with a junk environment and a junk `.env`: 38 passed.
- **Reviewer:** AC12, `git check-ignore -v` names all three paths.
- **Reviewer:** `npm run size:baseline` prints `{}`, matching the committed
  file.
- **Reviewer:** read the installed Langfuse 5.3.0 signatures and its host
  resolution.
- **Reviewer:** ran the CLI by hand: `config` with defaults and with keys
  (no sentinel shown), `ask` exits 2, and no subcommand gives usage and
  exit 2.
- **Reviewer:** reproduced the Progress test counts (38 and 375).
- **Coordinator, re-run:** `npm run verify` exits 0, with 375 kit tests
  passing, ruff "All checks passed!", "41 files already formatted", mypy
  "Success: no issues found in 10 source files" and "38 passed".
- **Coordinator, re-run:** `npm run check:intent` gives
  `type-check: PASS (intent 1, feature)`, exit 0.
- **Coordinator, re-run:** P3, P4, P24, C11 and A3 against
  `npm run verify:py`. All SURVIVED, as the reviewer reported.
- **Coordinator, re-run:** K4, K5, K6 and K7 against the full
  `npm run test:kit`. All SURVIVED (375 pass, 0 fail each). K7 is now
  confirmed on the full suite.
- **Coordinator, re-run:** an import-checker probe. `check_imports("state", …)`
  returns `[]` for `import langchain_openai`, `import langchain_community`,
  `from langgraph_sdk import x` and `import os` + `os.environ[...]`, and
  `['state: core imports httpx']` for `import httpx`. This matches findings 1
  and 10.
- **Coordinator, re-run:** `git status --short` is clean after every mutant.

Taken on trust:

- the exact `langchain-core` version in `uv.lock`;
- that the Langfuse exporter never blocks a run under other failure modes;
- the implementer's per-commit verify claims for intermediate commits.

**Mutation hygiene:** every mutant was restored by copy, and the final
`git status --short` is clean. A scratch `.env` for AC9 was created and then
deleted.
