<!-- generated-by: mediathek-assistant/review@0.3.0 -->
# §13 review — The channel filter also returns other channels whose name contains it

verdict: rework
tier: attested
reviewed-commit: cb947ac306d39c66f69254af282b9b5135c6ae96
round: 1
sampled: no
run: auto
live-check: owed

## Passes
| # | Pass | Result |
| --- | --- | --- |
| 1 | Intent and plan match | pass |
| 2 | Type check | pass |
| 3 | Behaviour against the spec (fix reproduction) | findings (1) |
| 4 | Tests prove the behaviour, not only pass | findings (1) |
| 5 | Conventions | pass |
| 6 | Numbers in prose | findings (2) |
| 7 | Documentation | pass |
| 8 | Guardrails and hygiene | pass |
| 9 | Repository-specific footguns | pass (no model settings touched) |
| 10 | Architecture | pass |

**Tier:** set by the path table. `src/mediathek/search.py` and `src/mediathek/cli.py` are `src/**` and not on the Reviewed list; the rest is tests and intent artefacts. `review_tier` is empty, nothing touches a prompt, and no finding is HIGH or CRITICAL.

**Pass 1.** The diff is subtasks 2 to 4 and 6, the three tests added for surviving mutants (recorded in Progress as a divergence), and the owner-approved amendment. Nothing outside that.

**Changed assertions.** Every changed assertion in an existing test is one the plan names:
- `test_api.py`, the five amended tests: only the hit count changes, 3 to 2.
- `test_cached_result_applies_since_without_a_request`: the tuple becomes `(1, True, 0, 2)` and `other_channel == 1` is added.
- `test_search_prints_hits_and_summary`: the first line is now the ZDF line, the summary is `"2 hits (fetched), 1 on other channels"`, there are 3 lines, and the request-body assertions are unchanged.
- `test_parse_recorded_hits`: the query has no channel now, and `result.query` is compared with that query.

The other test changes are additions: five new tests in `test_search.py` (53 → 58 collected). No test was removed.

**Pass 3.** `search.py:205-206` drops a hit when `query.channel is not None and hit.channel.casefold() != query.channel.casefold()`, inside `parse_response`, which `api.py:182` (fetched) and `api.py:244` (cached) both call with the caller's query. So the filter covers the CLI (`cli.py:113,118`) and the baseline tool (`baseline.py:162,169`). The planner's briefs build `SearchQuery(channel=...)` at `state.py:252-253`, but nothing searches them yet (no `client.search` in `nodes`/`graph`); they get the filter when they are searched, as the intent's "once they are searched" says.

Reproduction: `test_channel_filter_keeps_only_that_channel` fails on main's `search.py`+`cli.py` (M21) and passes on the branch. Without a channel the result is unchanged (`test_without_a_channel_every_channel_stays`, and the unchanged no-channel CLI and baseline tests).

A hit with an empty channel is dropped and counted as other channel when a filter is set (`"" != "zdf"`), as the plan's Risks say. No test has such a hit; it is the same comparison line.

The CLI clause `", N on other channels"` (`cli.py:95-96`) is word for word subtask 4, placed after `skipped` and before the `before` note.

## Type check
```
> mediathek-assistant@0.0.0 check:intent
> node scripts/check-intent.mjs

type-check: PASS (intent 13, fix)
  note:  5 file(s), 84 line(s) changed outside intents/.
exit: 0
```

## Findings
- **MEDIUM** `src/mediathek/search.py:205` with `src/mediathek/prompts/baseline_tools.md:14` and `src/mediathek/baseline.py:169-174`: the exact match changes what the single-agent baseline gets for channel spellings it cannot know. The baseline's tool description gives only "for example ZDF"; unlike the planner (`planner.md:11`), the baseline model has no list of spellings, and the service spells ARTE as `ARTE.DE` (`config.py:16`).
  - Before this fix, `channel: "ARTE"` or `"arte"` found ARTE.DE hits through the service's substring match.
  - Now every hit is dropped. The tool returns `no hits`, and the dropped count is never shown to the model (the plan keeps `other_channel` CLI-only).
  - The eval set has exactly this case: `evals/questions.yaml:36,44`, "Gibt es bei ARTE eine Dokumentation über Vincent van Gogh?" with expected channel `ARTE.DE`.
  - The plan's Risks considered spelling only for the planner, not that the baseline model has no list to choose from.
  - Needs decision: (a) accept it and open a follow-up intent; (b) put the service's channel spellings into `baseline_tools.md`'s `search.channel` text (a prompt change: Reviewed tier, and a plan amendment); (c) have the baseline tool's empty result say that N hits were on other channels (a plan change).
- **MEDIUM** `src/mediathek/cli.py:96`: the mutant `{result.other_channel + result.skipped}` survives (M18), because no test has both a skipped hit and an other-channel hit. The clause's position relative to the `before` note is not pinned either (M20 survives). Needs rework: add a CLI test with one malformed hit plus the fixture's ZDF-tivi hit, `--channel zdf --since <date that drops one ZDF hit>`, asserting the exact summary, e.g. `"N hits (fetched), 1 skipped, 1 on other channels, M before <date>"`. That kills M18 and M20 and fixes the order subtask 4 gives ("after skipped") and the code's current order (before the `before` note).
- **LOW** `intents/13-channel-filter-exact/plan.md:129-131` (Progress): "774 before … 777 after (774 + the two failing-first tests + three below)" is wrong both ways: 774 + 2 + 3 = 779, and main has 772 tests. Needs rework: correct the Progress entry to "772 before, 777 after (772 + 2 failing-first + 3)". The entry is below the Progress marker.
- **LOW** `intents/13-channel-filter-exact/plan.md:103` (Validation, live-check step 2): "`--channel zdf` — same hits (any case), now `(cached)`" is wrong. `build_request` sends the channel verbatim (`search.py:91-92`) and `cache_key` hashes the body (`search.py:103-110`), so `ZDF` and `zdf` are different cache entries and step 2 prints `(fetched)`. The live-check steps below are corrected. Worth a look: the line is above the Progress marker, so the plan stays as is.
- **LOW** `src/mediathek/search.py:205`: `casefold()` → `lower()` survives (M14). Equivalent for every spelling in `DEFAULT_CHANNELS`, which is all ASCII. Worth a look; no test needed.
- **LOW** history `d3fefe6`: a commit with verify red ("WIP (verify RED, stopped)") lands in main's history with the `--no-ff` merge, against subtask 1's "every commit has `verify` green". It is how the stop-and-amend rule was followed and it is documented in Progress; acceptable. The only cost is that `git bisect` can land on it. Worth a look.
- **LOW** `src/mediathek/search.py:205`: whitespace around the channel is not stripped (`SearchQuery.channel` has no `strip_whitespace`). `--channel " ZDF"`, or a model passing `"ZDF "`, now drops every hit. The plan chose "nothing looser", so the code follows it. Worth a look, and part of the decision in the first finding.

## Not checked
- What the real service returns for a channel-scoped query today, including whether its channel match is case-insensitive. The recorded fixture (query `zdf`, hits `ZDF`) suggests it is. This needs the live check (rule 3).
- How the baseline model actually spells channels (e.g. "ARTE" vs "ARTE.DE") on the eval questions, and so the real effect of the first finding. No model call was made.
- No test or fixture has an empty-channel hit under a channel filter; the behaviour was read from the code only.
- The planner path end to end: nothing searches briefs yet, so the "planner briefs" outcome is satisfied only by construction (`state.py:252-253` → `SearchQuery` → `parse_response`).
- Whether the full verify passed at the intermediate commits `1cbc347` and `8e93ac4`; only HEAD was run.

## Live check
- owed: rule 1 (`src/mediathek/cli.py` is a runtime entry point) and rule 3 (what the real MediathekViewWeb service returns for a channel-scoped query).
- steps (in the worktree `C:/Users/eric/src/mediathek-assistant-wt/13-channel-filter-exact`, network on, no API key needed):
  1. `uv run mediathek search Wärmepumpe --channel ZDF --refresh`
  2. `uv run mediathek search Wärmepumpe --channel ZDF` (the same spelling again)
  3. `uv run mediathek search Wärmepumpe --channel zdf`
  4. `uv run mediathek search Wärmepumpe`
  5. (for the first finding) `uv run mediathek search "van Gogh" --channel ARTE`, then `uv run mediathek search "van Gogh" --channel ARTE.DE`
- you should see:
  1. Every printed hit shows channel `ZDF` (no `ZDF-tivi` or `ZDFneo`). The last line reads `N hits (fetched)`, followed by `, K on other channels` if the service returned any.
  2. The same hits and summary, now `(cached)`.
  3. The same ZDF-only hits, but `(fetched)`: a different spelling is a different cache entry. This corrects plan step 2.
  4. Hits from several channels, and no "on other channels" note.
  5. `--channel ARTE` gives `0 hits (fetched), K on other channels` with K > 0, while `--channel ARTE.DE` gives ARTE.DE hits.

## Verified myself vs. taken on trust
- **Reviewer:**
  - HEAD `cb947ac…` on `fix/13-channel-filter-exact` in its own worktree; merge-base with main = `cbac44a`; nothing pushed.
  - `npm run verify` exit 0: kit 375/375, `All checks passed!`, `128 files already formatted`, `Success: no issues found in 39 source files`, `777 passed`.
  - `npm run check:intent`: `type-check: PASS (intent 13, fix)`, exit 0.
  - `npm run sdlc:scan -- --sample-due auto --exclude 13` → `sampled: yes`; not set, because the verdict is not `attest`. If a later round attests, a post-merge full read is due.
  - Test counts: main's `tests/test_search.py` collects 53, the branch's 58, the full branch suite 777; no `def test_` removed.
  - Mutants (byte backup, `git diff --quiet` asserted non-zero, full `uv run pytest`, restore, `cmp`; `git status --short` empty afterwards):

    | Mutant | Result | Killed by |
    | --- | --- | --- |
    | M1 `search.py:205` casefold dropped on the hit side | killed (21 failed) | `test_fetch_then_cache` and others |
    | M2 casefold dropped on the query side | killed | `test_channel_match_ignores_case_of_the_query` |
    | M3 `!=` → `==` | killed (21) | `test_api` suite |
    | M4 channel check removed | killed (10) | `test_fetch_then_cache`, failing-first test |
    | M5 `is not None` guard removed | killed (45) | `test_baseline` |
    | M6 guard inverted | killed (80) | |
    | M7 `other_channel += 1` removed | killed (5) | |
    | M8 `+= 2` | killed (5) | |
    | M9 field default `0` → `1` | killed | `test_other_channel_defaults_to_zero` |
    | M10 local init `other_channel = 1` | killed (11) | |
    | M11 `other_channel` not passed to `SearchResult` | killed (5) | |
    | M12 substring match (the original defect) | killed (10) | |
    | M13 prefix match | killed (10) | |
    | M14 `lower()` instead of `casefold()` | **survived** | equivalent for ASCII spellings |
    | M15 CLI clause removed | killed | `test_search_prints_hits_and_summary` |
    | M16 CLI reworded | killed | `test_search_prints_hits_and_summary` |
    | M17 CLI clause always shown | killed (5) | `test_search_second_run_is_cached_and_refresh_refetches` and others |
    | M18 CLI shows `other_channel + skipped` | **survived** | to be killed by the rework |
    | M19 channel check moved after `since` | killed | `test_hit_failing_channel_and_since_counts_once_as_other_channel` only |
    | M20 CLI clause moved after the `before` note | **survived** | to be killed by the rework |
    | M21 whole fix reverted (main's `search.py`+`cli.py`) | killed (12) | incl. `test_channel_filter_keeps_only_that_channel` |

  - The implementer's mutation claims hold: M2, M9 and M19 survive the plan's originally named tests and are each killed only by one of the three added tests (the plan's contract named the wrong test for M19).
- **Coordinator, re-run** (in the worktree at `cb947ac`):
  - `npm run verify`: `All checks passed!`, `777 passed`. Matches.
  - `npm run check:intent`: `type-check: PASS (intent 13, fix)`, 5 files, 84 lines. Matches.
  - M14-lower: SURVIVED (777 passed). Matches.
  - M18-plus-skipped: SURVIVED (777 passed). Matches.
  - M20-after-before: SURVIVED (777 passed). Matches.
  - M2-query-side: KILLED by `test_channel_match_ignores_case_of_the_query` (1 failed). Matches.
  - M9-default-1: KILLED by `test_other_channel_defaults_to_zero` (1 failed). Matches.
  - M19-after-since: KILLED by `test_hit_failing_channel_and_since_counts_once_as_other_channel` (1 failed). Matches.
  - Each restored by copy and asserted identical; `git status --short` clean afterwards.
- **Taken on trust:** the owner's "yes" behind the plan amendment (`221f782`), as recorded in the commit message and the plan.

**Mutants a rework is expected to kill:** M18 and M20 (`src/mediathek/cli.py:95-98`). M14 is an accepted equivalent survivor.
