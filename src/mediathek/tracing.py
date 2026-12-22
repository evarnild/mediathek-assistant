"""Tracing adapter: the LangChain callbacks for one run, off without Langfuse keys, and what
their spans carry."""

from contextlib import suppress
from typing import Any
from uuid import UUID

from langchain_core.callbacks import BaseCallbackHandler
from langfuse import Langfuse
from langfuse.langchain import CallbackHandler
from pydantic_core import to_jsonable_python

from mediathek.answering import ReadTask
from mediathek.config import Settings
from mediathek.state import WorkerTask


def tracing_enabled(settings: Settings) -> bool:
    """Tracing is on only when both Langfuse keys are set (the one rule, used by the CLI too)."""
    return settings.langfuse_public_key is not None and settings.langfuse_secret_key is not None


def _task_metadata(inputs: object) -> dict[str, Any]:
    """What tells parallel instances apart in a trace: the position and the brief's goal."""
    if isinstance(inputs, WorkerTask):
        return {"position": inputs.position, "goal": inputs.brief.goal}
    if isinstance(inputs, ReadTask):
        return {"position": inputs.entry.position, "goal": inputs.goal}
    return {}


class ReadableRuns(BaseCallbackHandler):
    """A callback mixin (§17 B9): worker and reader runs carry `position` and `goal`, and
    inputs and outputs go on as JSON types, never Python objects.

    It goes ahead of the real handler in the bases. Tracing never fails a run: a value that
    can't be converted goes on untouched, and an error in the handler's hook is dropped.
    """

    def on_chain_start(
        self,
        serialized: dict[str, Any] | None,
        inputs: Any,
        *,
        run_id: UUID,
        parent_run_id: UUID | None = None,
        tags: list[str] | None = None,
        metadata: dict[str, Any] | None = None,
        **kwargs: Any,
    ) -> Any:
        with suppress(Exception):
            extra = _task_metadata(inputs)
            if extra:
                metadata = {**(metadata or {}), **extra}
        with suppress(Exception):
            inputs = to_jsonable_python(inputs)
        with suppress(Exception):
            return super().on_chain_start(
                serialized,  # type: ignore[arg-type]  # Langfuse takes None
                inputs,
                run_id=run_id,
                parent_run_id=parent_run_id,
                tags=tags,
                metadata=metadata,
                **kwargs,
            )

    def on_chain_end(
        self,
        outputs: Any,
        *,
        run_id: UUID,
        parent_run_id: UUID | None = None,
        **kwargs: Any,
    ) -> Any:
        with suppress(Exception):
            outputs = to_jsonable_python(outputs)
        with suppress(Exception):
            return super().on_chain_end(
                outputs, run_id=run_id, parent_run_id=parent_run_id, **kwargs
            )


class _Handler(ReadableRuns, CallbackHandler):
    """The Langfuse handler with readable runs."""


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
    return _Handler(public_key=public_key)


def run_callbacks(settings: Settings) -> list[BaseCallbackHandler]:
    """Return the callbacks for one run: none, or one Langfuse handler."""
    if not tracing_enabled(settings):
        return []
    return [_make_handler(settings)]
