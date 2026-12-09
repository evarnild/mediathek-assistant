<!-- generated-by: mediathek-assistant/build-plan@0.3.0 -->
# §5 plan — The eval question set: 20 research questions with what a good answer must contain

Intent: [intent.md](intent.md) · Spec: [spec.md](spec.md)

Approved before any code exists. If the plan turns out wrong mid-execution,
stop, fix the plan, and re-approve — don't push through.

## Goal

Build three things:
- a typed, strictly checked loader for the eval set, in
  `mediathek.evalset`;
- the proposed set itself: `evals/questions.yaml` with 20 questions, and
  `evals/candidates.yaml` with 8 to 12 spares;
- a short `evals/README.md`.

After that, the owner only has to read, edit and approve. The owner's
approval (spec B10, AC10) is the live check and is not part of the build.

## Risks

- **Tests that pass whatever the code does.**
  - Each rule of B2 and B3 needs its own negative fixture, so that removing
    that one check fails one test.
  - The committed-file test (AC1) alone proves little, because a file that
    happens to be valid passes even with the checks gone.
- **The test working directory.** `tests/conftest.py:15-21` (autouse)
  `chdir`s every test into `tmp_path`. So the tests must find
  `evals/questions.yaml` from `Path(__file__)`, never by a relative path.
- **Unsafe YAML.** `yaml.load` with a full loader would build objects from
  tags. Only `yaml.safe_load` is allowed (AC8).
- **YAML type coercion.**
  - Unquoted `no`, `on` and `off` become booleans in YAML 1.1. Watch for a
    language code or a question text that coerces.
  - An unquoted date becomes a `date` object. `as_of`, `approved` and
    `since` must accept a parsed `date` and an ISO string alike.
  - Spec B1's `approved` may carry ` by-agent` after the date.
- **Merge overlap with §4.** §4 (in review on its own branch) also changes
  `pyproject.toml`'s dependency list, `uv.lock`, `PROGRESS.md` and
  `docs/specs/README.md`.
  - Whichever of §4 and §5 merges second will conflict there, and
    `npm run deliver` stops at a conflict.
  - Keep §5's edits to those files minimal and on separate lines: one
    dependency line, the 1.4 row only, and one PROGRESS line.
  - The owner decides the order and any rebase.
- **The content is a proposal.** The agent drafts questions without live
  data (spec B9), so a "little coverage" question may in fact have plenty.
  That is the owner's check in AC10, not something a test can show.
- **Stale line citations.** Re-check the lines below before launch.

## Verified against the codebase

Re-read on `main` at `f3bcad1` (2026-12-09).

- `tests/test_architecture.py:19-31`: `LAYERS` lists `api`, `tracing` and
  `config` as `ADAPTER`. A new module must be added there.
- `tests/test_architecture.py:33-43`: `CORE_FORBIDDEN` and
  `CORE_FORBIDDEN_PREFIXES` restrict only the core, so `yaml` is allowed in
  an adapter.
- `tests/conftest.py:15-21`: the autouse `isolated_environment` clears the
  `MEDIATHEK_`, `ANTHROPIC_`, `LANGFUSE_`, … variables and `chdir`s into
  `tmp_path`.
- `pyproject.toml:11-17`: the dependencies are httpx, langchain-core,
  langfuse, pydantic and pydantic-settings. PyYAML is not declared.
- `pyproject.toml:38-41`: mypy is strict over `src`, `tests` and `tools`,
  with the pydantic plugin.
- `pyproject.toml:46-51`: the dev group is mypy, pytest and ruff.
- `uv.lock:713-716`: `pyyaml` 6.0.4 is already locked (a dependency of
  `langchain-core`).
- `docs/specs/README.md:13`: row `| 1.4 | evals/questions.yaml | not started |`.
- `docs/architecture.md:39` and `CLAUDE.md:158`: the adapters row lists
  `api`, `tracing` and `config` and their I/O libraries.
- `evals/` does not exist on `main`.

## Where this goes

- **Modules touched:**
  - `tests/test_architecture.py`: `"evalset": ADAPTER`;
  - `pyproject.toml`: `pyyaml` in the dependencies, and `types-PyYAML` in
    the dev group;
  - `uv.lock`;
  - the adapters row in `docs/architecture.md:39` and `CLAUDE.md:158`: add
    `evalset`, and `yaml` to the I/O libraries;
  - `docs/specs/README.md` (row 1.4);
  - `PROGRESS.md`.
  - The "Today only …" sentence in `CLAUDE.md` is **not** touched, because
    §4 edits that line. It is noted in Progress for whichever intent merges
    second.
- **New modules:**
  - `src/mediathek/evalset.py`: the eval set's models, loader and
    holdout/tuning views (spec B6–B8).
  - `evals/questions.yaml`, `evals/candidates.yaml` and `evals/README.md`:
    data and docs, outside the package (spec B1–B5, B11).
  - `tests/test_evalset.py`.
- **Why there:** `evalset` reads a file, so by `docs/architecture.md`
  principle 1 it is an adapter, not core. It sits in the package, as spec
  Interpretation "Where the loader lives" says, so that 3.3 and 3.4 can
  import it.
- **Budget lines:** none. Every touched file stays under 500 lines.
- **New dependencies:**
  - `pyyaml`: spec B7, parsing the YAML the outline names. It is already in
    `uv.lock`, so nothing new is installed.
  - `types-PyYAML` (dev only): mypy strict needs stubs for `yaml`. It is
    the one new download.

## Subtasks

1. **Dependencies.**
   - Add `pyyaml>=6.0.4` to `[project].dependencies` and `types-PyYAML` to
     the dev group.
   - Run `uv lock` and `uv sync --locked`. Commit `pyproject.toml` and
     `uv.lock` together.
2. **The loader** (tests first).
   - `src/mediathek/evalset.py`, with:
     - `Scope`, `EvalQuestion` and `EvalSet` (frozen, `extra="forbid"`);
     - `EvalSetError`;
     - `load_eval_set(path, *, strict=True)`;
     - `holdout()` and `tuning()`.
   - Add `evalset` to `LAYERS`.
   - Each limit of B2 is a named module constant.
   - Error texts are `<question id or field>: <what is wrong>`, built from
     pydantic's `loc`.
3. **The proposed set.**
   - `evals/questions.yaml`: 20 questions meeting B1–B4. The header comment
     carries the "written with Eric" interpretation. `as_of` is the build
     day, and `approved` is empty.
   - `evals/candidates.yaml`: 8 to 12 spares.
   - The content rules:
     - German questions phrased as an editor would ask;
     - English ones about subjects where English makes sense (for example
       international topics);
     - the subjects of spec B9;
     - tricky questions mixing ambiguous terms (a word with two meanings, a
       person or place name shared by unrelated things) and thin coverage
       (niche or very recent topics);
     - quote every string that YAML could coerce.
4. **The docs.**
   - `evals/README.md`, as in spec B11.
   - The adapters rows in `docs/architecture.md` and `CLAUDE.md`.
   - Row 1.4 in `docs/specs/README.md`.
   - One `PROGRESS.md` line.
5. **Status.** Set `status: in-review` and write the Progress entry.

## Tests

`tests/test_evalset.py`. The fixtures are small YAML strings written into
`tmp_path`. A helper builds a valid 20-question set, so each negative test
changes one thing.

- **AC1** `test_the_committed_set_is_valid`. It loads
  `Path(__file__).parents[1] / "evals/questions.yaml"` strictly, and asserts
  the counts 7/7/6, the holdout 2/2/1 and 4–6 `en`.
- **AC2** `test_the_candidates_are_valid_and_distinct`. It loads the
  candidates with `strict=False`, and checks that no id or question text is
  shared with the set.
- **AC3:** one parametrized case per B2 rule:
  - each missing field;
  - an unknown key;
  - `kind: medium`;
  - `language: fr`;
  - a duplicate id;
  - an id `q21` or `x01`;
  - 9 and 301 characters;
  - a line break in a question;
  - 1 and 7 criteria;
  - a 201-character criterion;
  - `since: 2025-13-01`;
  - `holdout: "yes"`.

  Each asserts that `EvalSetError` names the question id and the field.
  Boundaries are included: 10, 300, 2, 6 and 200 pass.
- **AC4:** one case per B3 rule:
  - 19 and 21 questions;
  - 8/6/6;
  - 4 and 6 holdouts;
  - the split 3/1/1;
  - 3 and 7 `en`.

  Each fails strictly and passes with `strict=False`, and 4 and 6 `en` pass
  strictly.
- **AC5** `test_criteria_name_no_link_or_hit_id`, over both committed
  files.
- **AC6:** `holdout()` and `tuning()` give 5 and 15 questions, disjoint and
  in file order.
- **AC7:** a YAML syntax error, `b"\xff\xfe"` bytes and a missing path each
  give `EvalSetError`.
- **AC8:** a `!!python/object/apply:os.system` tag gives `EvalSetError`,
  and nothing runs.
- **The header:**
  - `as_of` and `approved` given unquoted or as strings;
  - `approved: 2026-12-10 by-agent` is accepted;
  - `approved: tomorrow` is rejected;
  - `version: 2` is rejected.
- **AC9:** the existing architecture test, with `evalset` in the table.
- **Mutation focus for review:**
  - each count constant;
  - each `strict` branch;
  - the holdout split check;
  - the id pattern;
  - `safe_load`;
  - the error wrapping.

## Validation

- `npm run verify` is green.
- `npm run check:intent` passes. The diff stays small: about 8 files and
  under about 700 lines including the YAML.
- **Live check:** the owner's approval (spec B10, AC10). The owner reads
  `evals/questions.yaml` and `evals/candidates.yaml`, may run
  `uv run mediathek search "<terms>"` to check coverage, and edits until
  satisfied. Then:
  - `approved: <date>` is set in `questions.yaml`;
  - `npm run verify` stays green;
  - `live_checked` is recorded.

  No runtime path changes, so `/review` may set `not-needed` by rule.
  Spec AC10 makes the check owed regardless, so `/review` should set it to
  `owed` and cite AC10.

## Assumptions I made

- **`types-PyYAML` is needed.** mypy strict on `import yaml` without stubs
  reports `import-untyped`. If the implementer finds the stubs already
  installed transitively, drop the dev line and say so in Progress.
- **`as_of` is the build day,** and the owner may change it when approving.
- **One combined commit per subtask,** as usual.
- **The candidates file is checked by the same loader,** non-strict, and
  nothing else reads it.
- **Version pin `pyyaml>=6.0.4`** matches the locked version.

## Progress

<!-- The implementer appends here, one entry per phase: date, commits, what
shipped, test counts, anything that diverged from the plan. Nothing above
this line is the implementer's to edit. -->

### Phase 1: subtasks 1-5 (2026-12-09)

- Commits: f559d1a (pyyaml, types-pyyaml; `uv lock` downloaded only types-pyyaml 6.0.12), a WIP loader commit, then the data/docs commit and a final status commit (see `git log`).
- Shipped: `src/mediathek/evalset.py` (frozen `Scope`, `EvalQuestion`, `EvalSet`, `EvalSetError`, `load_eval_set`, `holdout()`/`tuning()`), `tests/test_evalset.py` (75 tests), `evalset` in the architecture table, `evals/questions.yaml` (20: 7 simple, 7 breadth, 6 tricky; holdout 2/2/1; 5 English), `evals/candidates.yaml` (10), `evals/README.md`, adapters rows in `CLAUDE.md` and `docs/architecture.md`, spec row 1.4, one PROGRESS line. `approved` is empty.
- Tests: 369 pass in the suite. Mutation checks killed: each count constant, the English bounds, the criteria and question limits, the holdout split, the kind counts, `safe_load`, and the strict branch.
- Divergences: ids are `^[qc](01..20)$` so candidates (`c01`...) share the schema; strict mode does not additionally require `q` ids. Unquoted-date and `approved` forms are normalised to a string (`approved`) or a date (`as_of`, `since`). `CLAUDE.md`'s "Today only ..." sentence is NOT updated (§4 edits it); whichever of §4 and §5 merges second should add `evalset` there. Tricky-criterion quality is the owner's check (AC10); the test only checks 3+ criteria.

### Phase 2: review round 1 rework (2026-12-09)

- Resolutions: (1) `_read` also catches `ValueError` and `RecursionError`; tests for raw unquoted `since`/`approved` impossible dates and 2000 nested `[`. (2) a valid set with a `!!python/tuple` criterion list must raise (kills `full_load`). (3) ids `xq05`, `q050` rejected. (4) negative fixtures for `as_of` datetime strings and unquoted datetimes, `as_of: "1735603200"`, `since: 86400`, and unquoted `approved` datetimes. (5) `test_questions_must_be_a_list` loads non-strict and asserts "expected a list". (6) Correction: the Phase 1 entry says "5 English"; the committed set has 4 (q06, q11, q17, q19). Data not changed. (7) `version: true` and `1.0` rejected by a before-validator; tested. (8) comment at `ID_PATTERN`.
- Mutants killed by the full suite: S1 (no ^), S2 (no $), S3 (unanchored `_ISO_DATE`), S4 (no `_ISO_DATE` match), S5 (datetime guard in `_iso_date`), S6 (`return value`), S7 (datetime guard in `_approved`), S8 (`full_load`), S9 (no "expected a list").
- Tests: 384 pass in the suite (89 in `tests/test_evalset.py`... see verify).
- Count correction: `tests/test_evalset.py` has 90 tests; the whole suite 384 passed, and the kit tests 375.

### 2026-12-09: after the rebase onto 6791296 (coordinator)

§4 merged first; §5 was rebased onto main (conflicts in `PROGRESS.md` and `docs/specs/README.md`), so the commits above carry new hashes (`git range-diff`; e.g. f559d1a is now 777589d). The suite is now 574 passed, 90 of them in `tests/test_evalset.py`. Round 3's LOWs: pyyaml and types-pyyaml added to `CLAUDE.md`'s dependency sentence, and `konmari.md`'s hashes updated.
