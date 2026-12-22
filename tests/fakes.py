"""A scripted chat model and a recording callback handler: the baseline's test doubles.

Nothing here touches the network or a model. The fake reports usage metadata, so the token
budget is testable, and it records what every call received (the tools and `tool_choice`).
"""

import threading
from collections.abc import Sequence
from dataclasses import dataclass, field
from typing import Any
from uuid import UUID

from langchain_core.callbacks import BaseCallbackHandler, CallbackManagerForLLMRun
from langchain_core.language_models import BaseChatModel
from langchain_core.messages import AIMessage, BaseMessage
from langchain_core.outputs import ChatGeneration, ChatResult
from langchain_core.runnables import Runnable
from pydantic import Field


@dataclass
class ModelCall:
    messages: list[BaseMessage]
    tools: list[str]
    tool_choice: str | None


def reply(
    *calls: tuple[str, dict[str, Any]],
    text: str = "",
    tokens: tuple[int, int] = (100, 20),
    stop_reason: str | None = None,
) -> AIMessage:
    """An AIMessage with tool calls `(name, args)`, usage `(input, output)` and a stop reason."""
    return AIMessage(
        content=text,
        tool_calls=[
            {"name": name, "args": args, "id": f"call-{index}-{name}", "type": "tool_call"}
            for index, (name, args) in enumerate(calls)
        ],
        response_metadata={} if stop_reason is None else {"stop_reason": stop_reason},
        usage_metadata={
            "input_tokens": tokens[0],
            "output_tokens": tokens[1],
            "total_tokens": sum(tokens),
        },
    )


class FakeChatModel(BaseChatModel):
    """Plays the queued replies in order; a queued exception is raised instead."""

    script: list[Any]
    calls: list[ModelCall] = Field(default_factory=list)
    model: str = "fake-model"

    @property
    def _llm_type(self) -> str:
        return "fake"

    def bind_tools(
        self, tools: Sequence[Any], *, tool_choice: str | None = None, **kwargs: Any
    ) -> Runnable[Any, AIMessage]:
        names = [
            str(getattr(tool, "name", None) or getattr(tool, "__name__", tool)) for tool in tools
        ]
        return self.bind(recorded_tools=names, recorded_choice=tool_choice)

    def _generate(
        self,
        messages: list[BaseMessage],
        stop: list[str] | None = None,
        run_manager: CallbackManagerForLLMRun | None = None,
        **kwargs: Any,
    ) -> ChatResult:
        self.calls.append(
            ModelCall(
                messages=list(messages),
                tools=kwargs.get("recorded_tools", []),
                tool_choice=kwargs.get("recorded_choice"),
            )
        )
        if not self.script:
            raise AssertionError("the model was called more often than scripted")
        item = self.script.pop(0)
        if isinstance(item, Exception):
            raise item
        return ChatResult(generations=[ChatGeneration(message=item)])


def scripted(*script: AIMessage | Exception) -> FakeChatModel:
    return FakeChatModel(script=list(script), calls=[])


class KeyedChatModel(BaseChatModel):
    """Answers by a key found in the last message, never by call order, so parallel workers
    sharing it get the same reply whichever calls first. Thread-safe."""

    by_key: dict[str, AIMessage]
    messages_seen: list[str] = Field(default_factory=list)
    lock: Any = Field(default_factory=threading.Lock)

    @property
    def _llm_type(self) -> str:
        return "keyed-fake"

    def bind_tools(self, tools: Sequence[Any], **kwargs: Any) -> Runnable[Any, AIMessage]:
        return self

    def _generate(
        self,
        messages: list[BaseMessage],
        stop: list[str] | None = None,
        run_manager: CallbackManagerForLLMRun | None = None,
        **kwargs: Any,
    ) -> ChatResult:
        last = str(messages[-1].content)
        with self.lock:
            self.messages_seen.append(last)
        for key, message in self.by_key.items():
            if key in last:
                return ChatResult(generations=[ChatGeneration(message=message)])
        raise AssertionError(f"no reply is keyed to: {last[:80]}")


@dataclass
class Event:
    kind: str  # "chain", "chat_model" or "tool"
    name: str
    run_id: UUID
    parent_run_id: UUID | None
    metadata: dict[str, Any] = field(default_factory=dict)


class Recorder(BaseCallbackHandler):
    """Records every run start with its parent, to check that one root holds them all."""

    def __init__(self) -> None:
        self.events: list[Event] = []
        self.chain_inputs: list[Any] = []
        self.chain_outputs: dict[UUID, Any] = {}

    def on_chain_start(
        self,
        serialized: dict[str, Any] | None,
        inputs: Any,
        *,
        run_id: UUID,
        parent_run_id: UUID | None = None,
        name: str | None = None,
        metadata: dict[str, Any] | None = None,
        **kwargs: Any,
    ) -> None:
        self.events.append(Event("chain", name or "", run_id, parent_run_id, metadata or {}))
        self.chain_inputs.append(inputs)

    def on_chain_end(self, outputs: Any, *, run_id: UUID, **kwargs: Any) -> None:
        self.chain_outputs[run_id] = outputs

    def on_chat_model_start(
        self,
        serialized: dict[str, Any] | None,
        messages: list[list[BaseMessage]],
        *,
        run_id: UUID,
        parent_run_id: UUID | None = None,
        name: str | None = None,
        **kwargs: Any,
    ) -> None:
        label = name or (serialized or {}).get("name", "")
        self.events.append(Event("chat_model", label, run_id, parent_run_id))

    def on_tool_start(
        self,
        serialized: dict[str, Any] | None,
        input_str: str,
        *,
        run_id: UUID,
        parent_run_id: UUID | None = None,
        name: str | None = None,
        **kwargs: Any,
    ) -> None:
        label = name or (serialized or {}).get("name", "")
        self.events.append(Event("tool", label, run_id, parent_run_id))

    def root_of(self, event: Event) -> Event:
        by_id = {e.run_id: e for e in self.events}
        while event.parent_run_id is not None:
            event = by_id[event.parent_run_id]
        return event
