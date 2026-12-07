<!-- generated-by: mediathek-assistant/intent@0.3.0 -->
# §3 — Subtitles as timestamped text

**Type:** feature
**Originator:** me (owner)
**Source:** `outline.md` → "Plan", Session 1, step 2; `outline.md` → "Data source and its limits", "Subtitles"

## Problem

The answer `outline.md` asks for includes "timestamped quotes". The search
hits from §2 carry only a `url_subtitle`, which points at a subtitle file
and not at any text. Nothing in the package can turn that file into text
yet.

Three later steps need that text:

- the single-agent baseline (outline step 1.3), which has "the same tools
  (search, subtitles)";
- the `subtitle_reader` node (outline step 2.3), which "fetches subtitles
  and extracts up to 3 relevant quotes with timestamps";
- the injection security check (outline step 3.5), which plants "an
  injected instruction … in a … subtitle".

`outline.md` says what the input is and how to treat it. "`url_subtitle` is
often TTML/XML. Parse it to text with timestamps. Treat all subtitle and
description text as **untrusted**: it is data, never instructions." The
layout reserves `subtitles.py` for "TTML parsing to timestamped text".

The recorded §2 fixture shows the shape of a real subtitle URL:
`https://utstreaming.zdf.de/mtt/tivi/…/F1055451_hoh_deu_Zogg_Versumpft.xml`.
That is a ZDF host, not MediathekViewWeb.

## Outcome

- **A pure parser.** `src/mediathek/subtitles.py`, a core module, turns a
  TTML/XML subtitle document into an ordered list of cues: start, end and
  text. It is tested on a saved real sample.
  - Malformed, empty or hostile XML gives a typed error, or an empty result,
    and never a crash.
  - The parser doesn't resolve entities or fetch anything.
- **A fetch through the same client.** A subtitle file is fetched through
  the §2 client's rules: on-disk cache, rate limit, User-Agent, timeout and
  no cookies. Each subtitle URL is fetched at most once.
- **A way for the owner to read the subtitles of a hit by hand,** for
  example `mediathek subtitles <url>`, printing timestamped lines. It is
  also the live check.
- **Cue text is plain data.** It is returned as a string, with markup
  removed and control characters stripped where it is printed. Nothing
  interprets it.

## Constraints

- **Architecture.**
  - `subtitles` is core: pure, with no I/O and no `httpx`. The layer test
    already lists it.
  - Fetching belongs in the adapter, with the §2 client.
  - `subtitles.py` and `api.py` are both `CORE_CODE`, and `api.py` is a
    live-check path and Reviewed by path ("text sent to an external system
    without a human in between").
- **Untrusted input.** Subtitle files come from a third-party server.
  - The parser must be safe against hostile XML: entity expansion and
    external entities. It must also stay bounded on huge files.
  - Whether that needs `defusedxml` or the standard library suffices is a
    spec question. Any new dependency is justified in `plan.md`.
- **Data.**
  - Subtitles are copyrighted broadcast text.
  - The cache lives under `data/`, which is gitignored.
  - Any committed sample is a short excerpt, for the same "test fixture,
    not the dataset" reason as §2's fixtures. The spec sets the cap, and
    the owner accepts it with the spec.
- **No network in the suite.**
  - Recording a real sample means one live GET to a ZDF subtitle host. Like
    §2's fixtures, it happens only with the owner's yes.
  - The implementer and reviewer make no live requests.
- **Cost:** no model calls.
- **Out of scope:**
  - choosing quotes (that is `subtitle_reader`, step 2.3);
  - WebVTT or other subtitle formats, unless the sample shows one is
    common;
  - transcribing audio;
  - downloading video.

## Type-specific questions

### Feature
- **Users:**
  - the baseline and `subtitle_reader` (later intents), through typed
    functions;
  - the owner, through the CLI and in the demo.
- **What exists today:**
  - `Hit.url_subtitle` from §2 (on its branch, not yet merged);
  - `subtitles` is reserved as a core module in the layer table, with no
    file.
- **Open design questions** (for `spec.md`):
  1. **The cue model.** Seconds as float or as `timedelta`, and whether to
     keep speaker or style information. Also how to join a cue's lines
     (`<br/>`, nested `<span>`).
  2. **Which TTML dialect(s).** ZDF's EBU-TT-D, and ARD and others if
     their samples differ. Also the time expressions: `hh:mm:ss.mmm`,
     frames, ticks, `begin` and `dur`.
  3. **Hostile-XML safety.** `defusedxml`, or standard-library `expat`
     settings. Plus a size cap.
  4. **The fetch path.** A `fetch_subtitles(url)` on `MediathekClient`,
     whose limiter and cache are per client, not per host. Or a separate
     small client sharing the same rules. And whether a ZDF host needs its
     own rate limit.
  5. **Errors.** A 404 (subtitles often vanish when a programme expires), a
     non-XML body, and an empty document. Which ones are cached, for
     example "no subtitles".
  6. **The sample.** Which hit, how many cues to keep, and the cap on
     committed subtitle text.
  7. **The CLI command.** Its name, the output (`[hh:mm:ss] text`), and
     whether it takes a URL or a hit id.

## Assumptions I made

- **This is the next step.** `OVERVIEW.md` on the §2 branch names outline
  step 1.2, `subtitles.py`, next. §2 (step 1.1) is in review.
- **The type is feature:** a new capability, with design questions.
- **`blocked_by: 2`.** Fetching subtitles reuses and edits the §2 client
  (`api.py`: its cache, limiter and cookie policy) and uses
  `Hit.url_subtitle`, so it can't be built correctly until §2 is merged.
  The pure parser alone wouldn't need §2. If you'd rather start now, the
  spec could split off the parser. The spec and plan can be drafted while
  §2 finishes; only the build waits.
- **Fetching is in scope,** and not left to the `subtitle_reader` step.
  The baseline (step 1.3) needs a subtitle tool, and the outline's step 1.2
  only says "TTML to `[(start, end, text)]`". I read "the same tools" as
  needing a fetch before the baseline.
- **The review tier is left to the path table.** `api.py` is Reviewed by
  path already.
