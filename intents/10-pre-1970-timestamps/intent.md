<!-- generated-by: mediathek-assistant/intent@0.3.0 -->
# §10 — A pre-1970 broadcast date crashes the search on Windows

**Type:** fix
**Originator:** the owner, running the tagger experiment's pull (step 2)
**Source:** the owner's report: "Pull step 2 of the tagger experiment crashes:
search.py:_parse_hit calls datetime.fromtimestamp on a pre-1970 timestamp,
which raises OSError on Windows (query BR/'Dokumentation')."

## Problem

`search._parse_hit` (`src/mediathek/search.py:144`) turns the film list's
`timestamp` into `broadcast_at` with `datetime.fromtimestamp(timestamp,
tz=UTC)`. On Windows, that call raises `OSError: [Errno 22] Invalid argument`
for timestamps far enough before 1970: `-630720000`, early January 1950,
raises; `-1` doesn't. MediathekViewWeb carries archive programmes with old
broadcast dates, so a real query hits one: BR, "Dokumentation", in the
tagger pull.

The exception escapes `parse_response`, so **one old hit fails the whole
response**, and every caller of `MediathekClient.search` with it:
- `mediathek search`;
- the tagger pull, which stopped at step 2;
- the baseline's `search` tool (`mediathek ask`). Its handler catches
  `MediathekError`, not `OSError`, so the run would end on an uncaught error.

The same line also raises on values no platform accepts: `OverflowError` for
a huge number (`1e20`), `ValueError` for NaN. The film list shouldn't send
those, but the parser's rule is that a malformed hit is skipped and counted,
never fatal (`parse_response`'s `skipped`).

## Outcome

- A hit with a pre-1970 timestamp parses on every platform, with the correct
  UTC broadcast date, and stays in the result. Example: `-630720000` is
  `1950-01-06T00:00:00+00:00`.
- A hit whose timestamp can't be a date (NaN, infinite, outside Python's
  `datetime` range) is skipped and counted in `skipped`, like a hit with no
  timestamp today. The rest of the response still parses.
- `uv run python -m experiments.tagger.pull --max-requests 80` gets past
  BR/"Dokumentation".

## Constraints

- `search.py` is pure core: no I/O, no new dependency. The fix stays inside
  `_parse_hit`, or a small helper next to it.
- No change to `Hit`'s fields or types: `broadcast_at` stays a required,
  timezone-aware UTC `datetime`, so nothing downstream changes (`Item`, the
  baseline, the tagger, `since` filtering).
- **The cache needs no migration:** it stores the raw responses, and parsing
  happens on read, so cached responses with old timestamps parse correctly
  after the fix.
- The suite must not depend on the platform to prove the fix. The test
  values fail today on Windows (`OSError`), and the out-of-range ones fail on
  every platform.

## Decision: skip or keep

The owner asked the fix to decide.
- **A valid pre-1970 timestamp is kept.** It is a real broadcast date, and
  old archive programmes are exactly what an editorial research question may
  want. The bug is the platform call, not the data.
- **An unusable timestamp is skipped and counted,** the existing rule for a
  hit without one (`_parse_hit`'s docstring: "None when it lacks id, title,
  timestamp or url_website"). Keeping such a hit would need an optional
  `broadcast_at`, rippling through `Item`, `since` filtering, the baseline's
  output and the tagger, for data the service shouldn't send.

## Type-specific questions

### Fix
- **What broke:** `datetime.fromtimestamp(timestamp, tz=UTC)` raises `OSError`
  on Windows for older pre-1970 values. Expected: the UTC date. Out-of-range
  and NaN values raise `OverflowError` or `ValueError` everywhere, where a skip
  is expected.
- **Since when:** §2, commit 30a3c47 ("§2: search.py core … and hand-written
  fixtures"), which introduced `_parse_hit`. Its fixtures and tests used only
  post-1970 timestamps.
- **Impact:** any search whose response contains one such hit fails entirely:
  `mediathek search`, `mediathek ask` (a traceback through the baseline's tool
  handler) and the tagger pull. Only the owner hit it, while running the
  experiment. No wrong data was shown, and nothing leaked.
- **Reproduction:**
  - on Windows, `uv run python -c "from datetime import datetime, UTC;
    datetime.fromtimestamp(-630720000, tz=UTC)"` raises `OSError: [Errno 22]`;
  - through the parser: `parse_response` on a response whose one result has
    `"timestamp": -630720000`;
  - live: the tagger pull's BR/"Dokumentation" request.
- **The test that will fail first:** in `tests/test_search.py`, the
  parametrised hit cases (next to `float-timestamp-accepted`) gain:
  - `pre-1970-timestamp-accepted`: `-630720000` gives `broadcast_at ==
    datetime(1950, 1, 6, tzinfo=UTC)`. Fails today on Windows with `OSError`.
  - `nan-timestamp-skipped`, `inf-timestamp-skipped` and
    `huge-timestamp-skipped` (`1e20`): each skipped, `skipped == 1`, and the
    response's other hit still parsed. These fail today on every platform.

## Assumptions I made

- `follows_up: 2`: `_parse_hit` and its `fromtimestamp` call arrived with §2.
- The fix computes the date as the epoch plus a `timedelta`, which handles any
  value in `datetime`'s range on every platform, and catches `OverflowError`
  and `ValueError` for the rest. That is the plan's to confirm.
- Review tier from the path table: `search.py` is core, not a Reviewed path.
- No live check by path (`search.py` is not a runtime adapter path). The
  owner's rerun of the tagger pull is the practical proof, and the review
  decides whether it's owed.
