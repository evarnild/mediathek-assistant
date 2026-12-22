import copy
import io
import json
import re
import sys
from datetime import UTC, datetime
from typing import Any, Self

import httpx
import pytest
from langchain_core.callbacks import BaseCallbackHandler

from fakes import FakeChatModel, KeyedChatModel, reply, scripted
from harness import SUBTITLES, MockClientFactory, fixture_response
from mediathek import graph
from mediathek.api import MediathekClient, RequestFailed
from mediathek.baseline import BaselineError, BaselineRun
from mediathek.cli import HONESTY_LINE, main
from mediathek.config import Settings
from mediathek.run_stats import PlanStats, RunStats
from mediathek.search import Hit, MediathekError, SearchQuery, SearchResult
from mediathek.state import Answer, GraphState
from mediathek.subtitles import Cue, SubtitleError, Subtitles, SubtitlesUnavailable

SENTINEL = "sk-sentinel-0123456789"


def test_config_shows_the_planner_settings(capsys: pytest.CaptureFixture[str]) -> None:
    assert main(["config"]) == 0
    out = capsys.readouterr().out
    assert "planner_max_output_tokens: 2048" in out
    assert "worker_search_size: 25" in out
    assert "worker_max_output_tokens: 1024" in out
    assert "planner_channels: ('ARD', 'ZDF', '3Sat'" in out


def test_config_output(capsys: pytest.CaptureFixture[str], monkeypatch: pytest.MonkeyPatch) -> None:
    assert main(["config"]) == 0
    out = capsys.readouterr().out
    assert "tracing: off" in out
    assert "anthropic_api_key: unset" in out
    assert "max_workers: 5" in out
    assert "model_prices: {'claude-sonnet-5-5': (2.0, 10.0), 'claude-haiku-5-5': (0.1, 0.5)}" in out
    monkeypatch.setenv("ANTHROPIC_API_KEY", SENTINEL)
    assert main(["config"]) == 0
    captured = capsys.readouterr()
    assert "anthropic_api_key: set" in captured.out
    assert SENTINEL not in captured.out + captured.err


def test_config_tracing_on(
    capsys: pytest.CaptureFixture[str], monkeypatch: pytest.MonkeyPatch
) -> None:
    monkeypatch.setenv("LANGFUSE_PUBLIC_KEY", SENTINEL)
    monkeypatch.setenv("LANGFUSE_SECRET_KEY", SENTINEL)
    assert main(["config"]) == 0
    captured = capsys.readouterr()
    assert "tracing: on" in captured.out
    assert "langfuse_public_key: set" in captured.out
    assert SENTINEL not in captured.out + captured.err


def test_config_invalid(
    capsys: pytest.CaptureFixture[str], monkeypatch: pytest.MonkeyPatch
) -> None:
    monkeypatch.setenv("MEDIATHEK_MAX_WORKERS", "9")
    assert main(["config"]) == 1
    err = capsys.readouterr().err
    assert "max_workers" in err
    assert "Traceback" not in err


def test_no_command_is_usage_error(capsys: pytest.CaptureFixture[str]) -> None:
    with pytest.raises(SystemExit) as info:
        main([])
    assert info.value.code == 2
    assert capsys.readouterr().out == ""


# -- mediathek search ---------------------------------------------------------------

HITS = fixture_response("hits_hitzewelle_zdf.json")
FIRST_LINE = (
    "2026-12-06  ZDF-tivi  10:53  Versumpft (S01/E17)  "
    "https://www.zdf.de/video/animation/zogg-104/folge17-versumpft-100"
)


@pytest.fixture
def served(mock_client: MockClientFactory, monkeypatch: pytest.MonkeyPatch) -> Any:
    """Make the CLI use a client on a mock transport that answers with `payload`."""

    def serve(payload: dict[str, Any], status: int = 200) -> list[httpx.Request]:
        requests: list[httpx.Request] = []

        def handler(request: httpx.Request) -> httpx.Response:
            requests.append(request)
            return httpx.Response(status, json=payload)

        # The CLI closes its client after each command, so every command gets a fresh one
        # on the same cache folder.
        monkeypatch.setattr(
            "mediathek.cli._make_client", lambda settings: mock_client(handler).client
        )
        return requests

    return serve


def test_make_client_passes_the_loaded_settings(monkeypatch: pytest.MonkeyPatch) -> None:
    """The CLI hands `load_settings()`'s object to the client; no real client is built."""
    from mediathek.cli import _make_client

    received: list[Settings] = []

    class Recorder:
        def __init__(self, settings: Settings) -> None:
            received.append(settings)

    monkeypatch.setattr("mediathek.cli.MediathekClient", Recorder)
    settings = Settings(user_agent="loaded-settings-sentinel/1")
    assert isinstance(_make_client(settings), Recorder)
    assert len(received) == 1
    assert received[0] is settings


def test_search_builds_its_client_from_the_loaded_settings(
    monkeypatch: pytest.MonkeyPatch, capsys: pytest.CaptureFixture[str]
) -> None:
    monkeypatch.setenv("MEDIATHEK_USER_AGENT", "from-the-environment/2")
    received: list[Settings] = []

    def make(settings: Settings) -> MediathekClient:
        received.append(settings)
        return MediathekClient(
            settings, transport=httpx.MockTransport(lambda r: httpx.Response(200, json=HITS))
        )

    monkeypatch.setattr("mediathek.cli._make_client", make)
    assert main(["search", "hitzewelle"]) == 0
    assert [s.user_agent for s in received] == ["from-the-environment/2"]


def test_search_prints_hits_and_summary(served: Any, capsys: pytest.CaptureFixture[str]) -> None:
    requests = served(HITS)
    assert main(["search", "hitzewelle", "--channel", "zdf", "--size", "3"]) == 0
    out = capsys.readouterr()
    lines = out.out.splitlines()
    assert lines[0].startswith("2026-09-27  ZDF  43:06  Hitzewelle (S07/E05)  https://")
    assert lines[-1] == "2 hits (fetched), 1 on other channels"
    assert len(lines) == 3
    assert out.err == ""
    body = json.loads(requests[0].content)
    assert body["queries"][1] == {"fields": ["channel"], "query": "zdf"}
    assert body["size"] == 3


def test_search_second_run_is_cached_and_refresh_refetches(
    served: Any, capsys: pytest.CaptureFixture[str]
) -> None:
    requests = served(HITS)
    main(["search", "hitzewelle"])
    capsys.readouterr()
    assert main(["search", "hitzewelle"]) == 0
    assert capsys.readouterr().out.splitlines()[-1] == "3 hits (cached)"
    assert len(requests) == 1
    assert main(["search", "hitzewelle", "--refresh"]) == 0
    assert capsys.readouterr().out.splitlines()[-1] == "3 hits (fetched)"
    assert len(requests) == 2


def test_search_since_reports_dropped(served: Any, capsys: pytest.CaptureFixture[str]) -> None:
    served(HITS)
    assert main(["search", "hitzewelle", "--since", "2026-12-06"]) == 0
    lines = capsys.readouterr().out.splitlines()
    assert lines == [FIRST_LINE, "1 hits (fetched), 2 before 2026-12-06"]


def test_search_since_with_nothing_dropped_has_no_before_note(
    served: Any, capsys: pytest.CaptureFixture[str]
) -> None:
    served(HITS)
    assert main(["search", "hitzewelle", "--since", "2026-01-01"]) == 0
    assert capsys.readouterr().out.splitlines()[-1] == "3 hits (fetched)"


def test_search_size_defaults_to_the_query_default(served: Any) -> None:
    requests = served(HITS)
    assert main(["search", "hitzewelle"]) == 0
    assert json.loads(requests[0].content)["size"] == 25


def test_search_reports_skipped(served: Any, capsys: pytest.CaptureFixture[str]) -> None:
    served(fixture_response("incomplete_hit.json"))
    assert main(["search", "hitze"]) == 0
    lines = capsys.readouterr().out.splitlines()
    assert lines == [
        "2026-09-27  ZDF  10:00  Hitze im Test  https://example.org/video/1",
        "1 hits (fetched), 1 skipped",
    ]


def test_search_no_hits_is_success(served: Any, capsys: pytest.CaptureFixture[str]) -> None:
    served(fixture_response("empty_no_match.json"))
    assert main(["search", "xqzvnomatchzzq"]) == 0
    assert capsys.readouterr().out == "0 hits (fetched)\n"


def test_search_unknown_duration(served: Any, capsys: pytest.CaptureFixture[str]) -> None:
    payload = copy.deepcopy(HITS)
    del payload["result"]["results"][0]["duration"]
    served(payload)
    main(["search", "hitzewelle"])
    assert capsys.readouterr().out.splitlines()[0].split("  ")[2] == "--:--"


def test_search_strips_terminal_controls(served: Any, capsys: pytest.CaptureFixture[str]) -> None:
    payload = copy.deepcopy(HITS)
    hit = payload["result"]["results"][0]
    hit["title"] = "A\x1b[2JB\x9bC\x07D\x7fE\nF\tG"
    hit["channel"] = "ZD\x1bF"
    hit["url_website"] = "https://example.org/\x1b]0;pwn\x07x"
    served(payload)
    assert main(["search", "hitzewelle"]) == 0
    out = capsys.readouterr().out
    assert not any((ord(c) < 32 and c != "\n") or 127 <= ord(c) <= 159 for c in out)
    first = out.splitlines()[0]
    assert first == ("2026-12-06  ZDF  10:53  A[2JBCDE F G  https://example.org/]0;pwnx")
    assert len(out.splitlines()) == 4


def test_search_mediathek_error_exits_1(served: Any, capsys: pytest.CaptureFixture[str]) -> None:
    served({}, status=404)
    assert main(["search", "hitzewelle"]) == 1
    out = capsys.readouterr()
    assert out.out == ""
    assert out.err.startswith("search failed: ")
    assert "404" in out.err
    assert "Traceback" not in out.err
    assert len(out.err.splitlines()) == 1


def test_search_service_error_message_is_cleaned(
    served: Any, capsys: pytest.CaptureFixture[str]
) -> None:
    served({"err": ["bad \x1b[2J query"], "result": None})
    assert main(["search", "hitzewelle"]) == 1
    err = capsys.readouterr().err
    assert err == "search failed: bad [2J query\n"


def test_search_bad_since_is_usage_error(served: Any, capsys: pytest.CaptureFixture[str]) -> None:
    requests = served(HITS)
    with pytest.raises(SystemExit) as info:
        main(["search", "x", "--since", "yesterday"])
    assert info.value.code == 2
    assert "--since" in capsys.readouterr().err
    assert len(requests) == 0


@pytest.mark.parametrize(
    ("argv", "field"),
    [(["  "], "terms"), (["x", "--size", "0"], "size"), (["x", "--size", "51"], "size")],
)
def test_search_invalid_query_is_usage_error(
    served: Any, capsys: pytest.CaptureFixture[str], argv: list[str], field: str
) -> None:
    requests = served(HITS)
    with pytest.raises(SystemExit) as info:
        main(["search", *argv])
    assert info.value.code == 2
    assert field in capsys.readouterr().err
    assert len(requests) == 0


def test_search_invalid_settings_exits_1(
    served: Any,
    capsys: pytest.CaptureFixture[str],
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    requests = served(HITS)
    monkeypatch.setenv("MEDIATHEK_API_MIN_INTERVAL_S", "0.5")
    assert main(["search", "x"]) == 1
    err = capsys.readouterr().err
    assert "api_min_interval_s" in err
    assert "Traceback" not in err
    assert len(requests) == 0


def test_search_without_terms_is_usage_error(capsys: pytest.CaptureFixture[str]) -> None:
    with pytest.raises(SystemExit) as info:
        main(["search"])
    assert info.value.code == 2


# -- mediathek subtitles ------------------------------------------------------------

SUBTITLE_URL = "https://utstreaming.example/mtt/F1055451_hoh_deu.xml"
SAMPLE = (SUBTITLES / "zdf_ebu_tt_d.xml").read_bytes()


@pytest.fixture
def served_ttml(mock_client: MockClientFactory, monkeypatch: pytest.MonkeyPatch) -> Any:
    def serve(body: bytes, status: int = 200) -> list[httpx.Request]:
        requests: list[httpx.Request] = []

        def handler(request: httpx.Request) -> httpx.Response:
            requests.append(request)
            return httpx.Response(status, content=body)

        monkeypatch.setattr(
            "mediathek.cli._make_client", lambda settings: mock_client(handler).client
        )
        return requests

    return serve


def ttml(*paragraphs: str) -> bytes:
    body = "".join(paragraphs)
    return f'<tt xmlns="http://www.w3.org/ns/ttml"><body><div>{body}</div></body></tt>'.encode()


class FakeClient:
    """Stands in for a client whose answer XML could not carry (ESC is not valid XML 1.0)."""

    def __init__(self, result: Subtitles | Exception) -> None:
        self.result = result

    def __enter__(self) -> Self:
        return self

    def __exit__(self, *exc: object) -> None:
        return None

    def subtitles(self, url: str, *, refresh: bool = False) -> Subtitles:
        if isinstance(self.result, Exception):
            raise self.result
        return self.result


def fake(monkeypatch: pytest.MonkeyPatch, result: Subtitles | Exception) -> None:
    client = FakeClient(result)
    monkeypatch.setattr("mediathek.cli._make_client", lambda settings: client)


def test_subtitles_prints_lines_and_summary(
    served_ttml: Any, capsys: pytest.CaptureFixture[str]
) -> None:
    requests = served_ttml(SAMPLE)
    assert main(["subtitles", SUBTITLE_URL]) == 0
    out = capsys.readouterr()
    lines = out.out.splitlines()
    assert lines[0] == "[00:00:00] * Abenteuerliche Musik *"
    assert lines[1] == "[00:00:05] Wu-hu-huu!"
    assert lines[-1] == "20 cues (fetched)"
    assert len(lines) == 21
    assert out.err == ""
    assert len(requests) == 1


def test_subtitles_second_run_is_cached_and_refresh_refetches(
    served_ttml: Any, capsys: pytest.CaptureFixture[str]
) -> None:
    requests = served_ttml(SAMPLE)
    main(["subtitles", SUBTITLE_URL])
    capsys.readouterr()
    assert main(["subtitles", SUBTITLE_URL]) == 0
    assert capsys.readouterr().out.splitlines()[-1] == "20 cues (cached)"
    assert len(requests) == 1
    assert main(["subtitles", SUBTITLE_URL, "--refresh"]) == 0
    assert capsys.readouterr().out.splitlines()[-1] == "20 cues (fetched)"
    assert len(requests) == 2


def test_subtitles_start_time_rounds_down_and_counts_hours(
    served_ttml: Any, capsys: pytest.CaptureFixture[str]
) -> None:
    served_ttml(
        ttml(
            '<p begin="59.9s" end="61s">a</p>',
            '<p begin="01:02:03.9" end="02:00:00">b</p>',
            '<p begin="100h" end="101h">c</p>',
        )
    )
    assert main(["subtitles", SUBTITLE_URL]) == 0
    assert capsys.readouterr().out.splitlines()[:3] == [
        "[00:00:59] a",
        "[01:02:03] b",
        "[100:00:00] c",
    ]


def test_subtitles_summary_reports_dropped(
    served_ttml: Any, capsys: pytest.CaptureFixture[str]
) -> None:
    served_ttml(ttml('<p begin="5s" end="1s">bad</p>', '<p begin="1s" end="2s">ok</p>'))
    assert main(["subtitles", SUBTITLE_URL]) == 0
    assert capsys.readouterr().out.splitlines() == ["[00:00:01] ok", "1 cues (fetched), 1 dropped"]


def test_subtitles_zero_cues_is_success(
    served_ttml: Any, capsys: pytest.CaptureFixture[str]
) -> None:
    served_ttml(ttml())
    assert main(["subtitles", SUBTITLE_URL]) == 0
    assert capsys.readouterr().out == "0 cues (fetched)\n"


def test_subtitles_text_is_cleaned(
    monkeypatch: pytest.MonkeyPatch, capsys: pytest.CaptureFixture[str]
) -> None:
    cue = Cue(start_s=0.0, end_s=1.0, text="Hi\x1b[2J there\x9b31m\x07!")
    fake(monkeypatch, Subtitles(url=SUBTITLE_URL, cues=(cue,), dropped=0, from_cache=True))
    assert main(["subtitles", SUBTITLE_URL]) == 0
    out = capsys.readouterr().out
    assert out.splitlines()[0] == "[00:00:00] Hi[2J there31m!"
    assert not {"\x1b", "\x9b", "\x07"} & set(out)


def test_subtitles_c1_controls_in_xml_are_cleaned(
    served_ttml: Any, capsys: pytest.CaptureFixture[str]
) -> None:
    served_ttml(ttml('<p begin="0s" end="1s">a&#x9b;31mb</p>'))
    assert main(["subtitles", SUBTITLE_URL]) == 0
    assert capsys.readouterr().out.splitlines()[0] == "[00:00:00] a31mb"


def test_subtitles_unavailable_exits_1(
    served_ttml: Any, capsys: pytest.CaptureFixture[str]
) -> None:
    served_ttml(b"", 404)
    assert main(["subtitles", SUBTITLE_URL]) == 1
    out = capsys.readouterr()
    assert out.out == ""
    assert out.err == f"no subtitles: {SUBTITLE_URL}\n"


def test_subtitles_unavailable_url_is_cleaned(
    monkeypatch: pytest.MonkeyPatch, capsys: pytest.CaptureFixture[str]
) -> None:
    fake(monkeypatch, SubtitlesUnavailable("x"))
    assert main(["subtitles", "https://example.org/a\x1b[2J.xml"]) == 1
    assert capsys.readouterr().err == "no subtitles: https://example.org/a[2J.xml\n"


def test_subtitles_error_text_is_cleaned(
    monkeypatch: pytest.MonkeyPatch, capsys: pytest.CaptureFixture[str]
) -> None:
    fake(monkeypatch, SubtitleError("bad \x1b[2J url"))
    assert main(["subtitles", SUBTITLE_URL]) == 1
    assert capsys.readouterr().err == "subtitles failed: bad [2J url\n"


def test_subtitles_other_errors_exit_1(
    served_ttml: Any, capsys: pytest.CaptureFixture[str]
) -> None:
    served_ttml(b"<html/>")
    assert main(["subtitles", SUBTITLE_URL]) == 1
    err = capsys.readouterr().err
    assert err.startswith("subtitles failed: ") and "not TTML" in err
    assert main(["subtitles", "http://example.org/a.xml"]) == 1
    assert capsys.readouterr().err.startswith("subtitles failed: not a plain https URL")


def test_subtitles_request_failure_exits_1(
    served_ttml: Any, capsys: pytest.CaptureFixture[str]
) -> None:
    served_ttml(b"", 403)
    assert main(["subtitles", SUBTITLE_URL]) == 1
    assert capsys.readouterr().err == "subtitles failed: request failed after 1 attempt: HTTP 403\n"


def test_subtitles_invalid_settings_exits_1(
    served_ttml: Any,
    capsys: pytest.CaptureFixture[str],
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    requests = served_ttml(SAMPLE)
    monkeypatch.setenv("MEDIATHEK_API_MIN_INTERVAL_S", "0.5")
    assert main(["subtitles", SUBTITLE_URL]) == 1
    err = capsys.readouterr().err
    assert "api_min_interval_s" in err
    assert "Traceback" not in err
    assert len(requests) == 0


def test_subtitles_needs_a_url(capsys: pytest.CaptureFixture[str]) -> None:
    with pytest.raises(SystemExit) as info:
        main(["subtitles"])
    assert info.value.code == 2
    assert capsys.readouterr().out == ""


# -- mediathek ask ------------------------------------------------------------------------

ESC = chr(27)
CSI = chr(0x9B)  # a C1 control: valid in XML, and a terminal escape on some terminals
ASK_FIRST_ID = HITS["result"]["results"][0]["id"]


def ask_hits() -> dict[str, Any]:
    hits = copy.deepcopy(HITS)
    hits["result"]["results"][0]["title"] = f"Versumpft{ESC}[31m (S01/E17)"
    return hits


SUBTITLE_TEXT = f"Wu-hu{CSI}-huu!"
ASK_TTML = ttml(
    f'<p begin="5s" end="6s">{SUBTITLE_TEXT}</p>', '<p begin="9s" end="10s">Zweite Zeile</p>'
).decode()
ASK_DRAFT: dict[str, Any] = {
    "groups": [
        {
            "label": f"Anim{ESC}ation",
            "items": [
                {"hit_id": ASK_FIRST_ID, "summary": f"Eine{ESC}[2J Hitzewelle."},
                {"hit_id": "invented", "summary": "nicht gesehen"},
            ],
        }
    ],
    "quotes": [
        {"hit_id": ASK_FIRST_ID, "start_s": 5, "text": SUBTITLE_TEXT},
        {"hit_id": ASK_FIRST_ID, "start_s": 5, "text": "etwas Erfundenes"},
    ],
    "open_questions": [f"Mehr{ESC} Folgen?"],
}


def ask_script() -> FakeChatModel:
    return scripted(
        reply(("search", {"terms": "hitzewelle"}), tokens=(100, 20)),
        reply(("subtitles", {"hit_id": ASK_FIRST_ID}), tokens=(200, 30)),
        reply(("answer", ASK_DRAFT), tokens=(300, 40)),
    )


@pytest.fixture
def asking(mock_client: MockClientFactory, monkeypatch: pytest.MonkeyPatch) -> Any:
    """The CLI on a mock transport and a scripted model; returns the factory's calls."""

    def setup(
        model: FakeChatModel | None = None,
        ttml_body: str = ASK_TTML,
        hits: dict[str, Any] | None = None,
    ) -> list[Any]:
        def handler(request: httpx.Request) -> httpx.Response:
            if request.method == "POST":
                return httpx.Response(200, json=hits or ask_hits())
            return httpx.Response(200, content=ttml_body.encode())

        factory_calls: list[Any] = []

        def make_model(settings: Settings, which: str) -> FakeChatModel:
            factory_calls.append((settings, which))
            return model or ask_script()

        monkeypatch.setattr("mediathek.baseline.make_model", make_model)
        monkeypatch.setattr(
            "mediathek.cli._make_client", lambda settings: mock_client(handler).client
        )
        return factory_calls

    return setup


def test_ask_prints_the_layout(asking: Any, capsys: pytest.CaptureFixture[str]) -> None:
    calls = asking()
    assert main(["ask", "Was gab es zur Hitzewelle?"]) == 0
    out = capsys.readouterr()
    lines = out.out.splitlines()
    assert lines[:8] == [
        "Was gab es zur Hitzewelle?",
        "## Animation",
        "- 2026-12-06  ZDF-tivi  10:53  Versumpft[31m (S01/E17) \u2014 Eine[2J Hitzewelle.".replace(
            "\\u2014", "\u2014"
        ),
        "  https://www.zdf.de/video/animation/zogg-104/folge17-versumpft-100",
        '  [00:00:05] "Wu-hu-huu!"',
        "Open questions:",
        "- Mehr Folgen?",
        "complete",
    ]
    assert re.fullmatch(
        r"fake-model: 3 model calls, 2 tool calls, 600\+90 tokens, \d+\.\d s"
        r" · \$\? \(no price for fake-model\)",
        lines[8],
    )
    assert lines[9:] == ["2 unsupported claims dropped", HONESTY_LINE]
    assert out.err == ""
    assert [which for _, which in calls] == ["strong"]


def test_ask_prints_nothing_that_drives_the_terminal(
    asking: Any, capsys: pytest.CaptureFixture[str]
) -> None:
    asking()
    main(["ask", "q"])
    out = capsys.readouterr().out
    assert ESC not in out
    assert CSI not in out


def test_ask_marks_a_partial_answer_and_always_prints_the_honesty_line(
    asking: Any, capsys: pytest.CaptureFixture[str]
) -> None:
    asking(scripted(reply(text="a"), reply(text="b")))
    assert main(["ask", "q"]) == 0
    lines = capsys.readouterr().out.splitlines()
    assert lines[0] == "q"
    assert lines[1] == "partial: no structured answer"
    assert "unsupported" not in "".join(lines)
    assert lines[-1] == HONESTY_LINE


def test_ask_json_is_one_object_with_answer_and_stats(
    asking: Any, capsys: pytest.CaptureFixture[str]
) -> None:
    asking()
    assert main(["ask", "Frage?", "--json"]) == 0
    out = capsys.readouterr().out
    data = json.loads(out)
    assert out.count(chr(10)) == 1
    assert set(data) == {"answer", "stats"}
    assert data["answer"]["question"] == "Frage?"
    assert data["answer"]["complete"] is True
    assert data["answer"]["unsupported"] == 2
    item = data["answer"]["groups"][0]["items"][0]
    assert item["url"] == "https://www.zdf.de/video/animation/zogg-104/folge17-versumpft-100"
    assert item["title"] == "Versumpft[31m (S01/E17)"
    assert data["answer"]["open_questions"] == ["Mehr Folgen?"]
    assert data["stats"]["model_calls"] == 3
    assert ESC not in out
    assert CSI not in out


def test_ask_model_cheap_reaches_the_factory(asking: Any) -> None:
    calls = asking(scripted(reply(("answer", {}))))
    assert main(["ask", "q", "--model", "cheap"]) == 0
    assert [which for _, which in calls] == ["cheap"]


def test_ask_rejects_an_unknown_model(capsys: pytest.CaptureFixture[str]) -> None:
    with pytest.raises(SystemExit) as info:
        main(["ask", "q", "--model", "huge"])
    assert info.value.code == 2


def test_ask_without_a_question_is_a_usage_error() -> None:
    with pytest.raises(SystemExit) as info:
        main(["ask"])
    assert info.value.code == 2


def test_ask_provider_error_exits_1_with_the_stats(
    asking: Any, capsys: pytest.CaptureFixture[str]
) -> None:
    asking(scripted(reply(("search", {"terms": "x"}), tokens=(10, 5)), RuntimeError("boom")))
    assert main(["ask", "q"]) == 1
    out = capsys.readouterr()
    assert out.out == ""
    lines = out.err.splitlines()
    assert lines[0] == "ask failed: model call failed: RuntimeError: boom"
    assert lines[1].startswith("fake-model: 1 model calls, 1 tool calls, 10+5 tokens")
    assert lines[1].endswith(" · $? (no price for fake-model)")
    assert "Traceback" not in out.err


def test_ask_error_text_is_cleaned(asking: Any, capsys: pytest.CaptureFixture[str]) -> None:
    asking(scripted(RuntimeError(f"bad{ESC}[2J")))
    assert main(["ask", "q"]) == 1
    assert ESC not in capsys.readouterr().err


def test_ask_without_a_key_makes_no_request(
    monkeypatch: pytest.MonkeyPatch, capsys: pytest.CaptureFixture[str]
) -> None:
    def no_client(settings: Settings) -> None:
        raise AssertionError("a client was built")

    monkeypatch.setattr("mediathek.cli._make_client", no_client)
    assert main(["ask", "q"]) == 1
    out = capsys.readouterr()
    assert out.err == "ask failed: ANTHROPIC_API_KEY is not set (see .env.example)\n"
    assert out.out == ""


def test_ask_invalid_settings_exit_1(
    monkeypatch: pytest.MonkeyPatch, capsys: pytest.CaptureFixture[str]
) -> None:
    monkeypatch.setenv("MEDIATHEK_BASELINE_MAX_STEPS", "1")
    assert main(["ask", "q"]) == 1
    err = capsys.readouterr().err
    assert err.startswith("ask failed: invalid setting baseline_max_steps")
    assert "Traceback" not in err


def test_ask_service_error_in_the_client_is_not_a_traceback(
    asking: Any, monkeypatch: pytest.MonkeyPatch, capsys: pytest.CaptureFixture[str]
) -> None:
    asking()

    def explode(settings: Settings) -> None:
        raise MediathekError("cache folder unusable")

    monkeypatch.setattr("mediathek.cli._make_client", explode)
    assert main(["ask", "q"]) == 1
    assert capsys.readouterr().err == "ask failed: cache folder unusable\n"


def test_ask_quote_without_an_item_names_its_source(
    asking: Any, capsys: pytest.CaptureFixture[str]
) -> None:
    draft = {"quotes": [{"hit_id": ASK_FIRST_ID, "start_s": 5, "text": SUBTITLE_TEXT}]}
    asking(
        scripted(
            reply(("search", {"terms": "x"})),
            reply(("subtitles", {"hit_id": ASK_FIRST_ID})),
            reply(("answer", draft)),
        )
    )
    assert main(["ask", "q"]) == 0
    lines = capsys.readouterr().out.splitlines()
    assert lines[1:4] == [
        "Other quotes:",
        '- [00:00:05] Versumpft[31m (S01/E17) "Wu-hu-huu!"',
        "  https://www.zdf.de/video/animation/zogg-104/folge17-versumpft-100",
    ]


def test_ask_cleans_the_url_of_an_other_quote(
    asking: Any, capsys: pytest.CaptureFixture[str]
) -> None:
    hits = ask_hits()
    hits["result"]["results"][0]["url_website"] = f"https://www.zdf.de/a{ESC}b"
    draft = {"quotes": [{"hit_id": ASK_FIRST_ID, "start_s": 5, "text": SUBTITLE_TEXT}]}
    asking(
        scripted(
            reply(("search", {"terms": "x"})),
            reply(("subtitles", {"hit_id": ASK_FIRST_ID})),
            reply(("answer", draft)),
        ),
        hits=hits,
    )
    assert main(["ask", "q"]) == 0
    out = capsys.readouterr().out
    assert ESC not in out
    assert out.splitlines()[3] == "  https://www.zdf.de/ab"


def test_ask_prints_a_group_with_an_empty_label_as_a_bare_heading(
    asking: Any, capsys: pytest.CaptureFixture[str]
) -> None:
    asking(scripted(reply(("search", {"terms": "x"})), reply(("answer", one_item("   ", "s")))))
    assert main(["ask", "q"]) == 0
    lines = capsys.readouterr().out.splitlines()
    assert lines[1] == "## "
    assert lines[2].startswith("- 2026-12-06  ZDF-tivi  10:53  ")


def test_ask_quotes_print_under_their_own_item(
    asking: Any, capsys: pytest.CaptureFixture[str]
) -> None:
    second = HITS["result"]["results"][1]["id"]
    draft = {
        "groups": [
            {
                "label": "A",
                "items": [
                    {"hit_id": ASK_FIRST_ID, "summary": "eins"},
                    {"hit_id": second, "summary": "zwei"},
                ],
            }
        ],
        "quotes": [
            {"hit_id": ASK_FIRST_ID, "start_s": 5, "text": SUBTITLE_TEXT},
            {"hit_id": second, "start_s": 9, "text": "Zweite Zeile"},
        ],
    }
    asking(
        scripted(
            reply(("search", {"terms": "x"})),
            reply(("subtitles", {"hit_id": ASK_FIRST_ID})),
            reply(("subtitles", {"hit_id": second})),
            reply(("answer", draft)),
        )
    )
    assert main(["ask", "q"]) == 0
    lines = capsys.readouterr().out.splitlines()
    marks = [line for line in lines if line.startswith(("- ", "  [", "  http"))]
    assert [line[:12] for line in marks[:3]] == ["- 2026-12-06", "  https://ww", "  [00:00:05]"]
    assert marks[3].startswith("- 2026-09-")
    assert marks[5] == '  [00:00:09] "Zweite Zeile"'
    assert sum("[00:00:05]" in line for line in lines) == 1


def test_ask_cleans_the_item_url_the_question_the_model_name_and_the_stop_reason(
    asking: Any, monkeypatch: pytest.MonkeyPatch, capsys: pytest.CaptureFixture[str]
) -> None:
    hits = ask_hits()
    hits["result"]["results"][0]["url_website"] = f"https://www.zdf.de/a{ESC}b"
    model = scripted(
        reply(("search", {"terms": "x"})),
        reply(("answer", one_item("L", "s"))),
    )
    model.model = f"m{ESC}x"
    asking(model, hits=hits)
    assert main(["ask", f"q{ESC}uestion"]) == 0
    out = capsys.readouterr().out
    assert ESC not in out
    assert "  https://www.zdf.de/ab" in out
    assert out.splitlines()[0] == "question"
    assert "mx: 2 model calls" in out


def test_ask_cleans_a_stop_reason(
    mock_client: MockClientFactory,
    monkeypatch: pytest.MonkeyPatch,
    capsys: pytest.CaptureFixture[str],
) -> None:
    stats = RunStats(
        model="m", model_calls=0, tool_calls=0, input_tokens=0, output_tokens=0,
        searches=0, subtitle_reads=0, latency_s=0.0,
    )  # fmt: skip
    answer = Answer(
        question="q", groups=(), quotes=(), open_questions=(), complete=False,
        stop_reason=f"odd{ESC}[2J", unsupported=0,
    )  # fmt: skip
    monkeypatch.setattr("mediathek.baseline.make_model", lambda settings, which: object())
    monkeypatch.setattr(
        "mediathek.baseline.run_baseline", lambda *a, **k: BaselineRun(answer=answer, stats=stats)
    )
    monkeypatch.setattr(
        "mediathek.cli._make_client",
        lambda settings: mock_client(lambda request: httpx.Response(500)).client,
    )
    assert main(["ask", "q"]) == 0
    out = capsys.readouterr().out
    assert "partial: odd[2J" in out
    assert ESC not in out


def one_item(label: str, summary: str) -> dict[str, Any]:
    item = {"hit_id": ASK_FIRST_ID, "summary": summary}
    return {"groups": [{"label": label, "items": [item]}]}


def cp1252_stream() -> tuple[io.BytesIO, io.TextIOWrapper]:
    raw = io.BytesIO()
    return raw, io.TextIOWrapper(raw, encoding="cp1252", newline="")


def test_main_writes_utf8_to_redirected_output(
    asking: Any, monkeypatch: pytest.MonkeyPatch
) -> None:
    hits = ask_hits()
    hits["result"]["results"][0]["title"] = "Musik ♪ Nacht"
    asking(
        scripted(
            reply(("search", {"terms": "x"})),
            reply(("answer", one_item("→", "≈"))),
        ),
        hits=hits,
    )
    raw, out = cp1252_stream()
    monkeypatch.setattr(sys, "stdout", out)
    assert main(["ask", "q", "--json"]) == 0
    out.flush()
    data = json.loads(raw.getvalue().decode("utf-8"))
    assert data["answer"]["groups"][0]["items"][0]["title"] == "Musik ♪ Nacht"
    assert data["answer"]["groups"][0]["label"] == "→"


def test_main_writes_utf8_to_redirected_errors(monkeypatch: pytest.MonkeyPatch) -> None:
    raw, err = cp1252_stream()
    monkeypatch.setattr(sys, "stderr", err)
    monkeypatch.setattr("mediathek.cli._make_client", lambda settings: None)
    monkeypatch.setattr(
        "mediathek.baseline.make_model",
        lambda settings, which: (_ for _ in ()).throw(BaselineError("kaputt ♪")),
    )
    assert main(["ask", "q"]) == 1
    err.flush()
    assert raw.getvalue().decode("utf-8") == "ask failed: kaputt ♪" + chr(10)


def test_ask_baseline_error_class_is_exported() -> None:
    assert issubclass(BaselineError, MediathekError)


# -- mediathek plan (§8: B13, B14, AC9) ----------------------------------------------------

PLAN_BRIEFS: list[dict[str, Any]] = [
    {
        "goal": "Find documentaries about lighthouses",
        "terms_de": "Leuchtturm Dokumentation",
        "terms_en": "lighthouse documentary",
        "channel": "NDR",
        "since": "2020-01-01",
        "expected": "Programmes with dates",
    },
    {
        "goal": "Find reports",
        "terms_de": "Leuchtturm Reportage",
        "terms_en": "lighthouse report",
        "channel": None,
        "since": None,
        "expected": "News items",
    },
]


@pytest.fixture
def planning(monkeypatch: pytest.MonkeyPatch) -> Any:
    """Swap the planner's model factory for a scripted fake, as `asking` does for `ask`."""

    def setup(model: FakeChatModel | None = None) -> list[Any]:
        factory_calls: list[Any] = []

        def planner_model(settings: Settings) -> FakeChatModel:
            factory_calls.append(settings)
            return model or scripted(reply(("Plan", {"briefs": PLAN_BRIEFS}), tokens=(120, 30)))

        monkeypatch.setattr("mediathek.nodes.planner_model", planner_model)
        return factory_calls

    return setup


def test_plan_prints_the_briefs(planning: Any, capsys: pytest.CaptureFixture[str]) -> None:
    planning()
    assert main(["plan", "Gibt es etwas über Leuchttürme?"]) == 0
    out = capsys.readouterr()
    lines = out.out.splitlines()
    assert lines[:13] == [
        "Gibt es etwas über Leuchttürme?",
        "1. Find documentaries about lighthouses",
        "   de: Leuchtturm Dokumentation",
        "   en: lighthouse documentary",
        "   channel: NDR",
        "   since: 2020-01-01",
        "   expect: Programmes with dates",
        "2. Find reports",
        "   de: Leuchtturm Reportage",
        "   en: lighthouse report",
        "   channel: any",
        "   since: any",
        "   expect: News items",
    ]
    assert re.fullmatch(
        r"fake-model: 1 model calls, 120\+30 tokens, \d+\.\d s · \$\? \(no price for fake-model\)",
        lines[13],
    )
    assert lines[14:] == [HONESTY_LINE]
    assert out.err == ""


def test_plan_failed_prints_the_last_problems(
    planning: Any, capsys: pytest.CaptureFixture[str]
) -> None:
    model = scripted(
        reply(("Plan", {"briefs": PLAN_BRIEFS[:1] * 2})), reply(("Plan", {"briefs": []}))
    )
    planning(model)
    assert main(["plan", "q"]) == 1
    out = capsys.readouterr()
    assert out.out == ""
    lines = out.err.splitlines()
    assert lines[0] == (
        "plan failed: planner: no valid plan after 2 attempts: briefs: at least 1 brief is required"
    )
    assert re.fullmatch(
        r"fake-model: 2 model calls, 200\+40 tokens, \d+\.\d s · \$\? \(no price for fake-model\)",
        lines[1],
    )
    assert "Traceback" not in out.err


def test_an_empty_plan_exits_1_with_the_gap(
    planning: Any, capsys: pytest.CaptureFixture[str]
) -> None:
    planning(scripted(TimeoutError("slow")))
    assert main(["plan", "q"]) == 1
    out = capsys.readouterr()
    assert out.out == ""
    assert out.err.splitlines()[0] == "plan failed: planner: model call failed: TimeoutError: slow"


def test_plan_without_a_key(capsys: pytest.CaptureFixture[str]) -> None:
    assert main(["plan", "q"]) == 1
    out = capsys.readouterr()
    assert out.err == "plan failed: ANTHROPIC_API_KEY is not set (see .env.example)\n"
    assert out.out == ""


def test_plan_invalid_settings_exit_1(
    monkeypatch: pytest.MonkeyPatch, capsys: pytest.CaptureFixture[str]
) -> None:
    monkeypatch.setenv("MEDIATHEK_PLANNER_MAX_OUTPUT_TOKENS", "1")
    assert main(["plan", "q"]) == 1
    err = capsys.readouterr().err
    assert err.startswith("plan failed: invalid setting planner_max_output_tokens")
    assert "Traceback" not in err


def test_plan_reports_every_invalid_setting_on_one_line(
    monkeypatch: pytest.MonkeyPatch, capsys: pytest.CaptureFixture[str]
) -> None:
    monkeypatch.setenv("MEDIATHEK_MAX_WORKERS", "9")
    monkeypatch.setenv("MEDIATHEK_PLANNER_MAX_OUTPUT_TOKENS", "1")
    assert main(["plan", "q"]) == 1
    lines = capsys.readouterr().err.splitlines()
    assert len(lines) == 1
    first, second = lines[0].removeprefix("plan failed: invalid setting ").split("; ")
    assert first.startswith("max_workers: ")
    assert second.startswith("planner_max_output_tokens: ")


def test_plan_json(planning: Any, capsys: pytest.CaptureFixture[str]) -> None:
    planning()
    assert main(["plan", "q", "--json"]) == 0
    data = json.loads(capsys.readouterr().out)
    assert set(data) == {"plan", "gaps", "stats"}
    assert data["plan"] == PLAN_BRIEFS
    assert data["gaps"] == []
    assert data["stats"]["model"] == "fake-model"
    assert (data["stats"]["model_calls"], data["stats"]["input_tokens"]) == (1, 120)
    assert data["stats"]["output_tokens"] == 30
    assert data["stats"]["latency_s"] >= 0


def test_plan_json_of_an_empty_plan_still_exits_1(
    planning: Any, capsys: pytest.CaptureFixture[str]
) -> None:
    planning(scripted(TimeoutError("slow")))
    assert main(["plan", "q", "--json"]) == 1
    assert "planner: model call failed" in capsys.readouterr().err


@pytest.mark.parametrize("question", ["", "x" * 2001], ids=["empty", "too-long"])
def test_plan_with_a_bad_question_fails_cleanly(
    planning: Any, capsys: pytest.CaptureFixture[str], question: str
) -> None:
    planning(scripted())
    assert main(["plan", question]) == 1
    out = capsys.readouterr()
    assert out.out == ""
    assert out.err.startswith("plan failed: question: ")
    assert out.err.count("\n") == 1  # one line, no traceback
    assert "Traceback" not in out.err


def test_plan_cleans_model_text(planning: Any, capsys: pytest.CaptureFixture[str]) -> None:
    dirty = {
        **PLAN_BRIEFS[0],
        "goal": f"Goal{ESC}[2J",
        "terms_de": f"Hitze{CSI}x",
        "terms_en": f"heat{ESC}[2Jwave",
        "expected": f"Expect{CSI}ed",
    }
    planning(scripted(reply(("Plan", {"briefs": [dirty]}))))
    assert main(["plan", f"Frage{ESC}[2J"]) == 0
    out = capsys.readouterr().out
    assert ESC not in out
    assert CSI not in out
    assert "en: heat[2Jwave" in out
    assert "expect: Expected" in out
    planning(scripted(reply(("Plan", {"briefs": [dirty]}))))
    assert main(["plan", f"Frage{ESC}[2J", "--json"]) == 0
    data = json.loads(capsys.readouterr().out)  # json.dumps escapes controls; check the values
    assert data["plan"][0]["goal"] == "Goal[2J"
    assert data["plan"][0]["terms_de"] == "Hitzex"
    assert data["plan"][0]["terms_en"] == "heat[2Jwave"
    assert data["plan"][0]["expected"] == "Expected"


def test_plan_reaches_the_factory_with_the_settings(planning: Any) -> None:
    calls = planning()
    main(["plan", "q"])
    assert len(calls) == 1
    assert isinstance(calls[0], Settings)


def test_plan_tells_the_planner_todays_date(planning: Any, monkeypatch: pytest.MonkeyPatch) -> None:
    from datetime import date

    model = scripted(reply(("Plan", {"briefs": PLAN_BRIEFS})))
    planning(model)
    monkeypatch.setattr("mediathek.cli._today", lambda: date(2031, 2, 3))
    main(["plan", "q"])
    assert "2031-02-03" in str(model.calls[0].messages[0].content)


def test_plan_without_a_question_is_a_usage_error() -> None:
    with pytest.raises(SystemExit) as info:
        main(["plan"])
    assert info.value.code == 2


def test_plan_lines_show_gaps_under_a_heading() -> None:
    from datetime import date

    from mediathek.cli import _plan_lines
    from mediathek.state import Brief

    state = GraphState(
        question="q",
        today=date(2026, 12, 9),
        plan=(Brief.model_validate(PLAN_BRIEFS[1]),),
        plan_gaps=(f"planner: cut{ESC}[2J",),
    )
    stats = PlanStats(
        model="m",
        model_calls=2,
        input_tokens=3,
        output_tokens=4,
        latency_s=0.5,
        cost_usd=None,
        spend=(),
    )
    lines = _plan_lines(state, stats)
    assert lines[-4:] == [
        "Gaps:",
        "- planner: cut[2J",
        "m: 2 model calls, 3+4 tokens, 0.5 s · $0.0000",
        HONESTY_LINE,
    ]


def test_search_summary_names_every_kind_of_drop_in_order(
    served: Any, capsys: pytest.CaptureFixture[str]
) -> None:
    payload = copy.deepcopy(HITS)
    results = payload["result"]["results"]
    results[2]["timestamp"] = results[0]["timestamp"]  # a ZDF hit that stays after --since
    results.append({"channel": "ZDF"})  # a hit the parser cannot read
    served(payload)
    assert main(["search", "hitzewelle", "--channel", "zdf", "--since", "2026-12-01"]) == 0
    lines = capsys.readouterr().out.splitlines()
    assert len(lines) == 2
    assert lines[-1] == "1 hits (fetched), 1 skipped, 1 on other channels, 1 before 2026-12-01"


# -- mediathek research (§9: B13-B15, AC8) ---------------------------------------------------


def research_hit(hit_id: str, title: str = "Leuchtturm-Doku", url: str | None = None) -> Hit:
    return Hit(
        id=hit_id,
        channel="NDR",
        topic="Küste",
        title=title,
        description="d",
        broadcast_at=datetime(2024, 5, 6, 20, 15, tzinfo=UTC),
        duration_s=2700,
        url_website=url or f"https://example.invalid/{hit_id}",
        url_subtitle=None,
    )


class ResearchClient:
    """A stand-in for the client: a context manager answering every query with one hit."""

    def __init__(self) -> None:
        self.queries: list[SearchQuery] = []

    def __enter__(self) -> Self:
        return self

    def __exit__(self, *exc: object) -> None:
        return None

    def search(self, query: SearchQuery) -> SearchResult:
        self.queries.append(query)
        hit = research_hit("h-doku" if "Dokumentation" in query.terms else "h-report")
        return SearchResult(
            query=query, hits=(hit,), skipped=0, filtered_out=0, total=None, from_cache=False
        )


def worker_answer(hit_id: str, why: str, tokens: tuple[int, int] = (200, 40)) -> Any:
    hit = {"id": hit_id, "why": why}
    return reply(("WorkerReply", {"hits": [hit], "confidence": "medium"}), tokens=tokens)


RESEARCH_DRAFT = {
    "groups": [
        {"label": "Dokumentation", "items": [{"hit_id": "h-doku", "summary": "Eine Doku."}]}
    ],
    "open_questions": ["Gibt es mehr?"],
}


@pytest.fixture
def researching(monkeypatch: pytest.MonkeyPatch) -> Any:
    """Swap the models and the client: a scripted planner, a keyed worker model, a fake client."""

    def setup(
        planner: FakeChatModel | None = None,
        workers: KeyedChatModel | None = None,
        synthesiser: FakeChatModel | None = None,
        readers: KeyedChatModel | None = None,
    ) -> ResearchClient:
        client = ResearchClient()
        keyed = workers or KeyedChatModel(
            by_key={
                "goal: Find documentaries": worker_answer("h-doku", "Eine Doku."),
                "goal: Find reports": worker_answer("h-report", "Ein Bericht."),
            }
        )
        plan = planner or scripted(reply(("Plan", {"briefs": PLAN_BRIEFS}), tokens=(120, 30)))
        monkeypatch.setattr("mediathek.nodes.planner_model", lambda settings: plan)
        monkeypatch.setattr("mediathek.nodes.worker_model", lambda settings: keyed)
        monkeypatch.setattr("mediathek.synthesis.reader_model", lambda settings: readers or keyed)
        final = synthesiser or scripted(reply(("answer", RESEARCH_DRAFT), tokens=(300, 80)))
        monkeypatch.setattr("mediathek.synthesis.synthesiser_model", lambda settings: final)
        monkeypatch.setattr("mediathek.cli._make_client", lambda settings: client)
        return client

    return setup


def test_research_prints_the_plan_the_workers_the_stats_and_the_honesty_line(
    researching: Any, capsys: pytest.CaptureFixture[str]
) -> None:
    client = researching()
    assert main(["research", "Gibt es etwas über Leuchttürme?"]) == 0
    out = capsys.readouterr()
    lines = out.out.splitlines()
    assert lines[0] == "Gibt es etwas über Leuchttürme?"
    assert lines[1] == "1. Find documentaries about lighthouses"
    assert lines[12] == "   expect: News items"
    assert lines[13:] == [
        "Worker 1: Find documentaries about lighthouses",
        "confidence: medium",
        "2024-05-06 | NDR | 45:00 | Leuchtturm-Doku | https://example.invalid/h-doku",
        "    Eine Doku.",
        "Worker 2: Find reports",
        "confidence: medium",
        "2024-05-06 | NDR | 45:00 | Leuchtturm-Doku | https://example.invalid/h-report",
        "    Ein Bericht.",
        "Answer:",
        "## Dokumentation",
        "- 2024-05-06  NDR  45:00  Leuchtturm-Doku — Eine Doku.",
        "  https://example.invalid/h-doku",
        "Open questions:",
        "- Gibt es mehr?",
        "complete",
        "Spend:",
        lines[29],
        lines[30],
        lines[31],
        lines[32],
        HONESTY_LINE,
    ]
    assert re.fullmatch(r"planner  fake-model  1 calls  120\+30 tokens  \d+\.\d s  \$\?", lines[29])
    assert re.fullmatch(
        r"search_worker ×2  claude-haiku-5-5  2 calls  400\+80 tokens  \d+\.\d s  \$0\.0001",  # noqa: RUF001
        lines[30],
    )
    assert re.fullmatch(
        r"synthesiser  fake-model  1 calls  300\+80 tokens  \d+\.\d s  \$\?", lines[31]
    )
    assert re.fullmatch(
        r"4 model calls, 820\+190 tokens, 4 searches, 0 subtitle reads, \d+\.\d s"
        r" · \$\? \(no price for fake-model\)",
        lines[32],
    )
    assert out.err == ""
    assert len(client.queries) == 4


def test_research_prints_a_workers_gaps(
    researching: Any, capsys: pytest.CaptureFixture[str]
) -> None:
    keyed = KeyedChatModel(by_key={"": reply(text="prose")})
    researching(workers=keyed)
    assert main(["research", "q"]) == 0
    lines = capsys.readouterr().out.splitlines()
    assert "confidence: low" in lines
    assert any(line.startswith("- worker 1: no valid result after 2 attempts") for line in lines)


def test_research_json(researching: Any, capsys: pytest.CaptureFixture[str]) -> None:
    researching()
    assert main(["research", "q", "--json"]) == 0
    data = json.loads(capsys.readouterr().out)
    assert set(data) == {"plan", "workers", "gaps", "reader_gaps", "answer", "stats"}
    assert data["reader_gaps"] == []
    assert data["answer"]["groups"][0]["items"][0]["hit_id"] == "h-doku"
    assert data["answer"]["complete"] is True
    assert data["stats"]["subtitle_reads"] == 0
    assert data["plan"] == PLAN_BRIEFS
    assert [w["brief"] for w in data["workers"]] == [1, 2]
    assert data["workers"][0]["hits"][0]["id"] == "h-doku"
    assert data["gaps"] == []
    assert data["stats"]["searches"] == 4
    assert data["stats"]["model_calls"] == 4


def test_research_with_an_empty_plan_exits_1(
    researching: Any, capsys: pytest.CaptureFixture[str]
) -> None:
    researching(scripted(TimeoutError("slow")))
    assert main(["research", "q"]) == 1
    out = capsys.readouterr()
    assert out.out == ""
    assert (
        out.err.splitlines()[0] == "research failed: planner: model call failed: TimeoutError: slow"
    )
    assert "Traceback" not in out.err


def test_research_without_a_key_stops_before_the_client(
    monkeypatch: pytest.MonkeyPatch, capsys: pytest.CaptureFixture[str]
) -> None:
    def forbidden(settings: Settings) -> Any:
        raise AssertionError("no client may be built without a key")

    monkeypatch.setattr("mediathek.cli._make_client", forbidden)
    assert main(["research", "q"]) == 1
    err = capsys.readouterr().err
    assert err == "research failed: ANTHROPIC_API_KEY is not set (see .env.example)\n"


def test_research_invalid_settings_exit_1(
    monkeypatch: pytest.MonkeyPatch, capsys: pytest.CaptureFixture[str]
) -> None:
    monkeypatch.setenv("MEDIATHEK_WORKER_SEARCH_SIZE", "99")
    assert main(["research", "q"]) == 1
    assert capsys.readouterr().err.startswith("research failed: invalid setting worker_search_size")


def test_research_with_a_bad_question_fails_cleanly(
    researching: Any, capsys: pytest.CaptureFixture[str]
) -> None:
    researching(scripted())
    assert main(["research", ""]) == 1
    err = capsys.readouterr().err
    assert err.startswith("research failed: question: ")
    assert "Traceback" not in err


def test_research_cleans_film_list_and_model_text(
    researching: Any, capsys: pytest.CaptureFixture[str]
) -> None:
    dirty_title = f"Titel{ESC}[2J{CSI}x"
    dirty_url = f"https://example.invalid/u{ESC}[2J"
    answer = worker_answer("h-doku", f"Weil{ESC}[31m so{CSI}!")
    brief = {**PLAN_BRIEFS[0], "goal": f"Ziel{ESC}[2J{CSI}y"}

    def setup() -> None:
        planner = scripted(reply(("Plan", {"briefs": [brief]})))
        client = researching(planner, KeyedChatModel(by_key={"goal:": answer}))

        def search(query: SearchQuery) -> SearchResult:
            if query.terms == brief["terms_en"]:
                raise RequestFailed(1, f"down{ESC}[2J{CSI}z")
            hit = research_hit("h-doku", dirty_title, dirty_url)
            return SearchResult(
                query=query, hits=(hit,), skipped=0, filtered_out=0, total=None, from_cache=False
            )

        client.search = search

    setup()
    assert main(["research", "q"]) == 0
    out = capsys.readouterr().out
    assert ESC not in out
    assert CSI not in out
    assert "Titel[2Jx" in out
    assert "https://example.invalid/u[2J" in out
    assert "    Weil[31m so!" in out
    assert "Worker 1: Ziel[2Jy" in out
    assert "down[2Jz" in out
    setup()
    assert main(["research", "q", "--json"]) == 0
    data = json.loads(capsys.readouterr().out)
    assert data["workers"][0]["hits"][0]["title"] == "Titel[2Jx"
    assert data["workers"][0]["hits"][0]["why"] == "Weil[31m so!"
    assert data["workers"][0]["hits"][0]["url"] == "https://example.invalid/u[2J"
    assert "down[2Jz" in data["workers"][0]["gaps"][0]
    assert data["plan"][0]["goal"] == "Ziel[2Jy"


def test_research_prints_the_plans_gaps_after_the_workers_and_before_the_stats(
    researching: Any, monkeypatch: pytest.MonkeyPatch, capsys: pytest.CaptureFixture[str]
) -> None:
    # No planner reply yields both a plan and a gap today, so the gap is added to the final state.
    gap = "planner: a made-up gap"
    real = graph.run_graph
    monkeypatch.setattr(
        "mediathek.graph.run_graph",
        lambda *a, **k: real(*a, **k).model_copy(update={"plan_gaps": (gap,)}),
    )
    researching()
    assert main(["research", "q"]) == 0
    lines = capsys.readouterr().out.splitlines()
    at = lines.index("Gaps:")
    assert lines[at + 1] == f"- {gap}"
    assert lines.index("Worker 2: Find reports") < at
    assert lines[at + 2] == "Answer:"
    assert lines[-1] == HONESTY_LINE
    researching()
    assert main(["research", "q", "--json"]) == 0
    assert json.loads(capsys.readouterr().out)["gaps"] == [gap]


def test_plan_builds_no_client_and_no_worker_model(
    planning: Any, monkeypatch: pytest.MonkeyPatch, capsys: pytest.CaptureFixture[str]
) -> None:
    def forbidden(*args: Any) -> Any:
        raise AssertionError("plan must not build a client or a worker model")

    monkeypatch.setattr("mediathek.cli._make_client", forbidden)
    monkeypatch.setattr("mediathek.nodes.worker_model", forbidden)
    planning()
    assert main(["plan", "q"]) == 0


def test_config_shows_the_reader_and_synthesiser_settings(
    capsys: pytest.CaptureFixture[str],
) -> None:
    assert main(["config"]) == 0
    out = capsys.readouterr().out
    assert "reader_hits: 4" in out
    assert "reader_subtitle_chars: 12000" in out
    assert "reader_max_output_tokens: 1024" in out
    assert "synthesiser_max_output_tokens: 4096" in out


# -- mediathek research: the readers and the answer (§15: B17, AC7) ---------------------------

LEUCHT = "Der Leuchtturm steht seit 1900."


class ReadingResearchClient(ResearchClient):
    """Every hit has subtitles, served from memory; `broken` is the URL that fails."""

    def __init__(self, broken: str | None = None, error: Exception | None = None) -> None:
        super().__init__()
        self.broken, self.error = broken, error

    def search(self, query: SearchQuery) -> SearchResult:
        found = super().search(query)
        hit = found.hits[0].model_copy(
            update={"url_subtitle": f"https://x.invalid/{found.hits[0].id}"}
        )
        return found.model_copy(update={"hits": (hit,)})

    def subtitles(self, url: str) -> Subtitles:
        if self.error is not None:
            raise self.error
        if url.endswith(self.broken or "\0"):
            raise SubtitlesUnavailable("gone")
        cue = Cue(start_s=65.0, end_s=67.0, text=LEUCHT)
        return Subtitles(url=url, cues=(cue,), dropped=0, from_cache=False)


def reading_workers() -> KeyedChatModel:
    return KeyedChatModel(
        by_key={
            "goal: Find documentaries": worker_answer("h-doku", "Eine Doku."),
            "goal: Find reports": worker_answer("h-report", "Ein Bericht."),
        }
    )


def reading_readers() -> KeyedChatModel:
    """The readers' own model: it answers only a message that holds the question and the goal."""
    quote = reply(("ReaderReply", {"quotes": [{"start_s": 65, "text": LEUCHT}]}), tokens=(50, 10))
    return KeyedChatModel(
        by_key={
            "Question: q\nSearch goal: Find documentaries": quote,
            "Question: q\nSearch goal: Find reports": quote,
        }
    )


def draft_with_quote() -> Any:
    body = {
        **RESEARCH_DRAFT,
        "quotes": [
            {"hit_id": "h-doku", "start_s": 65, "text": LEUCHT},
            {"hit_id": "h-doku", "start_s": 5, "text": "Nie gesagt."},
        ],
    }
    return scripted(reply(("answer", body), tokens=(300, 80)))


def test_research_prints_the_readers_gaps_then_the_answer_with_its_quotes(
    researching: Any, monkeypatch: pytest.MonkeyPatch, capsys: pytest.CaptureFixture[str]
) -> None:
    readers = reading_readers()
    researching(workers=reading_workers(), readers=readers, synthesiser=draft_with_quote())
    client = ReadingResearchClient(broken="h-report")
    monkeypatch.setattr("mediathek.cli._make_client", lambda settings: client)
    assert main(["research", "q"]) == 0
    lines = capsys.readouterr().out.splitlines()
    gaps = lines.index("Reader gaps:")
    assert lines[gaps + 1] == "- reader h-report: no subtitles"
    assert lines[gaps + 2] == "Answer:"
    assert lines[gaps + 3] == "## Dokumentation"
    assert lines[gaps + 5] == "  https://example.invalid/h-doku"
    assert lines[gaps + 6] == f'  [00:01:05] "{LEUCHT}"'
    assert "partial" not in "\n".join(lines)
    assert re.fullmatch(
        r"5 model calls, 870\+200 tokens, 4 searches, 2 subtitle reads, \d+\.\d s"
        r" · \$\? \(no price for fake-model\)",
        lines[-3],
    )
    assert lines[-2] == "1 unsupported claims dropped"
    assert lines[-1] == HONESTY_LINE
    assert len(readers.messages_seen) == 1  # the reader ran on its own model (C09)


def test_research_json_carries_the_answer_and_the_reader_gaps(
    researching: Any, monkeypatch: pytest.MonkeyPatch, capsys: pytest.CaptureFixture[str]
) -> None:
    readers = reading_readers()
    researching(workers=reading_workers(), readers=readers, synthesiser=draft_with_quote())
    client = ReadingResearchClient(broken="h-report")
    monkeypatch.setattr("mediathek.cli._make_client", lambda settings: client)
    assert main(["research", "q", "--json"]) == 0
    data = json.loads(capsys.readouterr().out)
    assert data["reader_gaps"] == ["reader h-report: no subtitles"]
    assert [q["text"] for q in data["answer"]["quotes"]] == [LEUCHT]
    assert "position" not in data["answer"]["quotes"][0]
    assert data["answer"]["unsupported"] == 1
    assert data["stats"]["subtitle_reads"] == 2


def test_research_marks_a_failed_synthesiser_as_partial(
    researching: Any, capsys: pytest.CaptureFixture[str]
) -> None:
    researching(synthesiser=scripted(TimeoutError("slow")))
    assert main(["research", "q"]) == 0
    out = capsys.readouterr().out
    assert "partial: synthesiser failed: model call failed: TimeoutError: slow" in out
    assert "## Brief 1: Find documentaries about lighthouses" in out


def test_research_without_a_key_stops_before_every_new_model(
    capsys: pytest.CaptureFixture[str],
) -> None:
    assert main(["research", "q"]) == 1
    assert "ANTHROPIC_API_KEY is not set" in capsys.readouterr().err


def test_research_prints_reader_gaps_without_terminal_controls(
    researching: Any, monkeypatch: pytest.MonkeyPatch, capsys: pytest.CaptureFixture[str]
) -> None:
    researching(workers=reading_workers(), readers=reading_readers())
    client = ReadingResearchClient(error=MediathekError("\x1b[31mred\x1b[0m"))
    monkeypatch.setattr("mediathek.cli._make_client", lambda settings: client)
    assert main(["research", "q"]) == 0
    out = capsys.readouterr().out
    assert "\x1b" not in out  # C05
    assert "- reader h-doku: subtitles failed: MediathekError: [31mred[0m" in out


def test_research_counts_subtitle_reads_against_the_readers_setting(
    researching: Any, monkeypatch: pytest.MonkeyPatch, capsys: pytest.CaptureFixture[str]
) -> None:
    monkeypatch.setenv("MEDIATHEK_READER_HITS", "1")
    readers = reading_readers()
    researching(workers=reading_workers(), readers=readers, synthesiser=draft_with_quote())
    client = ReadingResearchClient()
    monkeypatch.setattr("mediathek.cli._make_client", lambda settings: client)
    assert main(["research", "q"]) == 0
    assert "4 searches, 1 subtitle reads," in capsys.readouterr().out  # C01
    assert len(readers.messages_seen) == 1


class FallbackClient(ResearchClient):
    """No hits for a query of two words, one hit for a single word: every worker query needs
    §16's broader retry, so each brief searches four times."""

    def search(self, query: SearchQuery) -> SearchResult:
        self.queries.append(query)
        known = "Leuchtturm" in query.terms
        hits = () if " " in query.terms else (research_hit("h-doku" if known else "h-report"),)
        return SearchResult(
            query=query, hits=hits, skipped=0, filtered_out=0, total=None, from_cache=False
        )


def test_research_counts_the_fallback_searches_in_the_stats(
    researching: Any, monkeypatch: pytest.MonkeyPatch, capsys: pytest.CaptureFixture[str]
) -> None:
    researching()
    client = FallbackClient()
    monkeypatch.setattr("mediathek.cli._make_client", lambda settings: client)
    assert main(["research", "q", "--json"]) == 0
    stats = json.loads(capsys.readouterr().out)["stats"]
    assert len(client.queries) == 8  # two briefs x two languages x (first try + broader retry)
    assert stats["searches"] == 8  # M02: the worker's count, not a cap of 2 per worker


# -- spend and cost (§17: B6, B7, B8; AC4, AC5) ----------------------------------------------

GROUP_KEYS = [
    "node",
    "model",
    "instances",
    "model_calls",
    "input_tokens",
    "output_tokens",
    "seconds",
    "cost_usd",
    "lines",
]
LINE_KEYS = ["position", "model_calls", "input_tokens", "output_tokens", "seconds", "cost_usd"]
PRICED = '{"fake-model": [2.0, 10.0], "claude-haiku-5-5": [0.1, 0.5]}'


def test_research_json_carries_the_groups_and_their_lines(
    researching: Any, monkeypatch: pytest.MonkeyPatch, capsys: pytest.CaptureFixture[str]
) -> None:
    monkeypatch.setenv("MEDIATHEK_MODEL_PRICES", PRICED)
    keyed = KeyedChatModel(
        by_key={
            "goal: Find documentaries": worker_answer("h-doku", "Eine Doku.", (200, 40)),
            "goal: Find reports": worker_answer("h-report", "Ein Bericht.", (500, 60)),
        }
    )
    researching(workers=keyed)
    assert main(["research", "q", "--json"]) == 0
    stats = json.loads(capsys.readouterr().out)["stats"]
    assert list(stats) == [
        "model_calls",
        "input_tokens",
        "output_tokens",
        "searches",
        "subtitle_reads",
        "latency_s",
        "cost_usd",
        "spend",
    ]
    assert [list(group) for group in stats["spend"]] == [GROUP_KEYS] * 3
    assert [g["node"] for g in stats["spend"]] == ["planner", "search_worker", "synthesiser"]
    workers = stats["spend"][1]
    assert (workers["instances"], workers["model_calls"]) == (2, 2)
    assert (workers["input_tokens"], workers["output_tokens"]) == (700, 100)
    assert [list(line) for line in workers["lines"]] == [LINE_KEYS] * 2
    assert [line["position"] for line in workers["lines"]] == [1, 2]
    assert [line["input_tokens"] for line in workers["lines"]] == [200, 500]
    assert workers["cost_usd"] == pytest.approx((700 * 0.1 + 100 * 0.5) / 1e6)
    assert stats["cost_usd"] == pytest.approx(
        (120 * 2 + 30 * 10 + 300 * 2 + 80 * 10 + 700 * 0.1 + 100 * 0.5) / 1e6
    )


@pytest.mark.parametrize("answered", [True, False])
def test_research_puts_the_spend_block_right_before_the_stats_line(
    researching: Any,
    monkeypatch: pytest.MonkeyPatch,
    capsys: pytest.CaptureFixture[str],
    answered: bool,
) -> None:
    if not answered:
        real = graph.run_graph
        monkeypatch.setattr(
            "mediathek.graph.run_graph",
            lambda *a, **k: real(*a, **k).model_copy(update={"answer": None}),
        )
    monkeypatch.setenv("MEDIATHEK_MODEL_PRICES", PRICED)
    researching()
    assert main(["research", "q"]) == 0
    lines = capsys.readouterr().out.splitlines()
    at = lines.index("Spend:")
    assert lines[at - 1] == ("complete" if answered else "    Ein Bericht.")
    assert [row.split("  ")[0] for row in lines[at + 1 : at + 4]] == [
        "planner",
        "search_worker ×2",  # noqa: RUF001
        "synthesiser",
    ]
    assert lines[at + 4].startswith("4 model calls, ")
    assert lines[at + 4].endswith(" s · $0.0020")
    assert lines[at + 5 :] == [HONESTY_LINE]


def test_plan_json_has_the_cost_and_one_planner_group(
    planning: Any, monkeypatch: pytest.MonkeyPatch, capsys: pytest.CaptureFixture[str]
) -> None:
    monkeypatch.setenv("MEDIATHEK_MODEL_PRICES", PRICED)
    planning()
    assert main(["plan", "q", "--json"]) == 0
    stats = json.loads(capsys.readouterr().out)["stats"]
    assert list(stats) == [
        "model",
        "model_calls",
        "input_tokens",
        "output_tokens",
        "latency_s",
        "cost_usd",
        "spend",
    ]
    (group,) = stats["spend"]
    assert (group["node"], group["instances"]) == ("planner", 1)
    assert stats["cost_usd"] == pytest.approx((120 * 2 + 30 * 10) / 1e6)


def test_a_failed_research_prints_the_suffix_on_its_stats_line(
    researching: Any, capsys: pytest.CaptureFixture[str]
) -> None:
    researching(scripted(TimeoutError("slow")))
    assert main(["research", "q"]) == 1
    lines = capsys.readouterr().err.splitlines()
    assert lines[1].endswith(" · $? (no price for fake-model)")


def test_without_any_price_research_names_every_model(
    researching: Any, monkeypatch: pytest.MonkeyPatch, capsys: pytest.CaptureFixture[str]
) -> None:
    monkeypatch.setenv("MEDIATHEK_MODEL_PRICES", "{}")
    researching()
    assert main(["research", "q"]) == 0
    out = capsys.readouterr().out
    assert " · $? (no price for fake-model, claude-haiku-5-5)" in out
    researching()
    assert main(["research", "q", "--json"]) == 0
    assert json.loads(capsys.readouterr().out)["stats"]["cost_usd"] is None


def test_ask_prices_its_one_baseline_group(
    asking: Any, monkeypatch: pytest.MonkeyPatch, capsys: pytest.CaptureFixture[str]
) -> None:
    monkeypatch.setenv("MEDIATHEK_MODEL_PRICES", PRICED)
    asking()
    assert main(["ask", "q"]) == 0
    assert " s · $0.0021" in capsys.readouterr().out
    asking()
    assert main(["ask", "q", "--json"]) == 0
    stats = json.loads(capsys.readouterr().out)["stats"]
    assert stats["cost_usd"] == pytest.approx((600 * 2 + 90 * 10) / 1e6)
    (group,) = stats["spend"]
    assert list(group) == GROUP_KEYS
    assert (group["node"], group["model"], group["model_calls"]) == ("baseline", "fake-model", 3)
    assert group["seconds"] == stats["latency_s"]


# -- a trace that was not sent (§17: B11, AC7) -----------------------------------------------

NOT_SENT = "trace not sent: Langfuse at http://localhost:3000 could not be reached"


def without_times(text: str) -> str:
    return re.sub(r"\d+\.\d s", "s", text)


def untraced(monkeypatch: pytest.MonkeyPatch, reachable: bool) -> None:
    """Keys set, with a fake Langfuse client and handler: nothing is sent anywhere."""

    class Client:
        def auth_check(self) -> bool:
            if not reachable:
                raise httpx.ConnectError("refused")
            return True

    monkeypatch.setenv("LANGFUSE_PUBLIC_KEY", "pk-junk")
    monkeypatch.setenv("LANGFUSE_SECRET_KEY", "sk-junk")
    monkeypatch.setenv("LANGFUSE_HOST", "http://localhost:3000")
    monkeypatch.setattr("mediathek.tracing.Langfuse", lambda **_: Client())
    monkeypatch.setattr("mediathek.tracing._Handler", lambda **_: BaseCallbackHandler())


@pytest.mark.parametrize("command", ["ask", "plan", "research"])
@pytest.mark.parametrize("as_json", [False, True])
def test_a_trace_that_was_not_sent_adds_one_line_on_stderr(
    asking: Any,
    planning: Any,
    researching: Any,
    monkeypatch: pytest.MonkeyPatch,
    capsys: pytest.CaptureFixture[str],
    command: str,
    as_json: bool,
) -> None:
    setup = {"ask": asking, "plan": planning, "research": researching}[command]
    argv = [command, "q", *(["--json"] if as_json else [])]
    setup()
    code = main(argv)
    plain = capsys.readouterr()
    assert plain.err == ""
    untraced(monkeypatch, reachable=False)
    setup()
    assert main(argv) == code == 0
    traced = capsys.readouterr()
    assert traced.err.splitlines() == [NOT_SENT]
    if as_json:
        assert set(json.loads(traced.out)) == set(json.loads(plain.out))
        assert "trace not sent" not in traced.out
    else:
        assert without_times(traced.out) == without_times(plain.out)
    untraced(monkeypatch, reachable=True)
    setup()
    assert main(argv) == 0
    assert capsys.readouterr().err == ""


def test_a_failed_command_keeps_its_exit_code_and_the_line_comes_last(
    planning: Any, monkeypatch: pytest.MonkeyPatch, capsys: pytest.CaptureFixture[str]
) -> None:
    untraced(monkeypatch, reachable=False)
    planning(scripted(TimeoutError("slow")))
    assert main(["plan", "q"]) == 1
    err = capsys.readouterr().err
    assert err.splitlines()[-1] == NOT_SENT
    assert "Traceback" not in err
