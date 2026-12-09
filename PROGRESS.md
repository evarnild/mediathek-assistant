# Progress

<!-- Working notes only (OUTLINE.md "PROGRESS.md format"). An intent's status and
gates are not kept here: they live in metadata.yml and show in `npm run queue`. -->

mode: SDLC (default)
current step: 2.1 built: §8 the graph's state and planner (`mediathek plan`) in review after round-1 rework; live check owed. Before: §4 single-agent baseline (`mediathek ask`) in review; live check owed. Before: §2 api client merged 2026-12-08 (a4476e6), §3 subtitles merged 2026-12-08 (cbd970a)
last session: 2026-12-09 — §8 `GraphState` and `Plan`/`Brief` in `state.py`, the planner node (`Plan` tool bound unforced, one retry, refusal ends at once, tokens always counted), the START-planner-END graph and `mediathek plan`; tested with a scripted fake and an offline patched `ChatAnthropic`. Before that, 2026-12-08 — §4 `state.py` (answer schema, `build_answer` citation check), `baseline.py` (search and subtitles tools, hand-written tool-calling loop with step and token limits, run stats, one Langfuse trace), `prompts/baseline.md`, `mediathek ask`; tested with a scripted fake model only. Before that, §3 `subtitles.py` (TTML to timestamped cues, refusing any DOCTYPE or ENTITY and over 2 MB), `MediathekClient.subtitles` (https only, no redirects, streamed to the cap, cached under `data/cache/subtitles/`, `.missing` markers for 404 and 410), `mediathek subtitles`, one real EBU-TT-D excerpt. Before that, 2026-12-07 — §2 MediathekViewWeb client: `search.py` (query, hits, parsing, cache key), `api.py` (disk cache, one request per second, retries), `mediathek search`, recorded fixtures
results so far: none yet
decisions:
- Stack: Python 3.12 + uv, pydantic, langfuse, httpx and langchain-anthropic (§4); langgraph arrived with §8 (the owner chose a real graph now); langgraph-checkpoint-sqlite arrives with the intent that first imports it.
- Models: strong (planner, synthesiser, verifier) is Sonnet 5.5 (`claude-sonnet-5-5`), the owner's choice for now; workers use Haiku 5.5 (`claude-haiku-5-5`). Both are settings, overridable by `MEDIATHEK_MODEL_*`.
- Run budget is in tokens (200000), not money: token counts come from the API, a price table would drift.
- `since` is a client-side filter with an honest `filtered_out` count: the service has no date field. The cache key is the request body sent, so `since` shares an entry with the same query without it.
- The baseline's loop is hand-written over `ChatAnthropic` (no LangGraph): every limit is visible and testable with a fake model. It uses the strong model by default (`--model cheap` for variants).
- Every link and quote in an answer is checked against what the tools returned (`state.build_answer`): the model supplies only a hit id and a summary, never a link; unverifiable claims are dropped and counted in `unsupported`. That count feeds the later link and quote accuracy comparison.
- Layers are enforced by `tests/test_architecture.py` (core, adapters, agents, entry), with no extra dependency.
open questions:
- Langfuse host: cloud or self-hosted (the default is the cloud URL).
- MediathekViewWeb usage terms: none published as of 2026-12-07. Ask the MediathekView project (or re-check) before the eval runs of steps 3.3-3.4.
- Loose channel matching: answered by §8 B4. A brief names a channel from `planner_channels` (exact, case-sensitive); the worker in step 2.2 keeps only hits whose channel equals it. The default list's spelling is confirmed live only for `ZDF` and `ZDF-tivi`.
eval set: §5 proposed `evals/questions.yaml` and `candidates.yaml` (agent-drafted, no live data); approved by the owner 2026-12-09.
next: 2.2 `search_worker` with `Send` fan-out (§8 built 2.1: `state.py` brief/plan/tally/graph state, `nodes.planner`, `graph.py`, `mediathek plan`; in review, live check owed)
tagger: §6 shipped the distillation experiment (`experiments/tagger/`, `notes/distillation.md`); the full pull, the paid labelling and the GPU training are the owner's runs, and `notes/distillation.md` holds the results.
