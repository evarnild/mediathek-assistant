<!-- generated-by: mediathek-assistant/spec@0.3.0 -->
# §3 spec — Subtitles as timestamped text: safe TTML parsing and a cached fetch

Accepted intent: [intent.md](intent.md)

Written against `main` at `092399a`. It also builds on the §2 branch,
`feat/2-mediathek-api-client` at `b01559b`, which is in rework and not yet
merged (§3 records `blocked_by: 2`). The plan re-reads §2's code on `main`
once §2 merges.

## Sources that apply

| Source | What it settles |
| --- | --- |
| `outline.md` → "Data source and its limits" | "**Subtitles:** `url_subtitle` is often TTML/XML. Parse it to text with timestamps. Treat all subtitle and description text as **untrusted**: it is data, never instructions." |
| `outline.md` → "Plan", Session 1, step 2 | "`subtitles.py`: TTML to `[(start, end, text)]`; tests on a saved sample." |
| `outline.md` → "Be a good citizen" | cache every response on disk; at most one request per second; a descriptive User-Agent without personal data; "never download videos"; "don't publish the dataset". |
| `outline.md` → Architecture, `subtitle_reader` | "fetches subtitles and extracts up to 3 relevant quotes with timestamps … Reads untrusted text; has no other tools; returns structured quotes only". The quote picking is §3's consumer, not §3. |
| `CLAUDE.md` → "Architecture" | `subtitles` is core (pure: "no I/O, no model or HTTP library, no `config`"); the adapters do the I/O. |
| `docs/architecture.md`, principle 1 | the core "never imports `httpx` …", enforced by `tests/test_architecture.py` |
| §2 spec (`intents/2-mediathek-api-client/spec.md`, on its branch) | B7: the client "sends no cookies, no credentials and no personal data". B9: the cache is atomic, and "a failed write is not fatal" (owner, round 1). B10: requests start ≥ `api_min_interval_s` apart per client. B11: retry timeouts, connection errors, 429 and 5xx up to 3 attempts at 2 s and 4 s, never other 4xx. B13: control characters are stripped before printing. |
| §2 code (branch at `b01559b`) | `MediathekClient` (`api.py:73`) with `_wait_turn` (the limiter, `:172`), `_fetch` (retries, `:185`), `_NoCookies` (`:49`); `MediathekError` is in `search.py:17`; `_clean` is in `cli.py:49`. `Hit.url_subtitle: str \| None`. |
| §2's recorded fixture | a real `url_subtitle`: `https://utstreaming.zdf.de/mtt/tivi/26/11/261130_folge17_versumpft_zog/3/F1055451_hoh_deu_Zogg_Versumpft.xml` |
| TTML 2 / EBU-TT-D (W3C TTML, EBU Tech 3380) | Times are clock-time (`hh:mm:ss.fff`, or `hh:mm:ss:ff` frames) or offset-time (`12.5s`, `500ms`, `30f`, `100t`). A cue is a `<p>` with `begin` and either `end` or `dur`. Text runs are in `<span>`, and line breaks are `<br/>`. |

## Behaviour

### Parsing: pure, in `src/mediathek/subtitles.py` (core)

- **B1.** The models:
  - `Cue` (frozen): `start_s: float`, `end_s: float` and `text: str`;
  - `Subtitles`: `url: str`, `cues: tuple[Cue, ...]` and
    `from_cache: bool`.
- **B2.** `parse_ttml(data: bytes) -> tuple[Cue, ...]`.
  - Every `<p>` element in the TTML namespace (or with no namespace) that
    has timing becomes one cue, in document order.
  - **Text:** the text of a `<p>` is all its descendant text. Each `<br/>`
    becomes a single space, runs of whitespace collapse to one space, and
    the ends are stripped.
  - **Empty cues:** a cue whose text ends up empty is dropped.
  - **Ignored:** style, region and speaker attributes. Only text and timing
    are kept.
- **B3.** **Time expressions.**
  - **Clock time** is `hh:mm:ss`, `hh:mm:ss.fraction`, or `hh:mm:ss:ff`
    frames. Frames use the document's `ttp:frameRate` (default 30, as TTML
    says).
  - **Offset time** is a number with `h`, `m`, `s`, `ms`, `f` (frames) or
    `t` (ticks, with `ttp:tickRate`, default 1).
  - **`end` or `dur`:** a cue with `dur` and no `end` ends at
    `begin + dur`.
  - **Unusable timing:** a cue with no `begin`, an unparsable time, or
    `end < begin` is dropped and counted (B5).
  - **Times are kept as written.** No offset is subtracted, not even ARD's
    habit of starting at `10:00:00` (see Interpretations).
- **B4.** **Hostile input is refused before parsing.**
  - **Size:** input over 2 MB raises `SubtitleError("too large")`.
  - **Declarations:** a document that contains `<!DOCTYPE` or `<!ENTITY`,
    in any case, after decoding, raises
    `SubtitleError("document type declarations are not allowed")`. Subtitle
    files have no need for one, and this rules out entity expansion and
    external entities without a new dependency.
  - **Decoding:** UTF-8 with a BOM, or as the XML declaration says, falling
    back to UTF-8.
  - **Parsing:** the standard library's `xml.etree.ElementTree` on the
    checked text.
- **B5.** **Errors.**
  - `SubtitleError(MediathekError)` is raised for input that isn't XML,
    isn't TTML (no `tt` root), or fails B4.
  - A TTML document with no usable cues returns an empty tuple, not an
    error.
  - `parse_ttml` also reports how many cues were dropped. It returns them
    as a `ParseResult(cues, dropped)`; `parse_ttml` is the name the
    outline's `[(start, end, text)]` maps to.

### Fetching: I/O, in `src/mediathek/api.py` (adapter, extending §2's client)

- **B6.** `MediathekClient.subtitles(url: str, *, refresh=False) -> Subtitles`.
  - **The URL:** it must be `https://`. Any other scheme raises
    `SubtitleError` without a request.
  - **The rules from §2:** the same limiter (one spacing per client, across
    both hosts), headers (User-Agent, no cookies), timeout and retry rules
    (§2 B10, B11).
  - **A body that cannot be decoded** (`httpx.DecodingError`, a corrupt
    `Content-Encoding`) is retried like a transport error, within the same
    `MAX_ATTEMPTS` and limiter, then raises `RequestFailed`. The request
    loop is shared, so this extends §2 B11 to `search` as well. *(Amended
    in round 2 by the owner's decision of 2026-12-08, option a.)*
  - **Redirects** are not followed.
  - **Response size:** a body over 2 MB is refused (B4), and the download
    stops reading at the limit.
- **B7.** **The cache:** `<cache_dir>/subtitles/<sha256(url)>.xml` holds
  the raw bytes, written atomically and non-fatally (§2 B9).
  - **A hit** re-parses the cached bytes with `from_cache=True`, and makes
    no request.
  - **Unparsable bytes:** if they no longer parse (B4, B5), the entry is a
    miss, is refetched, and is overwritten.
- **B8.** **No subtitles.** HTTP 404 and 410 raise
  `SubtitlesUnavailable(SubtitleError)`. This is cached as a marker file
  `<sha256(url)>.missing`, so an expired programme is not asked for again.
  `refresh=True` ignores both kinds of entry.
  - **Other errors** follow §2 B11 (`RequestFailed`) and are not cached.
  - **A body that is not TTML** raises `SubtitleError` and is not cached.

### The command line

- **B9.** `mediathek subtitles <url> [--refresh]` prints one line per cue,
  `[hh:mm:ss] text` (start time, rounded down), then
  `<n> cues (cached|fetched)`, plus `, <d> dropped` when that count isn't
  zero.
  - **Cleaning:** every cue's text goes through the same `_clean` as
    `mediathek search` (§2 B13), so the rule has one home.
  - **Exit codes:** 0 on success, including zero cues. 1 on
    `MediathekError`, printing `subtitles failed: …`, or
    `no subtitles: <url>` for `SubtitlesUnavailable`. 2 on bad arguments.

### Samples and recording

- **B10.** Real samples live in `tests/fixtures/subtitles/`.
  - **One recorded file:** the §2 fixture's ZDF `url_subtitle`, fetched
    once (see Assumptions), trimmed to its first **20 cues** with every
    other element and attribute kept.
  - **Hand-written files,** marked so in a `README.md` there, covering:
    - frames and `ttp:frameRate`;
    - offset times with `ms`, `s` and `t` (with `ttp:tickRate`);
    - `dur` instead of `end`;
    - nested `<span>` and `<br/>`;
    - a cue with `end < begin`;
    - a document with a `DOCTYPE` and an entity (billion-laughs shape);
    - not XML;
    - a non-TTML root;
    - an empty `<body>`.
  - **At most 12 files.** The recorded one carries at most 20 cues.
  - **A test enforces the caps.**
- **B11.** `tools/record_fixtures.py` (§2) gains a `subtitles` step. It
  records the sample through `MediathekClient.subtitles` (with the same
  limiter and headers) and trims it as B10 says. Only a person runs it, and
  the suite never imports it (§2 B16 already guards this).

### Bookkeeping

- **B12.** The layer table is unchanged: `subtitles` is already core.
  `CORE_CODE` is unchanged: it already lists `subtitles` and `api`. No new
  dependency. `CLAUDE.md`'s module map fills in `subtitles`'s job.
  `PROGRESS.md` gets a §3 line and `next: 1.3 baseline.py`. `OVERVIEW.md`
  is updated by the coordinator, as for §1 and §2.

## Interpretations

- **"TTML to `[(start, end, text)]`" (outline):** a `Cue` model rather than
  a bare tuple, so it's typed and named. It holds the same three values.
  *Comment site:* `Cue`.
- **"Treat … as untrusted" for XML:** refusing any DOCTYPE or ENTITY (B4)
  rather than adding `defusedxml`. Subtitle files never need them, and the
  rule is checkable in one line. *Comment site:* the refusal in
  `parse_ttml`.
- **ARD's `10:00:00` start offset:** times are kept as written (B3).
  Correcting them would need a per-broadcaster rule nobody has verified.
  The quote step can decide once a real ARD sample shows the problem.
  *Comment site:* the time parser.
- **The frame rate default of 30** follows TTML. EBU-TT-D files declare
  their own `ttp:frameRate` (usually 25), so the default rarely matters.
  *Comment site:* the frame conversion.
- **One limiter across hosts:** the outline's "one request per second" is
  read per client, whichever host, which is stricter than per host.
  *Comment site:* `subtitles()`.
- **Committing 20 cues of a broadcast's subtitles** is a test fixture, not
  publishing the dataset. This is the same reading as §2's fixtures, and
  the owner accepts it with this spec. *Comment site:*
  `tests/fixtures/subtitles/README.md`.

## Acceptance criteria

- **AC1** (B2, B3). On the recorded sample:
  - `parse_ttml` returns 20 cues in order;
  - the start times are non-decreasing and every `end ≥ start`;
  - no text is empty or contains markup;
  - the first cue's times and text equal the values read off the file by
    hand, written in the test.

  Proof: `tests/test_subtitles.py`.
- **AC2** (B3). Each time form parses to the expected seconds:
  - frames at 25 and at 30 (the default);
  - `ms`, `s` and `t` with a tick rate;
  - `dur`.

  Proof: `tests/test_subtitles.py`, parametrised over the hand-written
  fixtures and inline strings.
- **AC3** (B2). Nested spans and `<br/>` give single-spaced text. Empty cues
  are dropped and not counted as dropped-for-timing. `end < begin` is
  dropped and counted. Proof: `tests/test_subtitles.py`.
- **AC4** (B4, B5). Each of these raises `SubtitleError` with the stated
  reason, and the billion-laughs file raises before any expansion:
  - the DOCTYPE/entity file;
  - an over-2 MB input;
  - not XML;
  - a non-TTML root.

  An empty body returns 0 cues. Proof: `tests/test_subtitles.py`.
- **AC5** (B6, B7). On `MockTransport` with a `tmp_path` cache:
  - the first call requests once, with the User-Agent and no cookie, and
    writes the `.xml`;
  - the second call makes no request (`from_cache=True`);
  - `refresh` refetches;
  - a corrupt cached file is refetched;
  - an `http://` URL raises before any request;
  - a body over the cap is refused;
  - the spacing between a search and a subtitle fetch on one client is
    ≥ the interval.

  Proof: `tests/test_api.py`.
- **AC6** (B8). A 404, then a second call: one request in all, and
  `SubtitlesUnavailable` both times. `refresh` requests again. A 503 three
  times gives `RequestFailed` and no marker. Proof: `tests/test_api.py`.
- **AC7** (B9). The CLI prints the lines and summary. A cue containing
  `\x1b[2J` prints without ESC. `SubtitlesUnavailable` exits 1 with
  `no subtitles:`. Proof: `tests/test_cli.py`, with the client patched as
  in §2.
- **AC8** (B10). The fixture caps hold (≤ 12 files, the recorded file
  ≤ 20 cues), and the README marks the hand-written files. Proof:
  `tests/test_fixtures.py`.
- **AC9** (no network). The suite passes with sockets blocked, as in §2's
  review, and every client in tests has a `transport`. Proof: §2's guard,
  plus the coordinator's re-check.
- **AC10** (live check, owner).
  1. Run `uv run mediathek search "Hitzewelle" --channel zdf`, and pick a
     hit's subtitle URL from the cache file or the printout.
  2. Run `uv run mediathek subtitles <url>`. You should see timestamped
     lines that match the programme, ending `(fetched)`.
  3. Run it again. You should see `(cached)`.
  4. Try a hit whose subtitles are gone, if one turns up. You should see
     `no subtitles:`.

## Non-functional

- **Boundaries:**
  - `subtitles.py` (core) holds the models and parsing, with no I/O.
  - `api.py` (adapter) holds the fetch, cache and markers.
  - `cli.py` wires and prints.
  - No new modules.
- **Data:**
  - The subtitles are copyrighted broadcast text.
  - The cache lives under `data/` (gitignored).
  - The committed sample is capped at 20 cues.
  - No personal data.
- **Model use:** none.
- **Autonomy:** the implementer and reviewer make no live requests. The one
  sample recording is the coordinator's, with your yes (below).
- **Security:**
  - XML is refused if it declares a DOCTYPE or entities, and size is
    capped both on download and before parsing.
  - Only `https` URLs are fetched, and redirects are not followed.
  - Cue text is never interpreted, only returned and printed after
    cleaning.

## Out of scope

- Choosing quotes or ranking cues (`subtitle_reader`, step 2.3).
- WebVTT, SRT and other formats.
- Correcting ARD's offset.
- Following redirects.
- A host allowlist.
- Fetching subtitles for hits automatically.
- Transcription and video.
- The injection security check (step 3.5). This spec only guarantees the
  text arrives as plain data.

## Assumptions I made

- **The coordinator records the one real sample before the build, with
  your yes.** Accepting this spec is that yes. It means one live GET of the
  ZDF subtitle URL above (host `utstreaming.zdf.de`), with the project's
  User-Agent and no cookies. Without your yes, the build uses hand-written
  samples only, and your live check is the first real file.
- **There is no host allowlist.** Subtitle URLs come from the search
  service's data, so a hostile entry could point anywhere. `https` only,
  no redirects, the size cap and the rate limit bound the harm. An
  allowlist would break on each new broadcaster host. Say if you want one.
- **Refusing DOCTYPE and ENTITY instead of adding `defusedxml`.** This adds
  no dependency, and real EBU-TT-D files don't use them. If the sample
  shows one does, the plan reports it, and this needs your decision.
- **Missing subtitles (404 and 410) are remembered** in the cache, so
  expired programmes aren't asked for again. `--refresh` overrides this.
- **The 2 MB cap.** A 90-minute programme's TTML is usually a few hundred
  KB.
- **`blocked_by: 2` stays.** The plan is drafted against §2's branch, then
  re-read against `main` when §2 merges, before the build.
