<!-- generated-by: mediathek-assistant/konmari@0.1.0 -->
# §9 KonMari record

outcome: kept
base: 0291656

## Tidied
- 2e2c79a — src/mediathek/state.py — §9's new `_Frozen` base repeated what `Item`, `Group`, `Quote`, `Answer` and `Tally` each spell out (`model_config = ConfigDict(frozen=True)`). All ten frozen models now share the one base, which moves to the top of the module (principle 5). Behaviour is unchanged because the config is inherited, and the review's killed state mutants (S7, S10, S10b, S13, S19, S21) sit on lines this commit does not touch. `state.py` goes from 499 to 489 lines, which gives §15 some headroom. No file is budgeted (`npm run size:baseline` gives `{}`), so `scripts/size-baseline.json` is unchanged.

## Looked at and left
- The worker's attempt loop in `nodes.py` (model error, refusal, tool args, retry with `_correction`) mirrors the planner's. The plan says this is on purpose, and the helpers (`_usage`, `_refusal`, `_tool_args`, `_cut`, `_correction`) are already shared. What is left differs per node: the gap text, the return shape and the validator.
- `_reply_problems` (`nodes.py`) formats `loc: msg` from a `ValidationError`. `state._path` with `_brief_problems` and `cli._describe` do the same. `nodes` cannot import `cli`, and `_path` is private to `state`. Sharing it would mean a public error-formatting helper in the core and moving three call sites, two of them outside this diff. That is proposed below, not done here.
- `cli._research_failed`, `_plan_failed` and `_ask_failed` share a shape, but each prints its own command prefix and its own stats line. The new one follows its neighbours. Folding them is a different reason to change.
- `cli._worker_hit_lines` and `cli._hit_line` look alike, but they format different types (`CondensedHit`, `Hit`) with different separators (` | ` from spec B13, and two spaces for `search`). They stay apart.
- `cli._research_stats` and `_plan_stats` have different keys (`searches` against `model`), as their specs require.
- `search_worker`'s `task = state` alias in `nodes.py`: the `WorkerNode` Protocol names the parameter `state`, and the alias reads better than `state.brief`. It costs one line, so it is not worth the churn.
- The `searches += 1` counter in the worker equals `len(brief.queries())`. It is left as it is because it sits on review-mutated lines and reads directly.
- `tests/fakes.py` `KeyedChatModel` duplicates no existing fake. It answers by key rather than by order, which the parallel tests need.
- The pydantic import in `state.py` wraps to 8 lines because one line would be 102 characters, over the 100-character limit.

## Proposed refactor intents
- One validation-error formatter in the core: a public `state` helper (for example `problem_lines(error, prefix=())`) that gives the `<path>: <message>` lines. `state._brief_problems`, `nodes._reply_problems` and `cli._describe` would all use it, so a `ValidationError` reads the same way everywhere, with principle 4 as the reason. It touches code outside §9's change, so it is a `refactor` intent and is not done here.
