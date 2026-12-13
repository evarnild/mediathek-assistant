"""The `mediathek` command: wiring and presentation only."""

import argparse
import json
import sys
import time
from datetime import date

from pydantic import ValidationError
from pydantic_core import ErrorDetails

from mediathek import baseline, graph, nodes, synthesis
from mediathek.answering import BUDGET_MARK, reading_list
from mediathek.api import MediathekClient
from mediathek.config import Settings, load_settings
from mediathek.search import (
    Hit,
    MediathekError,
    SearchQuery,
    SearchResult,
    format_duration,
)
from mediathek.state import Answer, CondensedHit, GraphState, Item, Quote
from mediathek.subtitles import Cue, SubtitlesUnavailable, format_timestamp
from mediathek.tracing import tracing_enabled

HONESTY_LINE = "Prototype on public film-list data (MediathekViewWeb); not a ZDF system."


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


def _describe_all(error: ValidationError) -> str:
    return "; ".join(_describe(item) for item in error.errors())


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


def _hit_line(hit: Hit) -> str:
    fields = (
        hit.broadcast_at.strftime("%Y-%m-%d"),
        _clean(hit.channel),
        format_duration(hit.duration_s),
        _clean(hit.title),
        _clean(hit.url_website),
    )
    return "  ".join(fields)


def _summary(result: SearchResult) -> str:
    line = f"{len(result.hits)} hits ({'cached' if result.from_cache else 'fetched'})"
    if result.skipped:
        line += f", {result.skipped} skipped"
    if result.other_channel:
        line += f", {result.other_channel} on other channels"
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
        parser.error(_describe_all(error))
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
    return f"[{format_timestamp(cue.start_s)}] {_clean(cue.text)}"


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


def _quote_line(quote: Quote, *, with_title: bool = False) -> str:
    title = f"{_clean(quote.title)} " if with_title else ""
    return f'[{format_timestamp(quote.start_s)}] {title}"{_clean(quote.text)}"'


def _item_lines(item: Item, quotes: list[Quote]) -> list[str]:
    fields = (
        item.broadcast_at.strftime("%Y-%m-%d"),
        _clean(item.channel),
        format_duration(item.duration_s),
        f"{_clean(item.title)} — {_clean(item.summary)}",
    )
    lines = ["- " + "  ".join(fields), f"  {_clean(item.url)}"]
    return lines + [f"  {_quote_line(q)}" for q in quotes]


def _stats_line(stats: baseline.RunStats) -> str:
    return (
        f"{_clean(stats.model)}: {stats.model_calls} model calls, {stats.tool_calls} tool calls, "
        f"{stats.input_tokens}+{stats.output_tokens} tokens, {stats.latency_s:.1f} s"
    )


def _answer_body(answer: Answer) -> list[str]:
    """Groups, quotes, open questions and the complete/partial line: the layout `ask` and
    `research` share (§15 I5), so the two can be compared on one output."""
    lines: list[str] = []
    listed = {item.hit_id for group in answer.groups for item in group.items}
    for group in answer.groups:
        lines.append(f"## {_clean(group.label)}")
        for item in group.items:
            quotes = [q for q in answer.quotes if q.hit_id == item.hit_id]
            lines.extend(_item_lines(item, quotes))
    loose = [q for q in answer.quotes if q.hit_id not in listed]
    if loose:
        lines.append("Other quotes:")
        for quote in loose:
            lines.append(f"- {_quote_line(quote, with_title=True)}")
            lines.append(f"  {_clean(quote.url)}")
    if answer.open_questions:
        lines.append("Open questions:")
        lines.extend(f"- {_clean(q)}" for q in answer.open_questions)
    lines.append("complete" if answer.complete else f"partial: {_clean(answer.stop_reason or '')}")
    return lines


def _answer_tail(answer: Answer, stats_line: str) -> list[str]:
    lines = [stats_line]
    if answer.unsupported > 0:
        lines.append(f"{answer.unsupported} unsupported claims dropped")
    return [*lines, HONESTY_LINE]


def _answer_lines(run: baseline.BaselineRun) -> list[str]:
    answer = run.answer
    return [
        _clean(answer.question),
        *_answer_body(answer),
        *_answer_tail(answer, _stats_line(run.stats)),
    ]


def _cleaned(value: object) -> object:
    """The same cleaning for every text in a JSON structure."""
    if isinstance(value, str):
        return _clean(value)
    if isinstance(value, list):
        return [_cleaned(v) for v in value]
    if isinstance(value, dict):
        return {k: _cleaned(v) for k, v in value.items()}
    return value


def _ask_failed(reason: str, stats: baseline.RunStats | None = None) -> int:
    print(f"ask failed: {_clean(reason)}", file=sys.stderr)
    if stats is not None:
        print(_stats_line(stats), file=sys.stderr)
    return 1


def _ask(args: argparse.Namespace) -> int:
    try:
        settings = load_settings()
    except ValidationError as error:
        return _ask_failed("invalid setting " + _describe_all(error))
    try:
        model = baseline.make_model(settings, args.model)  # a missing key stops here, no request
        with _make_client(settings) as client:
            run = baseline.run_baseline(args.question, settings, client, model)
    except baseline.BaselineError as error:
        return _ask_failed(str(error), error.stats)
    except MediathekError as error:
        return _ask_failed(str(error))
    if args.json:
        data = {"answer": run.answer.model_dump(mode="json"), "stats": run.stats.model_dump()}
        print(json.dumps(_cleaned(data), ensure_ascii=False))
    else:
        print(chr(10).join(_answer_lines(run)))
    return 0


def _today() -> date:
    """The one place the CLI reads the clock for the planner, so tests can fix the date."""
    return date.today()


def _plan_stats(state: GraphState, model: str, latency_s: float) -> dict[str, object]:
    return {
        "model": model,
        "model_calls": state.tally.model_calls,
        "input_tokens": state.tally.input_tokens,
        "output_tokens": state.tally.output_tokens,
        "latency_s": round(latency_s, 1),
    }


def _plan_stats_line(stats: dict[str, object]) -> str:
    return (
        f"{_clean(str(stats['model']))}: {stats['model_calls']} model calls, "
        f"{stats['input_tokens']}+{stats['output_tokens']} tokens, {stats['latency_s']:.1f} s"
    )


def _brief_lines(state: GraphState) -> list[str]:
    """The question and the numbered briefs: the block `plan` and `research` share."""
    lines = [_clean(state.question)]
    for number, brief in enumerate(state.plan, start=1):
        channel = brief.channel if brief.channel is not None else "any"
        since = brief.since.isoformat() if brief.since is not None else "any"
        lines += [
            f"{number}. {_clean(brief.goal)}",
            f"   de: {_clean(brief.terms_de)}",
            f"   en: {_clean(brief.terms_en)}",
            f"   channel: {_clean(channel)}",
            f"   since: {since}",
            f"   expect: {_clean(brief.expected)}",
        ]
    return lines


def _gap_lines(state: GraphState) -> list[str]:
    return ["Gaps:", *(f"- {_clean(gap)}" for gap in state.plan_gaps)] if state.plan_gaps else []


def _plan_lines(state: GraphState, stats: dict[str, object]) -> list[str]:
    return [*_brief_lines(state), *_gap_lines(state), _plan_stats_line(stats), HONESTY_LINE]


def _plan_failed(reason: str, stats: dict[str, object] | None = None) -> int:
    print(f"plan failed: {_clean(reason)}", file=sys.stderr)
    if stats is not None:
        print(_plan_stats_line(stats), file=sys.stderr)
    return 1


def _plan(args: argparse.Namespace) -> int:
    try:
        settings = load_settings()
    except ValidationError as error:
        return _plan_failed("invalid setting " + _describe_all(error))
    try:
        model = nodes.planner_model(settings)  # a missing key stops here, no request
    except baseline.BaselineError as error:
        return _plan_failed(str(error))
    name = str(getattr(model, "model", None) or settings.model_strong)
    started = time.monotonic()
    try:
        state = graph.run_graph(args.question, settings, model, today=_today())
    except ValidationError as error:  # the question is checked by GraphState: empty or too long
        return _plan_failed(_describe_all(error))
    stats = _plan_stats(state, name, time.monotonic() - started)
    if not state.plan:
        return _plan_failed("; ".join(state.plan_gaps), stats)
    if args.json:
        data = {
            "plan": [brief.model_dump(mode="json") for brief in state.plan],
            "gaps": list(state.plan_gaps),
            "stats": stats,
        }
        print(json.dumps(_cleaned(data), ensure_ascii=False))
    else:
        print(chr(10).join(_plan_lines(state, stats)))
    return 0


def _worker_hit_lines(hit: CondensedHit) -> list[str]:
    fields = (
        hit.broadcast_at.strftime("%Y-%m-%d"),
        _clean(hit.channel),
        format_duration(hit.duration_s),
        _clean(hit.title),
        _clean(hit.url),
    )
    return [" | ".join(fields), f"    {_clean(hit.why)}"]


def _worker_lines(state: GraphState) -> list[str]:
    lines: list[str] = []
    for result in state.worker_results:
        goal = state.plan[result.brief - 1].goal
        lines += [f"Worker {result.brief}: {_clean(goal)}", f"confidence: {result.confidence}"]
        for hit in result.hits:
            lines += _worker_hit_lines(hit)
        lines.extend(f"- {_clean(gap)}" for gap in result.gaps)
    return lines


def _subtitle_reads(state: GraphState, settings: Settings) -> int:
    """Readers that fetched: those dispatched less those stopped by the budget before a fetch."""
    sent = len(reading_list(state.worker_results, settings.reader_hits))
    return sent - sum(BUDGET_MARK in text for _, text in state.reader_gaps)


def _research_stats(state: GraphState, settings: Settings, latency_s: float) -> dict[str, object]:
    return {
        "model_calls": state.tally.model_calls,
        "input_tokens": state.tally.input_tokens,
        "output_tokens": state.tally.output_tokens,
        "searches": sum(result.searches for result in state.worker_results),
        "subtitle_reads": _subtitle_reads(state, settings),
        "latency_s": round(latency_s, 1),
    }


def _research_stats_line(stats: dict[str, object]) -> str:
    return (
        f"{stats['model_calls']} model calls, {stats['input_tokens']}+{stats['output_tokens']} "
        f"tokens, {stats['searches']} searches, {stats['subtitle_reads']} subtitle reads, "
        f"{stats['latency_s']:.1f} s"
    )


def _research_failed(reason: str, stats: dict[str, object] | None = None) -> int:
    print(f"research failed: {_clean(reason)}", file=sys.stderr)
    if stats is not None:
        print(_research_stats_line(stats), file=sys.stderr)
    return 1


def _research(args: argparse.Namespace) -> int:
    try:
        settings = load_settings()
    except ValidationError as error:
        return _research_failed("invalid setting " + _describe_all(error))
    try:  # a missing key stops here, before any request
        planner, worker = nodes.planner_model(settings), nodes.worker_model(settings)
        reader = synthesis.reader_model(settings)
        synthesiser = synthesis.synthesiser_model(settings)
    except baseline.BaselineError as error:
        return _research_failed(str(error))
    started = time.monotonic()
    try:
        with _make_client(settings) as client:
            state = graph.run_graph(
                args.question,
                settings,
                planner,
                today=_today(),
                workers=(worker, client),
                reader=reader,
                synthesiser=synthesiser,
            )
    except ValidationError as error:  # the question is checked by GraphState
        return _research_failed(_describe_all(error))
    stats = _research_stats(state, settings, time.monotonic() - started)
    if not state.plan:
        return _research_failed("; ".join(state.plan_gaps), stats)
    if args.json:
        data = {
            "plan": [brief.model_dump(mode="json") for brief in state.plan],
            "workers": [result.model_dump(mode="json") for result in state.worker_results],
            "gaps": list(state.plan_gaps),
            "reader_gaps": [text for _, text in state.reader_gaps],
            "answer": state.answer.model_dump(mode="json") if state.answer else None,
            "stats": stats,
        }
        print(json.dumps(_cleaned(data), ensure_ascii=False))
    else:
        lines = [*_brief_lines(state), *_worker_lines(state), *_gap_lines(state)]
        if state.reader_gaps:
            lines.append("Reader gaps:")
            lines.extend(f"- {_clean(text)}" for _, text in state.reader_gaps)
        stats_line = _research_stats_line(stats)
        if state.answer is None:
            lines.extend([stats_line, HONESTY_LINE])
        else:
            lines.extend(["Answer:", *_answer_body(state.answer)])
            lines.extend(_answer_tail(state.answer, stats_line))
        print(chr(10).join(lines))
    return 0


def main(argv: list[str] | None = None) -> int:
    # Redirected output is cp1252 on Windows; titles, subtitles and model prose are not.
    for stream in (sys.stdout, sys.stderr):
        reconfigure = getattr(stream, "reconfigure", None)
        if reconfigure is not None:
            reconfigure(encoding="utf-8")
    parser = argparse.ArgumentParser(prog="mediathek")
    commands = parser.add_subparsers(dest="command", required=True)
    ask = commands.add_parser(
        "ask", help="answer a research question with the single-agent baseline (calls a model)"
    )
    ask.add_argument("question")
    ask.add_argument(
        "--model", choices=("strong", "cheap"), default="strong", help="which configured model"
    )
    ask.add_argument("--json", action="store_true", help="print one JSON object, not text")
    plan = commands.add_parser(
        "plan", help="show the search briefs the planner makes of a question (calls a model)"
    )
    plan.add_argument("question")
    plan.add_argument("--json", action="store_true", help="print one JSON object, not text")
    research = commands.add_parser(
        "research",
        help="plan a question, search, read subtitles and answer with sources (calls models)",
    )
    research.add_argument("question")
    research.add_argument("--json", action="store_true", help="print one JSON object, not text")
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
        return _ask(args)
    if args.command == "plan":
        return _plan(args)
    if args.command == "research":
        return _research(args)
    if args.command == "search":
        return _search(args, parser)
    if args.command == "subtitles":
        return _subtitles(args)
    return _config()


if __name__ == "__main__":
    sys.exit(main())
