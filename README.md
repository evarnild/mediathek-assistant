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

## Spend and cost

`plan`, `research` and `ask` end their stats line with the run's cost in USD, and `research`
prints a `Spend:` block with one row per node and model before it. The prices per model are in
`src/mediathek/config.py` (`MEDIATHEK_MODEL_PRICES` replaces them); a model without a price
shows as `$?`. `--json` carries the same numbers in `stats`.

## Tracing with a local Langfuse

Tracing is optional and on only when both Langfuse keys are set. Each run gives one trace,
named `mediathek-graph` (`mediathek-baseline` for `ask`), with the question, the plan, the
results, the quotes and the answer.

1. Get the Docker Compose file as Langfuse's own self-hosting docs say (Docker Compose guide,
   <https://langfuse.com/self-hosting>) and start it with `docker compose up`.
2. Open <http://localhost:3000>, create an account, an organisation and a project.
3. Create API keys in the project under Settings → API Keys.
4. Put them in `.env`, with the host:

   ```
   LANGFUSE_HOST=http://localhost:3000
   LANGFUSE_PUBLIC_KEY=<public key>
   LANGFUSE_SECRET_KEY=<secret key>
   ```

After resetting a Langfuse database (its volumes), the old keys are gone: create new ones.

If something is wrong, the command ends with one line on stderr and keeps its exit code:

```
trace not sent: Langfuse at http://localhost:3000 could not be reached
trace not sent: Langfuse at http://localhost:3000 rejected the keys
```

It comes from a check of the host and the keys after the run, so an export that fails while
both are fine is not reported; the SDK only logs a warning then.
