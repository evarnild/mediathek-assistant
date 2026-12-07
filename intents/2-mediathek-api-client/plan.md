<!-- generated-by: mediathek-assistant/build-plan@0.3.0 -->
# §2 plan — MediathekViewWeb client with on-disk cache, rate limit and recorded-response tests

Intent: [intent.md](intent.md) · Spec: [spec.md](spec.md)

Approved before any code exists. If the plan turns out wrong mid-execution,
stop, fix the plan, and re-approve — don't push through.

## Goal

This change gives the package its first real capability: a typed,
cached, rate-limited search over MediathekViewWeb that later agents can
call safely in parallel.

- Pure query building and parsing go in a new core module, `search.py`.
- HTTP, the disk cache, the 1-request-per-second limit and retries go in
  `api.py`.
- The owner gets a `mediathek search` command.
- The tests run only on recorded and hand-written responses.

Spec B1–B18 and AC1–AC13 are the finish line.

## Risks

- **A test reaches the network.** Every `MediathekClient` in tests must get
  an `httpx.MockTransport`.
  - Mitigation: a `conftest.py` fixture builds the test client.
  - The coordinator's re-check (AC12) searches the tests for
    `MediathekClient(` without `transport=`.
  - The suite also runs with the network variables pointing nowhere.
- **Rate-limit tests that pass whatever the code does.** Real `time.sleep`
  in tests is slow and flaky, and a limiter that never sleeps still passes
  a test that doesn't observe its sleeps.
  - Mitigation: inject `clock` and `sleep` (B7). Assert the exact sleep
    durations (AC7, AC8).
  - The threaded test asserts the spacing on the fake clock's recorded
    request-start times, not on wall time.
- **Cache-key drift.** If `build_request` and `cache_key` disagree with
  what is actually sent, the cache silently misses or collides. Mitigation:
  the client computes the key from the same body object it posts. AC5 and
  AC6 assert both.
- **Partial cache files** on a crash or on Windows rename semantics.
  Mitigation: write to `<key>.json.tmp` in the same folder, then
  `os.replace`, which is atomic on NTFS for a same-volume replace.
- **Real-response quirks** seen in the recorded fixtures (2026-12-07):
  - `err` is present and `null` on success.
  - Each hit also carries `size` and `filmlisteTimestamp`.
  - `queryInfo` has `totalResults`, `resultCount`, `totalEntries` and
    others.
  - **Channel matching is loose:** the query `zdf` returned a `ZDF-tivi`
    hit.

  The parser must ignore unknown keys and not assume the channel equals the
  filter. This plan doesn't add an exact-channel filter (the spec doesn't
  ask for one), but Progress must mention it for the planner intent.
- **Untrusted text reaching the terminal.** B13's stripping must cover ESC
  (`\x1b`) and C1 controls (`\x80`–`\x9f`), and keep `\n` out of
  one-line fields. AC9 uses `\x1b[2J`.
- **mypy strict with `httpx`.** `httpx` ships type hints, so no override
  should be needed. If one is, it goes in Progress. A `# type: ignore` in
  `src/` is never allowed.
- **Pass 9 lists no repository footguns.** Stale line citations: re-read
  the lines below before editing.

## Verified against the codebase

Re-read on `main` at `926a66f`.

- `pyproject.toml:1-4`: the dependency note, "httpx … arrive with the
  intent that first imports them".
- `pyproject.toml:11-16`: the runtime dependencies are `langchain-core`,
  `langfuse`, `pydantic` and `pydantic-settings`. There is no `httpx`.
- `pyproject.toml:44-49`: the dev group is mypy, pytest and ruff.
- `src/mediathek/config.py:30`:
  `http_timeout_s: float = Field(default=20.0, gt=0)`.
- `src/mediathek/config.py:31`:
  `user_agent: str = f"mediathek-assistant/{__version__} (research prototype)"`.
- `src/mediathek/config.py:32`: `cache_dir: Path = Path("data/cache")`.
- `.env.example:28`: `# MEDIATHEK_CACHE_DIR=data/cache`, the last settings
  line.
- `tests/test_architecture.py:19-30`: the `LAYERS` table.
  `"subtitles": CORE` is at :22 and `"cli": ENTRY` at :29. There is no
  `search` entry.
- `scripts/intent-check-lib.mjs:156`:
  `CORE_CODE = [/^src\/mediathek\/(state|subtitles|api|nodes|graph|baseline)\.py$/, /^src\/mediathek\/prompts\//]`.
- `scripts/intent-check-lib.test.mjs:128-136`: "knows which mediathek
  modules are core code", looping over
  `['state', 'subtitles', 'api', 'nodes', 'graph', 'baseline']`.
- `src/mediathek/cli.py:36-46`: `main()` with the `ask` and `config`
  subparsers, ending in `return _config()`.
- `REVIEW-POLICY.md:77-80`: `api.py` is a live-check runtime path.
- **The recorded live responses** (coordinator, 2026-12-07, 2 requests,
  with the owner's yes at spec acceptance):
  - **`hits_hitzewelle_zdf.json`:** 3 hits of
    `"totalResults": 167`. The top-level keys are `result` and `err`
    (`null`).
  - **`empty_no_match.json`:** 0 hits, `"totalResults": 0`.
  - Both are stored as
    `{"request": <body sent>, "response": <trimmed raw JSON>}`. Trimming
    removed `url_video*`, capped hits at 3 and cut descriptions to 300
    characters.
  - The coordinator commits them on the branch before the implementer
    starts.

## Where this goes

- **Modules touched:**
  - `src/mediathek/config.py`: adds `api_min_interval_s` (B10).
  - `src/mediathek/cli.py`: adds the `search` subcommand.
  - `tests/test_architecture.py`: adds `"search": CORE` to the layer
    table.
  - `scripts/intent-check-lib.mjs` (`CORE_CODE` gains `search`) and its
    test.
  - `pyproject.toml` and `uv.lock`: add `httpx`.
  - `.env.example`: adds `MEDIATHEK_API_MIN_INTERVAL_S`.
  - `CLAUDE.md`: the module map.
  - `PROGRESS.md` and `OVERVIEW.md` (B18).
- **New modules:**
  - `src/mediathek/search.py` (core): the query and hit models, request
    building, response parsing and the cache key, with no I/O.
  - `src/mediathek/api.py` (adapter): `MediathekClient`, with HTTP via
    `httpx`, the disk cache, the thread-safe rate limit, retries and the
    error types.
  - `tools/record_fixtures.py`: the owner's fixture recorder. It is not
    part of the package and not run by tests.
- **New test files:**
  - `tests/test_search.py`, `tests/test_api.py` and
    `tests/test_fixtures.py`;
  - `tests/fixtures/mediathekviewweb/*.json` and its `README.md`.
- **Why there:**
  - The parsing and keys are pure (principles 1 and 9), so they go in the
    core, where the layer test forbids `httpx`.
  - Only the adapter does I/O (principle 3).
  - The interval is a limit, so it lives in config (principle 4).
  - The errors live in `api.py`: they are raised by the adapter, and B5's
    parse errors are defined in `search.py` with `MediathekError` as their
    base. That base sits in `search.py` so the core needs no import from
    the adapter (principle 2).
- **Budget lines:** none. No budgeted file is near 500 lines.

## Subtasks

Each step ends with `npm run verify` green and a `§2:` commit.

### 0. Fixtures (the coordinator, before launch)

The two recorded files and `tests/fixtures/mediathekviewweb/README.md` are
committed on the branch. The README names:

- the recording date and the request bodies;
- the trimming rules;
- which files are hand-written;
- the spec's "test fixture, not the dataset" interpretation.

### 1. The core module, `search.py` (B1–B6)

- **Errors:** `MediathekError` (base), `ServiceError(messages: list[str])`
  and `MalformedResponse`.
- **`SearchQuery`:** a frozen Pydantic model.
  - `terms` is stripped, 1–200 characters.
  - `fields` is a tuple of a `Literal["title", "topic", "description"]`,
    non-empty, defaulting to all three.
  - `channel: str | None`, `since: date | None`.
  - `size` 1–50 (default 25), `offset` ≥ 0.
  - `extra="forbid"`.
- **`Hit`:**
  - `id`, `channel`, `topic` and `title` (strings);
  - `description: str | None`;
  - `broadcast_at: datetime` (UTC);
  - `duration_s: int | None`;
  - `url_website: str`;
  - `url_subtitle: str | None`.

  It has no video field. A comment there carries the "never download
  videos" interpretation.
- **`SearchResult`:** `query`, `hits: tuple[Hit, ...]`, `skipped`,
  `filtered_out`, `total: int | None`, `from_cache: bool`.
- **`build_request(query) -> dict[str, Any]`:** exactly B2.
- **`parse_response(raw, query, *, from_cache) -> SearchResult`:**
  - It raises on `err` (non-empty list or string) or on missing or
    non-list results.
  - Empty strings become `None`.
  - Incomplete hits are skipped and counted.
  - The `since` filter drops and counts hits.
  - It reads `total` from `queryInfo.totalResults`.
  - Unknown keys are ignored.
- **`cache_key(body) -> str`:** SHA-256 of
  `json.dumps(body, sort_keys=True, separators=(",", ":"), ensure_ascii=False).encode()`.
- **Layer table:** add `"search": CORE` to `tests/test_architecture.py`.
- **Tests:** `tests/test_search.py` covers AC1–AC5, loading the recorded
  fixtures. Add the hand-written fixtures `service_error.json`,
  `malformed.json` and `incomplete_hit.json`, in the same
  `{"request", "response"}` wrapper. That makes 5 files, B15's cap.

### 2. The client, `api.py` (B7–B11)

- **Dependency:** `uv add httpx`.
- **Config:** `config.py` gains
  `api_min_interval_s: float = Field(default=1.0, ge=1.0)`. `.env.example`
  gains its line, and `test_config.py` gets the AC7 rejection case.
- **`ENDPOINT`:** the constant `"https://mediathekviewweb.de/api/query"`.
- **`RequestFailed(MediathekError)`:** carries `attempts` and `cause`.
- **`MediathekClient.__init__(settings, *, transport=None, clock=time.monotonic, sleep=time.sleep)`:**
  - builds `httpx.Client(transport=transport, timeout=settings.http_timeout_s, headers={"User-Agent": settings.user_agent, "Content-Type": "text/plain"})`;
  - holds a `threading.Lock` and the last request's start time;
  - sets the cache folder to `settings.cache_dir / "mediathekviewweb"`.

  It also offers `close()` and context-manager support.
- **`search(query, *, refresh=False)`:**
  1. Build the body, then the key.
  2. Unless `refresh`, read the cache. A bad entry is a miss.
  3. On a miss or `refresh`, call `_fetch(body)`, then `parse_response`,
     then `_store(key, body, raw)`.
- **`_fetch`:** up to 3 attempts, run under the lock:
  - wait until `last_start + interval`, then record the start;
  - post `content=json.dumps(body)`;
  - classify the outcome:
    - a timeout, connection error, 429 or 5xx → retry, after
      `sleep(2 ** attempt)`, that is 2 s then 4 s;
    - another 4xx → `RequestFailed` immediately;
    - a non-JSON body → `MalformedResponse`.

  The backoff sleep happens outside the lock, so other threads are not
  starved. The spacing still holds, because each attempt re-enters the
  limiter.
- **`_store`:** write `{"request", "fetched_at", "response"}` to
  `<key>.json.tmp`, then `os.replace`. It creates the folder if it is
  missing.
- **Tests:** `tests/test_api.py` covers AC6–AC8, with `MockTransport`
  handlers that count calls and check the headers. There is also a threaded
  test: two threads on one client, the fake clock and a sleep that advances
  it, asserting the recorded start times are ≥ 1.0 apart.
- **Fixture:** a `conftest.py` fixture, `mock_client(handler)`.

### 3. The CLI (B12–B14)

- **`search` subparser:** `terms`, `--channel`, `--since`
  (`date.fromisoformat`), `--size` (int) and `--refresh`.
- **`_search(args)`:** loads the settings (exit 1 on `ValidationError`, as
  `_config` does), builds the query (exit 2 via `parser.error` on a
  `ValidationError` in the query), and runs the search. On
  `MediathekError` it writes `search failed: <message>` to stderr and
  returns 1.
- **Output:** one line per hit, then the summary.
- **`_clean(text)`:** removes C0 and C1 control characters and
  `\x7f`–`\x9f`, and replaces newlines and tabs with a space.
- **Wiring:** the CLI builds the client through `_make_client(settings)`,
  so tests can patch it with a `MockTransport` client.
- **Tests:** `tests/test_cli.py` covers AC9, including the `\x1b[2J` title,
  bad `--since`, and `MediathekError` → exit 1 with no traceback.

### 4. The fixture recorder and the fixture caps (B15, B16)

- **`tools/record_fixtures.py`:** uses `MediathekClient`, with `refresh=True`
  and a temporary `cache_dir`, to run the two recorded queries. It writes
  the trimmed `{"request", "response"}` files in the step 0 format, and
  prints what it wrote.
  - It needs the raw JSON, so the client exposes a small
    `fetch_raw(query)` for this script. It goes through the same limiter,
    headers and retries, and doesn't touch the cache.
  - Its docstring says that only a person runs it.
- **`tests/test_fixtures.py`:** covers AC10:
  - ≤ 5 files;
  - ≤ 3 hits each;
  - descriptions ≤ 300 characters;
  - no `url_video` key anywhere;
  - no test module imports `tools`, checked by an `ast` scan of `tests/`.

### 5. Bookkeeping (B17, B18)

- `CORE_CODE` adds `search`, and the kit test's loop adds `'search'`.
- `CLAUDE.md`'s module map adds `search` (core: query, hits, parsing,
  cache key) and fills in `api`'s job.
- `PROGRESS.md`:
  - `last session`;
  - the decisions: the `since` filter is client-side, and the cache key is
    the body sent;
  - the open questions: the **usage terms** (none published as of
    2026-12-07; ask the MediathekView project before the eval runs), and
    **loose channel matching** (`zdf` matches `ZDF-tivi`; the planner
    intent decides whether to filter exactly);
  - `next: 1.2 subtitles.py`.
- `OVERVIEW.md`: the Snapshot gains one §2 line, and Next becomes outline
  step 1.2.
- `npm run size:baseline` stays `{}`. Confirm it.

### Dependencies

- **`httpx`** (runtime): the HTTP client named in the confirmed stack. It
  offers sync, timeouts and `MockTransport` for tests without the network.
  It is pinned as a compatible range in `pyproject.toml`, exact in
  `uv.lock`.
- Nothing else. The rate limit, cache and retries use the standard
  library.

## Tests

| Rule | Test | What fails if it is mutated |
| --- | --- | --- |
| B1 | `test_search.py::test_query_invalid` (param) | each bound (blank, 201 chars, size 0/51, offset −1, unknown field) |
| B2 | `test_search.py::test_build_request_matches_outline` | exact equality with the outline's example (size 25) |
| B2 no channel | `test_search.py::test_build_request_without_channel` | there is one `queries` entry |
| B3 | `test_search.py::test_parse_recorded_hits` | order, UTC datetime, `None` for empty strings, no video attribute, `total == 167` |
| B3 skip | `test_search.py::test_incomplete_hit_skipped` | `skipped == 1` |
| B4 | `test_search.py::test_since_filters_and_counts` | `filtered_out` and remaining hits |
| B5 | `test_search.py::test_service_error`, `test_malformed` | the exception types and messages |
| B6 | `test_search.py::test_cache_key_*` | stable under key order; changes with channel, size and offset; equal with and without `since` |
| B8/B9 | `test_api.py::test_fetch_then_cache` | the call count goes 1 then 1; a file exists; `from_cache` flips |
| B9 refresh | `test_api.py::test_refresh_refetches` | the call count is 2 and the file content changes |
| B9 corrupt | `test_api.py::test_corrupt_cache_is_a_miss` | refetch with no exception |
| B9 no error cache | `test_api.py::test_error_not_cached` | no file after a `ServiceError` |
| B7 headers | `test_api.py::test_headers_and_timeout` | the User-Agent from settings, `text/plain`, the timeout |
| B10 | `test_api.py::test_spacing_sleeps_exactly`, `test_cache_hit_does_not_count`, `test_threads_are_spaced` | the exact sleep values; the start-time gaps ≥ 1.0 |
| B10 setting | `test_config.py::test_invalid[MIN_INTERVAL 0.5]` | `ge=1.0` |
| B11 | `test_api.py::test_retry_*` | the attempt counts, sleeps of 2 and 4, no retry on 404 or `err` |
| B12–B14 | `test_cli.py::test_search_*` | the line format, summary, escape stripping, exit codes |
| B15/B16 | `test_fixtures.py` | the caps and the no-import rule |
| B17 | `test_architecture.py` (`search` listed); the kit loop | an unlisted module, or `search` missing from `CORE_CODE` |

No test opens a socket.

## Validation

- `npm run verify` is green, with all five steps.
- `npm run check:intent` gives PASS, or FAIL only for an owed live check
  after review.
- AC12: the coordinator greps the tests for `MediathekClient(` without
  `transport`, then runs the suite with `HTTPS_PROXY=http://127.0.0.1:9`
  set. It stays green, which shows nothing tried the network.
- **Live check: owed** (`api.py` and `cli.py` are runtime paths). The owner
  runs AC13:
  1. Run `uv run mediathek search "Hitzewelle" --channel zdf`. You should
     see real hits, newest first, ending in `(fetched)`.
  2. Run the same command again. You should see `(cached)`, instantly.
  3. Add `--refresh`. You should see `(fetched)`.
  4. Run `ls data/cache/mediathekviewweb/`. It should hold one file per
     distinct query. `git status` should show nothing from `data/`.
  5. Add `--since 2025-01-01`. You should see a "before 2025-01-01" count
     if any hits were dropped.

## Assumptions I made

- **`MediathekError` and the parse errors live in `search.py` (core),
  and `RequestFailed` in `api.py`.** The core can't import from the
  adapter, and the CLI catches the shared base.
- **`fetch_raw` is a small public method on the client,** so the recorder
  reuses the limiter and headers instead of duplicating them (principle 5).
- **The fixture wrapper is `{"request", "response"}`.** It keeps each
  response next to the body that produced it. The tests read `response`.
- **The backoff happens outside the lock.** The 1-second spacing is
  enforced at each attempt's start, so concurrency can't break it.
- **The CLI's `--since` uses ISO dates** via `date.fromisoformat`.

## Progress

<!-- The implementer appends here, one entry per phase: date, commits, what
shipped, test counts, anything that diverged from the plan. Nothing above
this line is the implementer's to edit. -->

### 2026-12-07 - subtasks 1-5 (implementer)

Commits: `30a3c47` (search.py, hand-written fixtures), `e4d8665` (api.py, config, httpx), `8408ea5` (CLI), `f4f7e21` (recorder, fixture caps), then the bookkeeping commit (CORE_CODE, CLAUDE.md, docs, PROGRESS.md, this entry, status).

Shipped: B1-B17 as specified. Test counts at the end: 150 pytest tests (test_search 32, test_api 32, test_cli 21, test_fixtures 10, test_config 14, test_architecture 34, test_tracing 6, test_version 1, plus the kit's 375 node tests). No test opens a socket: every `MediathekClient` in tests has a `MockTransport` (enforced by an ast guard in `test_fixtures.py`).

Mutants run and killed: no spacing sleep, backoff constant 1, a cache hit resetting the spacing, `since` made exclusive, C1 controls not stripped, 4xx retried, error responses cached.

Divergences and notes:
- **OVERVIEW.md not edited (B18 half).** The launch rules forbid it for a subagent; PROGRESS.md is done. The coordinator or owner owes the Snapshot line and Next -> step 1.2.
- **Test helpers are in `tests/harness.py`,** not `conftest.py` (tests have no package, so test modules cannot import conftest cleanly). `conftest.py` holds only the `mock_client` fixture. test_cli.py and test_api.py import `harness` as a top-level module.
- **mypy now also checks `tools/`** (`files` in pyproject.toml). `tools/record_fixtures.py` `trim()` has no test: tests may not import the recorder (B16).
- **`fetch_raw` does not use `refresh=True` or a temporary cache dir** (the plan's step 4 mentions both); it bypasses the cache entirely, so neither is needed.
- **Cache temp file name** is `<key>.json.<pid>.<thread>.tmp`, not `<key>.json.tmp`, so two threads writing one key cannot clash.
- **Cache read** also checks that the entry's `request` equals the body (a mismatch is a miss), and a cached entry that fails to parse is a miss.
- **Retry backoff sleeps before the limiter,** `2 ** (attempt - 1)` for attempts 2 and 3 (2 s, 4 s); the spacing wait then only sleeps the remainder (tested with a 5 s interval).
- A cache write failure (`OSError`) propagates; the plan and spec do not say otherwise.
- **Docs also touched:** `docs/architecture.md` (core list) and `docs/specs/README.md` (row 1.1 now links §2), which name the core modules.
- **Loose channel matching** (`zdf` returned `ZDF-tivi`): no exact-channel filter was added, for the planner intent to decide. Recorded in PROGRESS.md.
- `npm run size:baseline` still prints `{}`. `uv add httpx` gave `httpx>=0.29.0`.

### 2026-12-07 - review round 1 rework (implementer)

Commits: `5c4681f` (api.py and its tests), `220a8cd` (CLI, search tests, guard, README), then this entry.

Shipped, finding -> test -> mutant killed:
- **H1** `test_threads_are_spaced`: the fake sleep also really sleeps 10 ms, and each start is the clock value the thread read last (where the limiter sets `_last_start`). Kills A8 (lock -> `nullcontext`). Flakiness, 20 runs each: with the lock 20/20 pass; with A8 0/20 pass.
- **H2** `_NoCookies` policy on the client's cookie jar; `test_no_cookies_are_stored_or_sent` (Set-Cookie answered, no `Cookie` on the next two requests). Kills the mutant removing the jar.
- **M1** `test_write_failing_part_way_leaves_the_old_entry` (refresh over an entry, `write_text` writes half then raises): kills A22.
- **M2** `test_corrupt_cache_is_a_miss` gained: `{}`, a valid response under another request, and the matching request holding the service error: kills A16, A17, A17b.
- **M3** `test_backoff_does_not_hold_up_other_threads` (20/20 with the lock-free backoff): kills A28b.
- **M4** `test_make_client_passes_the_loaded_settings` (recorder, no real client; replaces the real-client test) plus a `search`-level check: kills C10. The AC12 guard also matches `x.MediathekClient(...)`: kills G1b.
- **M5** (spec B9 as amended) `_store` removes the temp file and swallows `OSError`: `test_failed_rename_is_not_fatal`, and `test_unreadable_cache_entry_is_a_miss` now expects a result, not an error. A mutant narrowing the except is killed.
- **L1** `test_search_since_with_nothing_dropped_has_no_before_note`: kills C9. **L2** `--size` defaults to None and is passed only when given; `test_search_size_defaults_to_the_query_default`: kills C17. **L3** `test_type_guards` (7 cases): kills S17, S18, S22, S33. **L4** README line added.
- Not changed, as the owner decided: L5-L8 and C4.

Test counts: 167 pytest tests (was 150; test_api 39, test_cli 24, test_search 39), plus the kit's 375 node tests. All 16 mutants above were run one at a time against the full suite, each KILLED, each restored by byte copy (identical).

Divergences: the new `_NoCookies` policy class in `api.py` (stdlib `http.cookiejar` only, no dependency). The thread tests build their client directly with a `MockTransport` (not via `mock_client`) because they need a custom clock and sleep.

### Round-2 rework

- **L9** `test_uncreatable_cache_folder_is_not_fatal` (the cache root is a regular file, so `mkdir` raises; `search` returns 3 hits, from_cache False, 1 request, no `.tmp` left). Kills N9 (`mkdir` moved before the `try`): run against the suite, KILLED by this test alone, restored by byte copy (identical). No `src/` change.
- Not changed, as the owner decides: L10, the 1 s sleep, the Barrier nit.

Test counts: 168 pytest tests (was 167; test_api 40).
