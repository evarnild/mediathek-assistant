import pytest

from mediathek.cli import NOT_IMPLEMENTED, main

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
