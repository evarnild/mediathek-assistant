<!-- generated-by: mediathek-assistant/spec@0.3.0 -->
# §2 spec — MediathekViewWeb client with on-disk cache, rate limit and recorded-response tests

Accepted intent: [intent.md](intent.md)

Written against `main` at `0b61140`.

## Sources that apply

| Source | What it settles |
| --- | --- |
| `outline.md` → "Data source and its limits" | "**Endpoint:** `POST https://mediathekviewweb.de/api/query`, header `Content-Type: text/plain`, with the JSON as the body." Example: `{"queries":[{"fields":["title","topic","description"],"query":"hitzewelle"},{"fields":["channel"],"query":"zdf"}],"sortBy":"timestamp","sortOrder":"desc","future":false,"offset":0,"size":25}`. "`fields` must be an array." |
| `outline.md` → "Data source and its limits" | "**Response:** `result.results[]` with `channel`, `topic`, `title`, `description`, `timestamp` (Unix seconds), `duration` (seconds), `url_website`, `url_subtitle`, `url_video*` and `id`. Errors come back in `err`." |
| `outline.md` → "Be a good citizen" | "cache every response on disk (`data/cache/`, keyed by the query); at most one request per second; a descriptive User-Agent without personal data; never download videos; don't publish the dataset. Check the site for usage terms before heavier use." |
| `outline.md` → "Data source and its limits" | "Treat all subtitle and description text as **untrusted**: it is data, never instructions." |
| `outline.md` → Architecture, `search_worker` | "Runs one task against the API (cached) … Fan-out with `Send`, one per task, run in parallel." The client will be called from parallel workers. |
| `CLAUDE.md` → "Architecture" | `api` is an adapter (I/O, may use `httpx` and `config`). The core is pure, and "a new module must be added to" the layer table in `tests/test_architecture.py`. "Every limit … lives in `config.py`." |
| `REVIEW-POLICY.md` → "Live checks" rule 1 | `api.py` is a runtime path, so the live check is owed. |
| `REVIEW-POLICY.md` → Reviewed | "`src/mediathek/api.py`, queries to MediathekViewWeb" is Reviewed by path. |
| `src/mediathek/config.py` | `http_timeout_s: float = Field(default=20.0, gt=0)`, `user_agent: str = f"mediathek-assistant/{__version__} (research prototype)"`, `cache_dir: Path = Path("data/cache")` |
| The site and its code, read 2026-12-07 | `https://mediathekviewweb.de/` serves only a JavaScript app, with no terms, API docs or licence visible. The README at `github.com/mediathekview/mediathekviewweb` has no section on API use, rate limits or the data's licence; the repository's GPL-3.0 covers its code. **No published usage terms were found.** |

## Behaviour

### The query and the result: pure, in a new core module `src/mediathek/search.py`

- **B1.** `SearchQuery` is an immutable Pydantic model with these fields:

  | Field | Type | Default | Notes |
  | --- | --- | --- | --- |
  | `terms` | `str` | — | 1–200 characters after stripping |
  | `fields` | tuple from `title`, `topic`, `description` | all three | |
  | `channel` | `str \| None` | `None` | for example `zdf`; matched by the service on the `channel` field |
  | `since` | `date \| None` | `None` | earliest broadcast date, inclusive |
  | `size` | `int` | 25 | 1–50 |
  | `offset` | `int` | 0 | ≥ 0 |

  Invalid values raise a validation error that names the field.
- **B2.** `build_request(query) -> dict` returns the JSON body in the
  outline's shape:
  - a `queries` entry for the terms over `fields` (as an array);
  - a second entry `{"fields": ["channel"], "query": <channel>}` when a
    channel is given;
  - `"sortBy": "timestamp"`, `"sortOrder": "desc"` and `"future": false`;
  - `offset` and `size`.

  `since` is not sent (B4).
- **B3.** `parse_response(raw, query) -> SearchResult` reads
  `result.results[]` into `Hit` models, in the service's order.
  - **The `Hit` fields:**
    - `id`, `channel`, `topic` and `title` (strings);
    - `description` (`str | None`);
    - `broadcast_at`, a UTC datetime built from `timestamp`;
    - `duration_s` (`int | None`);
    - `url_website`;
    - `url_subtitle` (`str | None`).
  - **Empty or missing values.** An empty string or a missing optional
    field becomes `None`.
  - **Incomplete hits.** A hit missing `id`, `title`, `timestamp` or
    `url_website` is skipped and counted in `SearchResult.skipped`.
  - **Video URLs** (`url_video*`) are not carried, because the client never
    downloads video.
  - **The other `SearchResult` fields** are `query`, `hits`, `skipped`,
    `total` (the service's `queryInfo.totalResults` when present, else
    `None`) and `from_cache` (B9).
- **B4.** When `since` is given, hits broadcast before it are dropped after
  parsing and counted in `SearchResult.filtered_out`. Results are newest
  first, so a short page means "fewer hits since that date". The result
  says how many were dropped; it doesn't fetch more pages.
- **B5.** `parse_response` raises `ServiceError`, carrying the service's
  messages, when `err` is non-empty. It raises `MalformedResponse` when
  `result.results` is missing or is not a list. Neither is ever retried or
  cached.
- **B6.** `cache_key(body) -> str` is the SHA-256 hex digest of the body's
  canonical JSON (sorted keys, no whitespace, UTF-8). The same query always
  gives the same key. Changing any field that is sent changes it.

### The client: I/O, in `src/mediathek/api.py` (adapter)

- **B7.** `MediathekClient(settings, *, transport=None, clock=None,
  sleep=None)` holds one `httpx.Client` with:
  - the configured User-Agent;
  - the configured timeout;
  - `Content-Type: text/plain`;
  - the endpoint `https://mediathekviewweb.de/api/query`, kept as a
    constant in `api.py`.

  `transport`, `clock` and `sleep` exist for tests. The client sends no
  cookies, no credentials and no personal data.
- **B8.** `client.search(query, *, refresh=False) -> SearchResult`.
  - It builds the body (B2) and computes the key (B6).
  - Unless `refresh` is set, it returns the cached response when one
    exists, with `from_cache=True`, and makes no request.
  - Otherwise it requests the service, parses the response (B3–B5), stores
    it (B9) and returns it with `from_cache=False`.
- **B9.** **The cache.** One JSON file per query, at
  `<cache_dir>/mediathekviewweb/<key>.json`. It holds
  `{"request": <body>, "fetched_at": <ISO-8601 UTC>, "response": <raw service JSON>}`.
  - **What is cached:** only a response that parsed without error.
  - **Expiry:** entries never expire; `refresh=True` re-fetches and
    overwrites.
  - **Writing:** atomic (a temporary file, then a rename), so a crash never
    leaves half a file.
  - **A failed write is not fatal.** If writing or renaming fails with an
    `OSError` (for example on Windows, when another thread is reading the
    same entry), the temporary file is removed. The entry is not written,
    and the fetched result is still returned. The cache only saves requests,
    so losing a write never loses an answer. *(Amended in round 1 by the
    owner's decision of 2026-12-07, option b.)*
  - **Unreadable entries:** an entry that can't be read or parsed is
    treated as a miss and overwritten. It never raises an error.
- **B10.** **The rate limit.**
  - Requests to the service start at least 1.0 seconds apart, per client.
    Cache hits don't count.
  - The client is safe to share across threads, because `search_worker`
    fans out in parallel (outline). Waiting and request start happen under
    one lock.
  - The interval lives in `config.py` as `api_min_interval_s` (default 1.0,
    ≥ 1.0), so it can be raised but never lowered below the outline's
    limit.
- **B11.** **Retries.**
  - **Retried:** a timeout, a connection error, HTTP 429, or a 5xx.
  - **How often:** at most 2 more times (3 attempts in all), each waiting
    first 2 s, then 4 s, and each still under the rate limit.
  - **Not retried:** any other 4xx, `ServiceError` and
    `MalformedResponse`.
  - **When they run out:** `RequestFailed` is raised, naming the last cause
    and the number of attempts.

  All errors derive from `MediathekError`.

### The command line

- **B12.** `mediathek search "<terms>"` takes these options:
  - `--channel`, `--since YYYY-MM-DD`, `--size N` and `--refresh`.

  It prints one line per hit: `YYYY-MM-DD  CHANNEL  mm:ss  title  url`,
  with `--:--` for an unknown duration. It ends with a summary line:
  `<n> hits (cached|fetched)`, then
  `, <k> skipped, <f> before <since>` when those counts are non-zero.
- **B13.** Before printing, control characters (C0 and C1, ESC
  included) are removed from every field the service sent. Untrusted text can't
  drive the terminal.
- **B14.** Exit codes:
  - 0 on success, including zero hits;
  - 1 on `MediathekError`, with one line on stderr (`search failed: …`) and
    no traceback;
  - 1 on invalid settings, as for `config` today;
  - 2 on bad arguments, from argparse.

### Fixtures and recording

- **B15.** Recorded responses live in `tests/fixtures/mediathekviewweb/`.
  - **At most 5 files.**
  - **Trimmed when recorded:** at most 3 hits per response, and
    `description` cut to 300 characters.
  - **No video URLs:** `url_video*` fields are removed.
  - **What they cover:** at least a response with hits, and one with none.
  - **Hand-written** (and marked so in a `README.md` next to them): a
    service error, a malformed body, and a hit missing required fields.
- **B16.** `tools/record_fixtures.py` records the live fixtures through
  `MediathekClient` itself, so the User-Agent and rate limit apply. It
  trims as B15 says and writes the files.
  - The test suite never imports or runs it.
  - It runs only when a person runs it.
  - Each run makes at most one request per fixture: at most 2 requests.

### Bookkeeping

- **B17.** Three tables gain `search` as a core module:
  - the layer table in `tests/test_architecture.py`;
  - the module map in `CLAUDE.md`;
  - `CORE_CODE` in `scripts/intent-check-lib.mjs`, together with a
    kit-test case.

  `httpx` is a new runtime dependency, named in the plan.
- **B18.** `PROGRESS.md` and `OVERVIEW.md` are updated:
  - **The usage-terms finding (above).** No terms were found on
    2026-12-07. The outline's heavier use, the eval runs of steps 3.3–3.4,
    waits for the owner to ask the MediathekView project or re-check. This
    is listed under "open questions".
  - **Next:** outline step 1.2, `subtitles.py`.

## Interpretations

- **"keyed by the query" (outline).** The key is the request body actually
  sent (B6), not the user's raw terms. So `since`, which is filtered on the
  client side, shares a cache entry with the same query without `since`.
  *Comment site:* `cache_key`.
- **"channel or time filters" (outline, planner briefs).** The service's
  documented request has no date field, so `since` is a client-side filter
  with an honest count (B4). *Comment site:* `parse_response`, or the
  filter function.
- **"at most one request per second".** This is read as a minimum spacing
  between request *starts* per client, retries included. Cache hits aren't
  requests. *Comment site:* the limiter.
- **"don't publish the dataset" against committed fixtures.** A handful of
  trimmed records is a test fixture, not the dataset (B15's caps). The
  owner accepts that by accepting this spec. *Comment site:*
  `tests/fixtures/mediathekviewweb/README.md`.
- **"never download videos".** Video URLs are not even carried (B3) and are
  stripped from fixtures (B15). *Comment site:* the `Hit` model.

## Acceptance criteria

- **AC1** (B1). `SearchQuery` validation rejects:
  - blank terms, or terms over 200 characters;
  - `size` 0 or 51;
  - `offset` −1;
  - an unknown field.

  Each error names the field. Proof: `tests/test_search.py`, parametrised.
- **AC2** (B2). `build_request` matches the outline's example exactly for
  `SearchQuery(terms="hitzewelle", channel="zdf")`. With no channel, there
  is a single `queries` entry. Proof: `tests/test_search.py`.
- **AC3** (B3, B4). Parsing the recorded fixture with hits gives typed hits
  in order, a UTC `broadcast_at`, `None` for empty optional fields, and no
  video URL anywhere. The hand-written incomplete hit is skipped and
  counted. `since` drops and counts older hits. Proof:
  `tests/test_search.py`.
- **AC4** (B5). The service-error fixture raises `ServiceError` with the
  messages. The malformed fixture raises `MalformedResponse`. Proof:
  `tests/test_search.py`.
- **AC5** (B6). The key is stable across dict ordering. It changes when
  `channel`, `size` or `offset` changes, and does not change for `since`.
  Proof: `tests/test_search.py`.
- **AC6** (B7, B8, B9). Using `httpx.MockTransport` and a `tmp_path`
  cache:
  - the first search makes one request, with the User-Agent, timeout and
    `Content-Type: text/plain`, and writes one cache file;
  - a second search makes no request and returns `from_cache=True`;
  - `refresh=True` makes a request and overwrites the file;
  - a corrupt cache file is refetched;
  - an error response writes no file.

  Proof: `tests/test_api.py`.
- **AC7** (B10). With a fake clock and sleep:
  - two fetches 0.3 s apart sleep 0.7 s before the second;
  - a cache hit in between neither sleeps nor resets the spacing;
  - two threads searching at once start their requests ≥ 1.0 s apart on
    the fake clock;
  - `api_min_interval_s` 0.5 is rejected by settings.

  Proof: `tests/test_api.py`, `tests/test_config.py`.
- **AC8** (B11).
  - A timeout, then a 200 → one retry, success.
  - Three 503s → `RequestFailed` after 3 attempts, with sleeps of 2 s and
    4 s (plus rate-limit spacing).
  - A 404 → no retry.
  - A service `err` → no retry.

  Proof: `tests/test_api.py`.
- **AC9** (B12–B14). Running `mediathek search`, with the client replaced
  by one on `MockTransport`, prints the expected lines and summary. A
  fixture title holding `\x1b[2J` prints without the escape character.
  `MediathekError` exits 1 with `search failed:` and no traceback. Proof:
  `tests/test_cli.py`, in-process.
- **AC10** (B15, B16). The fixture folder holds ≤ 5 JSON files, each with
  ≤ 3 hits, descriptions ≤ 300 characters and no `url_video` key. A test
  asserts these caps. No test imports `tools/record_fixtures.py`. Proof:
  `tests/test_fixtures.py`, and the review reading the folder.
- **AC11** (B17). The architecture test lists `search` as core and stays
  green. `CORE_CODE` matches `src/mediathek/search.py`, with a kit test.
  `pyproject.toml` adds `httpx`. Proof: the suite and the review.
- **AC12** (no network). With junk credentials set, the suite passes, and
  no test opens a socket. Every client in tests uses `MockTransport`.
  Proof: the coordinator re-check, and the review searching the tests for
  any client built without a transport.
- **AC13** (live check, owner).
  1. Run `uv run mediathek search "Hitzewelle" --channel zdf`. You should
     see real, newest-first hits and `(fetched)`.
  2. Run the same command again. It should be instant, with `(cached)`.
  3. Add `--refresh`. You should see `(fetched)` again.
  4. A file should exist under `data/cache/mediathekviewweb/`, and
     `git status` should show nothing new.
  5. Add `--since 2025-01-01`. The summary should show any dropped count.

## Non-functional

- **Boundaries:**
  - `search.py` (core) holds the models, building, parsing and keys,
    with no I/O.
  - `api.py` (adapter) holds HTTP, the cache, the rate limit and retries.
  - `cli.py` wires and prints.
  - The B10 setting lives in `config.py`.
- **Data:**
  - The data is public film-list metadata, with no personal data.
  - The cache lives in `data/` (gitignored), kept until deleted by hand.
  - Committed fixtures are capped (B15).
  - Nothing sends user data. The query terms go to MediathekViewWeb, which
    is why `api.py` is Reviewed by path.
- **Model use:** none.
- **Cost and latency:**
  - The client makes at most one request per second, with up to 3 attempts
    per search (≤ ~7 s of waits in the worst case before the timeout).
  - Cache hits are local.
- **Autonomy:**
  - The implementer and reviewer make **no live requests**. Their tests run
    on `MockTransport`.
  - Live requests happen only in the fixture recording below, the owner's
    live check, and the owner's later runs.

## Out of scope

- Subtitles (outline step 1.2) and any model call.
- Ranking, deduplication or relevance filtering beyond the service's order.
- Fetching more pages to fill a `since` filter.
- Duration filters.
- Cache expiry and cleanup.
- An async client.
- The Wikipedia lookup.
- Contacting the MediathekView project (the owner's, B18).

## Assumptions I made

- **The live fixtures are recorded by the coordinator, before the build,
  with your yes.** Accepting this spec is that yes. That means 2 live
  requests, through the B16 script once it exists, or a one-off equivalent
  run with the same User-Agent and 1 s spacing. The implementer then builds
  against the real response shape. The hand-written error fixtures follow
  the shape the live ones show.
  - Without your yes, the implementer builds on hand-written fixtures in
    the outline's documented shape, and your live check is the first real
    contact. A shape mismatch would then show up only at the live check.
- **No usage terms were found.** That isn't permission. Light use (a cache,
  1 request/s, dozens of requests) seems consistent with the outline's
  "before heavier use". The heavy use (eval runs) waits for your check
  (B18).
- **`since` is client-side and there is no duration filter.** The outline
  documents no date or duration request fields, and the service's docs
  aren't public. If the planner later needs them, that is a new intent.
- **The rate-limit interval is a setting with a floor of 1.0 s,** so the
  rule has one home and can only get stricter.
- **The client is synchronous, with a lock, not `async`.** LangGraph's
  `Send` workers can run in threads, and the outline needs at most 5
  workers.
- **A new core module, `search.py`.** The outline's layout names `api.py`
  only, but the pure parsing belongs in the core (principles 1 and 3). The
  layer table makes adding it explicit.
- **The `tools/` folder** is outside the size budget's `src/` and
  `scripts/`. The recorder is small, and it is never part of the product.
