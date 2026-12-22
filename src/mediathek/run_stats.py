"""The numbers each command reports about its run, as typed models with their stats line.

Pure: the caller passes the latency, the prices and `reader_hits`; no clock and no `config`.
"""

from collections.abc import Sequence

from pydantic import BaseModel, ConfigDict

from mediathek.answering import subtitle_reads
from mediathek.spend import Prices, SpendGroup, SpendLine, cost_suffix, summarise, total_cost
from mediathek.state import GraphState


class _Frozen(BaseModel):
    model_config = ConfigDict(frozen=True)


class RunStats(_Frozen):
    """What one run cost, for the later comparison with the multi-agent graph."""

    model: str
    model_calls: int
    tool_calls: int
    input_tokens: int
    output_tokens: int
    searches: int
    subtitle_reads: int
    latency_s: float
    spend: tuple[SpendGroup, ...] = ()
    cost_usd: float | None = None


def baseline_stats(
    *,
    model: str,
    model_calls: int,
    tool_calls: int,
    input_tokens: int,
    output_tokens: int,
    searches: int,
    subtitle_reads: int,
    latency_s: float,
    prices: Prices,
) -> RunStats:
    """The baseline's stats, its spend as one `baseline` group (§17 B8).

    Interpretation (B8, "its calls, tokens and latency"): the counts are copied as the loop
    keeps them, so a failed model call is not counted here either.
    """
    line = SpendLine(
        node="baseline",
        model=model,
        model_calls=model_calls,
        input_tokens=input_tokens,
        output_tokens=output_tokens,
        seconds=latency_s,
    )
    spend = summarise((line,), prices)
    return RunStats(
        model=model,
        model_calls=model_calls,
        tool_calls=tool_calls,
        input_tokens=input_tokens,
        output_tokens=output_tokens,
        searches=searches,
        subtitle_reads=subtitle_reads,
        latency_s=latency_s,
        spend=spend,
        cost_usd=total_cost(spend),
    )


class PlanStats(_Frozen):
    """`plan`'s numbers, in the order `--json` prints them."""

    model: str
    model_calls: int
    input_tokens: int
    output_tokens: int
    latency_s: float
    cost_usd: float | None
    spend: tuple[SpendGroup, ...]

    def line(self) -> str:
        return (
            f"{self.model}: {self.model_calls} model calls, "
            f"{self.input_tokens}+{self.output_tokens} tokens, {self.latency_s:.1f} s"
            f"{cost_suffix(self.spend)}"
        )


class ResearchStats(_Frozen):
    """`research`'s numbers, in the order `--json` prints them."""

    model_calls: int
    input_tokens: int
    output_tokens: int
    searches: int
    subtitle_reads: int
    latency_s: float
    cost_usd: float | None
    spend: tuple[SpendGroup, ...]

    def line(self) -> str:
        return (
            f"{self.model_calls} model calls, {self.input_tokens}+{self.output_tokens} "
            f"tokens, {self.searches} searches, {self.subtitle_reads} subtitle reads, "
            f"{self.latency_s:.1f} s{cost_suffix(self.spend)}"
        )


def plan_stats(state: GraphState, model: str, latency_s: float, prices: Prices) -> PlanStats:
    spend = summarise(state.spend, prices)
    return PlanStats(
        model=model,
        model_calls=state.tally.model_calls,
        input_tokens=state.tally.input_tokens,
        output_tokens=state.tally.output_tokens,
        latency_s=round(latency_s, 1),
        cost_usd=total_cost(spend),
        spend=spend,
    )


def research_stats(
    state: GraphState, reader_hits: int, latency_s: float, prices: Prices
) -> ResearchStats:
    spend = summarise(state.spend, prices)
    gaps: Sequence[str] = [text for _, text in state.reader_gaps]
    return ResearchStats(
        model_calls=state.tally.model_calls,
        input_tokens=state.tally.input_tokens,
        output_tokens=state.tally.output_tokens,
        searches=sum(result.searches for result in state.worker_results),
        subtitle_reads=subtitle_reads(state.worker_results, gaps, reader_hits),
        latency_s=round(latency_s, 1),
        cost_usd=total_cost(spend),
        spend=spend,
    )
