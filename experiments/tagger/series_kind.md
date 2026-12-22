# Can a web search and a local model pre-fill the series kinds? (§19, experiment)

Status: skeleton. The script is tested on made-up fixtures only; it has never searched the
web or called Ollama. No result has been produced.

## The sheet

`data/tagger/series.csv`, UTF-8 (with or without BOM), comma or semicolon separated. The
script needs these columns; any other column is kept:

| column | meaning |
| --- | --- |
| `series` | the series name (sent in the search query) |
| `channel` | the channel (sent in the search query) |
| `titles` | example titles (seen by the local model only) |
| `kind` | `magazine`, `not` or `mixed`; the script fills only empty cells |

The names live in one place, at the top of `series_kind.py`. The script adds `confidence`
(`high`, `medium`, `low`), `reason` and `source_url` for the rows it fills. A row it filled
keeps its `confidence`; to have a row asked again, empty its `kind`.

## Run order

All from the repo root. Docker and Ollama run on your machine; nothing costs money.

1. `docker compose -f experiments/tagger/searxng/compose.yml up -d`, and `ollama pull qwen3:14b`.
2. `uv run python -m experiments.tagger.series_kind sample` writes
   `data/tagger/series_sample.csv` (40 series). Fill its `kind` column blind, before you open
   the filled `series.csv`. Don't copy the answers into `series.csv` before the run: a filled
   row gets no suggestion.
3. Optional probe: `uv run python -m experiments.tagger.series_kind run --limit 5`. It fills
   5 rows for real and caches their searches, so don't look at them if the sample isn't done,
   and it shortens the full run's time by about those 5 rows.
4. `uv run python -m experiments.tagger.series_kind run`. Close the sheet in your spreadsheet
   program first. A rerun skips filled rows and repeats no cached search; it asks the model
   again for `unknown` and failed rows.
5. `uv run python -m experiments.tagger.series_kind score` prints the agreement per
   confidence level, the `unknown`, gap and failed counts, and the lookup time. Each run's
   own wall time is a line in `data/tagger/series_kind_runs.jsonl`.

## What goes out

- To SearXNG on `127.0.0.1` (which forwards to public search engines): the series name and
  channel, nothing else.
- To the German Wikipedia API: the title of a Wikipedia page that came up in the results.
- The User-Agent is `series-kind-lookup/1.0`. At most one request per second to each.
- Answers are cached in `data/tagger/series_cache/`. Delete it to search afresh.

The web text is untrusted: the prompt fences it as data, the reply must match a fixed schema,
and the source URL is taken from the search results, never from the model's text. A page can
still sway the suggestion, which is why the review is yours.

## Results

Run on: (to fill: date, machine, model, SearXNG image version)

| confidence | sample rows with a suggestion | agreed | rate |
| --- | ---: | ---: | ---: |
| high | (to fill) | (to fill) | (to fill) |
| medium | (to fill) | (to fill) | (to fill) |
| low | (to fill) | (to fill) | (to fill) |

- Sample rows without a suggestion (unknown, gap, failed): (to fill)
- All series: filled (to fill), `unknown` (to fill), gaps (to fill), failed (to fill)
- Time of a full run with an empty cache: (to fill)

## Verdict

Review only the low-confidence rows, or all of them: (to fill, with the numbers above)
