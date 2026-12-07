<!-- generated-by: mediathek-assistant/review@0.3.0 -->
# §1 review: Confirm the Python/LangGraph stack and build the project skeleton

verdict: escalate
tier: reviewed
reviewed-commit: f175c21bc65294ddb0849e69a3f7f1ba4036dc41
round: 4
sampled: no
run: manual
live-check: owed

**Bottom line:** round 3's one finding is fixed and proven. The guard in
`test_real_tree_is_clean` kills W4 and W5. Nothing needs rework. Two
test-only mutants survive in the architecture test (Worth a look, below);
neither is a gap in what the product does.

Across rounds 1–3 the branch met AC1–AC12, and nothing in this round's
change touches them. AC13 is the owner's live check.

The tier is Reviewed, so the verdict is `escalate`: the owner reads the diff,
does the live check, records `live_checked:`, then merges.

This round ran by hand, after the `/auto 1` run stopped out of rounds
(`auto_round: 3`). It reviews only the change since round 3
(`458d69d..f175c21`). Earlier rounds are kept below as history.

**Tier, and what set it:** Reviewed, from the path table. The branch
touches `REVIEW-POLICY.md`, `scripts/intent-check-lib.mjs`,
`src/mediathek/config.py`, `.env.example` and `src/mediathek/tracing.py`.
`metadata.yml` (`review_tier: reviewed`) agrees. Nothing lowers it.

## Passes

| # | Pass | Result |
| --- | --- | --- |
| 1 | Intent and plan match | pass. The change since round 3 is the guard (`tests/test_architecture.py:145-147`), a rewrap at `docs/architecture.md:26-28`, a Progress entry, and the auto-stop record in `metadata.yml`. Nothing is out of scope |
| 2 | Type check | pass, with the allowed exception: FAIL, whose only error is the owed live check |
| 3 | Behaviour against the spec | pass. The guard makes B13's "reads every module under `src/mediathek/`" fail loudly if the walk finds nothing |
| 4 | Tests prove the behaviour | pass, with two Worth-a-look survivors (below) |
| 5 | Conventions | pass. No model, Langfuse or network call |
| 6 | Numbers in prose | pass. Progress says Python 59 and kit 375, both reproduced |
| 7 | Documentation | pass. Principle 1 is now wrapped |
| 8 | Guardrails and hygiene | pass. No dependency, lint or config change |
| 9 | Repository-specific footguns | pass (the list is empty) |
| 10 | Architecture | pass. Unchanged since round 3 |

## Type check

```
type-check: FAIL (intent 1, feature)
  error: A live check is owed and not recorded. Do the steps in intents/1-stack-and-skeleton/review.md → ## Live check, then set live_checked: <date> in intents/1-stack-and-skeleton/metadata.yml.
  note:  29 file(s), 1992 line(s) changed outside intents/.
exit: 1
```

This is the only error. Clearing it is the owner's job (the review skill's
exception), not rework.

## Findings

1. **LOW** `tests/test_architecture.py:153` (`test_every_module_is_listed`):
   its own walk could be made vacuous without any test failing.
   - Mutant W7b, pointing that test's `_module_files(SRC)` at
     `SRC / "x"`, survives (59 passed).
   - Not blocking:
     - The realistic failure, `SRC` itself wrong or the package moved, is
       W4. It is caught for both tests, since they share `SRC` and
       `_module_files`.
     - W7b is a hand-edit that makes a test check nothing. Any test can be
       weakened that way.
   - Worth a look: reuse the guarded file list in both tests (a small
     `_real_files()` helper that asserts the known modules).
2. **LOW** `tests/test_architecture.py:147`: the guard's own set is
   unproven. Mutant G1 (`{...} <= …` → `set() <= …`) survives.
   - That is inherent: a guard that is itself weakened passes.
   - W4 and W5 prove the guard fires as written.
   - Worth a look, no action.

### Mutants

Each mutant was applied by an exact, single-occurrence replace and restored
by copy. Each restore was byte-compared with `cmp`, and `git status --short`
was clean afterwards. They ran one at a time against `npm run verify:py`.

| Mutant | file:line | Change | Result | Killed by |
| --- | --- | --- | --- | --- |
| W4 | test_architecture.py:15 | `"src"` → `"srcx"` in `SRC` | KILLED | `test_real_tree_is_clean` (the guard) |
| W5 | :145 | `files = _module_files(SRC / "none")` | KILLED | `test_real_tree_is_clean` (the guard) |
| W7 | :153 | `_module_files(SRC / "none")` in `test_every_module_is_listed` | KILLED by ruff E501 only (line too long) | — |
| W7b | :153 | the same with `SRC / "x"`, so it fits | **SURVIVED** (pytest, 59 passed) | — (finding 1) |
| G1 | :147 | the guard set → `set()` | **SURVIVED** (59 passed) | — (finding 2) |

The docs rewrap and the Progress entry are prose, so there was nothing to
mutate there.

## Not checked

- **A real Langfuse round trip** (live-check rule 3). B9 was probed offline
  in round 1 only.
- **The rest of the branch** was not re-mutated: `src/`, `scripts/`, the
  verify chain and `config`/`tracing`/`cli`. None of it changed since
  round 3. Rounds 1–3 cover it (history below).
- **AC1's fresh clone and AC2's fault injection** were not repeated.
  `pyproject.toml`, `uv.lock` and the `package.json` scripts are unchanged
  since round 1.
- **Aliased or dynamic imports** are not caught, by design. This is
  documented in principle 1.
- **Linux and macOS** were not tried; Windows only.

## Live check

- **Owed:** rule 1 (`src/mediathek/cli.py` is an entry point and
  `src/mediathek/tracing.py` an integration adapter) and rule 3 (the
  real-key Langfuse display, AC13).
- **Where:** the worktree
  `C:/Users/eric/src/mediathek-assistant-wt/1-stack-and-skeleton`.
- **Steps:**
  1. Make sure there is no `.env`. Run `uv run mediathek config`.
     - You should see `tracing: off`, and `anthropic_api_key`,
       `langfuse_public_key` and `langfuse_secret_key` all `unset`.
  2. Run `cp .env.example .env`. Fill in your real `LANGFUSE_PUBLIC_KEY` and
     `LANGFUSE_SECRET_KEY`. If you self-host, set `LANGFUSE_HOST`, because
     `LANGFUSE_BASE_URL` is not read. Run `uv run mediathek config`.
     - You should see `tracing: on`, both keys as `set`, your host on the
       `langfuse_host:` line, and no key value anywhere.
  3. In `.env`, set `LANGFUSE_SECRET_KEY=` (empty). Run
     `uv run mediathek config`.
     - You should see `tracing: off` and `langfuse_secret_key: unset`.
       Restore the key afterwards, or delete `.env`.
  4. Run `uv run mediathek ask "Hitzewelle"`, then `echo $?`.
     - You should see `not implemented yet: the assistant arrives with the
       later intents`, and `2`.
  5. Run `git status --short`.
     - `.env` must not appear.
- No trace is expected in Langfuse yet: nothing makes a run until the
  baseline intent.

## Verified myself vs. taken on trust

Verified myself (coordinator, in the worktree at `f175c21` on
`feat/1-stack-and-skeleton`):

- **`npm run verify`:** exit 0. "pass 375 / fail 0", ruff "All checks
  passed!", "42 files already formatted", mypy "Success: no issues found in
  10 source files", and "59 passed".
- **`npm run check:intent`:** exit 1, with the owed live check as its only
  error (quoted above).
- **The diff since round 3** (`git diff 458d69d f175c21`): read in full.
- **Mutants:** W4, W5, W7, W7b and G1, with the results in the table.
- **`npm run sdlc:scan -- --sample-due manual --exclude 1`:** "nth attested
  manual change = 1, every 5, sampled: no". The verdict is not attest
  anyway.
- **Commit `350c81b`:** touches only `docs/architecture.md`, `plan.md` and
  `tests/test_architecture.py`, despite the implementer's note that it had
  swept in `review.md`.
- **Final `git status --short`:** clean.

Taken on trust:

- rounds 1–3's results for the code unchanged since (see history);
- the round 3 rework's own W4/W5 kills. I re-ran both, so these are now
  confirmed rather than trusted.

# Round 3 (history)

# §1 review: Confirm the Python/LangGraph stack and build the project skeleton

verdict: rework
tier: reviewed
reviewed-commit: 458d69dd624f44ef24030ed5721c43d98da6582f
round: 3
sampled: no
run: auto
live-check: owed

**Bottom line:** one LOW, mechanical blocker. Nothing checks that the
real-tree architecture tests found any modules. Point `SRC` at a folder that
doesn't exist (W4), or the walk at an empty one (W5), and both tests stay
green. The fix is one assertion.

Everything else is ready:

- all round 2 findings are resolved;
- AR9, AR12, AR13 and AR18 are killed;
- AR7 is equivalent, in the form the implementer meant;
- AC1–AC12 hold, and AC13 is the owner's live check;
- `check:intent` fails only on the owed live check.

**Tier, and what set it:** Reviewed, from the path table:
`REVIEW-POLICY.md`, `scripts/intent-check-lib.mjs`,
`src/mediathek/config.py`, `.env.example` and `src/mediathek/tracing.py`.
`metadata.yml` (`review_tier: reviewed`) agrees.

## Passes

| # | Pass | Result |
| --- | --- | --- |
| 1 | Intent and plan match | pass. The changes since round 2 map one-to-one to round 2's findings 1–7, plus the B13 amendment `e73c9a3` |
| 2 | Type check | pass, with the allowed exception: FAIL, whose only error is the owed live check |
| 3 | Behaviour against the spec | pass. B13 as narrowed: top-level keys only (`tests/test_architecture.py:156-157`), subpackage layer via the first name part (`:48`), every import form covered (`:231-253`). AC1–AC12 met, AC13 owed |
| 4 | Tests prove the behaviour | findings (1): W4 and W5 survive |
| 5 | Conventions | pass |
| 6 | Numbers in prose | pass. Python 59 (architecture 34, cli 5, config 13, tracing 6, version 1) and kit 375, both reproduced |
| 7 | Documentation | pass. Nit: `docs/architecture.md:26` is not wrapped like the rest |
| 8 | Guardrails and hygiene | pass. No new dependency, no secrets |
| 9 | Repository-specific footguns | pass (the list is empty) |
| 10 | Architecture | pass. The table stays once, in the test, with no dotted keys |

**Round 2 findings, as resolved:**

- 1 (AR12/AR13): resolved, by `test_module_walk_reaches_subfolders`.
- 2 (AR9): resolved.
- 3 (AR18): resolved.
- 4: resolved as decided (b).
- 5 (AR6): moot, because dotted keys are rejected.
- 6 and 7: resolved.
- 8: no action, as decided.

## Type check

```
type-check: FAIL (intent 1, feature)
  error: A live check is owed and not recorded. Do the steps in intents/1-stack-and-skeleton/review.md → ## Live check, then set live_checked: <date> in intents/1-stack-and-skeleton/metadata.yml.
  note:  29 file(s), 1987 line(s) changed outside intents/.
exit: 1
```

This is the only error. Clearing it is the owner's job (the review skill's
exception), not rework.

## Findings

1. **LOW** `tests/test_architecture.py:15` and `:144-153`
   (`test_real_tree_is_clean`, `test_every_module_is_listed`): nothing
   checks that the real-tree walk found any modules.
   - W4 (`"src"` → `"srcx"`) and W5 (the walk on `SRC / "none"`) both
     survive the full `npm run verify:py` (59 passed).
   - If the package moves, B13's "reads every module under
     `src/mediathek/`" silently checks nothing.
   - **Needs rework:** assert that the walk sees the known modules, for
     example
     `assert {"__init__", "cli", "config", "tracing"} <= {_dotted(p, SRC) for p in _module_files(SRC)}`.

Not findings:

- AR7, D1 and W2 are equivalent (see the mutants).
- The unwrapped line at `docs/architecture.md:26` is a nit.

### Mutants

Each mutant was applied by an exact, single-occurrence replace and restored
by copy, byte-compared. They ran one at a time against the Python suite.

| Mutant | file:line | Change | Result | Killed by |
| --- | --- | --- | --- | --- |
| L1 | test_architecture.py:48 | look up the full dotted name | KILLED | the 3 nested tests |
| L2 | :48 | look up the last part | KILLED | the 3 nested tests |
| L3 | :48 | unlisted name defaults to CORE | KILLED | flags [mystery], `test_unlisted_nested_module_fails` |
| AR12 | :137 | `rglob` → `glob` | KILLED | `test_module_walk_reaches_subfolders` |
| W2 | :137 | `sorted` → `list` | SURVIVED, equivalent (order affects messages only) | — |
| AR13 | :141 | `_dotted` → `path.stem` | KILLED | `test_module_walk_reaches_subfolders` |
| W3 | :141 | join with `/` | KILLED | `test_module_walk_reaches_subfolders` |
| W4 | :15 | `SRC` → `srcx` | **SURVIVED** | — (finding 1) |
| W5 | :146 | real walk on `SRC / "none"` | **SURVIVED** | — (finding 1) |
| W6 | :152 | `is None` → `is not None` | KILLED | `test_every_module_is_listed` |
| T1 | :19-30 | add a `"prompts.x": CORE` entry | KILLED | `test_layer_table_has_top_level_names_only` |
| AR7 (literal) | :61 | `".".join(parts[1])` | KILLED | `test_real_tree_is_clean` and 5 others |
| AR7b | :61 | `internal.add(parts[1])` | SURVIVED, equivalent (the layer reads only the first part; message text only) | — |
| AR8 | :80 | relative level ignored | KILLED | nested import tests |
| AR9 | :82 | `from .x` drops the package base | KILLED | `test_every_import_form_of_a_subpackage_module_is_layered` |
| AR10 | :84 | `from . import` drops the base | KILLED | nested tests |
| AR11 | :55 | package always `[]` | KILLED | nested tests |
| AR18 | :97 | `id == "os"` → `id != ""` | KILLED | accept [`state`, `x = settings.environ`] |
| AR16 | :122 | `> layer` → `> layer + 1` | KILLED | 6 flags + `test_higher_subpackage…` |
| D1 | :86 | self-import not discarded | SURVIVED, equivalent (same layer; an unlisted module returns earlier) | — |
| D2 | :76 | dunder not mapped to `__init__` | KILLED | `test_real_tree_is_clean` |

`package.json` and `docs/` changed prose only, so there was nothing to
mutate there. **Mutants a rework is expected to kill:** W4 and W5.

## Not checked

- **A real Langfuse round trip** (live-check rule 3). B9 was probed offline
  in round 1 only.
- **AC1's fresh clone and AC2's fault injection** were not repeated.
  `pyproject.toml`, `uv.lock` and the verify scripts are unchanged since
  round 1.
- **The kit mutants K1–K12** were not re-run. `scripts/` is unchanged since
  round 2.
- **Aliased or dynamic imports** are not caught, by design. This is now
  documented.
- **`sampled:`** was not computed, because the verdict is not attest.
- **Linux and macOS** were not tried; Windows only.

## Live check

- **Owed:** rule 1 (`src/mediathek/cli.py` is an entry point and
  `src/mediathek/tracing.py` an integration adapter) and rule 3 (the
  real-key Langfuse display).
- **Where:** the worktree
  `C:/Users/eric/src/mediathek-assistant-wt/1-stack-and-skeleton`.
- **Steps:**
  1. Make sure there is no `.env`. Run `uv run mediathek config`.
     - You should see `tracing: off`, and `anthropic_api_key`,
       `langfuse_public_key` and `langfuse_secret_key` all `unset`.
  2. Run `cp .env.example .env`. Fill in your real `LANGFUSE_PUBLIC_KEY` and
     `LANGFUSE_SECRET_KEY`. If you self-host, set `LANGFUSE_HOST`, because
     `LANGFUSE_BASE_URL` is not read. Run `uv run mediathek config`.
     - You should see `tracing: on`, both keys as `set`, your host on the
       `langfuse_host:` line, and no key value anywhere.
  3. In `.env`, set `LANGFUSE_SECRET_KEY=` (empty). Run
     `uv run mediathek config`.
     - You should see `tracing: off` and `langfuse_secret_key: unset`.
       Restore the key afterwards, or delete `.env`.
  4. Run `uv run mediathek ask "Hitzewelle"`, then `echo $?`.
     - You should see `not implemented yet: the assistant arrives with the
       later intents`, and `2`.
  5. Run `git status --short`.
     - `.env` must not appear.
- No trace is expected in Langfuse yet.

## Verified myself vs. taken on trust

Verified myself:

- **Reviewer:** `HEAD` is `458d69d`. `main` is `b840853`, the merge-base,
  and untouched.
- **Reviewer:** `npm run verify` exits 0 (kit 375/375, ruff, format, mypy,
  59 passed).
- **Reviewer:** `npm run check:intent` exits 1, with the live check as its
  only error.
- **Reviewer:** AC9, with a junk environment (keys,
  `LANGFUSE_HOST=http://127.0.0.1:9`, `MEDIATHEK_MAX_WORKERS=3`,
  `LANGSMITH_TRACING`, `LANGCHAIN_TRACING_V2`) and a junk `.env` (with
  `OTHER=1`): 59 passed. The `.env` was deleted afterwards.
- **Reviewer:** AC12, `git check-ignore` prints all three paths.
- **Reviewer:** ran the CLI offline: `config` shows `tracing: off` and every
  key `unset`; `ask` exits 2; `MEDIATHEK_MAX_WORKERS=9 … config` prints
  `invalid setting max_workers: …` and exits 1.
- **Reviewer:** the 21 mutants in the table.
- **Coordinator, re-run:** `npm run verify` exits 0: "pass 375 / fail 0",
  "All checks passed!", "42 files already formatted", "Success: no issues
  found in 10 source files", and "59 passed".
- **Coordinator, re-run:** `npm run check:intent` exits 1, with the owed
  live check as its only error.
- **Coordinator, re-run:** W4 (`"src"` → `"srcx"`) SURVIVED
  `npm run verify:py`, exit 0 with 59 passed. W5 SURVIVED (59 passed).
- **Coordinator, re-run:** the equivalents W2, AR7b
  (`internal.add(parts[1])`) and D1 (`internal.discard` → `pass`) all
  SURVIVED (59 passed).
- **Coordinator, re-run:** the kills the rework claimed:
  - AR9 KILLED (`test_every_import_form_of_a_subpackage_module_is_layered`);
  - AR18 KILLED
    (`test_checker_accepts_allowed_imports[state-x = settings.environ]`);
  - AR12 and AR13 KILLED (`test_module_walk_reaches_subfolders`).

  All match.
- **Coordinator, re-run:** every restore was byte-identical, and the final
  `git status --short` is clean.

Taken on trust:

- the round 1 and 2 results for the lines unchanged since (K1–K12, P3, P24,
  P27, C11, F2–F4, AC1, AC2).

# Round 2 (history)

# §1 review: Confirm the Python/LangGraph stack and build the project skeleton

verdict: rework
tier: reviewed
reviewed-commit: 0a9a2bdafd46f6f36c2b2426c5de4a72dd22e76d
round: 2
sampled: no
run: auto
live-check: owed

**Bottom line:** the round 1 rework is real, and almost all of it is proven.

- `npm run verify` is green: 375 kit tests, and 56 Python tests that also
  pass under junk credentials and a junk `.env`.
- `check:intent`'s only error is the owed live check.
- Every round 1 survivor is now killed: K4–K7, P3, P24 and C11.

The verdict is still rework. The new nested-module support in
`tests/test_architecture.py` is only partly proven: five mutants on its new
lines survive. In particular, the real-tree walk into subfolders (AR12,
AR13) is untested, and that was round 1 finding 9's point. Two design
points also need the owner's decision.

**Tier, and what set it:** Reviewed, from the path table:
`REVIEW-POLICY.md`, `scripts/intent-check-lib.mjs`,
`src/mediathek/config.py`, `.env.example` and `src/mediathek/tracing.py`.
`metadata.yml` (`review_tier: reviewed`) agrees.

## Passes

| # | Pass | Result |
| --- | --- | --- |
| 1 | Intent and plan match | pass. The rework commits map one-to-one to round 1's findings, `OVERVIEW.md` is updated (6c8a3e1), and there is no unplanned scope |
| 2 | Type check | pass, with the allowed exception: FAIL, whose only error is the owed live check |
| 3 | Behaviour against the spec | findings (1): B13 dotted-path naming rejects `from mediathek.<pkg> import <mod>` (finding 4) |
| 4 | Tests prove the behaviour | findings (3): survivors AR12/AR13, AR9, AR18 and AR6 |
| 5 | Conventions | pass |
| 6 | Numbers in prose | pass. Progress counts reproduced: Python 56 (architecture 31, cli 5, config 13, tracing 6, version 1), kit 375 |
| 7 | Documentation | findings (2): the `package.json` description is stale; principle 1 says *Enforced* more broadly than the checker enforces |
| 8 | Guardrails and hygiene | pass |
| 9 | Repository-specific footguns | pass (the list is empty) |
| 10 | Architecture | pass. The adapters row names `langchain_core` in the spec, `docs/architecture.md` and `CLAUDE.md` |

**Round 1 findings, resolution checked:**

- 1, the prefix rule: resolved (`tests/test_architecture.py:111-112`, with
  fixtures at :168-171).
- 2, K4–K7: resolved (`scripts/intent-check-lib.test.mjs:131-133`).
- 3, `OVERVIEW.md`: resolved, as decided.
- 4, the stale `README.md`: resolved.
- 5, P3: resolved.
- 6, blank credentials: resolved, as decided (spec B7).
- 7, `populate_by_name`: resolved, by removing it.
- 8, C11: resolved.
- 9, nested modules: **partly resolved** (findings 1 and 4 below).
- 10, `os.environ`: resolved.
- 11, `langchain_core` in the adapters row: resolved, as decided.
- 12 and 13, `REVIEW-POLICY.md`: resolved.
- 14, the dead branch: resolved, by removing it.
- 19, `LANGSMITH_*`/`LANGCHAIN_*`: resolved.
- 15–18: no action was decided. They are unchanged.

## Type check

```
type-check: FAIL (intent 1, feature)
  error: A live check is owed and not recorded. Do the steps in intents/1-stack-and-skeleton/review.md → ## Live check, then set live_checked: <date> in intents/1-stack-and-skeleton/metadata.yml.
  note:  29 file(s), 1967 line(s) changed outside intents/.
exit: 1
```

This is the only error, and clearing it is the owner's job (the review
skill's exception). It is not a rework finding.

## Findings

1. **MEDIUM** `tests/test_architecture.py:141-146` (`_module_files`,
   `_dotted`): no test proves that the real-tree walk reaches subfolders.
   - Amended B13 says "Modules in subfolders are checked too".
   - AR12 (`rglob` → `glob`) and AR13 (`_dotted` → `path.stem`) both
     survive. With either one, a future `src/mediathek/prompts/x.py` escapes
     `test_real_tree_is_clean` and `test_every_module_is_listed`.
   - **Needs rework:** make the walk take a root (`_module_files(root)`,
     `_dotted(path, root)`). Add a test that builds
     `tmp_path/"prompts"/"planner.py"` and `tmp_path/"cli.py"`, and asserts
     the dotted names `["cli", "prompts.planner"]`.
2. **LOW** `tests/test_architecture.py:87`: a `from .sibling import Name`
   inside a subpackage is untested. AR9 (dropping the package base)
   survives. **Needs rework:** add
   `assert check_imports("prompts.planner", "from .writer import W\n") == []`
   to `test_nested_imports_are_layered`.
3. **LOW** `tests/test_architecture.py:102`: AR18 (`id == "os"` →
   `id != ""`) survives, so nothing pins that only `os.` reads are flagged.
   **Needs rework:** add an accept case
   `("state", "x = settings.environ\n")` to
   `test_checker_accepts_allowed_imports`.
4. **LOW** `tests/test_architecture.py:74-77`: a nested module named only by
   its dotted path, as B13 allows (`prompts.planner`), is rejected when
   imported the natural way.
   - `from mediathek.prompts import planner` resolves to `prompts` alone, so
     it reports "imports unlisted module prompts".
   - A subpackage's `__init__.py` is walked as `prompts.__init__`, while
     imports of the package resolve to `prompts`.
   - It fails loudly, and no nested module exists yet.
   - **Needs decision:**
     - (a) resolve `from <pkg> import <name>` to `<pkg>.<name>` when that has
       a layer of its own, else to `<pkg>`, and treat `<pkg>` and
       `<pkg>.__init__` as the same entry; or
     - (b) narrow B13 to "a nested module is listed through its subpackage",
       dropping the dotted-path option.
5. **LOW** `tests/test_architecture.py:46-53` (`_layer_of` precedence): AR6
   (a listed package beats a module's own dotted entry) survives. Nothing
   rejects a table holding both `prompts` and `prompts.x`, although B13 says
   a listed subpackage's modules "all sit in one layer".
   **Needs decision:**
   - pin "own entry first" with a fixture that has both entries; or
   - reject a dotted entry below a listed subpackage, which enforces B13's
     one-layer rule.
6. **LOW** `package.json:6`: the description still reads "SDLC kit only for
   now; the stack is §1's decision. The kit's scripts need Node ≥ 22 and
   nothing else." **Needs rework:** reword it to the confirmed stack, for
   example "AI-native SDLC kit plus the mediathek Python product (uv); the
   kit needs Node ≥ 22."
7. **LOW** `docs/architecture.md:21-28`, principle 1: it says the core
   "imports only the standard library, `pydantic` and other core modules",
   marked *Enforced*.
   - The checker is a denylist, so `import numpy` or `import socket` in the
     core passes.
   - It is also syntactic: `import os as o`, `os.environb`, `os.unsetenv`,
     `from os import *` and `importlib.import_module(...)` all pass. These
     were probed.
   - B13 requires only the denylist.
   - Worth a look: one sentence saying the enforcement is a named-library
     denylist plus a syntactic `os` check.
8. **LOW**, the implementer's assumptions. That `import os as o` and
   `os.getenvb` are not caught is acceptable, given B13's listed forms. That
   a listed subpackage covers every module below it matches B13, apart from
   finding 5. Worth a look.

### Mutants

Each mutant was applied by an exact, single-occurrence replace and restored
by copy. They ran one at a time: Python mutants against
`npm run verify:py`, kit mutants against the full `npm run test:kit`.

| Mutant | file:line | Change | Result | Killed by |
| --- | --- | --- | --- | --- |
| AR1 | test_architecture.py:112 | prefix match → exact | KILLED | 4 × `test_checker_flags_violations` |
| AR2 | :103 | `os.` attribute check off | KILLED | flags [os.environ/getenv/putenv] |
| AR3 | :106 | `from os import` check off | KILLED | flags [from os import …] |
| AR4 | :136 | environment reads not reported | KILLED | 5 flags cases |
| AR5 | :49 | exact name only | KILLED | nested tests |
| AR6 | :49 | shortest prefix first | **SURVIVED** | — |
| AR7 | :66 | first name part only | KILLED | `test_nested_imports_are_layered` |
| AR8 | :85 | relative base ignores level | KILLED | same |
| AR9 | :87 | `from .x` drops the package base | **SURVIVED** | — |
| AR10 | :89 | `from . import x` drops the base | KILLED | same |
| AR11 | :60 | package always `[]` | KILLED | same |
| AR12 | :142 | `rglob` → `glob` | **SURVIVED** | — |
| AR13 | :146 | `_dotted` → `path.stem` | **SURVIVED** | — |
| AR14 | :118 | unlisted module treated as core | KILLED | flags [mystery], `test_unlisted_nested_module_fails` |
| AR15 | :126 | unlisted import not reported | KILLED | nested tests |
| AR16 | :127 | `> layer` → `> layer + 1` | KILLED | 6 flags + 2 nested |
| AR17 | :112 | exact denylist off | KILLED | flags [httpx] |
| AR18 | :102 | `id == "os"` → `id != ""` | **SURVIVED** | — |
| P3 | config.py:18 | `extra="forbid"` | KILLED | `test_unrelated_dotenv_key_is_ignored` |
| P24 | config.py:52 | `.strip()` removed | KILLED | `test_whitespace_environment_credential_is_unset`, `test_whitespace_secret_key_means_tracing_off` |
| P27 | config.py:52 | blank validator off | KILLED | `test_blank_credentials_are_unset` and the above |
| C11 | cli.py:38 | `required=False` | KILLED | `test_no_command_is_usage_error` |
| F2 | conftest.py:11 | `LANGSMITH_`/`LANGCHAIN_` not cleared | SURVIVED (expected: nothing reads them yet) | — |
| F3 | conftest.py:12 | `delenv` → `pass` | SURVIVED in a clean shell; KILLED under a junk environment | config/tracing tests |
| F4 | conftest.py:13 | no `chdir` | KILLED | `test_env_beats_dotenv` |
| K4–K7 | intent-check-lib.mjs:156 | drop state, subtitles, api, baseline | KILLED (each) | "knows which mediathek modules are core code" |

**Mutants a rework is expected to kill:**

- AR12 and AR13 (finding 1);
- AR9 (finding 2);
- AR18 (finding 3);
- AR6, if finding 5 is decided as "pin";
- the `from mediathek.prompts import planner` case, if finding 4 is decided
  as (a).

## Not checked

- **A real Langfuse round trip** (live-check rule 3). B9 was probed offline
  in round 1 only.
- **AC1's fresh clone and AC2's fault injection** were not repeated.
  `pyproject.toml`, `uv.lock` and the `package.json` scripts are unchanged
  since round 1.
- **The kit mutants K1–K3 and K8–K12** were not re-run. Their lines are
  unchanged since round 1.
- **Dynamic or aliased imports** are not caught, by design (finding 7).
- **`sampled:`** was not computed, because the verdict is not attest.
- **Linux and macOS** were not tried; Windows only.

## Live check

- **Owed:** rule 1 (`src/mediathek/cli.py` is an entry point and
  `src/mediathek/tracing.py` an integration adapter) and rule 3 (the
  real-key Langfuse display).
- **When and where:** after the rework, in the worktree
  `C:/Users/eric/src/mediathek-assistant-wt/1-stack-and-skeleton`.
- **Steps:**
  1. Make sure there is no `.env`. Run `uv run mediathek config`.
     - You should see `tracing: off`, and `anthropic_api_key`,
       `langfuse_public_key` and `langfuse_secret_key` all `unset`.
  2. Run `cp .env.example .env`. Fill in your real `LANGFUSE_PUBLIC_KEY` and
     `LANGFUSE_SECRET_KEY`. If you self-host, set `LANGFUSE_HOST`, because
     `LANGFUSE_BASE_URL` is not read. Run `uv run mediathek config`.
     - You should see `tracing: on`, both keys as `set`, your host on the
       `langfuse_host:` line, and no key value anywhere.
  3. In `.env`, set `LANGFUSE_SECRET_KEY=` (empty). Run
     `uv run mediathek config`.
     - You should see `tracing: off` and `langfuse_secret_key: unset`.
       Restore the key afterwards, or delete `.env`.
  4. Run `uv run mediathek ask "Hitzewelle"`, then `echo $?`.
     - You should see `not implemented yet: the assistant arrives with the
       later intents`, and `2`.
  5. Run `git status --short`.
     - `.env` must not appear.
- No trace is expected in Langfuse yet.

## Verified myself vs. taken on trust

Verified myself:

- **Reviewer:** `npm run verify` exits 0: 375 kit tests, ruff "All checks
  passed!", "42 files already formatted", mypy "Success: no issues found in
  10 source files", and "56 passed".
- **Reviewer:** `npm run check:intent` exits 1, with the owed live check as
  its only error.
- **Reviewer:** AC9, with a junk environment (keys,
  `MEDIATHEK_MAX_WORKERS=3`, `LANGSMITH_TRACING`, `LANGCHAIN_TRACING_V2`)
  and a junk `.env` (with `OTHER=1`): 56 passed. The `.env` was deleted
  afterwards.
- **Reviewer:** ran the CLI by hand: `config` with and without `.env`;
  `ask` exits 2; a bare `mediathek` prints usage and exits 2.
- **Reviewer:** AC12, `git check-ignore` prints all three paths.
- **Reviewer:** the checker probes behind findings 4 and 7.
- **Reviewer:** the 28 mutants in the table.
- **Reviewer:** `main` is `b840853`, the merge-base, and untouched.
- **Coordinator, re-run:** `npm run verify` exits 0: "pass 375 / fail 0",
  "All checks passed!", "42 files already formatted", "Success: no issues
  found in 10 source files", and "56 passed".
- **Coordinator, re-run:** `npm run check:intent` exits 1, with the owed
  live check as its only error (quoted above).
- **Coordinator, re-run:** AR6, AR9, AR18, AR12 and AR13 against
  `npm run verify:py`. All SURVIVED, matching the reviewer.
- **Coordinator, re-run:** the kills the rework claimed:
  - P3 KILLED (`test_unrelated_dotenv_key_is_ignored`);
  - P24 KILLED (`test_whitespace_environment_credential_is_unset`,
    `test_whitespace_secret_key_means_tracing_off`);
  - C11 KILLED (`test_no_command_is_usage_error`);
  - K4–K7 each KILLED on the full `npm run test:kit` (374 pass, 1 fail
    each).

  All match the reviewer and the implementer.
- **Coordinator, re-run:** every restore was byte-identical, and the final
  `git status --short` is clean.

Taken on trust:

- the round 1 results for the unchanged lines (K1–K3 and K8–K12, AC1, AC2).

# Round 1 (history)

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
