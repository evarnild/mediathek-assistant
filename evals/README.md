# The eval question set

`questions.yaml` holds the 20 research questions that the baseline and the graph both answer
(7 simple, 7 breadth, 6 tricky; 4 to 6 in English). Each carries `must_contain`: checkable
properties of a good answer, which the LLM judge (3.3) scores one by one and a reader can tick.
Load it with `mediathek.evalset.load_eval_set`; `EvalSet.holdout()` and `.tuning()` split it.

**The holdout rule** (`OUTLINE.md`, "Things to keep straight"): "Never tune prompts on the 20
eval questions and then report on the same set without saying so. Keep 5 questions as a
holdout." Five questions are marked `holdout: true` (2 simple, 2 breadth, 1 tricky). Tune on
`tuning()` only, and report the holdout separately.

**The criteria judge the answer, not fixed data.** They never name a hit id, a URL or an exact
title, because the film list changes. "Latest" and "recent" are read against `as_of`.

**The set is a proposal** until the owner sets `approved` (a date, optionally followed by
` by-agent`). It was written without calling the film list, so coverage is a guess: check it
with `uv run mediathek search "<terms>"`.

**Swapping in a candidate.** `candidates.yaml` has spares in the same schema. Copy one into
`questions.yaml` in place of a question, give it that question's id (`q01` to `q20`), keep the
mix and the holdout split, and run `uv run pytest tests/test_evalset.py`.
