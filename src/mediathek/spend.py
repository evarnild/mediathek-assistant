"""What a run spends and what it costs: the tally, one spend line per node instance, prices
applied at report time and the per-node summary with its text (§17 B1, B2, B4, B5).

A leaf of the core: stdlib and pydantic only, so `state` can import it.
"""

from collections.abc import Iterable, Mapping, Sequence

from pydantic import BaseModel, ConfigDict, Field


class _Frozen(BaseModel):
    model_config = ConfigDict(frozen=True)


class Tally(_Frozen):
    """What the run has spent: model calls and tokens (spec B10).

    Interpretation (spec I6): several nodes spend, so each returns only its own increment
    and the graph adds it (`add_tallies` is the reducer); no node overwrites another's
    spend. Cost in money is computed from tokens at report time, not stored.
    """

    model_calls: int = Field(default=0, ge=0)
    input_tokens: int = Field(default=0, ge=0)
    output_tokens: int = Field(default=0, ge=0)

    @property
    def total_tokens(self) -> int:
        return self.input_tokens + self.output_tokens


def add_tallies(left: Tally, right: Tally) -> Tally:
    return Tally(
        model_calls=left.model_calls + right.model_calls,
        input_tokens=left.input_tokens + right.input_tokens,
        output_tokens=left.output_tokens + right.output_tokens,
    )


# --- spend lines, cost and the per-node summary (§17) -------------------------------------

# Graph order (B5); the baseline is its own run. Any other node comes after these, by name.
NODE_ORDER = ("planner", "search_worker", "subtitle_reader", "synthesiser", "baseline")

# Model id -> (USD per million input tokens, USD per million output tokens).
Prices = Mapping[str, tuple[float, float]]


class SpendLine(_Frozen):
    """What one node instance spent on one model (B1). `position` is the brief or hit position
    of a worker or reader; `seconds` is the node's own elapsed time."""

    node: str
    position: int | None = Field(default=None, ge=0)
    model: str
    model_calls: int = Field(ge=0)
    input_tokens: int = Field(ge=0)
    output_tokens: int = Field(ge=0)
    seconds: float = Field(ge=0)


class PricedLine(_Frozen):
    """One instance's line with its cost, as a group carries it (B6)."""

    position: int | None
    model_calls: int
    input_tokens: int
    output_tokens: int
    seconds: float
    cost_usd: float | None


class SpendGroup(_Frozen):
    """The instances of one node on one model, summed (B5).

    Interpretation (spec I2): `seconds` is the longest instance, not the sum: parallel
    instances overlap, so the longest is the wall time.
    """

    node: str
    model: str
    instances: int
    model_calls: int
    input_tokens: int
    output_tokens: int
    seconds: float
    cost_usd: float | None
    lines: tuple[PricedLine, ...]  # in position order


def line_cost(line: SpendLine, prices: Prices) -> float | None:
    """The line's cost in USD, or None when its model has no price (B4)."""
    price = prices.get(line.model)
    if price is None:
        return None
    return line.input_tokens * price[0] / 1e6 + line.output_tokens * price[1] / 1e6


def _sum_costs(costs: Iterable[float | None]) -> float | None:
    """The sum, or None when any cost is unknown (B4)."""
    total = 0.0
    for cost in costs:
        if cost is None:
            return None
        total += cost
    return total


def _rank(key: tuple[str, str]) -> tuple[int, str, str]:
    node, model = key
    return (NODE_ORDER.index(node) if node in NODE_ORDER else len(NODE_ORDER), node, model)


def summarise(lines: Sequence[SpendLine], prices: Prices) -> tuple[SpendGroup, ...]:
    """One group per (node, model), in graph order (B5)."""
    grouped: dict[tuple[str, str], list[SpendLine]] = {}
    for line in lines:
        grouped.setdefault((line.node, line.model), []).append(line)
    groups = []
    for key in sorted(grouped, key=_rank):
        members = sorted(grouped[key], key=lambda line: line.position or 0)
        priced = tuple(
            PricedLine(
                **line.model_dump(exclude={"node", "model"}), cost_usd=line_cost(line, prices)
            )
            for line in members
        )
        groups.append(
            SpendGroup(
                node=key[0],
                model=key[1],
                instances=len(priced),
                model_calls=sum(line.model_calls for line in priced),
                input_tokens=sum(line.input_tokens for line in priced),
                output_tokens=sum(line.output_tokens for line in priced),
                seconds=max(line.seconds for line in priced),
                cost_usd=_sum_costs(line.cost_usd for line in priced),
                lines=priced,
            )
        )
    return tuple(groups)


def total_cost(groups: Sequence[SpendGroup]) -> float | None:
    return _sum_costs(group.cost_usd for group in groups)


def unpriced(groups: Sequence[SpendGroup]) -> tuple[str, ...]:
    """The models without a price, each once, in group order."""
    return tuple(dict.fromkeys(group.model for group in groups if group.cost_usd is None))


def _money(cost: float | None) -> str:
    return "$?" if cost is None else f"${cost:.4f}"


def spend_block(groups: Sequence[SpendGroup]) -> list[str]:
    """`Spend:` and one row per group (B6)."""
    rows = ["Spend:"]
    for group in groups:
        count = f" ×{group.instances}" if group.instances > 1 else ""  # noqa: RUF001 (B6)
        rows.append(
            f"{group.node}{count}  {group.model}  {group.model_calls} calls  "
            f"{group.input_tokens}+{group.output_tokens} tokens  {group.seconds:.1f} s  "
            f"{_money(group.cost_usd)}"
        )
    return rows


def cost_suffix(groups: Sequence[SpendGroup]) -> str:
    """What every stats line ends with: the total, or the models that have no price (B6)."""
    total = total_cost(groups)
    if total is None:
        return f" · $? (no price for {', '.join(unpriced(groups))})"
    return f" · {_money(total)}"
