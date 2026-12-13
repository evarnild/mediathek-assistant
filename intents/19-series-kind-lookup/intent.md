<!-- generated-by: mediathek-assistant/intent@0.3.0 -->
# §19 — Suggest each series' kind from a web search and a local model

**Type:** experiment
**Originator:** the owner, 2026-12-13: "create a script that looks on Internet
for each row … and then run it through a local model ollama:qwen3:14b to
assess the kind", then "let's create an official experiment for the script"
**Source:** intents/6-tagger-distillation (the tagger); the hand check of
2026-12-13

## Problem

The tagger's genre labels disagree with the owner on the boundary between
`news_magazine` and `documentary`.
- **The hand check:** the teacher's genre differs from the owner's on 13 of
  50 items. 7 of those are the owner's `news_magazine` against the teacher's
  `documentary`.
- **A rule in the teacher prompt didn't help.** The rule was "a segment of a
  recurring magazine is `news_magazine`". A relabel of the 714 `documentary`
  items under it made agreement worse: 15 of 50. It was reverted in `a4afd9e`.
- **Why:** whether an item belongs to a magazine is a fact about its series,
  and the description text doesn't carry it.

The owner chose to settle the boundary with a list of series kinds. That list
also becomes the genre reference for evaluating the student model. The sheet
`data/tagger/series.csv` holds 379 series covering 1,369 items. It is too long
to fill by hand comfortably. So the question is whether a web lookup plus a
local model can pre-fill it well enough for the owner to review.

## Outcome

- **A script** in `experiments/tagger/` fills the empty `kind` cells of
  `data/tagger/series.csv` with `magazine`, `not` or `mixed`. Each filled row
  also gets a confidence, a one-line reason and the source URL.
  - **The evidence:** a general web search through a self-hosted SearXNG in
    Docker. That's the title, URL and snippet of the top 5 results.
  - **When a result is a German Wikipedia page,** that page's lead section is
    added too. `unknown` or a failed reply leaves the
  cell empty. A `kind` the owner filled in is never overwritten.
- **A measured answer to the question:** on a sample the owner fills blind
  first (about 40 series), how often the suggestion matches the owner's kind,
  per confidence level. How many rows end `unknown`, and how long a full run
  takes on the local machine.
- **A note in `experiments/tagger/`** saying whether the owner should review
  only the low-confidence rows or all of them, and the numbers behind that.

## Constraints

- **Containment:** everything stays in `experiments/tagger/`, its prompt in
  `experiments/tagger/prompts/`, and its tests. No change to `src/mediathek/`.
  Data, the web cache and the sheet stay in `data/tagger/` (gitignored).
- **Outside requests:** go out from the owner's machine only.
  - **Searches** go through a local SearXNG container (`searxng/searxng`, the
    JSON format enabled, on `localhost`). It forwards each query to public
    engines, so there's no account and no API key.
  - **Wikipedia:** its public API, for lead sections only.
  - **Limits:** at most one request per second to each, and every answer is
    cached on disk so a rerun doesn't repeat the requests.
  - **The query** is the series name and its channel, nothing else.
  - **Setup:** the container's settings file and its start command live in
    `experiments/tagger/searxng/`. The script says plainly when SearXNG isn't
    reachable, and stops.
  - The User-Agent is a generic client name. No personal detail goes into any
    request.
  - The web text is untrusted. It is fenced in the prompt as data and never
    followed as instructions.
- **Model:** the owner's local Ollama, `qwen3:14b` by default, with thinking
  off and a JSON-schema reply. Free; no paid API call.
- **Tests:** the suite stays offline. Wikipedia and Ollama are faked, and the
  pure parts (the message, the reply parsing, the sheet handling) are tested.
- **Autonomy:** the script only suggests. The owner's review decides the list
  that is used for labels and evaluation.
- **No new dependency.** `httpx` is already in `pyproject.toml`.

## Type-specific questions

### Experiment
- **Question:** can a web search through SearXNG plus `qwen3:14b` pre-fill the
  series kinds so well that the owner needs to review only part of the list?
  And at which confidence is a suggestion trustworthy?
- **Containment:** `experiments/tagger/series_kind.py`, its prompt, its tests
  and `experiments/tagger/searxng/`, on the branch `exp/19-series-kind-lookup`.
  Nothing in core code.
- **What happens to the result:**
  - The filled and reviewed `series.csv` feeds a follow-up step of the tagger
    work: applying the kinds to the labels and using them as the genre
    reference. That step is not part of this intent.
  - The script and the note are kept in `experiments/tagger/` if they are
    useful, and otherwise dropped.

## Assumptions I made

- **SearXNG in Docker is the search, the owner's choice.** It was chosen over
  Brave Search (needs a key) and Claude's web search (paid).
  - **Snippets only:** whole pages aren't fetched, because parsing arbitrary
    HTML would bring in much more untrusted text for little gain.
  - **Wikipedia's lead section** is the one exception, through its API.
  - **A series with no useful results** gets `unknown`, or a low-confidence
    judgement from its name and example titles.
- **SearXNG's upstream engines may throttle 379 queries.** The script then
  waits and retries a few times, and records an empty search as a gap rather
  than guessing.
- **The blind sample of about 40 series is the owner's.** Like the hand check,
  it is filled before the suggestions are seen, so the measurement is honest.
- **The coordinator's draft is the starting point.** It is a draft script and
  prompt, kept in the session scratchpad, written before this intent existed.
  It was never on `main`.
- **Review tier:** left to the path table. Nothing under `src/` changes.
