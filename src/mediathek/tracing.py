"""Tracing adapter: the LangChain callbacks for one run, off without Langfuse keys."""

from langchain_core.callbacks import BaseCallbackHandler
from langfuse import Langfuse
from langfuse.langchain import CallbackHandler

from mediathek.config import Settings


def tracing_enabled(settings: Settings) -> bool:
    """Tracing is on only when both Langfuse keys are set (the one rule, used by the CLI too)."""
    return settings.langfuse_public_key is not None and settings.langfuse_secret_key is not None


def _make_handler(settings: Settings) -> BaseCallbackHandler:
    """Build the Langfuse handler for the installed SDK (v4-style API).

    Credentials live on the `Langfuse` client, which registers itself as the process
    singleton for its public key; the handler looks that client up by public key.
    Construction makes no network call: spans are exported in a background thread and a
    failure there is only logged as a warning, so Langfuse being down never fails a run.
    """
    assert settings.langfuse_public_key is not None
    assert settings.langfuse_secret_key is not None
    public_key = settings.langfuse_public_key.get_secret_value()
    # base_url, not host: the SDK lets LANGFUSE_BASE_URL in the environment beat `host`.
    Langfuse(
        public_key=public_key,
        secret_key=settings.langfuse_secret_key.get_secret_value(),
        base_url=settings.langfuse_host,
    )
    return CallbackHandler(public_key=public_key)


def run_callbacks(settings: Settings) -> list[BaseCallbackHandler]:
    """Return the callbacks for one run: none, or one Langfuse handler."""
    if not tracing_enabled(settings):
        return []
    return [_make_handler(settings)]
