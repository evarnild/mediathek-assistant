"""Spend lines, cost and the per-node summary (§17 B4, B5, AC3): pure."""

from typing import Any

import pytest
from pydantic import ValidationError

from mediathek.spend import (
    SpendLine,
    cost_suffix,
    line_cost,
    spend_block,
    summarise,
    total_cost,
    unpriced,
)

STRONG, CHEAP = "claude-sonnet-5-5", "claude-haiku-5-5"
PRICES = {STRONG: (2.00, 10.00), CHEAP: (0.10, 0.50)}


def line(node: str = "planner", model: str = STRONG, **parts: Any) -> SpendLine:
    values: dict[str, Any] = {
        "position": None,
        "model_calls": 1,
        "input_tokens": 0,
        "output_tokens": 0,
        "seconds": 0.0,
    }
    return SpendLine(node=node, model=model, **{**values, **parts})


def worker(position: int, tokens: tuple[int, int], seconds: float) -> SpendLine:
    return line(
        "search_worker",
        CHEAP,
        position=position,
        input_tokens=tokens[0],
        output_tokens=tokens[1],
        seconds=seconds,
    )


def test_a_line_costs_its_tokens_at_the_models_two_prices() -> None:
    priced = line(input_tokens=1_000_000, output_tokens=100_000)
    assert line_cost(priced, PRICES) == 3.0
    assert line_cost(line(model="other"), PRICES) is None


@pytest.mark.parametrize(
    "field", ["position", "model_calls", "input_tokens", "output_tokens", "seconds"]
)
def test_a_line_field_cannot_be_negative(field: str) -> None:
    bad: dict[str, Any] = {field: -1}
    with pytest.raises(ValidationError):
        line(**bad)


def test_groups_come_in_graph_order_with_sums_and_the_longest_seconds() -> None:
    lines = [
        line("zeta", STRONG),
        line("synthesiser", STRONG, input_tokens=5, seconds=4.0),
        worker(2, (200, 40), 1.5),
        line("alpha", STRONG),
        line("baseline", STRONG),
        line("subtitle_reader", CHEAP, position=1),
        worker(3, (300, 60), 0.5),
        line("planner", STRONG, input_tokens=50, output_tokens=10, seconds=2.0),
        worker(1, (100, 20), 1.0),
    ]
    groups = summarise(lines, PRICES)
    assert [g.node for g in groups] == [
        "planner",
        "search_worker",
        "subtitle_reader",
        "synthesiser",
        "baseline",
        "alpha",
        "zeta",
    ]
    workers = groups[1]
    assert (workers.instances, workers.model_calls) == (3, 3)
    assert (workers.input_tokens, workers.output_tokens) == (600, 120)
    assert workers.seconds == 1.5
    assert [p.position for p in workers.lines] == [1, 2, 3]
    assert [p.input_tokens for p in workers.lines] == [100, 200, 300]
    assert [p.cost_usd for p in workers.lines] == pytest.approx([0.00002, 0.00004, 0.00006])
    assert workers.cost_usd == pytest.approx(0.00012)
    assert (groups[0].instances, groups[0].seconds) == (1, 2.0)


def test_one_node_on_two_models_is_two_groups() -> None:
    groups = summarise([line(model=STRONG), line(model=CHEAP)], PRICES)
    assert [(g.node, g.model, g.instances) for g in groups] == [
        ("planner", CHEAP, 1),
        ("planner", STRONG, 1),
    ]


def test_an_unpriced_model_makes_its_group_and_the_total_unknown() -> None:
    lines = [
        line(input_tokens=1_000_000),
        line("search_worker", "x", position=1, input_tokens=1),
        line("subtitle_reader", "y", position=1),
        line("synthesiser", "x"),
    ]
    groups = summarise(lines, PRICES)
    assert [g.cost_usd for g in groups] == [2.0, None, None, None]
    assert total_cost(groups) is None
    assert unpriced(groups) == ("x", "y")
    assert cost_suffix(groups) == " · $? (no price for x, y)"


def test_the_total_and_the_suffix_sum_the_groups() -> None:
    groups = summarise(
        [line(input_tokens=5_000, output_tokens=200), worker(1, (1_000, 400), 0.0)], PRICES
    )
    assert total_cost(groups) == pytest.approx(0.0123)
    assert unpriced(groups) == ()
    assert cost_suffix(groups) == " · $0.0123"


def test_the_spend_block_is_one_row_per_group() -> None:
    lines = [worker(n, (100, 20), seconds) for n, seconds in ((1, 0.4), (2, 1.2), (3, 0.9))]
    lines.append(line(model="x", input_tokens=7, output_tokens=3, seconds=2.26))
    assert spend_block(summarise(lines, PRICES)) == [
        "Spend:",
        "planner  x  1 calls  7+3 tokens  2.3 s  $?",
        "search_worker ×3  claude-haiku-5-5  3 calls  300+60 tokens  1.2 s  $0.0001",  # noqa: RUF001
    ]
