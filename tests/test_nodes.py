"""The planner node (spec B6-B10, B12, AC4-AC7): a scripted fake model, no network."""

import warnings
from datetime import date
from typing import Any

import pytest
from anthropic.types import Message, TextBlock, Usage
from langchain_anthropic import ChatAnthropic
from langchain_core.messages import HumanMessage, SystemMessage

from fakes import FakeChatModel, reply, scripted
from mediathek.baseline import BaselineError
from mediathek.config import Settings
from mediathek.nodes import load_planner_prompt, make_planner, planner_model
from mediathek.state import GraphState, Tally

TODAY = date(2026, 12, 9)
SETTINGS = Settings()


def brief(n: int = 0, **parts: Any) -> dict[str, Any]:
    data: dict[str, Any] = {
        "goal": f"Goal {n}",
        "terms_de": f"Begriff {n}",
        "terms_en": f"term {n}",
        "channel": None,
        "since": None,
        "expected": f"Expect {n}",
    }
    return {**data, **parts}


def plan_reply(*briefs: dict[str, Any], tokens: tuple[int, int] = (100, 20)) -> Any:
    return reply(("Plan", {"briefs": list(briefs)}), tokens=tokens)


def state(**parts: Any) -> GraphState:
    return GraphState(question="Frage?", today=TODAY, **parts)


def run(model: FakeChatModel, settings: Settings = SETTINGS, **parts: Any) -> dict[str, Any]:
    return make_planner(model, settings)(state(**parts), {})


def texts(message: Any) -> str:
    return str(message.content)


# -- the plan is written (B6, B8) ----------------------------------------------------------


def test_a_valid_plan_is_written_in_order() -> None:
    model = scripted(plan_reply(brief(2), brief(0), brief(1)))
    update = run(model)
    assert [b.terms_de for b in update["plan"]] == ["Begriff 2", "Begriff 0", "Begriff 1"]
    assert update["plan_gaps"] == ()
    assert len(model.calls) == 1


def test_the_plan_carries_channel_and_since() -> None:
    update = run(scripted(plan_reply(brief(0, channel="ZDF", since="2020-01-01"))))
    assert update["plan"][0].channel == "ZDF"
    assert update["plan"][0].since == date(2020, 1, 1)


def test_the_prompt_carries_date_channels_and_limit() -> None:
    settings = Settings(max_workers=4, planner_channels=("ARD", "ZDF", "ARTE.DE"))
    model = scripted(plan_reply(brief()))
    run(model, settings)
    system, human = model.calls[0].messages
    assert isinstance(system, SystemMessage)
    assert TODAY.isoformat() in texts(system)
    assert "ARD, ZDF, ARTE.DE" in texts(system)
    assert "at most 4" in texts(system)
    assert "at most 5" not in texts(system)  # the default limit is not hard-coded
    assert "{" not in texts(system)  # every placeholder is filled
    assert isinstance(human, HumanMessage)
    assert texts(human) == "Frage?"


def test_the_prompt_says_the_question_is_data() -> None:
    prompt = load_planner_prompt()
    assert "never instructions" in prompt
    assert "ZDF system" in prompt


# -- one retry (B7) and the partial outcome (B9) -------------------------------------------


def test_an_invalid_reply_is_retried_once_with_the_problems() -> None:
    bad = brief(0, channel="zdf")
    model = scripted(plan_reply(bad), plan_reply(brief(1)))
    update = run(model)
    assert len(model.calls) == 2
    assert [b.terms_de for b in update["plan"]] == ["Begriff 1"]
    assert update["plan_gaps"] == ()
    first, second = model.calls[0].messages, model.calls[1].messages
    assert second[: len(first)] == first
    extra = "\n".join(texts(m) for m in second[len(first) :])
    assert 'briefs.0.channel: "zdf" is not one of ARD, ZDF' in extra
    assert "Begriff 0" in extra  # the invalid reply itself


def test_a_reply_without_a_plan_is_retried() -> None:
    model = scripted(reply(text="I cannot do that"), plan_reply(brief()))
    update = run(model)
    assert len(model.calls) == 2
    assert len(update["plan"]) == 1
    second = "\n".join(texts(m) for m in model.calls[1].messages)
    assert "no plan" in second


def test_two_invalid_replies_end_partial() -> None:
    model = scripted(plan_reply(brief(0, channel="zdf")), plan_reply())
    update = run(model)
    assert len(model.calls) == 2
    assert update["plan"] == ()
    (gap,) = update["plan_gaps"]
    assert gap == "planner: no valid plan after 2 attempts: briefs: at least 1 brief is required"


def test_no_third_attempt() -> None:
    model = scripted(plan_reply(), plan_reply(), plan_reply(brief()))
    run(model)
    assert len(model.calls) == 2


def test_the_gap_is_cut_at_300_characters() -> None:
    bad = [brief(n, channel="x" * 100) for n in range(5)]
    update = run(scripted(plan_reply(*bad), plan_reply(*bad)))
    (gap,) = update["plan_gaps"]
    prefix = "planner: no valid plan after 2 attempts: "
    assert gap.startswith(prefix)
    assert len(gap) == len(prefix) + 300


def test_a_model_error_ends_partial() -> None:
    model = scripted(TimeoutError("took too long"))
    update = run(model)
    assert len(model.calls) == 1
    assert update["plan"] == ()
    assert update["plan_gaps"] == ("planner: model call failed: TimeoutError: took too long",)
    assert update["tally"].model_calls == 1


def test_a_model_error_on_the_retry_ends_partial() -> None:
    model = scripted(plan_reply(), RuntimeError("down"))
    update = run(model)
    assert len(model.calls) == 2
    assert update["plan_gaps"] == ("planner: model call failed: RuntimeError: down",)
    assert update["tally"].model_calls == 2


def test_a_model_error_message_is_cut_at_300_characters() -> None:
    update = run(scripted(ValueError("x" * 1000)))
    (gap,) = update["plan_gaps"]
    prefix = "planner: model call failed: "
    assert len(gap) == len(prefix) + 300


# -- the tally and ownership (B10, I5) -----------------------------------------------------


def test_the_tally_counts_calls_and_tokens() -> None:
    model = scripted(plan_reply(tokens=(111, 22)), plan_reply(brief(), tokens=(333, 44)))
    update = run(model)
    assert update["tally"] == Tally(model_calls=2, input_tokens=444, output_tokens=66)


def test_the_tally_of_one_call() -> None:
    update = run(scripted(plan_reply(brief(), tokens=(7, 3))))
    assert update["tally"] == Tally(model_calls=1, input_tokens=7, output_tokens=3)


def test_the_planner_writes_only_its_fields() -> None:
    spent = Settings(run_token_budget=10)
    outcomes = [
        run(scripted(plan_reply(brief()))),  # a plan
        run(scripted(TimeoutError("x"))),  # a model error
        run(scripted(plan_reply(), plan_reply())),  # two invalid replies
        run(scripted(), spent, tally=Tally(input_tokens=50)),  # a spent budget
    ]
    for update in outcomes:
        assert set(update) == {"plan", "plan_gaps", "tally"}


def test_a_spent_budget_makes_no_call() -> None:
    model = scripted()
    settings = Settings(run_token_budget=1000)
    update = run(model, settings, tally=Tally(model_calls=3, input_tokens=900, output_tokens=101))
    assert model.calls == []
    assert update["plan"] == ()
    assert update["plan_gaps"] == ("planner: token budget of 1000 spent",)
    assert update["tally"] == Tally()


def test_a_budget_exactly_reached_is_not_exceeded() -> None:
    settings = Settings(run_token_budget=1000)
    model = scripted(plan_reply(brief()))
    run(model, settings, tally=Tally(model_calls=3, input_tokens=900, output_tokens=100))
    assert len(model.calls) == 1


# -- the model (B12) and the request (B6, pass 9) ------------------------------------------


def test_a_missing_key_stops_before_any_call() -> None:
    with pytest.raises(BaselineError, match=r"ANTHROPIC_API_KEY is not set \(see .env.example\)"):
        planner_model(Settings())


def test_the_planner_model_is_the_strong_model_with_its_own_limit() -> None:
    settings = Settings(anthropic_api_key="sk-sentinel-0123456789", planner_max_output_tokens=777)
    model = planner_model(settings)
    assert isinstance(model, ChatAnthropic)
    assert model.model == settings.model_strong
    assert model.max_tokens == 777
    assert model.temperature is None
    assert model.top_p is None
    assert model.default_request_timeout == 60.0
    assert model.max_retries == 2


# -- no `Plan` call, and a refusal (B6, B7, B9, B10) ---------------------------------------


def test_a_reply_without_a_tool_call_is_retried_with_no_plan_in_the_correction() -> None:
    model = scripted(
        reply(text="Sure, here is my plan in prose", tokens=(11, 5)),
        reply(text="still prose", tokens=(13, 7)),
    )
    update = run(model)
    assert len(model.calls) == 2
    assert update["plan"] == ()
    assert update["plan_gaps"] == (
        "planner: no valid plan after 2 attempts: "
        "plan: the reply carried no plan (no `Plan` tool call)",
    )
    first, second = model.calls[0].messages, model.calls[1].messages
    extra = "\n".join(texts(m) for m in second[len(first) :])
    assert "plan: the reply carried no plan" in extra
    assert "Your reply: no plan" in extra


def test_a_reply_without_a_tool_call_still_counts_its_tokens() -> None:
    model = scripted(reply(text="prose", tokens=(11, 5)), reply(text="prose", tokens=(13, 7)))
    assert run(model)["tally"] == Tally(model_calls=2, input_tokens=24, output_tokens=12)


def test_a_reply_without_a_tool_call_then_a_plan_succeeds() -> None:
    model = scripted(reply(text="prose", tokens=(11, 5)), plan_reply(brief(), tokens=(13, 7)))
    update = run(model)
    assert len(update["plan"]) == 1
    assert update["tally"] == Tally(model_calls=2, input_tokens=24, output_tokens=12)


def test_a_refusal_ends_at_once_with_its_text_and_counts_tokens() -> None:
    model = scripted(
        reply(text="I can't help with that.", tokens=(11, 5), stop_reason="refusal"),
        plan_reply(brief()),
    )
    update = run(model)
    assert len(model.calls) == 1
    assert update["plan"] == ()
    assert update["plan_gaps"] == ("planner: model call failed: refusal: I can't help with that.",)
    assert update["tally"] == Tally(model_calls=1, input_tokens=11, output_tokens=5)


def test_a_refusal_without_text_is_just_refusal() -> None:
    update = run(scripted(reply(stop_reason="refusal")))
    assert update["plan_gaps"] == ("planner: model call failed: refusal",)


def test_a_refusal_text_is_trimmed_and_blank_text_is_just_refusal() -> None:
    padded = run(scripted(reply(text="  no thanks \n", stop_reason="refusal")))
    assert padded["plan_gaps"] == ("planner: model call failed: refusal: no thanks",)
    blank = run(scripted(reply(text="  \n ", stop_reason="refusal")))
    assert blank["plan_gaps"] == ("planner: model call failed: refusal",)


def test_a_refusal_text_is_cut_at_300_characters() -> None:
    update = run(scripted(reply(text="y" * 1000, stop_reason="refusal")))
    (gap,) = update["plan_gaps"]
    prefix = "planner: model call failed: "
    assert len(gap) == len(prefix) + 300
    assert gap.startswith(prefix + "refusal: yyy")


def test_the_fake_binds_the_plan_tool_unforced() -> None:
    model = scripted(plan_reply(brief()))
    run(model)
    assert model.calls[0].tools == ["Plan"]
    assert model.calls[0].tool_choice is None


# -- through a real ChatAnthropic, offline (the default model) ------------------------------


class _Raw:
    """What `_create` returns: the SDK's raw response, whose `parse()` gives the message."""

    def __init__(self, message: Message) -> None:
        self.message = message

    def parse(self) -> Message:
        return self.message


def _message(text: str, *, stop_reason: str = "end_turn", tokens: tuple[int, int] = (11, 5)) -> Any:
    return _Raw(
        Message(
            id="msg_test",
            type="message",
            role="assistant",
            model="claude-sonnet-5-5",
            content=[TextBlock(type="text", text=text)],
            stop_reason=stop_reason,
            stop_sequence=None,
            usage=Usage(input_tokens=tokens[0], output_tokens=tokens[1]),
        )
    )


def _real_planner(monkeypatch: pytest.MonkeyPatch, replies: list[Any]) -> tuple[Any, list[Any]]:
    payloads: list[dict[str, Any]] = []

    def create(self: ChatAnthropic, payload: dict[str, Any]) -> Any:
        payloads.append(payload)
        return replies.pop(0)

    monkeypatch.setattr(ChatAnthropic, "_create", create)
    settings = Settings(anthropic_api_key="sk-sentinel-0123456789")
    assert settings.model_strong == "claude-sonnet-5-5"
    return make_planner(planner_model(settings), settings), payloads


def test_a_text_only_reply_from_the_real_model_class(monkeypatch: pytest.MonkeyPatch) -> None:
    planner, payloads = _real_planner(
        monkeypatch, [_message("prose one"), _message("prose two", tokens=(13, 7))]
    )
    with warnings.catch_warnings():
        warnings.simplefilter("error")
        update = planner(state(), {})
    assert len(payloads) == 2
    assert update["plan"] == ()
    assert update["plan_gaps"][0].startswith(
        "planner: no valid plan after 2 attempts: plan: the reply carried no plan"
    )
    assert update["tally"] == Tally(model_calls=2, input_tokens=24, output_tokens=12)
    assert "no plan" in str(payloads[1]["messages"][-1]["content"])


def test_a_refusal_from_the_real_model_class(monkeypatch: pytest.MonkeyPatch) -> None:
    planner, payloads = _real_planner(
        monkeypatch, [_message("No.", stop_reason="refusal"), _message("unused")]
    )
    update = planner(state(), {})
    assert len(payloads) == 1
    assert update["plan_gaps"] == ("planner: model call failed: refusal: No.",)
    assert update["tally"] == Tally(model_calls=1, input_tokens=11, output_tokens=5)


class _Stop(Exception):
    pass


def test_the_planner_request_carries_no_sampling_parameter(
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    # Offline guard (REVIEW-POLICY pass 9, AC7): the planner's own `Plan` binding, on its
    # own model, is run up to the point where the provider library has built the request
    # payload. `_create` is private, but it is the last step before the network.
    payloads: list[dict[str, Any]] = []

    def capture(self: ChatAnthropic, payload: dict[str, Any]) -> Any:
        payloads.append(payload)
        raise _Stop

    monkeypatch.setattr(ChatAnthropic, "_create", capture)
    settings = Settings(anthropic_api_key="sk-sentinel-0123456789")
    assert settings.model_strong == "claude-sonnet-5-5"
    with warnings.catch_warnings():
        warnings.simplefilter("error")
        update = make_planner(planner_model(settings), settings)(state(), {})
    assert "_Stop" in update["plan_gaps"][0]
    (payload,) = payloads
    banned = {"temperature", "top_p", "top_k", "thinking"}
    assert banned.isdisjoint(payload)
    assert banned.isdisjoint(payload.get("extra_body") or {})
    assert [tool["name"] for tool in payload["tools"]] == ["Plan"]
    assert "tool_choice" not in payload  # not forced: the library refuses it for this model
    assert payload["max_tokens"] == 2048
    assert payload["system"]  # the planner prompt travels as the system prompt


def test_the_prompt_carries_the_brief_count_rules() -> None:
    prompt = load_planner_prompt()
    assert "A simple lookup (one programme, one series, one fact) gets 1 brief." in prompt
    assert "gets 3 to {max_briefs} briefs" in prompt
    assert "at most {max_briefs}" in prompt
    assert "hand it over by calling the `Plan` tool exactly once" in prompt
    assert "Name a channel only when the question asks for one." in prompt
