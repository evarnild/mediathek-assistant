"""The one typed settings object: every limit, model name and credential lives here."""

import json
from pathlib import Path
from typing import Annotated, Any

from pydantic import Field, NonNegativeFloat, SecretStr, field_validator
from pydantic_settings import BaseSettings, NoDecode, SettingsConfigDict

from mediathek import __version__

# MediathekView channel names as the film list spells them (§8 spec, Assumptions); confirmed
# live for `ZDF` and `ZDF-tivi` only.
DEFAULT_CHANNELS = (
    "ARD",
    "ZDF",
    "3Sat",
    "ARTE.DE",
    "BR",
    "HR",
    "MDR",
    "NDR",
    "RBB",
    "SR",
    "SWR",
    "WDR",
    "PHOENIX",
    "KiKA",
    "ZDF-tivi",
    "DW",
    "Funk.net",
    "ORF",
    "SRF",
)


class Settings(BaseSettings):
    """Settings from the environment and a `.env` file; the environment wins."""

    model_config = SettingsConfigDict(
        env_prefix="MEDIATHEK_",
        env_file=".env",
        extra="ignore",
    )

    # Current Claude 5 model IDs as of 2026-12, overridable with MEDIATHEK_MODEL_*.
    # Strong: planner, synthesiser, verifier (the owner chose Sonnet 5.5 for now).
    model_strong: str = "claude-sonnet-5-5"
    # Cheap: workers.
    model_cheap: str = "claude-haiku-5-5"

    # §17 B3: USD per million (input, output) tokens per model id, from the Claude API model
    # table (cached 2026-11-03). Haiku's is the rate for prompts up to 100K tokens ($0.50 /
    # $2.50 beyond), far above this project's calls (spec I4). NoDecode: the validator below
    # parses the JSON, so malformed input is a settings error like any other.
    model_prices: Annotated[dict[str, tuple[NonNegativeFloat, NonNegativeFloat]], NoDecode] = {
        "claude-sonnet-5-5": (2.00, 10.00),
        "claude-haiku-5-5": (0.10, 0.50),
    }

    max_workers: int = Field(default=5, ge=1, le=5)
    max_verifier_loops: int = Field(default=2, ge=1, le=2)
    run_token_budget: int = Field(default=200_000, gt=0)
    http_timeout_s: float = Field(default=20.0, gt=0)
    user_agent: str = f"mediathek-assistant/{__version__} (research prototype)"
    cache_dir: Path = Path("data/cache")
    # Minimum seconds between MediathekViewWeb request starts (outline: at most one per
    # second). It can be raised, never lowered below the outline's limit.
    api_min_interval_s: float = Field(default=1.0, ge=1.0)

    # The single-agent baseline (§4, spec B7): model calls per run, characters of subtitles
    # one read returns to the model, and output tokens per model call.
    baseline_max_steps: int = Field(default=12, ge=2, le=30)
    baseline_subtitle_chars: int = Field(default=12_000, ge=1_000, le=50_000)
    baseline_max_output_tokens: int = Field(default=4_096, ge=256, le=16_384)

    # The planner (§8, spec B4, B6): the channel names a brief may use, spelled as the film
    # list spells them (matched exactly, case-sensitively; the baseline's search tool lists
    # them too), and output tokens per call.
    planner_channels: tuple[str, ...] = Field(default=DEFAULT_CHANNELS, min_length=1)
    planner_max_output_tokens: int = Field(default=2_048, ge=256, le=8_192)

    # The search workers (§9, spec B6, B7): hits asked of the service per query, and output
    # tokens per worker model call.
    worker_search_size: int = Field(default=25, ge=1, le=50)
    worker_max_output_tokens: int = Field(default=1_024, ge=256, le=4_096)

    # The subtitle reader and the synthesiser (§15, spec B18): hits read per run, characters of
    # subtitles one reader is shown, and output tokens per reader and per synthesiser call.
    reader_hits: int = Field(default=4, ge=1, le=5)
    reader_subtitle_chars: int = Field(default=12_000, ge=1_000, le=50_000)
    reader_max_output_tokens: int = Field(default=1_024, ge=256, le=4_096)
    synthesiser_max_output_tokens: int = Field(default=4_096, ge=256, le=16_384)

    # Provider credentials keep the providers' standard names (no prefix).
    anthropic_api_key: SecretStr | None = Field(default=None, validation_alias="ANTHROPIC_API_KEY")
    langfuse_public_key: SecretStr | None = Field(
        default=None, validation_alias="LANGFUSE_PUBLIC_KEY"
    )
    langfuse_secret_key: SecretStr | None = Field(
        default=None, validation_alias="LANGFUSE_SECRET_KEY"
    )
    langfuse_host: str = Field(
        default="https://cloud.langfuse.com", validation_alias="LANGFUSE_HOST"
    )

    @field_validator("model_prices", mode="before")
    @classmethod
    def _prices_from_json(cls, value: Any) -> Any:
        if not isinstance(value, str):
            return value
        try:
            return json.loads(value)
        except json.JSONDecodeError as error:
            raise ValueError(f"MEDIATHEK_MODEL_PRICES: not valid JSON ({error})") from error

    @field_validator(
        "anthropic_api_key", "langfuse_public_key", "langfuse_secret_key", mode="before"
    )
    @classmethod
    def _blank_credential_is_unset(cls, value: Any) -> Any:
        """`KEY=` in .env.example copied to .env means unset, not an empty key."""
        if isinstance(value, str) and not value.strip():
            return None
        return value


def load_settings() -> Settings:
    """Load the settings from the environment and `.env` in the working directory."""
    return Settings()
