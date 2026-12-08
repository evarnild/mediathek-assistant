<!-- generated-by: mediathek-assistant/review@0.3.0 -->
# §3 review — Subtitles as timestamped text: safe TTML parsing and a cached fetch

verdict: escalate
tier: reviewed
reviewed-commit: 898ef3371d699f39756de013b0b7d3668f8ce7ad
round: 3
sampled: no
run: auto
live-check: owed

**Why this tier.** The path table sets Reviewed: the branch diff touches
`src/mediathek/api.py`, which sends text to an external system without a
human in between. `metadata.yml` leaves `review_tier:` empty. This round
has no CRITICAL or HIGH finding.

**Why this verdict.** Both round-2 findings that needed work are resolved:
- **H1-r2 is fixed,** and the four new test cases prove it.
- **M1-r2 matches the owner's decision.** It was decided as option (a), and
  spec B6 was amended in 0db5e53. The code matches, and a new search-path
  test proves it.

No finding this round needs rework. The tier is Reviewed, so the verdict is
`escalate`: the owner reads the diff, then runs the owed live check.

**Sampling.** `npm run sdlc:scan -- --sample-due auto --exclude 3`
printed `nth attested auto change = 1, every 3, sampled: no`.

## Passes

| # | Pass | Result |
| --- | --- | --- |
| 1 | Intent and plan match | pass. e8c8c21 is H1-r2's mechanical fix and M1-r2's option (a), recorded in spec B6. There is no unplanned scope. |
| 2 | Type check | pass. The FAIL's only error is the owed live check. |
| 3 | Behaviour against the spec | pass. Every hostile timing case is dropped and counted. `api.py:321` retries `httpx.DecodingError` within `MAX_ATTEMPTS` and the limiter, then raises `RequestFailed`, on both `search` and `subtitles`, as amended B6 says. |
| 4 | Tests prove the behaviour | pass. All 5 mutants on the new behaviour are killed. PORT and R-A32 survive, as expected. |
| 5 | Conventions | pass. The new tests use `mock_client` and `MockTransport`, with no live calls. |
| 6 | Numbers in prose | pass. 294 tests, and four new timing cases, each of which kills `except ValueError`. |
| 7 | Documentation | findings (1): L1-r3 |
| 8 | Guardrails and hygiene | pass. No new disable comment, dependency, secret or cap change. |
| 9 | Repository-specific footguns | pass. The list is empty. Round 2's candidate, "guarding a numeric conversion against `ValueError` only, when int → float raises `OverflowError`", has recurred and been fixed. Consider adding it. |
| 10 | Architecture | pass. In `subtitles.py`, only the except tuple changed. The core still imports only the stdlib, pydantic and `mediathek.search`. |

## Type check

```
> mediathek-assistant@0.0.0 check:intent
> node scripts/check-intent.mjs

type-check: FAIL (intent 3, feature)
  error: A live check is owed and not recorded. Do the steps in intents/3-subtitles/review.md → ## Live check, then set live_checked: <date> in intents/3-subtitles/metadata.yml.
  note:  25 file(s), 1568 line(s) changed outside intents/.
exit: 1
```

This FAIL's only error is the owed live check. That is expected and the
owner's to clear, so it is not a rework finding.

## Findings

### This round

- **LOW (L1-r3)** `src/mediathek/api.py:304-305`. **The `_request`
  docstring is stale.**
  - **What it says:** "timeouts, connection errors, 429 and 5xx are
    retried".
  - **What the code does:** since amended B6, `:321` also retries
    `httpx.DecodingError`.
  - Worth a look: add "and bodies that cannot be decoded" to the docstring.
    It is a doc-only fix that fits the KonMari step.
- **LOW (L1-r2, carried)** `src/mediathek/api.py:110`. **The PORT mutant
  still survives.** It is masked by `except httpx.InvalidURL` at `:217`.
  Worth a look.
- **LOW (L2-r2, carried)** `src/mediathek/subtitles.py:81-84`. **BOM-less
  UTF-16 with leading whitespace is refused as "not XML".** Worth a look.

### Round 2 findings: resolution

| Finding | Resolution | Verified by |
| --- | --- | --- |
| H1-r2, `OverflowError` for 310 to 4300-digit hours or frames | fixed: `subtitles.py:123` catches `(ValueError, OverflowError)` | A probe of 7 hostile cases gave `cues=1 dropped=1`, through both `parse_ttml` and `MediathekClient.subtitles` on `MockTransport`. The cases: 400- and 4000-digit hours `begin`, 400-digit frames, 400-digit hours `end`, 400- and 4000-digit hours `dur`, and 400-digit hours with a fraction. The H2-overflow mutant is killed by 4 tests. |
| M1-r2, an unspecified `DecodingError` retry | resolved by the owner's decision (a): spec B6 was amended in 0db5e53, and the code matches | DEC-off is killed by the subtitles and search decoding tests. SEARCH-noretry and SUB-noretry are each killed. |
| L1-r2, PORT masked | left open (Worth a look) | PORT survives |
| L2-r2, BOM-less UTF-16 with leading whitespace | left open (Worth a look) | the code is unchanged |
| R-A32 | left open (§2 L8, the owner's decision) | survives |

### Mutants

**Method.** Each mutant was applied by byte replacement, with CRLF
preserved. The harness asserted that the pattern was unique and the file
had changed, then ran the full `uv run pytest -q -x -p no:cacheprovider` and
restored the file from a byte copy. `git status --short` was empty at the
end.

| Mutant | Target | Change | Result |
| --- | --- | --- | --- |
| H2-overflow | subtitles.py:123 | `except (ValueError, OverflowError):` → `except ValueError:` | KILLED by test_unusable_timing_is_dropped_and_counted[paragraph11]–[paragraph14] (the 4 new cases) |
| H2-valueerror | subtitles.py:123 | `except (ValueError, OverflowError):` → `except OverflowError:` | KILLED by test_unusable_timing_is_dropped_and_counted[paragraph8] (5000-digit hours) |
| DEC-off | api.py:321 | `(httpx.TransportError, httpx.DecodingError)` → `httpx.TransportError` | KILLED by test_a_body_that_cannot_be_decoded_is_a_failed_request and test_a_search_body_that_cannot_be_decoded_is_retried_then_fails |
| SEARCH-noretry | api.py:321-322 | inserted `if method == "POST" and isinstance(error, httpx.DecodingError): raise RequestFailed(attempt, …)` | KILLED by test_a_search_body_that_cannot_be_decoded_is_retried_then_fails |
| SUB-noretry | api.py:321-322 | the same with `method == "GET"` | KILLED by test_a_body_that_cannot_be_decoded_is_a_failed_request |
| PORT | api.py:110 | `_ = parts.port` → `_ = parts.hostname` | SURVIVED (masked by `:217`; L1-r2) |
| R-A32 | api.py:296 | `or reply.status < 200` removed | SURVIVED (§2 L8, the owner's decision) |

**Survivors:** PORT and R-A32. Both are known and accepted, and neither needs
rework.

**Do the tests prove the behaviour?** Yes, for everything this round
changed:
- each new timing case fails under the pre-fix except clause;
- the decoding retry is pinned on both paths, by request count and by
  `attempts`;
- a mutant that removes the retry from one path only is killed, for each
  path.

## Not checked

- **Real servers.** Neither ZDF nor any other subtitle host, nor
  MediathekViewWeb, was contacted. That leaves these unchecked:
  - real redirects and cookies;
  - `Content-Encoding` despite `identity`;
  - real decoding failures, and the cost of the 3-attempt retry against
    them;
  - chunk sizes.

  Everything ran on `MockTransport` only (live-check rule 3).
- **Other broadcasters' TTML** is untested: ARD, BR, SWR, a `10:00:00`
  offset, and timing on `<div>` or `<span>`. Only the ZDF sample is real.
- **Hostile timing beyond the probe set.** Not probed: a 4000-digit frames
  field, ticks with 310 to 4300 digits, and a huge or tiny `ttp:frameRate`
  combined with large frames. The except clause covers both exception types
  on every `_seconds` path, but only by reading the code.
- **Declared multi-byte encodings** were not fuzzed beyond round 2's
  probes.
- **§2's `_request` mutants** (R-A8 and the rest) were not re-run. Only the
  except tuple changed (round 2), and DEC-off covers it.
- **`tools/record_fixtures.py`** was not run, because it needs the network.
- **The expat version in the owner's runtime** is unverified.
- **No end-to-end suite exists,** so none was run.

## Live check

- **Why it is owed:**
  - Rule 1: the branch diff touches `src/mediathek/api.py` and
    `src/mediathek/cli.py`.
  - Rule 3: the real behaviour of the third-party subtitle host and the
    MediathekViewWeb API (Not checked, "Real servers").
- **When:** on the final commit, after the KonMari step.
- **Steps**, in the worktree
  `C:/Users/eric/src/mediathek-assistant-wt/3-subtitles`:
  1. Run `uv run mediathek subtitles https://utstreaming.zdf.de/mtt/tivi/26/11/261130_folge17_versumpft_zog/3/F1055451_hoh_deu_Zogg_Versumpft.xml`.
     - You should see 228 lines, the first
       `[00:00:00] * Abenteuerliche Musik *`, ending `228 cues (fetched)`.
  2. Run the same command again.
     - You should see `228 cues (cached)` at once.
  3. Look in `data/cache/subtitles/`.
     - You should see one `<sha256>.xml`, and no `.tmp` or `.missing`.
  4. Run `uv run mediathek search "Hitzewelle" --channel zdf`, take a
     `url_subtitle` from a hit, and run
     `uv run mediathek subtitles <that url>`.
     - You should see readable timestamped lines. For an expired programme
       you should see `no subtitles: <url>` and exit code 1.
  5. Run `uv run mediathek subtitles http://example.org/a.xml`.
     - You should see `subtitles failed: not a plain https URL: …`, with
       exit code 1 and no request made.

  There should be no traceback at any step.

## Verified myself vs. taken on trust

**Coordinator, re-run** (in the worktree at 898ef33):
- `npm run verify` exited 0: kit tests 375/375, ruff check passed, 63 files
  already formatted, mypy found no issues in 19 source files, and pytest
  passed 294. This matches the reviewer and the implementer.
- `npm run check:intent`: FAIL only on the owed live check, with 25 files
  and 1568 lines changed. This matches.
- **Mutants,** re-applied by byte replacement and run against the full
  suite, each restored by copy:
  - H2-overflow: KILLED by `[paragraph11]`;
  - H2-valueerror: KILLED by `[paragraph8]`;
  - DEC-off: KILLED. With `-k cannot_be_decoded`, both the subtitles test
    and the search test fail;
  - PORT: SURVIVED;
  - R-A32: SURVIVED.

  All match the review.
- `git status --short` was clean afterwards.

**Reviewer, ran itself:**
- `npm run verify` and `check:intent`, as above;
- `sdlc:scan --sample-due auto --exclude 3`, which printed `sampled: no`;
- the H1-r2 probe (7 cases, through `parse_ttml` and the client);
- 9 mutant runs, plus 2 re-runs without `-x`.

**Taken on trust:**
- that the four new cases failed before the fix. The equivalent was
  verified: under the `except ValueError` mutant, all four fail.
- that §2's earlier `_request` mutants still die.

**Nit:** `subtitles.py`'s `removeprefix("\ufeff")` is still dead code
(round 1's S11).

# Round 2 (history)

# §3 review — Subtitles as timestamped text: safe TTML parsing and a cached fetch

verdict: rework
tier: reviewed
reviewed-commit: 879ca298c31a02a70ecc0aed1e934277c668c4d5
round: 2
sampled: no
run: auto
live-check: owed

**Why this tier.** The path table sets Reviewed: the diff touches
`src/mediathek/api.py`, which sends text to an external system without a
human in between. `metadata.yml` leaves `review_tier:` empty. Round 1's
`# noqa: B018` is gone (`api.py:110` now reads `_ = parts.port`). This
round's HIGH finding would also make it Reviewed on its own.

**Why this verdict.**
- The rework closes H1, H3, M1, M2, L1, L2, L3 and L4, and every round-1
  mutant it claimed to kill is now killed.
- H2 is only partly fixed. An hours or frames field with roughly 310 to 4300
  digits still crashes `parse_ttml` with `OverflowError`. That is HIGH and
  needs rework, and the fix is mechanical.
- L5 was fixed by adding a retry that the spec does not have. It also
  changes §2's `search` path, so it **needs the owner's decision**. The auto
  run stops here.

**Sampling.** `npm run sdlc:scan -- --sample-due auto --exclude 3`
printed `nth attested auto change = 1, every 3, sampled: no`.

## Passes

| # | Pass | Result |
| --- | --- | --- |
| 1 | Intent and plan match | findings (1): M1-r2. The L5 retry of `httpx.DecodingError` goes beyond the spec: §3 B6 adopts §2 B11. The rest of 50e41f4 is the rework round 1 asked for. |
| 2 | Type check | pass. The FAIL's only error is the owed live check, which is the owner's to clear. |
| 3 | Behaviour against the spec | findings (1): H1-r2, the partly fixed H2. H1 is fixed: re-probed, and the parser is never called. |
| 4 | Tests prove the behaviour | findings (1): H1-r2, since no test covers 310 to 4300 digits. All 13 claimed round-1 kills are confirmed. Of 12 mutants on the new lines, 11 are killed and PORT survives, masked (L1-r2). |
| 5 | Conventions | pass. The new tests use `MockTransport` and `mock_client`, with no live calls. |
| 6 | Numbers in prose | pass. 289 tests is right, and so are L2's corrected counts: 10 hand-written fixtures, 12 files. |
| 7 | Documentation | pass. `CLAUDE.md:162` lists `subtitles` (L3). |
| 8 | Guardrails and hygiene | pass. The `noqa` was removed, and no new disable comment, dependency or secret was added. |
| 9 | Repository-specific footguns | pass. The list is empty. Candidates to add: (1) "a check on decoded text is bypassed when the parser re-detects the encoding"; (2) "guarding a numeric conversion against `ValueError` only, when `int → float` raises `OverflowError`". |
| 10 | Architecture | pass. `subtitles.py` still imports only the stdlib, pydantic and `mediathek.search`. `_seconds` is a pure core helper. |

## Type check

```
> mediathek-assistant@0.0.0 check:intent
> node scripts/check-intent.mjs

type-check: FAIL (intent 3, feature)
  error: A live check is owed and not recorded. Do the steps in intents/3-subtitles/review.md → ## Live check, then set live_checked: <date> in intents/3-subtitles/metadata.yml.
  note:  25 file(s), 1548 line(s) changed outside intents/.
exit: 1
```

This FAIL's only error is the owed live check. That is expected and the
owner's to clear, so it is not a rework finding.

## Findings

### This round

- **HIGH (H1-r2)** `src/mediathek/subtitles.py:121-124`, `:132-139`. **H2
  is only partly fixed: a long hours or frames field still crashes.**
  - **Why:** `_time` catches only `ValueError`. Python's `int()` raises
    `ValueError` above 4300 digits. Below that limit, `int(hours) * 3600`
    yields a huge int. `total + float(...)`, `int(frames) / frame_rate` or
    `float(total)` then raises
    `OverflowError: int too large to convert to float`.
  - **Reproduced:**
    - `begin="<400 digits>:00:00"` raises `OverflowError`.
    - So do 4000-digit hours, `00:00:00:<400 digits>` frames and
      `end="<400 digits>:00:00"`.
    - Through `MediathekClient.subtitles` it escapes as a
      non-`MediathekError`, so the CLI shows a traceback.
  - **Which rules it breaks:** the intent's "never a crash" and spec B3's
    "an unparsable time … is dropped and counted".
  - **Needs rework:**
    - In `_time`, catch `(ValueError, OverflowError)`.
    - Add `f'<p begin="{"9" * 400}:00:00" end="10h">…</p>'` and
      `f'<p begin="00:00:01:{"9" * 400}" end="10h">…</p>'` to
      `test_unusable_timing_is_dropped_and_counted`.
    - These cases must kill the mutant
      `except (ValueError, OverflowError)` → `except ValueError`.

- **MEDIUM (M1-r2)** `src/mediathek/api.py:321`. **L5 was fixed with a new
  kind of retry, which neither the spec nor the plan has.**
  - **What it does:** `except (httpx.TransportError, httpx.DecodingError)`
    sends a body that fails `Content-Encoding` decoding through the retry
    loop. That costs 3 requests, with 2 s and 4 s of backoff, then raises
    `RequestFailed(3, "DecodingError: …")`.
  - **What the spec says:** §3 B6 adopts §2 B11, which retries "timeouts,
    connection errors, 429 and 5xx" and nothing else.
  - **Why it reaches §2:** `_request` is shared, so §2's `search` path
    changes too. `search` sends the default `Accept-Encoding`, so gzip is
    normal there. A corrupt answer from MediathekViewWeb now costs 3
    requests instead of a traceback.
  - **What round 1 asked for:** only that the error be mapped to
    `RequestFailed` or `SubtitleError`.
  - **On the merits:** the retry is defensible, since a corrupted stream can
    be transient, and it stays bounded by `MAX_ATTEMPTS` and the limiter.
    But it adds requests to external services beyond the spec's retry rule.
  - **Needs decision:**
    - **(a)** Keep the retry and amend the spec: a line in B6, or a note
      against §2 B11.
    - **(b)** Map `DecodingError` to `RequestFailed(attempt, cause)` with no
      retry. This is the smaller change and stays within today's spec. Its
      test asserts `attempts == 1` and one request, for both `subtitles` and
      `search`.

- **LOW (L1-r2)** `src/mediathek/api.py:110`. **The port check is still
  unproven: the mutant PORT survives.**
  - **The mutant:** `_ = parts.port` → `_ = parts.hostname`.
  - **Why it survives:** `except httpx.InvalidURL` at `:217` refuses the
    same URL with `SubtitleError` and makes no request. The mutant does take
    one limiter slot.
  - Worth a look: keep one defence with its own test, or accept the pair as
    defence in depth.

- **LOW (L2-r2)** `src/mediathek/subtitles.py:81-84`, `:203`. **BOM-less
  UTF-16 with leading whitespace is refused as "not XML".**
  - **Why:** the sniff looks only at the first two bytes.
  - **Why it doesn't matter yet:** the file is refused and never parsed.
    The spec names no BOM-less UTF-16.
  - Worth a look only if a real file shows it.

### Round 1 findings: resolution

| Finding | Resolution | Verified by |
| --- | --- | --- |
| H1, BOM-less UTF-16 DOCTYPE bypass | fixed | Probe: utf-16-le and -be, with and without a declaration or leading whitespace, and utf-32. All refused, with 0 calls to the `ET.fromstring` spy. Separately, `ET.fromstring` on a `str` ignores the declared encoding. |
| H2, hostile timing crashes | partly fixed, see H1-r2 | 4301-digit hours, a 400-digit offset, `begin + dur` overflow and 400-digit ticks are dropped. 400–4300-digit hours or frames still crash with `OverflowError`. |
| H3, stream cap boundary | fixed | P21 killed |
| M1, vacuous bad-clock case | fixed | S37 killed |
| M2, parser strictness | fixed | S39, S38 and S26 killed |
| L1, survivors | fixed | S16, P14, P23c, P28, C12, R-reply-attempt and R-fetch-attempt killed. S15b's line was deleted; re-adding `or root.get(name)` is killed. |
| L2, stale numbers | fixed, in a new Progress entry | counts re-checked |
| L3, CLAUDE.md module list | fixed | `CLAUDE.md:162` |
| L4, noqa | fixed; the masking remains (L1-r2) | PORT survives |
| L5, gzip `DecodingError` traceback | fixed with a retry, which needs a decision (M1-r2) | DEC-off killed |
| L6, begin with no end or dur | left open, as told | — |
| L7, root local name only | left open, as told | — |
| R-A32 | left open (§2 L8, the owner's decision) | still survives |

### Mutants

**Method.** A harness applied each mutant by byte replacement, with CRLF
preserved, and asserted that the pattern was unique and the file changed.
Then it ran the full `uv run pytest -q -x -p no:cacheprovider` and restored
the file from a byte copy. `git status --short` was empty at the end.

**Round-1 mutants re-run** (the rework claimed to kill these):

| Mutant | Target | Change | Result |
| --- | --- | --- | --- |
| P21 | api.py:74 | `total > limit` → `>=` | KILLED by test_stream_stops_once_the_cap_is_passed_at_a_chunk_boundary |
| S37 | subtitles.py:68 | `(\d+):(\d{2}):(\d{2})` → `(\d+):(\d+):(\d+)` | KILLED by test_unusable_timing_is_dropped_and_counted (bad clock) |
| S39 | subtitles.py:68 | `$` removed from `_CLOCK` | KILLED by test_unusable_timing… (`00:00:01.5x`) |
| S38 | subtitles.py:69 | `$` removed from `_OFFSET` | KILLED by test_unusable_timing… (`1.5sx`) |
| S26 | subtitles.py:160 | `item is not paragraph and` removed | KILLED by test_text_after_a_paragraph_is_not_part_of_it |
| S16 | subtitles.py:110 | `value if value > 0 else default` → `value` | KILLED by test_time_forms[30f-ttp:frameRate="0"-1.0] |
| S15b (inverse) | subtitles.py:105 | `or root.get(name)` re-added | KILLED by test_time_forms[30f-frameRate="25"-1.0] |
| P14 | api.py:107 | `and parts.username is None` removed | KILLED by test_subtitles_refuse_other_urls_without_a_request[https://user@example.org/a.xml] |
| P23c | api.py:123 | `dropped=result.dropped` → `dropped=0` | KILLED by test_a_cache_hit_keeps_the_dropped_count |
| P28 | api.py:226 | `with contextlib.suppress(OSError):` → `if True:` | KILLED by test_a_marker_that_cannot_be_removed_does_not_fail_a_refresh |
| C12 | cli.py:123 | `except ValidationError` → `except KeyError` (in `_subtitles`) | KILLED by test_subtitles_invalid_settings_exits_1 |
| R-reply-attempt | api.py:320 | `_Reply(..., attempt)` → `_Reply(..., 1)` | KILLED by test_attempts_count_after_a_retry_for_subtitles |
| R-fetch-attempt | api.py:297 | `RequestFailed(reply.attempt, …)` → `RequestFailed(1, …)` (`_fetch`) | KILLED by test_attempts_count_after_a_retry_for_search |
| R-sub-attempt | api.py:223 | the same, in `subtitles` | KILLED by test_attempts_count_after_a_retry_for_subtitles |

**New behavioural lines in 50e41f4:**

| Mutant | Target | Change | Result |
| --- | --- | --- | --- |
| U-le-off | subtitles.py:81 | `if data.startswith(b"<\x00"):` → `if False:` | KILLED by test_declarations_in_utf16_without_a_bom_are_refused[utf-16-le] |
| U-be-off | subtitles.py:83 | `if data.startswith(b"\x00<"):` → `if False:` | KILLED by …[utf-16-be] |
| U-le-codec | subtitles.py:82 | `utf-16-le` → `utf-16-be` | KILLED by …[utf-16-le] |
| U-be-codec | subtitles.py:84 | `utf-16-be` → `utf-16-le` | KILLED by …[utf-16-be] |
| N-nul-off | subtitles.py:203 | `if "\x00" in text:` → `if False:` | KILLED by test_nul_in_the_decoded_text_is_refused |
| N-nul-msg | subtitles.py:204 | `"not XML"` → `"nul"` | KILLED by test_nul_in_the_decoded_text_is_refused |
| T-except | subtitles.py:123 | `except ValueError` → `except KeyError` | KILLED by test_unusable_timing…[5000-digit hours] |
| T-isfinite | subtitles.py:125 | the `math.isfinite` guard removed | KILLED by test_unusable_timing…[400-digit offset] |
| T-strip | subtitles.py:122 | `text.strip()` → `text` | KILLED by test_time_forms[  2s ] |
| K-cue-finite | subtitles.py:183 | `if end is not None and not math.isfinite(end):` → `if False:` | KILLED by test_unusable_timing…[begin + dur] |
| DEC-off | api.py:321 | `(httpx.TransportError, httpx.DecodingError)` → `httpx.TransportError` | KILLED by test_a_body_that_cannot_be_decoded_is_a_failed_request |
| PORT | api.py:110 | `_ = parts.port` → `_ = parts.hostname` | SURVIVED (masked: L1-r2) |

**Survivors:**
- PORT, `api.py:110`: masked, Worth a look (L1-r2).
- R-A32, `api.py:296` (`or reply.status < 200` removed): left open by the
  owner's §2 decision.

**Expected killed after the next rework:**
- **H2-overflow** (`subtitles.py:123`,
  `except (ValueError, OverflowError)` → `except ValueError`). Probe:
  `begin="<400 digits>:00:00"` is dropped and counted.
- **If the owner picks (b) for M1-r2:** a mutant that puts `DecodingError`
  back into the retry tuple fails an `attempts == 1` test.

**Do the tests prove the behaviour?** Yes, for everything the rework
touched, with one gap: no test reaches the `OverflowError` range of
H1-r2.

## Not checked

- **Real servers.** Neither ZDF nor any other subtitle server was
  contacted, so real redirects, cookies, `Content-Encoding` despite
  `identity`, decoding failures and chunk sizes are unchecked. Everything is
  on `MockTransport` (live-check rule 3).
- **The search path's `DecodingError` retry.** Only the subtitles path has a
  test; the search path is inferred from the shared `_request`.
- **Other broadcasters' TTML.** ARD, BR, SWR, a `10:00:00` offset, and
  timing on `<div>` or `<span>` are untested. Only the ZDF sample is real.
- **Declared multi-byte encodings** were not fuzzed beyond the probes.
- **§2's `_request` mutants (R-A8 and the rest)** were not re-run this
  round. Only the except tuple changed, and DEC-off covers it.
- **`tools/record_fixtures.py`** was not re-run.
- **The expat version in the owner's runtime** matters less now that the
  refusal comes first, but it is still unverified.
- **No end-to-end suite exists,** so none was run.

## Live check

- **Why it is owed:**
  - Rule 1: the diff touches `src/mediathek/api.py` and
    `src/mediathek/cli.py`.
  - Rule 3: the third-party subtitle host and the MediathekViewWeb API.
- **When:** after the H1-r2 rework and the M1-r2 decision, on the final
  reworked commit.
- **Steps**, in the worktree
  `C:/Users/eric/src/mediathek-assistant-wt/3-subtitles`:
  1. Run `uv run mediathek subtitles https://utstreaming.zdf.de/mtt/tivi/26/11/261130_folge17_versumpft_zog/3/F1055451_hoh_deu_Zogg_Versumpft.xml`.
     - You should see 228 lines, the first
       `[00:00:00] * Abenteuerliche Musik *`, ending `228 cues (fetched)`.
  2. Run the same command again.
     - You should see `228 cues (cached)` at once.
  3. Look in `data/cache/subtitles/`.
     - You should see one `<sha256>.xml`, and no `.tmp` or `.missing`.
  4. Run `uv run mediathek search "Hitzewelle" --channel zdf`, take a
     `url_subtitle` from a hit, and run
     `uv run mediathek subtitles <that url>`.
     - You should see readable timestamped lines. For an expired programme
       you should see `no subtitles: <url>` and exit code 1.
  5. Run `uv run mediathek subtitles http://example.org/a.xml`.
     - You should see `subtitles failed: not a plain https URL: …`, with
       exit code 1 and no request made.

  There should be no traceback at any step.

## Verified myself vs. taken on trust

**Coordinator, re-run** (in the worktree at 879ca29):
- `npm run verify` exited 0: kit tests 375/375, ruff check passed, 63 files
  already formatted, mypy found no issues in 19 source files, and pytest
  passed 289. This matches the reviewer and the implementer.
- `npm run check:intent` FAILs only on the owed live check, with 25 files
  and 1548 lines changed. This matches.
- **The claimed round-1 kills** were re-applied by byte replacement. Each
  ran the full suite and was restored by copy. All are KILLED, by the same
  tests the review names: P21, S37, S39, S38, S26, S16, P14, P23c, P28, C12,
  R-reply-attempt, R-fetch-attempt, S15b (inverse) and DEC-off.
- **The survivors:** PORT and R-A32 SURVIVED. This matches.
- **The H2 probe:**
  - 400-digit hours and 400-digit frames: `OverflowError`. This matches
    H1-r2.
  - 4301-digit hours: dropped, 1. This matches.
  - 400-digit offset: dropped, 1. This matches.
- `git status --short` was clean afterwards.

**Reviewer, ran itself:**
- verify and check:intent, as above;
- the H1 probe, with an `ET.fromstring` spy: 0 calls;
- the H2 probe, including through `MediathekClient.subtitles` on
  `MockTransport`, with no cache file written;
- 27 mutant runs, with `git status --short` empty afterwards;
- `sdlc:scan --sample-due auto --exclude 3`, which printed `sampled: no`.

**Taken on trust:**
- the coordinator's account of how the sample was recorded;
- that §2's `_request` mutants killed in round 1 still die, since only the
  except tuple changed.

**Nit:** `subtitles.py`'s `removeprefix("\ufeff")` is still dead code
(round 1's S11).

# Round 1 (history)

# §3 review — Subtitles as timestamped text: safe TTML parsing and a cached fetch

verdict: rework
tier: reviewed
reviewed-commit: 89d24a72b25cea2b26b311cd025eb3d9a39220f6
round: 1
sampled: no
run: auto
live-check: owed

**Why this tier.** The path table makes it Reviewed:
`src/mediathek/api.py` is listed as "text sent to an external system without
a human in between". Two other inputs would each make it Reviewed on their
own: the diff adds a lint-disable comment in `src/` (`api.py:110`,
`# noqa: B018`), and the report has HIGH findings. `metadata.yml` leaves
`review_tier:` empty.

**Why this verdict.** Two HIGH behaviour findings need rework (H1 and H2). A
third HIGH (H3) is a surviving mutant on the size cap. The worst is H1:
B4's DOCTYPE/ENTITY refusal can be bypassed with UTF-16 that has no BOM.

**Sampling.** `sdlc:scan --sample-due auto --exclude 3` printed
`nth attested auto change = 1, every 3, sampled: no`. The verdict isn't
attest in any case.

## Passes

| # | Pass | Result |
| --- | --- | --- |
| 1 | Intent and plan match | pass. The refactor is planned (subtask 2). The extra `Accept-Encoding: identity` and the stricter `_check_url` are recorded as divergences in Progress. |
| 2 | Type check | pass (PASS) |
| 3 | Behaviour against the spec | findings (2): H1, H2 |
| 4 | Tests prove the behaviour | findings (4): H3, M1, M2, L1. Survivors are below. |
| 5 | Conventions | pass. No live calls in the suite, clients use `MockTransport`, settings come from `config`, and `_clean` is reused. |
| 6 | Numbers in prose | findings (1): L2 |
| 7 | Documentation | findings (1): L3 |
| 8 | Guardrails and hygiene | findings (1): L4, a new `noqa`. No new dependency and no secret. The fixture is a 20-cue excerpt. No text reaches a shell, `eval`, SQL or HTML. |
| 9 | Repository-specific footguns | pass. The list is empty. A candidate to add: "a check on decoded text is bypassed when the parser re-detects the encoding" (H1). |
| 10 | Architecture | pass. `subtitles` is core and imports only the stdlib, pydantic and `mediathek.search`. `api` goes adapter → core. `_write_atomic` generalises `_store` (principle 5). `MAX_BYTES` lives in one place (principle 4). The spec's comment sites are present (principle 11). |

## Type check

```
> mediathek-assistant@0.0.0 check:intent
> node scripts/check-intent.mjs

type-check: PASS (intent 3, feature)
  note:  24 file(s), 1410 line(s) changed outside intents/.
exit: 0
```

## Findings

- **HIGH (H1)** `src/mediathek/subtitles.py:71-86`, `:189-192`. **B4's
  DOCTYPE/ENTITY refusal is bypassed by UTF-16 with no BOM.**
  - **How it gets through:** `_decode` falls back to UTF-8. NUL bytes are
    valid UTF-8, so the decoded text reads `<\x00!\x00D\x00O…`, and
    `_DECLARATION` doesn't match. `ET.fromstring` then re-detects the
    encoding and parses the document, entities included.
  - **Reproduced:** a `utf-16-le` or `utf-16-be` document with an internal
    entity parses, and `&c;` expands.
  - **What limits the damage today:** a 10-level billion-laughs is stopped
    by expat 2.6.4's own amplification guard, and `SYSTEM` entities are not
    resolved. But that is not the spec's control, and the plan's rule "the
    parser never sees text that wasn't checked" does not hold.
  - **Needs rework:**
    - Refuse decoded text that contains U+0000, which is illegal in
      XML 1.0. Or detect BOM-less UTF-16 (`<\x00` / `\x00<`) and decode it
      as UTF-16 before the check.
    - Add `utf-16-le` and `utf-16-be` no-BOM cases to
      `test_declarations_are_refused_before_parsing`, with the `no_parse`
      fixture.

- **HIGH (H2)** `src/mediathek/subtitles.py:116,122,127`,
  `src/mediathek/cli.py:115`. **Hostile timing crashes instead of giving a
  typed error.** The intent says malformed or hostile XML gives "a typed
  error, or an empty result, and never a crash".
  - A clock time with more than 4300 digits in the hours or frames field
    raises a bare `ValueError` ("Exceeds the limit (4300 digits) for integer
    string conversion") out of `parse_ttml`, and so out of
    `client.subtitles`.
  - `begin="<400 digits>s" end="<400 digits>s"` gives a cue with
    `start_s=inf`. `_cue_line` then raises `OverflowError`, a traceback from
    `mediathek subtitles`.
  - **Needs rework:**
    - In `_time`, treat a non-finite result, and any `ValueError` from
      `int()`/`float()`, as an unparsable time. B3 already says such a cue
      is dropped and counted.
    - Add both cases to `test_unusable_timing_is_dropped_and_counted`.

- **HIGH (H3)** `src/mediathek/api.py:74`. **The stream cap boundary is
  unproven.** Mutant P21 (`total > limit` → `total >= limit`) survives.
  - **What the mutant allows:** with it, a body larger than the cap whose
    chunk boundary falls exactly on `MAX_BYTES` is cut to `MAX_BYTES` bytes
    and accepted.
  - **Why the tests miss it:**
    `test_oversized_body_is_refused_and_not_fully_read` uses 1000-byte
    chunks, which never land on 2,097,152.
  - **Needs rework:** add a case with
    `CountingStream(total=MAX_BYTES * 2, chunk=1024)` (or
    `chunk=MAX_BYTES`) that expects "too large" and
    `MAX_BYTES < yielded`.

- **MEDIUM (M1)** `tests/test_subtitles.py:161`. **The "bad clock" case is
  vacuous.**
  - **Why:** `<p begin="1:2:3" end="5s">` is dropped for `end < begin`,
    whatever the clock regex does.
  - **So** mutant S37 survives (`_CLOCK` `(\d{2}):(\d{2})` →
    `(\d+):(\d+)`).
  - **Needs rework:** use `end="10h"`.

- **MEDIUM (M2)** `src/mediathek/subtitles.py:67,68,144`. **Parser
  strictness is untested.** Three mutants survive:
  - S39: `$` removed from `_CLOCK`, so `00:00:01.5x` would parse.
  - S38: `$` removed from `_OFFSET`, so `1.5sx` would parse.
  - S26: `item is not paragraph and` removed, so text after `</p>` joins
    the cue.

  **Needs rework:**
  - add `begin="00:00:01.5x"` and `begin="1.5sx"` to the unusable-timing
    cases;
  - add a `<div><p …>a</p>stray</div>` case that asserts the text is `"a"`.

- **LOW (L1)** **Other survivors that are real gaps.** Each one needs rework,
  by a test or the change named:
  - `subtitles.py:103`, S16: `value if value > 0 else default` → `value`.
    - The gap: the `frameRate="0"` case at `test_subtitles.py:74` uses
      `1s`, which never divides by the frame rate.
    - Needs rework: make that case `30f`, expecting 1.0.
  - `subtitles.py:98`, S15b: the bare `frameRate` fallback is untested.
    - Needs rework: drop `or root.get(name)`, since spec B3 names
      `ttp:frameRate`.
  - `api.py:107`, P14: the username check removed.
    - Needs rework: add `https://user@example.org/a.xml` to the refused
      URLs.
  - `api.py:123`, P23c: the cached `dropped` → 0.
    - Needs rework: assert `dropped` on a cache hit of a document with a
      dropped cue.
  - `api.py:226`, P28: `suppress(OSError)` around the marker unlink.
    - Needs rework: a test where `Path.unlink` raises on a successful
      refresh.
  - `cli.py:123`, C12: `ValidationError` not caught in `_subtitles`.
    - Needs rework: a `subtitles` twin of
      `test_search_invalid_settings_exits_1`.
  - `api.py:320` and `api.py:297`: R-reply-attempt and R-fetch-attempt
    (`attempt` → `1`).
    - The gap: the attempt count in "request failed after N attempts" for a
      non-retryable status after a retry is unproven.
    - Needs rework: a 503-then-404 test asserting `attempts == 2`.

- **LOW (L2)** `intents/3-subtitles/plan.md`, in Progress. **Stale
  numbers.**
  - It says "9 hand-written files". There are 10 (`HAND_WRITTEN_SUBTITLES`
    in `tests/test_fixtures.py`), and 10 plus the excerpt plus `README.md`
    makes 12.
  - It says the §2 mutant list "is not in this branch". It is, in
    `intents/2-mediathek-api-client/review.md`.
  - Needs rework: correct both in a new Progress entry. That is below the
    marker, so it is the implementer's to edit.

- **LOW (L3)** `CLAUDE.md:162`. The text "Today only `config`, `tracing`,
  `search`, `api` and `cli` exist" leaves out `subtitles`. Needs rework:
  add `subtitles`.

- **LOW (L4)** `src/mediathek/api.py:110`. **A new `# noqa: B018` in
  `src/`.** It routes the change to Reviewed by policy, and it is redundant:
  - P16 (port check removed) survives because `except httpx.InvalidURL` at
    `:217` catches the same URL.
  - P17 (InvalidURL not mapped) survives because the port check catches it
    first.

  Worth a look: keep one defence, with its own test, and write
  `_ = parts.port` instead of the bare expression to avoid the disable
  comment.

- **LOW (L5)** `src/mediathek/api.py:315-322`. **A gzip body that fails to
  decode gives a traceback.**
  - A response with `Content-Encoding: gzip` and a bad body raises
    `httpx.DecodingError`, which is not a `TransportError`. It escapes as a
    non-`MediathekError`, and the CLI shows a traceback. The `search` path
    has had the same gap since §2.
  - **Memory stays bounded.** A gzip body the server sends despite
    `identity` is decoded chunk by chunk, so memory is bounded by about one
    network chunk times the compression ratio. 20 MB of gzip-encoded zeros
    gave "too large".
  - Worth a look: map `httpx.DecodingError` to `RequestFailed` or
    `SubtitleError`.

- **LOW (L6)** `src/mediathek/subtitles.py:168`, the implementer's
  assumption. **A `<p>` with a `begin` but neither `end` nor `dur` is
  dropped and counted.**
  - The spec has no rule for it. TTML would give the cue an indefinite or
    inherited end.
  - The real ZDF sample has an `end` on every one of its 228 cues.
  - It is documented in the `parse_ttml` docstring.
  - Worth a look when an ARD sample arrives.

- **LOW (L7)** `src/mediathek/subtitles.py:195`. **The root check takes
  the local name only,** so `<x:tt xmlns:x="urn:other">` is accepted as
  TTML. It is harmless. Worth a look.

### Mutants

**Method.** 124 runs, one at a time, against the full
`uv run pytest -q -x`.
- Each mutant was applied by byte replacement, with CRLF preserved.
- A check asserted that the file changed, then the file was restored from a
  byte backup.
- `git status --short` was empty at the end.

**Survived, not equivalent.** A rework is expected to kill all of these
except R-A32.

| Mutant | Target | Change |
| --- | --- | --- |
| P21 | api.py:74 | `total > limit` → `total >= limit` |
| S37 | subtitles.py:67 | `(\d+):(\d{2}):(\d{2})` → `(\d+):(\d+):(\d+)` |
| S39 | subtitles.py:67 | `(?:\.(\d+)\|:(\d+))?$"` → without `$` |
| S38 | subtitles.py:68 | `(ms\|h\|m\|s\|f\|t)$"` → without `$` |
| S26 | subtitles.py:144 | `if item is not paragraph and item.tail:` → `if item.tail:` |
| S16 | subtitles.py:103 | `return value if value > 0 else default` → `return value` |
| S15b | subtitles.py:98 | `… or root.get(name)` removed |
| P14 | api.py:107 | `and parts.username is None` removed |
| P23c | api.py:123 | `dropped=result.dropped` → `dropped=0` (cache hit) |
| P28 | api.py:226 | `with contextlib.suppress(OSError):` → `if True:` |
| C12 | cli.py:123 | `except ValidationError` → `except KeyError` (in `_subtitles`) |
| R-reply-attempt | api.py:320 | `_Reply(..., attempt)` → `_Reply(..., 1)` |
| R-fetch-attempt | api.py:297 | `RequestFailed(reply.attempt, …)` → `RequestFailed(1, …)` |
| R-A32 | api.py:296 | `or reply.status < 200` removed (§2 L8, left open by the owner's decision) |

Two new behaviour probes must also pass after the rework:
- **H1:** BOM-less UTF-16 with a DOCTYPE raises.
- **H2:** an hours field with more than 4300 digits, and an infinite offset,
  are dropped and counted.

**Survived, equivalent or masked (no action):**

| Mutant | Target | Why it needs no action |
| --- | --- | --- |
| S3 | subtitles.py:74 | UTF-8 BOM branch off: `removeprefix` covers it |
| S10 | subtitles.py:65 | `\s*` removed: XML forbids `<! DOCTYPE` |
| S11 | subtitles.py:192 | `removeprefix` removed: dead code, since both BOM branches strip the BOM |
| S38b | subtitles.py:68 | alternation reordered: anchored, so it backtracks |
| S41 | subtitles.py:66 | `^` removed: `re.match` anchors anyway |
| P12 | api.py:106 | `.lower()` removed: `urlsplit` lowercases the scheme |
| P15 | api.py:109 | password check removed: a password implies a username |
| P16 / P17 | api.py:110 / :217 | each is masked by the other (L4) |
| P20 | api.py:77 | no slice: `parse_ttml` refuses the oversized body anyway |

**Killed in `subtitles.py`:**

| Mutant | Target | Killed by |
| --- | --- | --- |
| S1 | :182 `>` → `>=` | test_body_exactly_at_the_cap_is_accepted |
| S2 | :182 size check off | test_oversized_body_is_refused_and_not_fully_read |
| S2b | :16 cap + 1 | test_size_cap_boundary |
| S4 | :76 UTF-16 BOM branch off | test_declarations_are_refused_before_parsing[utf16] |
| S5 | :79 declared encoding ignored | test_utf8_bom_and_declared_latin1_decode |
| S5b | :82 LookupError not caught | test_utf8_bom_and_declared_latin1_decode |
| S6 | :85 decode error not caught | test_undecodable_bytes |
| S7 | :65 no IGNORECASE | test_declarations…[lower] |
| S8 | :65 ENTITY alternative off | test_declarations…[entity] |
| S8b | :65 DOCTYPE alternative off | test_declarations…[upper] |
| S9 | :189 check off | test_a_hostile_body_is_refused_and_not_cached |
| S12 | :195 root check off | test_a_body_that_is_not_ttml_is_not_cached |
| S13 | :94 unprefixed `p` rejected | test_body_exactly_at_the_cap_is_accepted |
| S14 | :94 any namespace accepted | test_non_ttml_paragraphs_are_ignored |
| S15 | :98 `ttp:` lookup off | test_time_forms[…frameRate="25"-1.48] |
| S17 | :101 rate ValueError not caught | test_time_forms[30f-…abc] |
| S18 | :118 fraction ignored | test_time_forms |
| S19 / S19b | :122 frames | test_time_forms[00:00:01:12…] |
| S19c / S19d | :19–20 default frame and tick rates | test_time_forms |
| S20 / S20b | :116 minute and hour factors | test_subtitles_start_time_rounds_down_and_counts_hours |
| S21 | :128 ms scale | test_time_forms[1500ms] |
| S21b | :128 h scale | test_subtitles_start_time_rounds_down_and_counts_hours |
| S21c | :128 m scale | test_time_forms[2m] |
| S22 | :131 f and t swapped | test_time_forms[25f] |
| S23 | :112 no strip | test_time_forms[  2s ] |
| S24 | :147 `br` → "" | test_nested_spans_and_br |
| S25 | :144 tails dropped | test_nested_spans_and_br |
| S27 | :149 no `reversed` | test_nested_spans_and_br |
| S28 | :152 no whitespace collapse | test_recorded_sample |
| S28b | :152 no strip at all | test_subtitles_fetch_then_cache |
| S29 | :166 dur not added | test_dur_gives_begin_plus_dur |
| S30 | :164 dur branch off | test_dur_gives_begin_plus_dur |
| S31 | :169 `<` → `<=` | test_end_equal_to_begin_is_kept |
| S31b | :169 end < begin kept | test_subtitles_summary_reports_dropped |
| S33 | :168 no end → instant cue | test_unusable_timing…[no end and no dur] |
| S34 | :206 not counted | test_subtitles_summary_reports_dropped |
| S35 | :207 empty cues kept | test_empty_cues_are_dropped_silently |
| S36 | :202 `p` → `span` | test_subtitles_fetch_then_cache |
| S40 | :159 missing begin unchecked | test_unusable_timing…[no begin] |

**Killed in `api.py`:**

| Mutant | Target | Killed by |
| --- | --- | --- |
| P1 | :222 3xx accepted | test_a_redirect_is_not_followed |
| P2 | :219 410 not a missing marker | test_missing_subtitles_are_remembered[410] |
| P2b | :219 404 not a missing marker | test_missing_subtitles_are_remembered[404] |
| P3 | :220 no marker write | test_missing_subtitles_are_remembered |
| P4 | :207 marker not checked | test_missing_subtitles_are_remembered |
| P5 | :206 refresh ignored | test_subtitles_refresh_refetches |
| P5b | :206 refresh always | test_subtitles_fetch_then_cache |
| P6 | :225 no xml write | test_subtitles_fetch_then_cache |
| P7 | :224-225 write before parse | test_oversized_body_is_refused_and_not_fully_read |
| P8 | :227 stale marker kept | test_refresh_asks_again_after_a_marker_and_a_success_removes_it |
| P9 | :215 `limit=None` | test_oversized_body_is_refused_and_not_fully_read |
| P10 | :215 no identity encoding | test_subtitles_fetch_then_cache |
| P11 | :202 no URL check | test_subtitles_refuse_other_urls…[http] |
| P12b | :106 http allowed | test_subtitles_refuse_other_urls…[http] |
| P13 | :107 hostname not required | …[https:///a.xml] |
| P18 | :147 subtitle dir = search dir | test_subtitles_fetch_then_cache |
| P19 | :74 read never stops | test_oversized_body… |
| P21b | :77 slice to `limit` | test_oversized_body… |
| P22 | :122 corrupt cache not a miss | test_corrupt_cached_file_is_refetched |
| P23 | :123 cache hit gives `from_cache=False` | test_subtitles_fetch_then_cache |
| P23b | :228 fetch gives `from_cache=True` | test_subtitles_fetch_then_cache |
| P25 | :272 bytes written lossily | test_subtitles_fetch_then_cache |
| P26 | :268 no mkdir | test_fetch_then_cache |
| P27 | :275 temp file not unlinked | test_unreadable_cache_entry_is_a_miss |
| P29 | :203 md5 instead of sha256 | test_subtitles_fetch_then_cache |

**Killed in `cli.py`:**

| Mutant | Target | Killed by |
| --- | --- | --- |
| C1 | :115 `round` instead of floor | test_subtitles_start_time_rounds_down_and_counts_hours |
| C2 | :116 minutes 61 | test_subtitles_start_time_rounds_down_and_counts_hours |
| C3 | cue text not cleaned | test_subtitles_text_is_cleaned |
| C4 | URL not cleaned | test_subtitles_unavailable_url_is_cleaned |
| C5 | `SubtitlesUnavailable` not special | test_subtitles_unavailable_exits_1 |
| C6 | error not cleaned | test_subtitles_error_text_is_cleaned |
| C7b | cached and fetched swapped | test_subtitles_prints_lines_and_summary |
| C8 | dropped always shown | test_subtitles_prints_lines_and_summary |
| C9b | refresh not passed | test_subtitles_second_run_is_cached_and_refresh_refetches |
| C10 | unavailable exits 0 | test_subtitles_unavailable_exits_1 |
| C11 | failed exits 0 | test_subtitles_error_text_is_cleaned |
| C13 | dispatch to `_config` | test_subtitles_prints_lines_and_summary |
| C14 | stderr → stdout | test_subtitles_unavailable_exits_1 |

**§2's mutants re-run on `_request` (plan subtask 2).** §2's `review.md`
names A8, A22, A28b and A32 individually, and lists the rest by category.
The reviewer derived one mutant per category on the new lines:

| Mutant | Target | Result |
| --- | --- | --- |
| R-A8 | api.py:286, lock → `nullcontext` | KILLED by test_threads_are_spaced (run once) |
| R-A28b | api.py:313, backoff under the lock | KILLED by test_backoff_does_not_hold_up_other_threads |
| R-attempts | `MAX_ATTEMPTS` 3 → 2 | KILLED by test_retry_three_503s_fail |
| R-backoff | `2 ** attempt` | KILLED by test_retry_timeout_then_success |
| R-backoff-skip | `attempt > 2` | KILLED by test_backoff_does_not_hold_up_other_threads |
| R-429 not retried | | KILLED by test_retry_status_then_success[429] |
| R-5xx `> 500` | | KILLED by test_retry_status_then_success[500] |
| R-transport narrowed | `TimeoutException` | KILLED by test_retry_connection_error_then_success |
| R-transport not retried | | KILLED by test_retry_timeout_then_success |
| R-cause text | | KILLED by test_retry_three_503s_fail |
| R-retryable returned | | KILLED by test_backoff_does_not_hold_up_other_threads |
| R-no-limiter | | KILLED by test_spacing_sleeps_exactly |
| R-fetch 4xx accepted | | KILLED by test_no_retry_on_404 |
| R-malformed not mapped | | KILLED by test_non_json_body_is_malformed |
| R-search method PUT | | KILLED by test_headers_and_timeout |
| R-search content | | KILLED by test_headers_and_timeout |
| R-final cause | | KILLED by test_retry_three_503s_fail |
| R-final attempts | | KILLED by test_retry_three_503s_fail |
| R-A32 | | SURVIVED (as in §2) |
| R-reply-attempt | | SURVIVED (L1) |
| R-fetch-attempt | | SURVIVED (L1) |

§2's suite passes unchanged, which is the refactor proof the plan asks for.

**Do the tests prove the behaviour?** Mostly yes. Every spec AC has a test
that kills its main mutants:
- the DOCTYPE refusal, with `fromstring` patched to fail;
- the streamed cap, with a counted stream;
- the 302, which is not followed;
- marker staleness;
- the cache paths;
- the shared limiter;
- output cleaning.

The exceptions are H3 (the stream cap's exact boundary), M1 (one vacuous
case) and the parser-strictness gaps in M2. H1 and H2 are behaviour that no
test covers at all.

## Not checked

- **Real subtitle servers.** Neither the real ZDF host nor any other real
  subtitle server was contacted: cookies, redirects, `Content-Encoding`
  despite `identity`, chunk sizes and latency are all unchecked. All fetch
  behaviour is proven on `MockTransport` only (live-check rule 3).
- **Other broadcasters' TTML** is untested: ARD, BR, SWR, default-namespace
  files, a `10:00:00` offset, and untimed `<p>` with the timing on `<div>`
  or `<span>`. Only the ZDF EBU-TT-D sample is real.
- **The expat version in the owner's runtime.** H1's damage is limited only
  by the amplification guard in expat 2.4 and later. The worktree's venv has
  2.6.4.
- **SSRF and internal hosts.** An `https://localhost/…` or private-IP
  subtitle URL is fetched. The spec explicitly has no allowlist, and that
  was accepted.
- **`tools/record_fixtures.py`** is not covered by the suite, by design.
  - `trim_ttml` was run offline only. On the raw sample it gives 20 cues,
    identical to the committed fixture. A default-namespace document trims
    and re-parses to 20 cues. It drops XML comments.
  - `record_subtitles` was not run, because it needs the network.
- **R-A8 was run once,** not repeatedly. It is a thread-timing test.
- **No end-to-end suite exists,** so none was run.

## Live check

- **Why it is owed:**
  - Rule 1: the diff touches `src/mediathek/api.py` and
    `src/mediathek/cli.py`.
  - Rule 3: the third-party subtitle host (`utstreaming.zdf.de`), whose real
    redirects, cookies and encoding are under Not checked.
- **When:** after the rework, on the reworked commit.
- **Steps**, in the worktree
  `C:/Users/eric/src/mediathek-assistant-wt/3-subtitles`:
  1. Run `uv run mediathek subtitles https://utstreaming.zdf.de/mtt/tivi/26/11/261130_folge17_versumpft_zog/3/F1055451_hoh_deu_Zogg_Versumpft.xml`.
     - You should see 228 lines, the first
       `[00:00:00] * Abenteuerliche Musik *`, ending `228 cues (fetched)`.
  2. Run the same command again.
     - You should see `228 cues (cached)` at once.
  3. Look in `data/cache/subtitles/`.
     - You should see one `<sha256>.xml`, and no `.tmp` or `.missing`.
  4. Run `uv run mediathek search "Hitzewelle" --channel zdf`, take a
     `url_subtitle` from a hit, and run
     `uv run mediathek subtitles <that url>`.
     - You should see readable timestamped lines. For an expired programme
       you should see `no subtitles: <url>` and exit code 1.
  5. Run `uv run mediathek subtitles http://example.org/a.xml`.
     - You should see `subtitles failed: not a plain https URL: …`, with
       exit code 1 and no request made.

  There should be no traceback at any step.

## Verified myself vs. taken on trust

**Coordinator, re-run** (in the worktree at 89d24a7):
- `npm run verify` exited 0:
  - kit tests 375/375;
  - ruff check passed;
  - ruff format: 62 files already formatted;
  - mypy: no issues in 19 source files;
  - pytest: 267 passed.

  This matches the reviewer and the implementer.
- `npm run check:intent`: PASS, with 24 files and 1410 lines changed
  outside `intents/`. This matches.
- **H1 probe:** a `utf-16-le` or `utf-16-be` document, with no BOM and an
  internal DOCTYPE/ENTITY, is PARSED: cue text `lollollol`. This matches.
- **H2 probe:** a 4301-digit hours field crashes with
  `ValueError: Exceeds the limit (4300 digits)…`. A `400-digit s` begin and
  end gives a cue `(inf, inf)` with `dropped=0`. This matches.
- **Every surviving mutant** the review lists was re-applied by byte
  replacement, then the full `uv run pytest -q -x` was run and the file
  restored by copy. All 24 SURVIVED, matching the review:
  - not equivalent: P21, S37, S39, S38, S26, S16, S15b, P14, P23c, P28,
    C12, R-reply-attempt, R-fetch-attempt, R-A32;
  - equivalent or masked: S3, S10, S11, S38b, S41, P12, P15, P16, P17, P20.
- **Harness sanity check:** P9 (`limit=MAX_BYTES` → `limit=None`) is
  KILLED by `test_oversized_body_is_refused_and_not_fully_read`.
- `git status --short` was clean afterwards.
- This is round 1, so there were no earlier rework claims to re-check.

**Reviewer, ran itself:**
- `npm run verify` and `npm run check:intent`, both as above.
- pytest with sockets blocked (`socket.connect`, `create_connection` and
  `getaddrinfo` patched): 267 passed.
- 124 mutant runs; `git status --short` was empty afterwards.
- The test count on `main`: 168. On the branch: 267.
- The sample numbers from the plan, read-only on
  `data/samples/F1055451_zdf_tivi.xml`:
  - 51,672 bytes;
  - 228 `<tt:p`, 79 `<tt:br` and 307 `<tt:span`;
  - no DOCTYPE or ENTITY.

  The excerpt is byte-identical to the committed fixture.
- Fixtures: 12 files. The excerpt has 20 `<tt:p`, and the README names
  every hand-written file.
- Offline probes for H1, H2, gzip/`DecodingError` and `trim_ttml`, all with
  `MockTransport` only.
- `sdlc:scan --sample-due auto --exclude 3`.

**Taken on trust:**
- that expat's amplification guard is present in the owner's runtime;
- the coordinator's account of how the sample was recorded (one GET, no
  `Set-Cookie`).

**Nit, not a finding:** `subtitles.py:192`'s `removeprefix("\ufeff")` is
dead code (S11 is equivalent).

## KonMari check

The step ran after round 3 (`escalate`), from base 442dbd0. Its record,
`konmari.md` (071accc), says `outcome: kept`. There are three tidy-up commits:

- 93bc4d2: the `_request` docstring names the decoding retry (L1-r3).
- 955fae1: one `_settings` helper in `cli.py` replaces three copies of the
  settings-loading block.
- fe06a74: `MediathekClient.subtitle_cache_file(url)` gives the subtitle
  cache path one home, used by `api.py` and `tools/record_fixtures.py`.

`reviewed-commit` does not move.

**Coordinator, re-run** (in the worktree at 071accc):

- `npm run verify` exited 0: kit tests 375/375, ruff check passed, 64 files
  already formatted (one more: `konmari.md`), and mypy found no issues in 19
  source files.
  - The pytest count is 294, the same as the review's.
  - There are no lint warnings, so the warning count didn't rise.
- `npm run check:intent` FAILs only on the owed live check: 25 files, 1586
  lines.
- `scripts/size-baseline.json` is `{}`. No file is budgeted, so no ceiling
  was involved.
- Killed mutants on the moved lines were re-applied by byte replacement,
  each run against the full suite and restored by copy. All are still killed:
  - P29, sha256 → md5 in `subtitle_cache_file`: KILLED by
    test_subtitles_fetch_then_cache.
  - P18, `_subtitles_dir` → `_cache_dir` in `subtitle_cache_file`: KILLED by
    test_subtitles_fetch_then_cache.
  - Marker suffix `.missing` → `.xml`: KILLED by
    test_subtitles_fetch_then_cache.
  - C12, `except ValidationError` → `except KeyError` in the moved
    `_settings`: KILLED by test_config_invalid,
    test_search_invalid_settings_exits_1 and
    test_subtitles_invalid_settings_exits_1.
- `git status --short` was clean afterwards.

**The reviewer's read of the KonMari commits only (`442dbd0..HEAD`): keep.**

1. **Within reach: yes.** Each commit touches only lines this intent added,
   plus the `_config`/`_search` copies that `_settings` folds in.
2. **Behaviour unchanged: yes.**
   - Exit codes and stderr are as before.
   - `xml_path.with_suffix(".missing")` equals the old `<sha>.missing` for
     every URL, because a hex digest has no dot. This was probed with URLs
     containing dots, a query string and non-ASCII text.
   - The recorder's output path is unchanged.
3. **No test assertion or case changed, and no dependency, lint suppression
   or cap was added.**
4. **The Judged principles are respected.** The public
   `subtitle_cache_file` is the adapter owning its cache layout, which gives
   the naming rule one home (principle 4). The dependency direction is
   unchanged (principle 2). It is one read-only path accessor on a
   Reviewed-tier path; noted for the owner's diff read.
5. **`konmari.md` is inaccurate on one point,** in the first bullet of
   "Looked at and left". Keeping `removeprefix("\ufeff")` is right, but the
   reason given is wrong:
   - A doubled BOM leaves one U+FEFF after decoding, which `ET.fromstring`
     accepts with or without the strip.
   - The strip matters for a **tripled** BOM, which leaves two U+FEFF after
     decoding.
   - The record is left as committed, because a later edit would be an
     unlisted commit after it. This note is the correction.
   - No test covers the strip. That is outside a tidy-up's reach, so it is
     Worth a look, not a finding.
