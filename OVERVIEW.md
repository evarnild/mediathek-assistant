# mediathek-assistant overview

A short orientation, edited rarely and by the owner. Nothing here tracks
status.

- **The queue** (what is in flight, queued, shipped or stopped, with type,
  status, gates and merge hash) is generated: `npm run queue`. It reads
  each `intents/<id>-<slug>/metadata.yml` (from the intent's branch while
  that branch is unmerged, else from `main`). `npm run queue -- --next-id`
  prints the id a new intent takes. Nobody edits a queue by hand.
- **Work items** live in `intents/<id>-<slug>/`; see
  [`intents/README.md`](intents/README.md). A new idea is a draft intent
  (`/intent`), which the queue lists under Queued once it is committed.
- **How a change moves** from intent to merge: [`sdlc.md`](sdlc.md).

## Snapshot

- 2026-12-07: repository created with the AI-native SDLC kit (ai-sdlc-kit).
- §1: stack confirmed. Python 3.12 + uv, Pydantic, Langfuse, pytest, ruff
  and mypy are in. LangGraph, langchain-anthropic, httpx and
  langgraph-checkpoint-sqlite arrive with the intent that first imports
  them. The skeleton is in place: typed config, a Langfuse tracing hook
  that is off without keys, a stub `mediathek` CLI, and an import-layer
  test. `npm run verify` checks the kit and the Python code. Working notes
  are in `PROGRESS.md`. The handover brief is `OUTLINE.md`.
- §2: `mediathek search` and a MediathekViewWeb client (`api.py`). It
  caches every response on disk, sends at most one request per second and
  retries what is worth retrying. Its pure parsing lives in `search.py`, and
  the tests run on recorded responses. The site publishes no usage terms,
  so the heavy eval runs wait for the owner to ask the MediathekView
  project (`PROGRESS.md`).

## Next

- Outline step 1.2: `subtitles.py`, which turns TTML subtitles into
  timestamped text, with tests on a saved sample. Start it with
  `/intent --feature`.
