from pathlib import Path

import pytest
from pydantic import ValidationError

from mediathek import __version__
from mediathek.cli import main
from mediathek.config import Settings, load_settings

SENTINEL = "sk-sentinel-0123456789"


def test_defaults() -> None:
    s = Settings()
    assert s.model_strong == "claude-sonnet-5-5"
    assert s.model_cheap == "claude-haiku-5-5"
    assert s.model_prices == {
        "claude-sonnet-5-5": (2.00, 10.00),
        "claude-haiku-5-5": (0.10, 0.50),
    }
    assert s.max_workers == 5
    assert s.max_verifier_loops == 2
    assert s.run_token_budget == 200_000
    assert s.http_timeout_s == 20.0
    assert s.user_agent == f"mediathek-assistant/{__version__} (research prototype)"
    assert s.cache_dir == Path("data/cache")
    assert s.api_min_interval_s == 1.0
    assert s.baseline_max_steps == 12
    assert s.baseline_subtitle_chars == 12_000
    assert s.baseline_max_output_tokens == 4_096
    assert s.planner_max_output_tokens == 2_048
    assert s.worker_search_size == 25
    assert s.worker_max_output_tokens == 1_024
    assert s.planner_channels[:3] == ("ARD", "ZDF", "3Sat")
    assert "ZDF-tivi" in s.planner_channels
    assert len(s.planner_channels) == 19
    assert s.anthropic_api_key is None
    assert s.langfuse_public_key is None
    assert s.langfuse_secret_key is None
    assert s.langfuse_host == "https://cloud.langfuse.com"


def test_env_beats_dotenv(monkeypatch: pytest.MonkeyPatch, tmp_path: Path) -> None:
    (tmp_path / ".env").write_text("MEDIATHEK_MAX_WORKERS=4\n")
    assert load_settings().max_workers == 4
    monkeypatch.setenv("MEDIATHEK_MAX_WORKERS", "3")
    assert load_settings().max_workers == 3


def test_credentials_from_env(monkeypatch: pytest.MonkeyPatch) -> None:
    monkeypatch.setenv("LANGFUSE_HOST", "https://lf.example")
    monkeypatch.setenv("ANTHROPIC_API_KEY", SENTINEL)
    s = load_settings()
    assert s.langfuse_host == "https://lf.example"
    assert s.anthropic_api_key is not None
    assert s.anthropic_api_key.get_secret_value() == SENTINEL


@pytest.mark.parametrize(
    ("name", "value"),
    [
        ("MEDIATHEK_MAX_WORKERS", "0"),
        ("MEDIATHEK_MAX_WORKERS", "6"),
        ("MEDIATHEK_MAX_VERIFIER_LOOPS", "0"),
        ("MEDIATHEK_MAX_VERIFIER_LOOPS", "3"),
        ("MEDIATHEK_HTTP_TIMEOUT_S", "0"),
        ("MEDIATHEK_RUN_TOKEN_BUDGET", "-1"),
        ("MEDIATHEK_API_MIN_INTERVAL_S", "0.5"),
        ("MEDIATHEK_BASELINE_MAX_STEPS", "1"),
        ("MEDIATHEK_BASELINE_MAX_STEPS", "31"),
        ("MEDIATHEK_BASELINE_SUBTITLE_CHARS", "999"),
        ("MEDIATHEK_BASELINE_SUBTITLE_CHARS", "50001"),
        ("MEDIATHEK_BASELINE_MAX_OUTPUT_TOKENS", "255"),
        ("MEDIATHEK_BASELINE_MAX_OUTPUT_TOKENS", "16385"),
        ("MEDIATHEK_PLANNER_MAX_OUTPUT_TOKENS", "255"),
        ("MEDIATHEK_PLANNER_MAX_OUTPUT_TOKENS", "8193"),
        ("MEDIATHEK_PLANNER_CHANNELS", "[]"),
        ("MEDIATHEK_WORKER_SEARCH_SIZE", "0"),
        ("MEDIATHEK_WORKER_SEARCH_SIZE", "51"),
        ("MEDIATHEK_WORKER_MAX_OUTPUT_TOKENS", "255"),
        ("MEDIATHEK_WORKER_MAX_OUTPUT_TOKENS", "4097"),
    ],
)
def test_invalid(monkeypatch: pytest.MonkeyPatch, name: str, value: str) -> None:
    monkeypatch.setenv(name, value)
    with pytest.raises(ValidationError) as info:
        load_settings()
    field = name.removeprefix("MEDIATHEK_").lower()
    assert field in str(info.value)


def test_blank_credentials_are_unset(tmp_path: Path) -> None:
    (tmp_path / ".env").write_text(
        "ANTHROPIC_API_KEY=\nLANGFUSE_PUBLIC_KEY=\nLANGFUSE_SECRET_KEY= \n"
    )
    s = load_settings()
    assert s.anthropic_api_key is None
    assert s.langfuse_public_key is None
    assert s.langfuse_secret_key is None


def test_secret_not_shown(monkeypatch: pytest.MonkeyPatch) -> None:
    monkeypatch.setenv("ANTHROPIC_API_KEY", SENTINEL)
    monkeypatch.setenv("LANGFUSE_SECRET_KEY", SENTINEL)
    s = load_settings()
    assert SENTINEL not in repr(s)
    assert SENTINEL not in str(s)


def test_unrelated_dotenv_key_is_ignored(tmp_path: Path) -> None:
    (tmp_path / ".env").write_text("OTHER=1")
    assert load_settings().max_workers == 5


def test_whitespace_environment_credential_is_unset(monkeypatch: pytest.MonkeyPatch) -> None:
    monkeypatch.setenv("LANGFUSE_SECRET_KEY", " ")
    monkeypatch.setenv("LANGFUSE_PUBLIC_KEY", "pk-sentinel")
    s = load_settings()
    assert s.langfuse_secret_key is None


@pytest.mark.parametrize(
    ("name", "value", "field"),
    [
        ("MEDIATHEK_BASELINE_MAX_STEPS", "2", "baseline_max_steps"),
        ("MEDIATHEK_BASELINE_MAX_STEPS", "30", "baseline_max_steps"),
        ("MEDIATHEK_BASELINE_SUBTITLE_CHARS", "1000", "baseline_subtitle_chars"),
        ("MEDIATHEK_BASELINE_SUBTITLE_CHARS", "50000", "baseline_subtitle_chars"),
        ("MEDIATHEK_BASELINE_MAX_OUTPUT_TOKENS", "256", "baseline_max_output_tokens"),
        ("MEDIATHEK_BASELINE_MAX_OUTPUT_TOKENS", "16384", "baseline_max_output_tokens"),
    ],
)
def test_baseline_limits_accept_their_bounds(
    monkeypatch: pytest.MonkeyPatch, name: str, value: str, field: str
) -> None:
    monkeypatch.setenv(name, value)
    assert getattr(load_settings(), field) == int(value)


@pytest.mark.parametrize("value", ["256", "8192"])
def test_planner_setting_ranges(monkeypatch: pytest.MonkeyPatch, value: str) -> None:
    monkeypatch.setenv("MEDIATHEK_PLANNER_MAX_OUTPUT_TOKENS", value)
    assert load_settings().planner_max_output_tokens == int(value)


@pytest.mark.parametrize(
    ("name", "value", "field"),
    [
        ("MEDIATHEK_WORKER_SEARCH_SIZE", "1", "worker_search_size"),
        ("MEDIATHEK_WORKER_SEARCH_SIZE", "50", "worker_search_size"),
        ("MEDIATHEK_WORKER_MAX_OUTPUT_TOKENS", "256", "worker_max_output_tokens"),
        ("MEDIATHEK_WORKER_MAX_OUTPUT_TOKENS", "4096", "worker_max_output_tokens"),
    ],
)
def test_worker_setting_ranges(
    monkeypatch: pytest.MonkeyPatch, name: str, value: str, field: str
) -> None:
    monkeypatch.setenv(name, value)
    assert getattr(load_settings(), field) == int(value)


def test_planner_channels_come_from_a_json_list(monkeypatch: pytest.MonkeyPatch) -> None:
    monkeypatch.setenv("MEDIATHEK_PLANNER_CHANNELS", '["ZDF", "ARD"]')
    assert load_settings().planner_channels == ("ZDF", "ARD")


def test_reader_and_synthesiser_defaults() -> None:
    s = Settings()
    assert s.reader_hits == 4
    assert s.reader_subtitle_chars == 12_000
    assert s.reader_max_output_tokens == 1_024
    assert s.synthesiser_max_output_tokens == 4_096


@pytest.mark.parametrize(
    ("name", "low", "high"),
    [
        ("reader_hits", 1, 5),
        ("reader_subtitle_chars", 1_000, 50_000),
        ("reader_max_output_tokens", 256, 4_096),
        ("synthesiser_max_output_tokens", 256, 16_384),
    ],
)
def test_reader_setting_ranges(
    monkeypatch: pytest.MonkeyPatch, name: str, low: int, high: int
) -> None:
    for ok in (low, high):
        monkeypatch.setenv(f"MEDIATHEK_{name.upper()}", str(ok))
        assert getattr(load_settings(), name) == ok
    for bad in (low - 1, high + 1):
        monkeypatch.setenv(f"MEDIATHEK_{name.upper()}", str(bad))
        with pytest.raises(ValidationError):
            load_settings()


def test_model_prices_come_from_the_environment_as_json(monkeypatch: pytest.MonkeyPatch) -> None:
    monkeypatch.setenv("MEDIATHEK_MODEL_PRICES", '{"x": [1, 2]}')
    assert load_settings().model_prices == {"x": (1.0, 2.0)}
    monkeypatch.setenv("MEDIATHEK_MODEL_PRICES", "{}")
    assert load_settings().model_prices == {}


@pytest.mark.parametrize("value", ['{"x": [-1, 2]}', '{"x": [1, -2]}', '{"x": [1]}', "not json"])
def test_bad_model_prices_are_a_settings_error_naming_the_variable(
    monkeypatch: pytest.MonkeyPatch, capsys: pytest.CaptureFixture[str], value: str
) -> None:
    monkeypatch.setenv("MEDIATHEK_MODEL_PRICES", value)
    with pytest.raises(ValidationError, match="model_prices"):
        load_settings()
    assert main(["config"]) == 1
    err = capsys.readouterr().err
    assert "invalid setting model_prices" in err
    assert "Traceback" not in err
