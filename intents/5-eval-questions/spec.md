<!-- generated-by: mediathek-assistant/spec@0.3.0 -->
# §5 spec — The eval question set: 20 research questions with what a good answer must contain

Accepted intent: [intent.md](intent.md)

Written against `main` at `232c169`. §4 (the baseline) is not merged there.
This intent does not need it: the set describes answers, and it doesn't
run anything.

## Sources that apply

| Source | What it settles |
| --- | --- |
| `OUTLINE.md` → "Plan", Session 1, step 4 | "`evals/questions.yaml`: 20 questions written with Eric, mixing simple lookups ("latest ZDF documentary on X"), breadth questions (a topic across formats and years) and tricky ones (ambiguous terms, little coverage); each with notes on what a good answer must contain." |
| `OUTLINE.md` → "Things to keep straight" | "Never tune prompts on the 20 eval questions and then report on the same set without saying so. Keep 5 questions as a holdout." |
| `OUTLINE.md` → "Layout" | `evals/` holds `questions.yaml # 20 test questions` and `judge.py, run_eval.py, labels.csv`. |
| `OUTLINE.md` → Session 3, steps 3–4 | The judge scores "relevance, coverage of the question, factual and link accuracy, quote accuracy and usefulness for an editor". `run_eval.py` runs "baseline versus graph on all 20 questions". |
| `OUTLINE.md` (opening) | An answer is "a sourced overview: programmes grouped by format, short summaries, links, timestamped quotes and open questions". |
| `OUTLINE.md` → "Data source and its limits" | The data is MediathekViewWeb, a public film list; "don't publish the dataset". |
| `intents/4-single-agent-baseline/spec.md` | The `Answer` shape (B1): groups, items, quotes, open questions, `complete`, `stop_reason`. It also says "answer in the question's language". |
| `CLAUDE.md` → "Architecture" | The four layers. A new module is added to `tests/test_architecture.py`'s table. "Nothing in the suite touches the network." |
| `CLAUDE.md` → "Conventions" | "No new dependency arrives without a line in the intent's `plan.md` saying why." |
| Owner's answers, 2026-12-09 | 1a: an agent proposes candidates, and the owner keeps, edits or drops them. 2a: 7 simple, 7 breadth, 6 tricky, with the holdout at 2, 2 and 1. 3a: mostly German, about 5 English. |

## Behaviour

### The file: `evals/questions.yaml`

- **B1. The set's header.** A YAML mapping with:
  - `version: 1`;
  - `as_of`: an ISO date, the day the set was written. "Latest" and
    "recent" in a question are judged against it;
  - `approved`: empty, or an ISO date (optionally followed by `by-agent`)
    the day the owner approved the set;
  - `questions`: a list of exactly 20 entries.
- **B2. One question.** A mapping with:
  - `id`: `q01` to `q20`, unique;
  - `kind`: `simple`, `breadth` or `tricky`;
  - `language`: `de` or `en`. The answer is expected in that language;
  - `question`: the question as a user would type it, 10 to 300
    characters, one line;
  - `holdout`: `true` or `false`;
  - `must_contain`: 2 to 6 criteria. Each is one sentence, at most 200
    characters, that a reader or the judge can check against an `Answer`;
  - `scope` (optional): `channel` (a channel name as the film list spells
    it) and/or `since` (an ISO date), when the question itself restricts
    them;
  - `why` (optional): one sentence on what the question tests, for the
    owner and the comparison write-up, not for the judge.
- **B3. The mix.**
  - Exactly 7 `simple`, 7 `breadth` and 6 `tricky` questions.
  - The holdout is exactly 2 simple, 2 breadth and 1 tricky (5 in all).
  - Between 4 and 6 questions have `language: en`; the rest are `de`.
- **B4. The criteria are judged against the answer, never against fixed
  data.** A criterion never names a hit id, a URL or an exact title that
  must appear. It states a property of a good answer, for example:
  - "names at least two formats";
  - "gives a timestamped quote";
  - "says that coverage is thin, or lists an open question about it";
  - "every item is from 2024 or later";
  - "answers in German".

  Each `tricky` question has at least one criterion on how the answer
  handles the difficulty, such as stating the ambiguity, asking or noting
  which meaning it took, or admitting little coverage.

### The candidates: `evals/candidates.yaml`

- **B5. Spares for the owner's choice.** The same schema as B2, holding 8
  to 12 further proposed questions with ids `c01`, `c02` and so on. The
  owner swaps them into `questions.yaml` at will. It has no mix or count
  rule beyond B2, and nothing reads it except the loader's test.

### The loader: `src/mediathek/evalset.py` (adapters)

- **B6. Typed models.** Frozen pydantic models `Scope`, `EvalQuestion` and
  `EvalSet` mirror B1–B2, with the field limits of B2. Unknown keys are an
  error.
- **B7. `load_eval_set(path) -> EvalSet`** reads the file as UTF-8, parses
  it with `yaml.safe_load`, and validates it.
  - With `strict=True` (the default), B3's counts and holdout split are
    enforced too.
  - `strict=False` checks only the per-question schema. It is used for
    `candidates.yaml`.
  - Any problem raises `EvalSetError` with every problem listed, each as
    `<question id or field>: <what is wrong>`. It never raises a raw
    traceback type.
- **B8. Convenience views.** `EvalSet.holdout()` and `EvalSet.tuning()`
  return the 5 holdout questions and the 15 others, in file order. The
  judge (3.3) and `run_eval.py` (3.4) use them. That way "report on the
  holdout separately" is one call, not a filter each script re-writes.

### How the set is written (owner's decision 1a)

- **B9. Agent proposal, owner decision.**
  - The build proposes about 30 questions in all: 20 in `questions.yaml`
    meeting B3, and the rest in `candidates.yaml`.
  - The proposals cover ZDF and other public broadcasters' typical
    subjects: documentaries, news magazines, science, history, culture,
    sport, regional programmes and children's programmes.
  - They are written without calling MediathekViewWeb. The build's agents
    never touch a live system, so coverage is a guess the owner checks.
  - `approved` is left empty by the build.
- **B10. The owner's approval.**
  - The owner reads both files. They keep, edit, swap or rewrite
    questions and criteria, and may run `uv run mediathek search` to check
    coverage.
  - The approval is the date in `approved`. The owner writes it, or an
    agent writes `<date> by-agent` on their request.
  - It is the live check of this intent: `live_checked` is recorded with
    it.

### Docs

- **B11.**
  - `evals/README.md`, a short file covering:
    - what the set is for;
    - the holdout rule, quoted from `OUTLINE.md`;
    - that the criteria judge the answer, not fixed data;
    - how to swap in a candidate.
  - `docs/specs/README.md`: row 1.4 links this spec.
  - `PROGRESS.md` is updated as usual.

## Interpretations

- **"20 questions written with Eric."** This is read as an agent proposal
  edited and approved by the owner (decision 1a). The approval date in the
  file is the record. *(The comment heads `questions.yaml`.)*
- **"Notes on what a good answer must contain."** This is read as a list of
  checkable criteria (`must_contain`), not free prose. The judge (3.3) can
  then score them one by one, and a reader can tick them. *(Comment at
  `EvalQuestion`.)*
- **"Latest ZDF documentary on X".** "Latest" depends on the day the eval
  runs. The set's `as_of` date anchors it. The criteria say what a good
  answer does: names the newest matching programme it found, with its date.
  They never say which programme that is. *(Comment at `as_of`.)*
- **"Keep 5 questions as a holdout."** The holdout is fixed when the set is
  written, and spread across the kinds (decision 2a), so each kind is
  represented in both halves. *(Comment at `holdout()`.)*
- **Where the loader lives.** `OUTLINE.md`'s layout puts the evals'
  scripts in `evals/`, outside the package. The loader goes in the package
  as `mediathek.evalset` (adapters, because it reads a file). The scripts of
  3.3 and 3.4, the tests and any later caller can then import it without
  path tricks. *(Module docstring.)*

## Acceptance criteria

- **AC1.** `load_eval_set("evals/questions.yaml")` returns 20 questions. The
  mix is 7/7/6, the holdout is 2/2/1, and 4–6 questions are English. (test:
  `tests/test_evalset.py::test_the_committed_set_is_valid`)
- **AC2.** `load_eval_set("evals/candidates.yaml", strict=False)` succeeds,
  and no id or question text repeats one in `questions.yaml`. (test:
  `test_the_candidates_are_valid_and_distinct`)
- **AC3.** Each schema rule of B2 is rejected with an `EvalSetError` naming
  the question and field:
  - a missing field, an unknown key, a bad kind or language;
  - a duplicate id;
  - a question that is too long, too short or has a line break;
  - fewer than 2 or more than 6 criteria;
  - a bad `since`.

  (tests: parametrized fixtures in `tests/test_evalset.py`)
- **AC4.** Each B3 rule is rejected under `strict=True` and allowed under
  `strict=False`:
  - 19 or 21 questions;
  - 8 simple;
  - 4 or 6 holdouts;
  - a holdout split of 3/1/1;
  - 3 or 7 English questions.

  (tests)
- **AC5.** No committed criterion contains `http`, `www.` or a hit-id-like
  token (a 20+ character run of `[A-Za-z0-9+/=]`). Every tricky question has
  a criterion on its difficulty. That is checked by the owner in B10, and a
  test checks the first part.
  (test: `test_criteria_name_no_link_or_hit_id`)
- **AC6.** `holdout()` and `tuning()` return 5 and 15 questions, disjoint,
  in file order. (test)
- **AC7.** A YAML syntax error, a non-UTF-8 file and a missing file each
  raise `EvalSetError`, not a raw `yaml` or `OSError` exception. (tests)
- **AC8.** `yaml.safe_load` is used, never `yaml.load`. (test: a file with a
  `!!python/object` tag raises `EvalSetError`)
- **AC9.** `tests/test_architecture.py` lists `evalset` in the adapters
  layer, and the suite still makes no network call. (test: the existing
  architecture test; `npm run verify`)
- **AC10. The owner's check (the live check).** The owner reads
  `questions.yaml` and `candidates.yaml`, and edits them until every
  question is one they'd ask and every criterion is one they'd judge by.
  The owner may run `mediathek search` for coverage. Then `approved` is set,
  `verify` stays green after the edits, and `live_checked` is recorded.

## Non-functional

- **Boundaries.**
  - `src/mediathek/evalset.py` is in the adapters layer: file I/O, pydantic
    and yaml. Nothing in core imports it.
  - The data files live in `evals/`, outside the package, and are not
    shipped in the wheel.
- **Data.**
  - No personal data.
  - The questions are about public programmes. They contain no film-list
    data, no hit ids and no URLs (B4, AC5).
  - Nothing from the dataset is published, as `OUTLINE.md` requires.
- **Model use.** None. No model is called to write, check or load the set.
  Candidate questions are drafted by the build agent itself, as text.
- **Autonomy.**
  - The build proposes; only the owner approves (B10).
  - No agent sets `approved` without the owner's request in the
    conversation.
  - No live MediathekViewWeb or model call is made.
- **New dependency.** PyYAML, declared directly. It is already in `uv.lock`
  as a dependency of `langchain-core`, so nothing new is installed. The
  plan gives the justification line. `types-PyYAML` is added for mypy
  strict, as a dev dependency.

## Out of scope

- the judge, its rubric and `labels.csv` (3.3);
- `run_eval.py`, the runs and the comparison (3.4);
- running the baseline on the set, and tuning anything on it;
- checking the questions against live coverage by machine;
- English translations of the German questions.

## Assumptions I made

- **The field set** (B2). `language`, `scope` and `why` were added beyond
  the outline. `language` serves the owner's decision 3a, and the
  baseline's "answer in the question's language" rule.
- **Ids are `q01`–`q20`.** They are positional labels and stay stable when
  a question's text is edited. A swapped-in candidate takes the id of the
  question it replaces.
- **4–6 English questions** reads "about 5" with a tolerance of one, so
  the owner can swap without breaking the check.
- **A question's length is 10–300 characters, with 2–6 criteria of at most
  200 characters each.** These limits keep a question to what a user would
  type, and the criteria scorable.
- **The candidates file exists** so that decision 1a ("about 30
  candidates") leaves the spares visible and reusable, not lost in a chat.
- **The loader goes in the package, not `evals/`** (Interpretation above).
  The kit's `CORE_CODE` list doesn't change, because `evalset` is not core.
- **The owner's approval is this intent's live check** (B10, AC10). No
  runtime path changes, but the content is the owner's to judge, so the
  intent is not finished without it.
- **`types-PyYAML` as a dev dependency** for mypy strict. If mypy is happy
  without it, the plan drops it.
