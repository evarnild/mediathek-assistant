# Progress

<!-- Working notes only (OUTLINE.md "PROGRESS.md format"). An intent's status and
gates are not kept here: they live in metadata.yml and show in `npm run queue`. -->

mode: SDLC (default)
current step: 1.2 done: §2 api client merged 2026-12-08 (a4476e6), §3 subtitles merged 2026-12-08 (cbd970a)
last session: 2026-12-08 — §3 `subtitles.py` (TTML to timestamped cues, refusing any DOCTYPE or ENTITY and over 2 MB), `MediathekClient.subtitles` (https only, no redirects, streamed to the cap, cached under `data/cache/subtitles/`, `.missing` markers for 404 and 410), `mediathek subtitles`, one real EBU-TT-D excerpt. Before that, 2026-12-07 — §2 MediathekViewWeb client: `search.py` (query, hits, parsing, cache key), `api.py` (disk cache, one request per second, retries), `mediathek search`, recorded fixtures
results so far: none yet
decisions:
- Stack: Python 3.12 + uv, pydantic, langfuse; langgraph, langchain-anthropic, httpx and langgraph-checkpoint-sqlite arrive with the intent that first imports them.
- Models: strong (planner, synthesiser, verifier) is Sonnet 5.5 (`claude-sonnet-5-5`), the owner's choice for now; workers use Haiku 5.5 (`claude-haiku-5-5`). Both are settings, overridable by `MEDIATHEK_MODEL_*`.
- Run budget is in tokens (200000), not money: token counts come from the API, a price table would drift.
- `since` is a client-side filter with an honest `filtered_out` count: the service has no date field. The cache key is the request body sent, so `since` shares an entry with the same query without it.
- Layers are enforced by `tests/test_architecture.py` (core, adapters, agents, entry), with no extra dependency.
open questions:
- Langfuse host: cloud or self-hosted (the default is the cloud URL).
- MediathekViewWeb usage terms: none published as of 2026-12-07. Ask the MediathekView project (or re-check) before the eval runs of steps 3.3-3.4.
- Loose channel matching: the query `zdf` returned a `ZDF-tivi` hit. The client does not filter on the exact channel; the planner intent decides whether to.
next: 1.3 `baseline.py`
later: docs/backlog.md (distil a tagger; after session 1)
