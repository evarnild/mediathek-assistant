"""The `mediathek` command: wiring and presentation only."""

import argparse
import sys
from datetime import date

from pydantic import ValidationError
from pydantic_core import ErrorDetails

from mediathek.api import MediathekClient
from mediathek.config import Settings, load_settings
from mediathek.search import Hit, MediathekError, SearchQuery, SearchResult
from mediathek.subtitles import Cue, SubtitlesUnavailable
from mediathek.tracing import tracing_enabled

NOT_IMPLEMENTED = "not implemented yet: the assistant arrives with the later intents"


def _show_settings(settings: Settings) -> None:
    for name in Settings.model_fields:
        value = getattr(settings, name)
        if name.endswith(("_key",)):
            print(f"{name}: {'set' if value is not None else 'unset'}")
        else:
            print(f"{name}: {value}")
    print(f"tracing: {'on' if tracing_enabled(settings) else 'off'}")


def _describe(item: ErrorDetails) -> str:
    field = ".".join(str(part) for part in item["loc"])
    return f"{field}: {item['msg']}"


def _report_invalid_settings(error: ValidationError) -> None:
    for item in error.errors():
        print(f"invalid setting {_describe(item)}", file=sys.stderr)


def _settings() -> Settings | None:
    """The loaded settings, or None after reporting why they are invalid."""
    try:
        return load_settings()
    except ValidationError as error:
        _report_invalid_settings(error)
        return None


def _config() -> int:
    settings = _settings()
    if settings is None:
        return 1
    _show_settings(settings)
    return 0


def _clean(text: str) -> str:
    """Make service text safe to print: whitespace becomes a space, control characters go.

    Titles and URLs come from the service and are untrusted; ESC and the C1 controls
    (0x80-0x9f) could otherwise drive the terminal.
    """
    spaced = text.replace(chr(13), " ").replace(chr(10), " ").replace(chr(9), " ")
    return "".join(c for c in spaced if not (ord(c) < 32 or 127 <= ord(c) <= 159))


def _duration(hit: Hit) -> str:
    if hit.duration_s is None:
        return "--:--"
    minutes, seconds = divmod(max(hit.duration_s, 0), 60)
    return f"{minutes:02d}:{seconds:02d}"


def _hit_line(hit: Hit) -> str:
    fields = (
        hit.broadcast_at.strftime("%Y-%m-%d"),
        _clean(hit.channel),
        _duration(hit),
        _clean(hit.title),
        _clean(hit.url_website),
    )
    return "  ".join(fields)


def _summary(result: SearchResult) -> str:
    line = f"{len(result.hits)} hits ({'cached' if result.from_cache else 'fetched'})"
    if result.skipped:
        line += f", {result.skipped} skipped"
    if result.filtered_out and result.query.since is not None:
        line += f", {result.filtered_out} before {result.query.since.isoformat()}"
    return line


def _make_client(settings: Settings) -> MediathekClient:
    """The one place the CLI builds a client, so tests can swap in a mock transport."""
    return MediathekClient(settings)


def _search(args: argparse.Namespace, parser: argparse.ArgumentParser) -> int:
    settings = _settings()
    if settings is None:
        return 1
    options = {} if args.size is None else {"size": args.size}  # the default lives in SearchQuery
    try:
        query = SearchQuery(terms=args.terms, channel=args.channel, since=args.since, **options)
    except ValidationError as error:
        parser.error("; ".join(_describe(item) for item in error.errors()))
    try:
        with _make_client(settings) as client:
            result = client.search(query, refresh=args.refresh)
    except MediathekError as error:
        print(f"search failed: {_clean(str(error))}", file=sys.stderr)
        return 1
    for hit in result.hits:
        print(_hit_line(hit))
    print(_summary(result))
    return 0


def _cue_line(cue: Cue) -> str:
    hours, rest = divmod(int(cue.start_s), 3600)  # the start time, rounded down
    minutes, seconds = divmod(rest, 60)
    return f"[{hours:02d}:{minutes:02d}:{seconds:02d}] {_clean(cue.text)}"


def _subtitles(args: argparse.Namespace) -> int:
    settings = _settings()
    if settings is None:
        return 1
    try:
        with _make_client(settings) as client:
            result = client.subtitles(args.url, refresh=args.refresh)
    except SubtitlesUnavailable:
        print(f"no subtitles: {_clean(args.url)}", file=sys.stderr)
        return 1
    except MediathekError as error:
        print(f"subtitles failed: {_clean(str(error))}", file=sys.stderr)
        return 1
    for cue in result.cues:
        print(_cue_line(cue))
    line = f"{len(result.cues)} cues ({'cached' if result.from_cache else 'fetched'})"
    if result.dropped:
        line += f", {result.dropped} dropped"
    print(line)
    return 0


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(prog="mediathek")
    commands = parser.add_subparsers(dest="command", required=True)
    ask = commands.add_parser("ask", help="answer a research question (not implemented yet)")
    ask.add_argument("question")
    search = commands.add_parser("search", help="search MediathekViewWeb (cached, rate limited)")
    search.add_argument("terms")
    search.add_argument("--channel")
    search.add_argument("--since", type=date.fromisoformat, metavar="YYYY-MM-DD")
    search.add_argument("--size", type=int)
    search.add_argument("--refresh", action="store_true", help="ignore the cache and fetch again")
    subtitles = commands.add_parser(
        "subtitles", help="show a subtitle file's cues with timestamps (cached, rate limited)"
    )
    subtitles.add_argument("url")
    subtitles.add_argument(
        "--refresh", action="store_true", help="ignore the cache and fetch again"
    )
    commands.add_parser("config", help="show the effective settings")
    args = parser.parse_args(argv)
    if args.command == "ask":
        print(NOT_IMPLEMENTED, file=sys.stderr)
        return 2
    if args.command == "search":
        return _search(args, parser)
    if args.command == "subtitles":
        return _subtitles(args)
    return _config()


if __name__ == "__main__":
    sys.exit(main())
