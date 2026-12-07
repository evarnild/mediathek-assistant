<!-- generated-by: mediathek-assistant/intent@0.3.0 -->
# §2 — MediathekViewWeb client with cache and rate limit

**Type:** feature
**Originator:** me (owner)
**Source:** `outline.md` → "Plan", Session 1, step 1; `OVERVIEW.md` → "Next"; `PROGRESS.md` → `next: 1.1 api.py`

## Problem

The assistant has no way to find programmes yet. Every later step
(the baseline in outline step 1.3, the `search_worker` in 2.2, and the
eval runs in 3.3–3.4) needs to search the public film list. Today the
package has only `config`, `tracing` and `cli`.

`outline.md` names the data source and how to treat it.

- **The data source:** MediathekViewWeb, "a community-run search over the
  public film list of German public broadcasters … not an official ZDF
  API".
- **The rules for using it.** The outline says "Be a good citizen":
  - "cache every response on disk (`data/cache/`, keyed by the query)";
  - "at most one request per second";
  - "a descriptive User-Agent without personal data";
  - "never download videos";
  - "don't publish the dataset";
  - "Check the site for usage terms before heavier use".

The eval runs every question twice for each of two systems (outline step
3.4). Without a cache, they would hit a volunteer-run service hundreds of
times for the same queries. Without a typed result, every caller would
parse raw JSON its own way.

## Outcome

- **A client in `src/mediathek/api.py`.** It sends a search (query terms,
  the fields they match, channel and time filters, sort, offset and size)
  to MediathekViewWeb. It returns typed results: channel, topic, title,
  description, date, duration, website URL, subtitle URL and id. A service
  error comes back as a typed error.
- **Every response is cached on disk** under the configured cache folder,
  keyed by the query. A repeated query makes no request.
- **The client is rate-limited and identified.** It sends at most one
  request per second, with the configured User-Agent and timeout from
  `config.py`.
- **Tests run on recorded responses.** They use responses saved under
  `tests/`, and cover a hit, an empty result, a service error, a timeout,
  a cache hit and the rate limit. No test reaches the network.
- **The owner can run a search by hand.** For example, a
  `mediathek search "<terms>"` command prints the hits. It gives the
  owner a live check and gives the later intents a tool to build on.

## Constraints

- **Architecture.**
  - `api` is an adapter (CLAUDE.md layer table). It may use `httpx` and
    `config`.
  - Pure parts belong in the core: the query building and response parsing.
  - `api.py` is core code under `CORE_CODE`, a live-check path under
    REVIEW-POLICY rule 1, and Reviewed by path ("text sent to an external
    system without a human in between").
- **Data.**
  - The work touches public film-list metadata only; no personal data.
  - The cache lives under `data/`, which is gitignored. Neither the cache
    nor the dataset is committed or published.
  - The recorded test responses are small excerpts, and only as many as
    the tests need. Both of these are owner decisions for the spec: how
    many responses to record, and whether publishing excerpts in the repo
    is acceptable.
- **The suite never calls the service** (`CLAUDE.md` → "Conventions").
  Recording the fixtures is a separate, deliberate step: the owner runs it
  or approves it, and the result is committed.
- **Untrusted text.** Titles and descriptions are data, never instructions
  (`outline.md`: "Treat all subtitle and description text as
  **untrusted**"). The client only carries them. Nothing in it interprets
  them.
- **Dependencies.** The work adds `httpx`, the first time it is used.
  `plan.md` justifies it.
- **What the agent may do.** It builds on its own branch. It makes no live
  calls from tests, and no bulk crawl of the service. Gates, merge and
  push stay with the owner.
- **Out of scope:**
  - subtitles (outline step 1.2);
  - any model call;
  - ranking or filtering beyond what the API does;
  - downloading video;
  - the Wikipedia background lookup.

## Type-specific questions

### Feature
- **Users:**
  - the later agent code (baseline, `search_worker`), through a typed
    function;
  - the owner, through the CLI command and in the demo.
- **What exists today:**
  - nothing for search;
  - `config.py` already holds `user_agent`, `http_timeout_s` and
    `cache_dir` (`data/cache`), waiting for this client.
- **Open design questions** (for `spec.md`):
  1. **The search function's shape:** one function taking a typed query
     object, or keyword arguments. Also, which filters the later
     `planner` briefs need: channel, time range, minimum duration.
  2. **The cache key and format.** A hash of the canonical query JSON, or
     something readable. One JSON file per response. Whether entries
     expire, or are kept until deleted by hand.
  3. **What counts toward the rate limit.** Requests only, or cache hits
     too. And whether the limit is per client or per process.
  4. **Errors:**
     - a service `err`, a timeout, a non-200 response and malformed JSON;
     - which of them are retried, how many times, and whether any is
       cached.
  5. **Recording the fixtures.** A script that records live responses into
     `tests/fixtures/`, run by the owner. Or hand-trimmed responses.
  6. **The CLI command.** Its name, the output format, and whether it can
     bypass the cache.
  7. **Usage terms.** Who reads them and where the result is recorded
     before the eval phase's heavier use.

## Assumptions I made

- **This is the next step.** `OVERVIEW.md`, `PROGRESS.md` and the outline
  all put `api.py` (outline step 1.1) first, and nothing else is queued.
- **The type is feature.** It adds a new integration and has design
  questions.
- **It has no blockers.** §1 is merged and provides `config.py`, the layer
  test and the verify chain.
- **The review tier is left to the path table.** `api.py` is already
  Reviewed by path, so `review_tier` is empty.
- **A `mediathek search` CLI command is in scope.** The outline doesn't ask
  for one for this step. I included it so the owner has a live check, and
  because the baseline will need the same tool anyway. Drop it if you'd
  rather keep this step to the library.
- **The usage terms check (question 7) belongs in the spec,** not the
  build. The agent doesn't browse the site on its own.
