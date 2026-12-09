<!-- generated-by: mediathek-assistant/intent@0.3.0 -->
# §13 — The channel filter also returns other channels whose name contains it

**Type:** fix
**Originator:** the coordinator, during §8's live check (step 3), confirmed by the owner's "create intents for the 2 fixes"
**Source:** intents/8-graph-state-and-planner (live check 2026-12-09); the recorded fixture `hits_hitzewelle_zdf.json`

## Problem

A search restricted to one channel returns programmes from other channels too.
`mediathek search … --channel ZDF`, the baseline's `search` tool with
`channel: ZDF`, and every planner brief with `channel: ZDF` all come back with
ZDF-tivi hits mixed in. The service matches the channel field as a substring,
so "ZDF" matches "ZDF-tivi", and "ARD" can match "ARD-alpha". The tool
description promises otherwise: "Restrict the search to one channel, for
example ZDF" (`prompts/baseline_tools.md`), and the planner picks from an
exact list of channel spellings (`prompts/planner.md`). A research answer
that the user scoped to one broadcaster then cites programmes from another,
without saying so.

## Outcome

- A search with `channel` set returns only hits whose channel is that channel
  (the comparison's case rule is settled in the plan), on every path that
  takes a channel: `mediathek search`, the baseline's `search` tool, and the
  planner's briefs once they are searched.
- A search without `channel` returns exactly what it returns today.
- An offline test built on the recorded ZDF fixture fails today (it receives
  the ZDF-tivi hit) and passes after the fix.

## Constraints

- The filtering logic is pure and lives in the core (`search.py`); the
  adapter (`api.py`) keeps doing HTTP, caching and pacing only.
- No live call in the suite: tests use the recorded fixtures.
- No new dependency.
- `search.py` and `api.py` are core code and the tool description is a
  prompt, so the change is at least Attested; a prompt change makes it
  Reviewed (REVIEW-POLICY.md).
- Out of scope: changing which channels exist or their spellings, and the
  planner's channel list.

## Type-specific questions

### Fix
- **What broke:** observed: `channel=ZDF` yields hits with `channel == "ZDF-tivi"`. Expected: only `channel == "ZDF"`.
- **Since when:** §2 (`30a3c47`, `build_request` sends the channel as a service query on the `channel` field, which the service matches as a substring). The fixture test already asserts a ZDF-tivi hit for a `channel="zdf"` query (`tests/test_search.py:98`) without treating it as wrong.
- **Impact:** every channel-scoped search by the owner, the baseline or the planner. No data leaked; answers can cite programmes from a broadcaster the question excluded.
- **Reproduction:** offline: `parse_response(fixture_response("hits_hitzewelle_zdf.json"), SearchQuery(terms="hitzewelle", channel="zdf"), from_cache=False)` contains "Versumpft (S01/E17)" with channel "ZDF-tivi". Live: `uv run mediathek search Wärmepumpe --channel ZDF` (seen in §8's live check, step 3).
- **The test that will fail first:** in `tests/test_search.py`, a test that the hits for a `channel="zdf"` query on the recorded fixture are all channel "ZDF" (today it gets the ZDF-tivi hit).

## Assumptions I made

- Exact means equal after case-folding ("zdf" matches "ZDF", not "ZDF-tivi"). If the owner wants a channel family ("ZDF" including ZDF-tivi and ZDFneo), that is a different rule and the plan must say so.
- Filtering after the service returns its page means a page can hold fewer than `size` hits, and `offset` keeps counting the service's hits, not the filtered ones. The plan decides whether that is acceptable or whether the request asks for more.
- The existing assertion `first.channel == "ZDF-tivi"` in `test_parse_recorded_hits` describes the raw parse and may stay if filtering happens in a separate step; the plan decides where the filter sits.
- `follows_up: 2`, since the substring behaviour has been there since §2's request builder.
