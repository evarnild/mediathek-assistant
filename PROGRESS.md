# Progress

<!-- Working notes only (outline.md "PROGRESS.md format"). An intent's status and
gates are not kept here: they live in metadata.yml and show in `npm run queue`. -->

mode: SDLC (default)
current step: 0 (§1 skeleton)
last session: 2026-12-07 — §1 stack and skeleton: uv project, typed settings, Langfuse hook (off without keys), stub CLI, layer test, kit bookkeeping
results so far: none yet
decisions:
- Stack: Python 3.12 + uv, pydantic, langfuse; langgraph, langchain-anthropic, httpx and langgraph-checkpoint-sqlite arrive with the intent that first imports them.
- Models: strong (planner, synthesiser, verifier) is Sonnet 5.5 (`claude-sonnet-5-5`), the owner's choice for now; workers use Haiku 5.5 (`claude-haiku-5-5`). Both are settings, overridable by `MEDIATHEK_MODEL_*`.
- Run budget is in tokens (200000), not money: token counts come from the API, a price table would drift.
- Layers are enforced by `tests/test_architecture.py` (core, adapters, agents, entry), with no extra dependency.
open questions:
- Langfuse host: cloud or self-hosted (the default is the cloud URL).
later: docs/backlog.md (distil a tagger; after session 1)
next: 1.1 api.py (the MediathekViewWeb client, cache, one request per second, recorded-response tests)
