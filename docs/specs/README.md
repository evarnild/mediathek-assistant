# Specs index

This is an index only. A spec's text lives in `intents/<id>-*/spec.md`, once
(principle 4); nothing else lives in `docs/specs/`. Each row links to the spec
of the § that builds the outline step, or says "not started".

| Outline step | What | Spec |
| --- | --- | --- |
| 0 | Skeleton | [§1](../../intents/1-stack-and-skeleton/spec.md) |
| 1.1 | `api.py` | [§2](../../intents/2-mediathek-api-client/spec.md) |
| 1.2 | `subtitles.py` | [§3](../../intents/3-subtitles/spec.md) |
| 1.3 | `baseline.py` and `cli.py` | [§4](../../intents/4-single-agent-baseline/spec.md) |
| 1.4 | `evals/questions.yaml` | [§5](../../intents/5-eval-questions/spec.md) |
| 2.1 | `state.py` and planner | [§8](../../intents/8-graph-state-and-planner/spec.md) |
| 2.2 | `search_worker` with `Send` fan-out | [§9](../../intents/9-search-workers/spec.md) |
| 2.3 | `subtitle_reader` and `synthesiser` | [§15](../../intents/15-subtitle-reader-and-synthesiser/spec.md) |
| 2.4 | Langfuse tracing per node, cost tally | [§17](../../intents/17-tracing-and-cost-per-node/spec.md) |
| 3.1 | Verifier with loop limit | not started |
| 3.2 | `editor_review` with `interrupt()` | not started |
| 3.3 | LLM judge | not started |
| 3.4 | `run_eval.py` and the comparison | not started |
| 3.5 | Security check (injected instructions) | not started |
