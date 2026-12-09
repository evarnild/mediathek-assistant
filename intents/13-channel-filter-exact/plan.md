<!-- generated-by: mediathek-assistant/build-plan@0.3.0 -->
# §13 plan — The channel filter also returns other channels whose name contains it

Intent: [intent.md](intent.md)

Approved before any code exists. If the plan turns out wrong mid-execution,
stop, fix the plan, and re-approve — don't push through.

## Goal

A search with `channel` set returns only hits whose channel equals it,
ignoring case ("zdf" keeps "ZDF", drops "ZDF-tivi"), on every path that
searches: `mediathek search`, the baseline's `search` tool and the
planner's briefs. They all build a `SearchQuery` and get their hits from
`search.parse_response`, so the filter goes there, next to the existing
client-side `since` filter, and is applied to fetched and cached responses
alike. The request sent to the service does not change (the service still
narrows by substring, which keeps the cache keys as they are). Hits dropped
for their channel are counted in a new `SearchResult.other_channel` and
shown in the CLI summary the way `since` drops are.

## Risks

- **Tests that encode the defect.** Three existing tests assert ZDF-tivi
  hits for a `channel="zdf"` query; they must change, and only in the way
  this plan names (below). Any other changed assertion is out of scope.
- **Miscounting with `since`.** `filtered_out` is shown as "N before
  <date>" (`cli.py:95-96`); counting channel drops there would make that
  line wrong. Channel drops get their own counter, and a hit failing both
  filters is counted once, as `other_channel` (channel is checked first).
- **Case and spelling.** The planner's list spells channels as the service
  does ("ARD", "ZDF", "3Sat", "ARTE.DE", …); the CLI and the baseline accept
  any spelling, so the comparison is `casefold()` on both sides, nothing
  looser (no strip of punctuation, no prefix match).
- **Empty channel.** A hit without a channel parses as `channel=""`
  (`search.py:164`); with a channel filter set it is dropped as other
  channel. Without a filter it stays, as today.
- **Short pages.** The filter runs after the service returns its page, so a
  page can hold fewer than `size` hits, and `offset` counts the service's
  hits. This is the same rule `since` follows today ("no further page is
  fetched", `search.py:181-182`) and the intent's accepted assumption.
- Pass 9 footguns: none of the model-call rules apply (no model code is
  touched). Line citations below were read at the commit named.

## Verified against the codebase

Re-read on `main` at `158f824`.

- `src/mediathek/search.py:43` — `SearchQuery.channel: str | None = None`.
- `src/mediathek/search.py:68-76` — `SearchResult` fields `query, hits, skipped, filtered_out, total, from_cache` (frozen).
- `src/mediathek/search.py:87-99` — `build_request` sends the channel as `{"fields": ["channel"], "query": channel}`; unchanged by this plan.
- `src/mediathek/search.py:164` — `channel=_text(raw.get("channel")) or ""`.
- `src/mediathek/search.py:175-213` — `parse_response`: the `since` filter (`:200-201`) counts into `filtered_out`; docstring `:181-182` states the no-further-page rule.
- `src/mediathek/api.py:182` and `:244` — `parse_response` runs on fetched and on cached raw responses with the caller's query, so one change covers both.
- `src/mediathek/cli.py:91-97` — `_summary`: hits, `skipped`, and `filtered_out` "before <date>" only when `since` is set.
- `src/mediathek/baseline.py:162` and `src/mediathek/state.py:252-253` — the baseline tool and the planner's briefs build `SearchQuery(..., channel=...)`; no change needed there.
- `src/mediathek/config.py:13-17` — `DEFAULT_CHANNELS` spellings ("ARD", "ZDF", "3Sat", "ARTE.DE", …).
- `tests/fixtures/mediathekviewweb/hits_hitzewelle_zdf.json` — recorded for query "hitzewelle" + channel "zdf"; hit channels in order: "ZDF-tivi", "ZDF", "ZDF".
- `tests/test_search.py:20` — `QUERY = SearchQuery(terms="hitzewelle", channel="zdf")`; `:87-102` `test_parse_recorded_hits` parses the fixture with `QUERY` and asserts three titles, `first.channel == "ZDF-tivi"` and `(skipped, filtered_out, from_cache) == (0, 0, False)`.
- `tests/test_search.py:135-145` — `test_since_filters_and_counts` (no channel; unchanged).
- `tests/test_api.py:27` — `QUERY = SearchQuery(terms="hitzewelle", channel="zdf", size=3)`; `:60-64` `test_cached_result_applies_since_without_a_request` asserts `(calls, from_cache, len(hits), filtered_out) == (1, True, 1, 2)`.
- `tests/test_cli.py:137-149` — `test_search_prints_hits_and_summary` runs `search hitzewelle --channel zdf --size 3`, asserts the ZDF-tivi line first, `"3 hits (fetched)"` and 4 lines.
- `tests/test_tagger_experiment.py:384` — constructs `SearchResult(...)` with every current field by keyword.

## Where this goes

- **Modules touched:** `src/mediathek/search.py` (the filter and the counter, core, pure), `src/mediathek/cli.py` (one summary clause, entry). Tests: `tests/test_search.py`, `tests/test_api.py`, `tests/test_cli.py`.
- **New modules:** none.
- **Why there:** the `since` filter already lives in `parse_response` (core, pure, tested without I/O); the channel rule is the same kind of client-side filter on the same data (`docs/architecture.md`, pure vs I/O). The CLI only presents the count.
- **Budget lines:** none (search.py 213 lines, cli.py 367).

## Subtasks

1. **Failing-first test** (run it red before subtask 2, then commit it with subtask 2 so every commit has `verify` green): in `tests/test_search.py`, `test_channel_filter_keeps_only_that_channel`: parse the recorded fixture with `SearchQuery(terms="hitzewelle", channel="zdf")`; assert the titles are `["Hitzewelle (S07/E05)", "Hitzewelle (S07/E05) (Audiodeskription)"]`, every hit's channel is "ZDF", and `other_channel == 1`. Also `test_without_a_channel_every_channel_stays`: the same fixture with no channel keeps all three hits, `other_channel == 0`.
2. **The filter.** `SearchResult` gains `other_channel: int = 0` (default, so `test_tagger_experiment.py:384` keeps working). In `parse_response`, before the `since` check: when `query.channel is not None` and `hit.channel.casefold() != query.channel.casefold()`, count `other_channel` and skip the hit. Extend the docstring: the service matches the channel as a substring, so the exact match is a client-side filter, counted in `other_channel`, no further page fetched.
3. **Tests that encoded the defect,** changed only as follows:
   - `test_parse_recorded_hits`: parse with `SearchQuery(terms="hitzewelle")` (no channel) instead of `QUERY`; its assertions stay as they are (it tests the raw parse), except that `result.query` is compared with that same no-channel query instead of `QUERY`.
   - *(Amended 2026-12-09 on the owner's yes: the first build found these.)* `tests/test_api.py` `test_fetch_then_cache`, `test_unreadable_cache_entry_is_a_miss`, `test_failed_rename_is_not_fatal`, `test_uncreatable_cache_folder_is_not_fatal` and `test_retry_timeout_then_success` keep `QUERY` (channel "zdf", `tests/test_api.py:27`) and expect 2 hits instead of 3; nothing else in them changes. They test caching and retries, and a no-channel `QUERY` would change what the cache-key tests (`QUERY` vs `OTHER`) mean.
   - `test_cached_result_applies_since_without_a_request`: expected tuple becomes `(1, True, 0, 2)` and add `result.other_channel == 1` (the only hit after `since` is ZDF-tivi).
   - `test_search_prints_hits_and_summary`: the first printed line is now the "2026-09-27  ZDF  43:06  Hitzewelle (S07/E05)" one, the summary `"2 hits (fetched), 1 on other channels"`, and 3 lines in all; the request-body assertions stay.
4. **CLI summary.** In `_summary`, after `skipped`: `if result.other_channel: line += f", {result.other_channel} on other channels"`. The changed `test_search_prints_hits_and_summary` shows the note; `test_search_second_run_is_cached_and_refresh_refetches` (plain `search hitzewelle`, ends in `"3 hits (fetched)"`) already shows its absence without a channel.
5. **Docs.** README line 22 shows only the syntax (`[--channel C]`), so it stays. No prompt change: `prompts/baseline_tools.md:14` ("Restrict the search to one channel") already states the fixed behaviour.
6. Progress entry, `status: in-review`.
7. *(Amended 2026-12-09 on the owner's decision "b" for review round 1's first finding.)* **The baseline learns the spellings.** In `src/mediathek/prompts/baseline_tools.md`, `## search.channel` becomes: "Restrict the search to one channel. Spell it exactly as one of these: {channels}." and the header comment lists the new `{channels}` placeholder (filled by `baseline.py`: the search tool). In `baseline.make_tools` (which has `settings`), the search tool's args schema gets that text with `{channels}` replaced by `", ".join(settings.planner_channels)` (the same setting and join the planner uses, `nodes.py:47`; one home per value), e.g. a `pydantic.create_model` subclass of `SearchArgs` overriding `channel`'s description; `SearchArgs` itself keeps working for validation. The `config.py:67-68` comment on `planner_channels` says the baseline's search tool lists them too. No rename of the setting. Tests (offline, in `tests/test_baseline.py`): the bound search tool's JSON schema for `channel` contains every name in `settings.planner_channels` and no `{channels}`; with a custom `MEDIATHEK_PLANNER_CHANNELS`-style override (or a `Settings(planner_channels=("ZDF", "ARTE.DE"))`) it lists exactly those; the request payload test (`test_the_request_payload_is_accepted_and_carries_no_sampling_parameter`) still passes.
8. *(Round 1, Needs rework.)* A CLI test with one malformed hit, the fixture's ZDF-tivi hit and a `since` that drops one ZDF hit, asserting the exact summary `"N hits (fetched), 1 skipped, 1 on other channels, M before <date>"` (kills M18 and M20); and the Progress counts corrected to 772 before, 777 after the first build.

## Tests

- **Failing first:** `test_channel_filter_keeps_only_that_channel` (subtask 1) fails on `main`: it receives the ZDF-tivi hit and `SearchResult` has no `other_channel`.
- **Mutation contract** (each must be killed):
  - drop the `casefold()` on either side → the "zdf" query drops every "ZDF" hit: the failing-first test.
  - `!=` → `==`, or the whole check removed → failing-first test.
  - `query.channel is not None` guard removed or inverted → `test_without_a_channel_every_channel_stays` (or a crash on `None.casefold()`).
  - `other_channel += 1` removed or `+= 2` → `other_channel == 1` assertions (search, api).
  - channel check moved after `since` (so a hit failing both counts as `filtered_out`) → `test_cached_result_applies_since_without_a_request` (`filtered_out` 3 vs 2).
  - CLI clause removed or reworded → `test_search_prints_hits_and_summary`.
  - `other_channel` default changed to 1 → the no-channel test and every "N hits (…)" summary.
- Offline only: recorded fixtures and `httpx.MockTransport`; no network.

## Validation

- `npm run verify` green; `npm run check:intent` PASS.
- **Live check (owed by path: `cli.py` is a runtime entry point, and the result depends on the real service):**
  1. `uv run mediathek search Wärmepumpe --channel ZDF --refresh` — every printed hit shows channel `ZDF` (no `ZDF-tivi`, `ZDFneo`), and the summary ends `, N on other channels` when the service returned any.
  2. `uv run mediathek search Wärmepumpe --channel zdf` — same hits (any case), now `(cached)`.
  3. `uv run mediathek search Wärmepumpe` — hits from several channels, no "on other channels" note.

## Assumptions I made

- "Exact" is equality after `casefold()`, as the accepted intent assumed; a channel family (ZDF incl. ZDF-tivi) is out of scope.
- A short page is acceptable, following the `since` rule; no extra request is made to fill the page.
- The new count is shown in the CLI only; the baseline's `search` tool output and the planner do not report it (they never reported `filtered_out` either).
- Channel is checked before `since`, so a hit failing both is counted once, as other channel.

## Progress

<!-- The implementer appends here, one entry per phase: date, commits, what
shipped, test counts, anything that diverged from the plan. Nothing above
this line is the implementer's to edit. -->

### 2026-12-09 — build (implementer)

Commits: `d3fefe6` (WIP, verify red: the first build found six tests the plan
had not named; stopped and reported), then after the owner's amendment
(`221f782`, subtask 3) `1cbc347` (the filter, `other_channel`, CLI clause and
all test changes) and a follow-up commit adding three tests.

Shipped: `search.parse_response` keeps only hits whose channel equals the
query's channel after `casefold()`, counted in the new
`SearchResult.other_channel` (default 0), checked before `since`; the CLI
summary shows ", N on other channels". Tests: 772 passed before (the 2 new
failing-first tests red on `main`), 777 after the first build (772 + 2
failing-first + 3 for the surviving mutants). The existing tests changed exactly as the plan and its
amendment say.

Mutants (each run against the full suite, restored by copy, identical):
casefold dropped on the hit side, `!=` to `==`, check removed, guard inverted:
killed (`test_fetch_then_cache` first, and the failing-first test);
guard removed: killed (`test_distinct_queries_have_distinct_files`);
`other_channel` increment removed or `+= 2`: killed
(`test_cached_result_applies_since_without_a_request`); CLI clause removed or
reworded: killed (`test_search_prints_hits_and_summary`).
Three survived the planned tests and got a test each (divergence from the
plan's "killed by" claims): casefold dropped on the query side (the recorded
query is already lower case) ->
`test_channel_match_ignores_case_of_the_query`; default changed to 1
(`parse_response` always passes the count) ->
`test_other_channel_defaults_to_zero`; channel check moved after `since` (no
hit in the earlier tests failed both) ->
`test_hit_failing_channel_and_since_counts_once_as_other_channel`. All three
now killed.

Divergences: the amendment above, and the three added tests. The live check
in the plan's Validation is still owed to the owner.

### 2026-12-09 — review round 1 rework (implementer)

Subtask 7 (`git log`: "the baseline's search tool lists the channel
spellings"): `## search.channel` now reads "Spell it exactly as one of these:
{channels}."; `baseline.make_tools` builds a `create_model` subclass of
`SearchArgs` with the filled description as the search tool's args schema
(`SearchArgs` itself, and its raw-template description, unchanged); the
`config.py` comment on `planner_channels` mentions the baseline. Two tests in
`tests/test_baseline.py`. Mutants, all killed by those two tests: placeholder
left unfilled; `Settings()` instead of `settings` (killed by the override test
only); first name only; the plain `SearchArgs` left as the schema.

Subtask 8 ("CLI summary test with every drop kind"):
`test_search_summary_names_every_kind_of_drop_in_order` asserts
`"1 hits (fetched), 1 skipped, 1 on other channels, 1 before 2026-12-01"`.
Killed M18 (`other_channel + skipped`) and M20 (clause after the `before`
note), each restored by copy.

Tests: 777 before this rework, 780 after (777 + 2 + 1). Divergences: none.

### 2026-12-09 — review round 2 rework (implementer)

Mutant B8 (`(str | None, Field(` to `(str, Field(` in `baseline.make_tools`)
survived: the bound schema rejected a null `channel`, which no test sent. Added
`test_search_accepts_a_null_channel_and_sends_no_channel_query`
(`tests/test_baseline.py`): `search.invoke({"terms": ..., "channel": None})`
succeeds, the request carries no channel query, and the schema's `channel`
allows null. B8 is now killed by it (full suite, restored by copy, identical).
Tests: 780 before, 781 after. Divergences: none.
