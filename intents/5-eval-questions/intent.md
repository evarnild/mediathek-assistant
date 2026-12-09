<!-- generated-by: mediathek-assistant/intent@0.3.0 -->
# §5 — The eval question set: 20 research questions with what a good answer must contain

**Type:** feature
**Originator:** me (owner)
**Source:** `OUTLINE.md` → "Plan", Session 1, step 4; `docs/specs/README.md`,
row 1.4 ("`evals/questions.yaml`, not started"); `OUTLINE.md` → "Things to
keep straight" (the holdout rule)

## Problem

The project exists to answer "When is multi-agent worth it over a single
agent, measured on quality, cost and latency?" (`OUTLINE.md` → "Why this
project exists"). Answering it needs a fixed set of questions that both
systems run on, and a stated standard for each answer. Neither exists:
there is no `evals/` folder.

The outline asks for:
- "20 questions written with Eric";
- a mix of:
  - simple lookups ("latest ZDF documentary on X");
  - breadth questions ("a topic across formats and years");
  - tricky ones ("ambiguous terms, little coverage");
- each with "notes on what a good answer must contain".

Later steps depend on it:
- the LLM judge (3.3) scores answers against these notes;
- `run_eval.py` (3.4) runs "baseline versus graph on all 20 questions";
- the outline says to keep 5 questions as a holdout. Prompts must never be
  tuned on the eval questions and then reported on the same set without
  saying so.

Without the set written down before the graph exists, the questions would
risk being chosen to suit whichever system is ahead.

## Outcome

- **The question set.** `evals/questions.yaml` holds exactly 20 questions:
  - each with a stable id, its kind (simple, breadth or tricky), and notes
    on what a good answer must contain;
  - all three kinds present, in proportions the spec sets;
  - 5 of them marked as the holdout.
- **The owner wrote or approved every question and every note.** The
  file's history or its header says so.
- **The file is checked.** A test loads the file and fails on any of these:
  a missing field, a duplicate id, a wrong count, a wrong holdout size, or
  an unknown kind. The suite still makes no network or model call.

## Constraints

- **Owner's content.** The questions and notes are the owner's.
  - An agent may propose candidates and wording. The owner decides what
    goes in.
  - No question is copied from the live checks of §4, which used "your own
    questions, not eval questions".
- **Holdout discipline.** The 5 holdout questions are marked in the file,
  and no prompt is tuned on them (`OUTLINE.md`). Tuning on the other 15 is
  allowed, but must be said when results are reported.
- **The data drifts.** The film list changes daily, and entries expire.
  - Notes state criteria a good answer meets, such as "at least two
    formats", "a quote with a timestamp" or "says when coverage is thin".
    They do not name fixed hit ids that may disappear.
  - The date the set was written is recorded, so "latest" can be judged.
- **No live calls in the suite.** Writing the notes may use cached
  `mediathek search` results the owner runs. The MediathekViewWeb usage
  rule applies: `OVERVIEW.md` says heavy eval runs wait for the owner to ask
  the MediathekView project. This intent runs no eval; it only writes the
  set.
- **No personal data, nothing ZDF-internal.** Questions are about public
  programmes only, and the project says "prototype on public film-list
  data".
- **Boundaries.** `evals/` sits outside `src/mediathek/`.
  - If the spec adds a loader that the product imports, it goes in a layer
    from `tests/test_architecture.py`'s table.
  - Otherwise the loader lives with the evals, and only the test reads it.
- **Out of scope:**
  - the judge and its rubric (3.3);
  - `run_eval.py` and the comparison (3.4);
  - `labels.csv`;
  - running either system on the set.

## Type-specific questions

### Feature
- **Users:**
  - The owner, who writes and approves the set and later reports results
    from it.
  - The judge (3.3) and `run_eval.py` (3.4), which read it.
  - An interviewer, indirectly: the set is what the comparison's numbers
    rest on.
- **What exists today:** nothing. There is no `evals/` folder. The only
  questions so far are the owner's own live-check questions for §4, which
  are kept apart from the set on purpose.
- **Open design questions** for the spec to settle:
  1. **The schema.** Beyond id, kind, question, notes and holdout: is there
     a language field (German or English, and does the answer have to be in
     that language), and an optional channel or date scope? Are the notes
     free text or a list of must-contain items, which is easier for the
     judge to score item by item?
  2. **The mix.** How many simple, breadth and tricky questions, and how
     are the 5 holdouts spread across the kinds? For example 7/7/6, with
     holdouts of 2/2/1.
  3. **How the questions get written.** Either the owner writes all 20, or
     an agent proposes candidates grounded in cached search results and the
     owner edits and approves them. Either way, how is the owner's approval
     recorded: a header line, or the commit?
  4. **"Latest" and drift.** Is there an "as of" date per question or for
     the whole set? What does a note say when the right answer depends on
     the day it runs?
  5. **The loader.** Is it a small typed loader (pydantic) that 3.3 and 3.4
     reuse, or only a test that reads the YAML? Where does it live? PyYAML
     would be a new dependency and needs a line in the plan, and JSON would
     avoid it. The outline names `questions.yaml`.
  6. **Language.** German questions, English questions, or a mix? The
     outline's example question is English, while the data is German.

## Assumptions I made

- **Type: feature.** The work adds a file format, a check and probably a
  loader that later steps import, so it is more than a one-file
  adjustment. Twenty questions with notes also pass the adjustment limit of
  60 lines.
- **Review tier: left empty,** so the path table decides. `evals/questions.yaml`
  is not a Reviewed path, and only the judge's rubric in `evals/judge.py`
  is. The questions are not a prompt the product ships.
- **Not blocked by §4.** The set doesn't depend on the baseline's code. §4
  is linked as related work only, since it defines the `Answer` shape the
  notes describe.
- **Notes as criteria, not hit ids,** because of the drift.
- **The holdout is fixed when the set is written,** not chosen at run time.
- **The step number.** "1.4 from spec/readme.md" was read as the
  `docs/specs/README.md` row for outline step 1.4.
