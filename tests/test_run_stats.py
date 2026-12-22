"""The stats models and their builders (§17 B6, B7, B8): pure."""

from datetime import date

from mediathek.run_stats import baseline_stats, plan_stats, research_stats
from mediathek.spend import SpendLine, Tally
from mediathek.state import GraphState, WorkerResult

PRICES = {"strong": (2.00, 10.00), "cheap": (0.10, 0.50)}


def state() -> GraphState:
    lines = (
        SpendLine(
            node="planner",
            model="strong",
            model_calls=1,
            input_tokens=1_000,
            output_tokens=100,
            seconds=1.0,
        ),
        SpendLine(
            node="search_worker",
            position=1,
            model="cheap",
            model_calls=1,
            input_tokens=2_000,
            output_tokens=200,
            seconds=2.0,
        ),
    )
    return GraphState(
        question="q",
        today=date(2026, 12, 9),
        worker_results=(WorkerResult(brief=1, searches=3),),
        tally=Tally(model_calls=2, input_tokens=3_000, output_tokens=300),
        spend=lines,
    )


def test_plan_stats_keep_todays_fields_first_and_add_cost_and_spend() -> None:
    stats = plan_stats(state(), "strong", 1.26, PRICES)
    assert list(stats.model_dump()) == [
        "model",
        "model_calls",
        "input_tokens",
        "output_tokens",
        "latency_s",
        "cost_usd",
        "spend",
    ]
    assert stats.cost_usd == sum(g.cost_usd or 0 for g in stats.spend)
    assert stats.line() == "strong: 2 model calls, 3000+300 tokens, 1.3 s · $0.0033"


def test_research_stats_keep_todays_fields_first_and_add_cost_and_spend() -> None:
    stats = research_stats(state(), 4, 2.04, PRICES)
    assert list(stats.model_dump()) == [
        "model_calls",
        "input_tokens",
        "output_tokens",
        "searches",
        "subtitle_reads",
        "latency_s",
        "cost_usd",
        "spend",
    ]
    assert (stats.searches, stats.subtitle_reads, stats.latency_s) == (3, 0, 2.0)
    assert stats.line() == (
        "2 model calls, 3000+300 tokens, 3 searches, 0 subtitle reads, 2.0 s · $0.0033"
    )


def test_unpriced_stats_say_so() -> None:
    stats = plan_stats(state(), "strong", 0.0, {})
    assert stats.cost_usd is None
    assert stats.line().endswith(" · $? (no price for strong, cheap)")


def test_the_baselines_spend_is_one_group_with_its_counts_and_latency() -> None:
    stats = baseline_stats(
        model="strong",
        model_calls=3,
        tool_calls=2,
        input_tokens=1_000_000,
        output_tokens=100_000,
        searches=1,
        subtitle_reads=1,
        latency_s=4.125,
        prices=PRICES,
    )
    (group,) = stats.spend
    assert (group.node, group.model, group.instances) == ("baseline", "strong", 1)
    assert (group.model_calls, group.input_tokens, group.output_tokens) == (3, 1_000_000, 100_000)
    assert group.seconds == stats.latency_s == 4.125
    assert stats.cost_usd == group.cost_usd == 3.0
