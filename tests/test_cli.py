import copy
import json
from pathlib import Path
from typing import Any

import httpx
import pytest

from harness import MockClientFactory
from mediathek.api import MediathekClient
from mediathek.cli import NOT_IMPLEMENTED, main
from mediathek.config import Settings

SENTINEL = "sk-sentinel-0123456789"


def test_ask_stub(capsys: pytest.CaptureFixture[str]) -> None:
    assert main(["ask", "Hitzewelle"]) == 2
    out = capsys.readouterr()
    assert out.err.strip() == ("not implemented yet: the assistant arrives with the later intents")
    assert NOT_IMPLEMENTED in out.err
    assert out.out == ""


def test_config_output(capsys: pytest.CaptureFixture[str], monkeypatch: pytest.MonkeyPatch) -> None:
    assert main(["config"]) == 0
    out = capsys.readouterr().out
    assert "tracing: off" in out
    assert "anthropic_api_key: unset" in out
    assert "max_workers: 5" in out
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

FIXTURES = Path(__file__).parent / "fixtures" / "mediathekviewweb"


def recorded(name: str) -> dict[str, Any]:
    data: dict[str, Any] = json.loads((FIXTURES / name).read_text(encoding="utf-8"))
    response: dict[str, Any] = data["response"]
    return response


HITS = recorded("hits_hitzewelle_zdf.json")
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
    assert lines[0] == FIRST_LINE
    assert lines[1].startswith("2026-09-27  ZDF  43:06  Hitzewelle (S07/E05)  https://")
    assert lines[-1] == "3 hits (fetched)"
    assert len(lines) == 4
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
    served(recorded("incomplete_hit.json"))
    assert main(["search", "hitze"]) == 0
    lines = capsys.readouterr().out.splitlines()
    assert lines == [
        "2026-09-27  ZDF  10:00  Hitze im Test  https://example.org/video/1",
        "1 hits (fetched), 1 skipped",
    ]


def test_search_no_hits_is_success(served: Any, capsys: pytest.CaptureFixture[str]) -> None:
    served(recorded("empty_no_match.json"))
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
