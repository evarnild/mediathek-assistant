"""Suggest each series' kind (magazine or not) from a web search and a local Ollama model.

Fills only empty `kind` cells of `data/tagger/series.csv`; the owner's review decides.
Needs the local SearXNG container (`searxng/compose.yml`) and a local Ollama.
How to run and what to measure: `series_kind.md`. From the repo root:

  uv run python -m experiments.tagger.series_kind sample    # the owner's blind sheet, first
  uv run python -m experiments.tagger.series_kind run
  uv run python -m experiments.tagger.series_kind score
"""

import argparse
import contextlib
import csv
import hashlib
import io
import json
import os
import random
import sys
import tempfile
import time
from collections import Counter
from collections.abc import Callable
from dataclasses import dataclass
from http.cookiejar import CookieJar, DefaultCookiePolicy
from pathlib import Path
from typing import Any
from urllib.parse import unquote, urlsplit

import httpx

from .taxonomy import DATA_DIR, PROMPTS, append_jsonl, read_jsonl

# --- the sheet's columns: the one place they are named --------------------------------------
SERIES = "series"
CHANNEL = "channel"
TITLES = "titles"  # example titles, passed to the model as the cell's text
KIND = "kind"
REQUIRED_COLUMNS = (SERIES, CHANNEL, TITLES, KIND)
CONFIDENCE = "confidence"
REASON = "reason"
SOURCE_URL = "source_url"
ADDED_COLUMNS = (CONFIDENCE, REASON, SOURCE_URL)  # appended when the sheet lacks them

KINDS = ("magazine", "not", "mixed")
UNKNOWN = "unknown"
LEVELS = ("high", "medium", "low")

# --- services -------------------------------------------------------------------------------
SEARXNG_URL = "http://127.0.0.1:8888"
OLLAMA_URL = "http://127.0.0.1:11434"
WIKIPEDIA_API = "https://de.wikipedia.org/w/api.php"
WIKIPEDIA_HOSTS = ("de.wikipedia.org", "de.m.wikipedia.org")
MODEL = "qwen3:14b"
USER_AGENT = "series-kind-lookup/1.0"  # generic on purpose: no personal detail
MIN_INTERVAL_S = 1.0  # between request starts, per outside service
RETRY_WAITS_S = (5.0, 15.0, 30.0)  # when a search comes back empty or refused
WEB_TIMEOUT_S = 30.0
MODEL_TIMEOUT_S = 300.0
NUM_CTX = 8192  # Ollama's smaller default would silently cut the prompt
NUM_PREDICT = 400

TOP_RESULTS = 5
MAX_TITLES_CHARS = 600
MAX_SNIPPET_CHARS = 500
MAX_LEAD_CHARS = 2000
MAX_REASON_CHARS = 200

SAMPLE_SIZE = 40
SAMPLE_SEED = 19


class StopRun(Exception):
    """Something the owner has to fix; the message says what, and the run stops."""


# --- the sheet ------------------------------------------------------------------------------


@dataclass
class Sheet:
    fields: list[str]
    rows: list[dict[str, str]]
    delimiter: str = ","
    encoding: str = "utf-8"
    newline: str = "\n"


def read_sheet(path: Path, required: tuple[str, ...] = REQUIRED_COLUMNS) -> Sheet:
    """The CSV with its delimiter (`,` or `;`), BOM and line ending, so a rewrite keeps them."""
    try:
        raw = path.read_bytes()
    except OSError as error:
        raise StopRun(f"cannot read {path}: {error}") from error
    encoding = "utf-8-sig" if raw.startswith(b"\xef\xbb\xbf") else "utf-8"
    try:
        text = raw.decode(encoding)
    except UnicodeDecodeError as error:
        raise StopRun(f"{path} is not UTF-8; save it as CSV UTF-8 and run again") from error
    header = text.split("\n", 1)[0]
    delimiter = ";" if header.count(";") > header.count(",") else ","
    reader = csv.DictReader(io.StringIO(text, newline=""), delimiter=delimiter, restval="")
    fields = list(reader.fieldnames or [])
    missing = [c for c in required if c not in fields]
    if missing:
        raise StopRun(
            f"{path} lacks the column(s) {', '.join(missing)}; it has: {', '.join(fields)}"
        )
    if len(set(fields)) != len(fields):
        raise StopRun(f"{path} has a column name twice: {', '.join(fields)}")
    rows: list[dict[str, str]] = []
    for row in reader:
        if None in row:  # more cells than columns: a rewrite would lose them
            raise StopRun(f"{path} line {reader.line_num} has more cells than the header")
        rows.append(row)
    return Sheet(fields, rows, delimiter, encoding, "\r\n" if "\r\n" in text else "\n")


def write_atomic(path: Path, text: str, encoding: str = "utf-8") -> None:
    """A temporary file in the same folder, then a rename."""
    path.parent.mkdir(parents=True, exist_ok=True)
    handle, name = tempfile.mkstemp(dir=path.parent, suffix=".tmp")
    try:
        with os.fdopen(handle, "w", encoding=encoding, newline="") as out:
            out.write(text)
        os.replace(name, path)
    finally:
        with contextlib.suppress(OSError):
            os.unlink(name)


def write_sheet(path: Path, sheet: Sheet) -> None:
    out = io.StringIO()
    writer = csv.DictWriter(
        out, fieldnames=sheet.fields, delimiter=sheet.delimiter, lineterminator=sheet.newline
    )
    writer.writeheader()
    writer.writerows(sheet.rows)
    try:
        write_atomic(path, out.getvalue(), sheet.encoding)
    except PermissionError as error:
        raise StopRun(f"cannot write {path}; close it in your spreadsheet program") from error


def row_key(row: dict[str, Any]) -> tuple[str, str]:
    return (str(row[SERIES]).strip(), str(row[CHANNEL]).strip())


def safe_cell(text: str) -> str:
    """One line that a spreadsheet won't run as a formula (the text comes from web and model)."""
    line = " ".join(text.split())
    return "'" + line if line.startswith(("=", "+", "-", "@")) else line


def fill_row(path: Path, key: tuple[str, str], suggestion: "Suggestion", url: str) -> None:
    """Put a suggestion into the rows of `key` whose `kind` is still empty.

    The sheet is read again here, so a cell the owner saved during the run is kept.
    """
    sheet = read_sheet(path)
    sheet.fields += [c for c in ADDED_COLUMNS if c not in sheet.fields]
    changed = False
    for row in sheet.rows:
        for column in ADDED_COLUMNS:
            row.setdefault(column, "")
        if row_key(row) == key and not row[KIND].strip():
            row[KIND] = suggestion.kind
            row[CONFIDENCE] = suggestion.confidence
            row[REASON] = safe_cell(suggestion.reason)
            row[SOURCE_URL] = url
            changed = True
    if changed:
        write_sheet(path, sheet)


# --- the pure parts: query, results, message, reply -----------------------------------------


@dataclass(frozen=True)
class Result:
    title: str
    url: str
    snippet: str
    lead: str = ""


def query_for(series: str, channel: str) -> str:
    """The whole search query: the series name and its channel, nothing else."""
    return " ".join(f"{series} {channel}".split())


def parse_results(payload: Any) -> list[Result]:
    """The top results of a SearXNG JSON answer that have an http(s) URL."""
    items = payload.get("results") if isinstance(payload, dict) else None
    found: list[Result] = []
    for item in items if isinstance(items, list) else []:
        if not isinstance(item, dict):
            continue
        url = str(item.get("url") or "")
        if not url.startswith(("https://", "http://")) or any(c.isspace() for c in url):
            continue
        found.append(Result(str(item.get("title") or ""), url, str(item.get("content") or "")))
        if len(found) == TOP_RESULTS:
            break
    return found


def wikipedia_title(url: str) -> str | None:
    """The article title when `url` is a German Wikipedia page, else None."""
    try:
        parts = urlsplit(url)
    except ValueError:
        return None
    if parts.hostname not in WIKIPEDIA_HOSTS or not parts.path.startswith("/wiki/"):
        return None
    title = unquote(parts.path.removeprefix("/wiki/")).replace("_", " ").strip()
    # `|` would ask the API for several pages at once
    return title if title and "|" not in title else None


def _fenced(text: str, limit: int) -> str:
    """Untrusted text as one capped line that can neither open nor close a tag."""
    return " ".join(text.split())[:limit].replace("<", "(").replace(">", ")")


def render_message(row: dict[str, str], results: list[Result]) -> str:
    """The user message: the series and its evidence, all of it fenced as data."""
    lines = [
        "<series>",
        f"name: {_fenced(row[SERIES], MAX_TITLES_CHARS)}",
        f"channel: {_fenced(row[CHANNEL], MAX_TITLES_CHARS)}",
        f"example titles: {_fenced(row[TITLES], MAX_TITLES_CHARS)}",
    ]
    for number, result in enumerate(results, start=1):
        lines += [
            f'<result n="{number}">',
            f"title: {_fenced(result.title, MAX_SNIPPET_CHARS)}",
            f"url: {_fenced(result.url, MAX_SNIPPET_CHARS)}",
            f"snippet: {_fenced(result.snippet, MAX_SNIPPET_CHARS)}",
        ]
        if result.lead:
            lines.append(f"wikipedia lead: {_fenced(result.lead, MAX_LEAD_CHARS)}")
        lines.append("</result>")
    lines.append("</series>")
    return "\n".join(lines)


def reply_schema() -> dict[str, Any]:
    return {
        "type": "object",
        "additionalProperties": False,
        "required": ["kind", "confidence", "reason", "source"],
        "properties": {
            "kind": {"type": "string", "enum": [*KINDS, UNKNOWN]},
            "confidence": {"type": "string", "enum": list(LEVELS)},
            "reason": {"type": "string"},
            "source": {"type": "integer", "minimum": 0, "maximum": TOP_RESULTS},
        },
    }


@dataclass(frozen=True)
class Suggestion:
    kind: str
    confidence: str
    reason: str
    source: int


def parse_suggestion(text: str, results: int) -> Suggestion | None:
    """The suggestion in a model reply, or None when it breaks the schema.

    A source number past the results shown is refused. With no source the judgement rests on
    the name and titles, so its confidence is `low` whatever the model says.
    """
    try:
        data = json.loads(text.strip())
    except ValueError:
        return None
    if not isinstance(data, dict) or set(data) != set(reply_schema()["required"]):
        return None
    kind, confidence, reason, source = (
        data["kind"],
        data["confidence"],
        data["reason"],
        data["source"],
    )
    if kind not in (*KINDS, UNKNOWN) or confidence not in LEVELS or not isinstance(reason, str):
        return None
    if type(source) is not int or not 0 <= source <= results:
        return None
    reason = " ".join(reason.split())[:MAX_REASON_CHARS]
    if not reason:
        return None
    return Suggestion(kind, confidence if source else "low", reason, source)


# --- the outside services -------------------------------------------------------------------


def require_local(url: str, what: str) -> str:
    """`url` when it points at this machine, else StopRun."""
    try:
        parts = urlsplit(url)
        local = parts.scheme in ("http", "https") and parts.hostname in (
            "localhost",
            "127.0.0.1",
            "::1",
        )
    except ValueError:
        local = False
    if not local:
        raise StopRun(f"{what} must run on localhost, not {url}")
    return url.rstrip("/")


class Limiter:
    """At least `MIN_INTERVAL_S` between the starts of two requests to one service."""

    def __init__(self, clock: Callable[[], float], sleep: Callable[[float], None]) -> None:
        self._clock = clock
        self._sleep = sleep
        self._last: float | None = None

    def wait(self) -> None:
        if self._last is not None:
            remaining = self._last + MIN_INTERVAL_S - self._clock()
            if remaining > 0:
                self._sleep(remaining)
        self._last = self._clock()


def _client(timeout: float, transport: httpx.BaseTransport | None, *, env: bool) -> httpx.Client:
    return httpx.Client(
        timeout=timeout,
        transport=transport,
        trust_env=env,  # off for localhost, so no proxy sits in between
        cookies=CookieJar(policy=DefaultCookiePolicy(allowed_domains=[])),
        headers={"User-Agent": USER_AGENT},
    )


def _cache_file(folder: Path, key: str) -> Path:
    return folder / f"{hashlib.sha256(key.encode('utf-8')).hexdigest()}.json"


def _read_cache(path: Path, key: str) -> Any:
    try:
        entry = json.loads(path.read_text(encoding="utf-8"))
        return entry["answer"] if entry["request"] == key else None
    except (OSError, ValueError, KeyError, TypeError):
        return None


def _write_cache(path: Path, key: str, answer: Any) -> None:
    write_atomic(path, json.dumps({"request": key, "answer": answer}, ensure_ascii=False))


class Web:
    """SearXNG and the German Wikipedia, each rate-limited, every answer cached on disk."""

    def __init__(
        self,
        cache_dir: Path,
        *,
        searxng_url: str = SEARXNG_URL,
        transport: httpx.BaseTransport | None = None,
        clock: Callable[[], float] = time.monotonic,
        sleep: Callable[[float], None] = time.sleep,
    ) -> None:
        self._searxng = require_local(searxng_url, "SearXNG")
        self._cache = cache_dir
        self._sleep = sleep
        self._search_limit = Limiter(clock, sleep)
        self._wiki_limit = Limiter(clock, sleep)
        self._local = _client(WEB_TIMEOUT_S, transport, env=False)
        self._outside = _client(WEB_TIMEOUT_S, transport, env=True)

    def close(self) -> None:
        self._local.close()
        self._outside.close()

    def _unreachable(self, error: Exception) -> StopRun:
        return StopRun(
            f"SearXNG is not reachable at {self._searxng} ({type(error).__name__}). Start it with "
            "`docker compose -f experiments/tagger/searxng/compose.yml up -d` and run again."
        )

    def search(self, query: str) -> list[Result]:
        """The top results, or [] when the search stays empty (the caller records a gap).

        An empty or refused search is retried after a wait. An empty answer is cached only
        when no engine reported trouble, so a throttled query is asked again on a rerun.
        """
        path = _cache_file(self._cache / "searxng", query)
        cached = _read_cache(path, query)
        if cached is not None:
            return parse_results(cached)
        for wait in (*RETRY_WAITS_S, None):
            self._search_limit.wait()
            try:
                response = self._local.get(
                    f"{self._searxng}/search", params={"q": query, "format": "json"}
                )
            except httpx.ConnectError as error:
                raise self._unreachable(error) from error
            except httpx.TransportError as error:
                if wait is None:
                    raise self._unreachable(error) from error
                self._sleep(wait)
                continue
            status = response.status_code
            if status != 429 and status < 500:
                payload = _search_payload(response)
                results = parse_results(payload)
                if results or (wait is None and not payload.get("unresponsive_engines")):
                    _write_cache(path, query, payload)
                if results:
                    return results
            if wait is not None:
                self._sleep(wait)
        return []

    def lead(self, title: str) -> str | None:
        """The lead section of a German Wikipedia article ("" if none), or None if it failed."""
        path = _cache_file(self._cache / "wikipedia", title)
        cached = _read_cache(path, title)
        if isinstance(cached, str):
            return cached
        self._wiki_limit.wait()
        try:
            response = self._outside.get(
                WIKIPEDIA_API,
                params={
                    "action": "query",
                    "prop": "extracts",
                    "exintro": "1",
                    "explaintext": "1",
                    "redirects": "1",
                    "format": "json",
                    "formatversion": "2",
                    "titles": title,
                },
            )
            response.raise_for_status()
            page = response.json()["query"]["pages"][0]
            extract = str(page.get("extract") or "")[:MAX_LEAD_CHARS]
        except (httpx.HTTPError, ValueError, KeyError, IndexError, TypeError, AttributeError):
            return None  # not cached: a rerun asks again
        _write_cache(path, title, extract)
        return extract


def _search_payload(response: httpx.Response) -> dict[str, Any]:
    if response.status_code == 200:
        with contextlib.suppress(ValueError):
            payload = response.json()
            if isinstance(payload, dict):
                return payload
    raise StopRun(
        f"SearXNG answered HTTP {response.status_code} without JSON results; check that "
        "experiments/tagger/searxng/settings.yml is mounted (it enables the json format)."
    )


# A model is anything that turns (system prompt, user message) into reply text, or None when
# that one call failed. The real one is local Ollama; tests pass a fake.
Model = Callable[[str, str], str | None]


def ollama_model(
    model: str = MODEL,
    *,
    url: str = OLLAMA_URL,
    transport: httpx.BaseTransport | None = None,
) -> Model:
    base = require_local(url, "Ollama")
    client = _client(MODEL_TIMEOUT_S, transport, env=False)

    def call(system: str, user: str) -> str | None:
        body = {
            "model": model,
            "messages": [
                {"role": "system", "content": system},
                {"role": "user", "content": user},
            ],
            "stream": False,
            "think": False,
            "format": reply_schema(),
            "options": {"temperature": 0, "num_ctx": NUM_CTX, "num_predict": NUM_PREDICT},
        }
        try:
            response = client.post(f"{base}/api/chat", json=body)
        except httpx.ConnectError as error:
            raise StopRun(f"Ollama is not reachable at {base}; start it and run again") from error
        except httpx.HTTPError:
            return None
        if response.status_code == 404:
            raise StopRun(f"Ollama has no model {model}; run `ollama pull {model}`")
        if response.status_code != 200:
            return None
        try:
            return str(response.json()["message"]["content"])
        except (ValueError, KeyError, TypeError):
            return None

    return call


# --- the run --------------------------------------------------------------------------------


def lookup(row: dict[str, str], web: Web, model: Model, system: str) -> dict[str, Any]:
    """One series: search, add Wikipedia leads, ask the model. Returns the log line.

    `outcome` is `filled`, `unknown`, `gap` (no search result, so the model isn't asked) or
    `failed` (no usable reply).
    """
    series, channel = row_key(row)
    line: dict[str, Any] = {SERIES: series, CHANNEL: channel}
    found = web.search(query_for(series, channel))
    if not found:
        return {**line, "outcome": "gap"}
    results: list[Result] = []
    leads_failed = 0
    for result in found:
        title = wikipedia_title(result.url)
        if title is not None:
            lead = web.lead(title)
            leads_failed += lead is None
            result = Result(result.title, result.url, result.snippet, lead or "")
        results.append(result)
    line["wikipedia_failed"] = leads_failed
    reply = model(system, render_message(row, results))
    suggestion = None if reply is None else parse_suggestion(reply, len(results))
    if suggestion is None:
        return {**line, "outcome": "failed", "raw": reply}
    url = results[suggestion.source - 1].url if suggestion.source else ""
    return {
        **line,
        "outcome": "unknown" if suggestion.kind == UNKNOWN else "filled",
        KIND: suggestion.kind,
        CONFIDENCE: suggestion.confidence,
        REASON: suggestion.reason,
        SOURCE_URL: url,
    }


def run(
    sheet_path: Path,
    web: Web,
    model: Model,
    *,
    log_path: Path,
    runs_path: Path,
    model_name: str = MODEL,
    limit: int | None = None,
    clock: Callable[[], float] = time.monotonic,
    progress: Callable[[str], None] = lambda _: None,
) -> dict[str, Any]:
    """Fill the empty `kind` cells, one row at a time, each saved before the next.

    The run's counts and time are appended to `runs_path`, also when it stops early.
    """
    system = (PROMPTS / "series_kind.md").read_text(encoding="utf-8")
    rows = read_sheet(sheet_path).rows
    todo = [r for r in rows if not r[KIND].strip() and r[SERIES].strip()]
    todo = todo if limit is None else todo[:limit]
    counts: Counter[str] = Counter()
    started = clock()
    stopped = "interrupted"
    try:
        for number, row in enumerate(todo, start=1):
            row_started = clock()
            line = lookup(row, web, model, system)
            line["seconds"] = round(clock() - row_started, 3)
            line["model"] = model_name
            append_jsonl(log_path, line)
            if line["outcome"] == "filled":
                suggestion = Suggestion(line[KIND], line[CONFIDENCE], line[REASON], 0)
                fill_row(sheet_path, row_key(row), suggestion, line[SOURCE_URL])
            counts[line["outcome"]] += 1
            progress(f"{number}/{len(todo)}: {line['outcome']}")
        stopped = "complete"
    finally:
        report = {
            "model": model_name,
            "prompt_sha256": hashlib.sha256(system.encode()).hexdigest(),
            "rows": len(rows),
            "to_do": len(todo),
            "filled": counts["filled"],
            "unknown": counts["unknown"],
            "gap": counts["gap"],
            "failed": counts["failed"],
            "seconds": round(clock() - started, 1),
            "stopped": stopped,
        }
        append_jsonl(runs_path, report)
    return report


# --- the blind sample and the score ----------------------------------------------------------


def write_sample(sheet_path: Path, out: Path, n: int = SAMPLE_SIZE, seed: int = SAMPLE_SEED) -> int:
    """The blind sheet: n series with an empty `kind`, carrying no suggestion.

    Drawn from the rows the owner hasn't filled by hand: `kind` empty, or filled by the script.
    An existing file is never overwritten, since it holds hand work.
    """
    if out.exists():
        raise StopRun(f"{out} exists; move it away first (it may hold your answers)")
    sheet = read_sheet(sheet_path)
    pool = sorted(
        (
            r
            for r in sheet.rows
            if r[SERIES].strip() and (not r[KIND].strip() or r.get(CONFIDENCE, "").strip())
        ),
        key=row_key,
    )
    chosen = random.Random(seed).sample(pool, min(n, len(pool)))
    blind = [{SERIES: r[SERIES], CHANNEL: r[CHANNEL], TITLES: r[TITLES], KIND: ""} for r in chosen]
    write_sheet(
        out,
        Sheet(list(REQUIRED_COLUMNS), blind, sheet.delimiter, "utf-8-sig", sheet.newline),
    )
    return len(blind)


def score(
    sample: list[dict[str, str]], sheet: list[dict[str, str]], log: list[dict[str, Any]]
) -> dict[str, Any]:
    """Agreement of the model's suggestions (from the log) with the owner's blind kinds.

    The log, not the sheet, so a cell corrected in review doesn't count as the model's answer.
    Each series' latest log line wins.
    """
    latest = {row_key(line): line for line in log}
    levels = {level: {"suggested": 0, "agreed": 0} for level in LEVELS}
    missed: Counter[str] = Counter()
    for number, row in enumerate(sample, start=2):  # the header is line 1
        truth = row[KIND].strip().casefold()
        if truth not in KINDS:
            raise StopRun(f"sample row {number}: `kind` must be one of {', '.join(KINDS)}")
        line = latest.get(row_key(row))
        if line is None or line["outcome"] != "filled":
            missed["not_run" if line is None else line["outcome"]] += 1
            continue
        level = levels[line[CONFIDENCE]]
        level["suggested"] += 1
        level["agreed"] += line[KIND] == truth
    seen = [latest[k] for k in {row_key(r) for r in sheet} if k in latest]
    return {
        "sample": {
            "size": len(sample),
            "by_confidence": {
                name: {**v, "rate": v["agreed"] / v["suggested"] if v["suggested"] else None}
                for name, v in levels.items()
            },
            "without_suggestion": dict(missed),
        },
        "all_series": {
            "rows": len(sheet),
            "looked_up": len(seen),
            "outcomes": dict(Counter(line["outcome"] for line in seen)),
            "filled_by_confidence": dict(
                Counter(line[CONFIDENCE] for line in seen if line["outcome"] == "filled")
            ),
            "lookup_seconds": round(sum(line["seconds"] for line in seen), 1),
        },
    }


# --- command line ----------------------------------------------------------------------------


def main(argv: list[str] | None = None, *, transport: httpx.BaseTransport | None = None) -> int:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--sheet", type=Path, default=DATA_DIR / "series.csv")
    parser.add_argument("--sample-sheet", type=Path, default=DATA_DIR / "series_sample.csv")
    parser.add_argument("--log", type=Path, default=DATA_DIR / "series_suggestions.jsonl")
    sub = parser.add_subparsers(dest="cmd", required=True)
    sub.add_parser("sample", help=f"write the blind sheet of {SAMPLE_SIZE} series")
    fill = sub.add_parser("run", help="fill the empty `kind` cells")
    fill.add_argument("--model", default=MODEL)
    fill.add_argument("--searxng-url", default=SEARXNG_URL)
    fill.add_argument("--ollama-url", default=OLLAMA_URL)
    fill.add_argument("--limit", type=int, default=None, help="only the first N empty rows")
    sub.add_parser("score", help="agreement with the filled blind sheet")
    args = parser.parse_args(argv)
    if args.cmd == "run" and args.limit is not None and args.limit < 0:
        parser.error("--limit must not be negative")

    try:
        if args.cmd == "sample":
            count = write_sample(args.sheet, args.sample_sheet)
            print(
                f"wrote {count} series to {args.sample_sheet}: fill `kind` "
                f"({', '.join(KINDS)}) before you look at any suggestion"
            )
        elif args.cmd == "run":
            model = ollama_model(args.model, url=args.ollama_url, transport=transport)
            web = Web(
                args.sheet.parent / "series_cache",
                searxng_url=args.searxng_url,
                transport=transport,
            )
            with contextlib.closing(web):
                report = run(
                    args.sheet,
                    web,
                    model,
                    log_path=args.log,
                    runs_path=args.log.with_name("series_kind_runs.jsonl"),
                    model_name=args.model,
                    limit=args.limit,
                    progress=print,
                )
            print(json.dumps(report, indent=2))
        else:
            report = score(
                read_sheet(args.sample_sheet).rows,
                read_sheet(args.sheet).rows,
                read_jsonl(args.log),
            )
            print(json.dumps(report, indent=2))
    except StopRun as stop:
        print(stop, file=sys.stderr)
        return 1
    return 0


if __name__ == "__main__":
    sys.exit(main())
