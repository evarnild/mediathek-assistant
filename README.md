# mediathek-assistant

A multi-agent LangGraph prototype that answers editorial research questions about public-broadcaster Mediathek content with a sourced overview, measured against a single-agent baseline.

Run with the AI-native SDLC from the start.

The repository holds the AI-native SDLC kit and the Python product under
`src/mediathek/` (Python 3.12 with uv, LangGraph, langchain-anthropic,
Pydantic, httpx, pytest and Langfuse; `pyproject.toml` installs what the
code imports so far). See [`sdlc.md`](sdlc.md) for how a change moves from
intent to merge, [`OVERVIEW.md`](OVERVIEW.md) for the snapshot, and
`npm run queue` for what is queued.

```
npm run setup:worktree  # uv sync --locked: the Python environment
npm run verify        # the one check before a change is done
npm run check:intent  # does this branch match its intent?
npm run queue         # every intent by status, generated from metadata.yml
npm run inbox         # what waits on you, and the words that move it
uv run mediathek ask "<question>"  # the single-agent baseline: needs ANTHROPIC_API_KEY (--model cheap, --json)
uv run mediathek plan "<question>" [--json]  # the planner's search briefs for a question: needs ANTHROPIC_API_KEY
uv run mediathek research "<question>" [--json]  # the plan, one search worker per brief, subtitle readers and a sourced answer in ask's layout: needs ANTHROPIC_API_KEY
uv run mediathek config            # the effective settings, secrets hidden
uv run mediathek search "<terms>" [--channel C] [--since YYYY-MM-DD] [--size N] [--refresh]
uv run mediathek subtitles <https url> [--refresh]  # a subtitle file as [hh:mm:ss] lines, cached
```

Prerequisites: Node ≥ 22 for the kit, and [uv](https://docs.astral.sh/uv/) for the Python product.
