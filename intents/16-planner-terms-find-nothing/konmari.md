<!-- generated-by: mediathek-assistant/konmari@0.1.0 -->
# §16 KonMari record

outcome: kept
base: f764f058422657d4ed613a10cc42a6facda71fdf

## Tidied
- 86231a8 — src/mediathek/state.py — `WorkerResult.searches` back on one line with a trailing comment, like the fields around it. The reworded comment had pushed ruff into a three-line parenthesised default. `le=4` is unchanged, so mutants T1 to T3 are still killed.

## Looked at and left
- `broader_terms` and `_PUNCTUATION` in search.py: the other word handling in the package (`" ".join(text.split())` in baseline, state and subtitles) normalises whitespace and does not filter words, so it is not a duplicate (principle 5).
- The worker's `search` closure and fallback loop in nodes.py: tight already. `broader` is computed even when there are hits, but moving it into the condition would touch the N1/N2/N8 lines for no real gain, and §15 edits nodes.py in parallel. The model-retry loops were left alone as instructed.
- The literal `4` in `le=4`: one use, with its reason in the comment. A named constant would be a separate choice (principle 4), and nothing else reads it.
- `import re` inside `test_the_prompts_examples_use_no_format_word_in_their_terms`: a test file, edited only when a move forces it.
- planner.md: the wording is pinned by the prompt tests. It is left as is.

## Proposed refactor intents
- none
