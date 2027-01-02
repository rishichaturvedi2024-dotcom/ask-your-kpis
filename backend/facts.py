"""Turns query rows into the comparison. Every number on screen starts here."""

import math
from collections.abc import Sequence
from decimal import Decimal
from typing import Any

from backend.contracts import (
    ALL,
    PERIOD,
    Driver,
    Facts,
    Movement,
    PeriodValue,
    Row,
    SqlPlan,
)
from backend.datasets import current
from backend.errors import Rejected
from backend.metric import Metric

_COUNT = {3: "three", 4: "four"}
COLUMNS = {"period", "segment", "value"}
Table = dict[str, dict[str, Decimal]]  # period -> segment -> value


def build_facts(
    plan: SqlPlan,
    metric: Metric,
    raw: Sequence[dict[str, Any]],
    measures: Sequence[dict[str, Any]],
) -> tuple[Facts, list[Row]]:
    """Return the facts and the checked rows, or raise Rejected with a reason.

    `metric` is what the SQL measures. `measures` come from our own query, for every month from
    the first to the last one returned. Each row must agree with them, and the figures shown are
    then taken from them: the query may have rounded, or skipped a month of the trend.
    """
    table = _read_rows(plan, raw)
    _verify(plan, metric, table, measures)
    periods = sorted({row["period"] for row in measures})
    totals = {period: _expected(metric, measures, period, ALL) for period in periods}
    # A total is always split, also when the query returned only the sum of all regions.
    split = metric.kind == "sum" and plan.region is None
    segments = current().regions if split else tuple(table[plan.focus_period])
    focus, baseline = (
        {name: _expected(metric, measures, period, name) for name in segments}
        for period in (plan.focus_period, plan.baseline_period)
    )

    by_segment: list[Movement] = []
    if len(focus) > 1:
        by_segment = [
            Movement(segment=name, **_compare(focus[name], baseline[name])) for name in focus
        ]
        by_segment.sort(key=lambda item: (-abs(item.delta), item.segment))

    total = _compare(totals[plan.focus_period], totals[plan.baseline_period])
    facts = Facts(
        metric=metric.label,
        unit=metric.unit,
        currency=current().currency,
        kind=metric.kind,
        region=plan.region,
        focus=PeriodValue(period=plan.focus_period, value=total["focus"]),
        baseline=PeriodValue(period=plan.baseline_period, value=total["baseline"]),
        delta=total["delta"],
        delta_pct=total["delta_pct"],
        by_segment=by_segment,
        drivers=_drivers(plan, metric, by_segment[0].segment if by_segment else None, measures),
        trend=[
            PeriodValue(period=period, value=float(value))
            for period, value in totals.items()
            if value is not None
        ],
    )
    rows = [
        Row(period=period, segment=segment, value=float(value))
        for period in sorted(table)
        for segment, value in sorted(table[period].items())
    ]
    return facts, rows


def months_returned(plan: SqlPlan, raw: Sequence[dict[str, Any]]) -> tuple[str, str]:
    """The first and last month to check: those of the rows, and the two compared."""
    periods = {period for row in raw if PERIOD.fullmatch(str(period := row.get("period")))}
    periods |= {plan.focus_period, plan.baseline_period}
    return min(periods), max(periods)


def _read_rows(plan: SqlPlan, raw: Sequence[dict[str, Any]]) -> Table:
    if not raw:
        raise Rejected("the query returned no rows")
    table: Table = {}
    for row in raw:
        if set(row) != COLUMNS:
            raise Rejected("the query must return exactly the columns period, segment and value")
        period, segment, value = row["period"], row["segment"], row["value"]
        if not isinstance(period, str) or not PERIOD.fullmatch(period):
            raise Rejected("period must look like YYYY-MM; use DATE_FORMAT(month, '%Y-%m')")
        if segment not in (*current().regions, ALL):
            raise Rejected("segment must be a region name or 'All'")
        if segment in table.setdefault(period, {}):
            raise Rejected("more than one row for the same period and segment; fix GROUP BY")
        table[period][segment] = _decimal(value)

    for period in (plan.focus_period, plan.baseline_period):
        if period not in table:
            raise Rejected(f"the query returned no rows for {period}")
    segments = set(table[plan.focus_period])
    if any(set(found) != segments for found in table.values()):
        raise Rejected("every month must have the same segments")
    if ALL in segments and len(segments) > 1:
        raise Rejected("return region rows or 'All' rows, not both")
    if plan.kind == "ratio" and segments != {ALL}:
        raise Rejected("a ratio must use segment 'All', because ratios cannot be added up")
    if plan.region and not segments <= {plan.region, ALL}:
        raise Rejected(f"region is {plan.region}, so only its rows may be returned")
    if plan.region is None and segments not in ({ALL}, set(current().regions)):
        raise Rejected(f"return all {_COUNT[len(current().regions)]} regions, or set region")
    return table


def _decimal(value: Any) -> Decimal:
    if isinstance(value, bool) or not isinstance(value, int | float | Decimal):
        raise Rejected("value must be a number in every row")
    if not math.isfinite(value):
        raise Rejected("value must be finite in every row")
    return value if isinstance(value, Decimal) else Decimal(str(value))


def _compare(focus: Decimal, baseline: Decimal) -> dict[str, float | None]:
    delta = focus - baseline
    # Not rounded here: rounding twice can show a wrong last digit.
    pct = None if baseline == 0 else float(delta / abs(baseline) * 100)
    return {
        "focus": float(focus),
        "baseline": float(baseline),
        "delta": float(delta),
        "delta_pct": pct,
    }


def _verify(
    plan: SqlPlan, metric: Metric, table: Table, measures: Sequence[dict[str, Any]]
) -> None:
    """Every value of every month must match our own query for the same columns."""
    regions = {plan.region} if plan.region else set(current().regions)
    periods = table.keys() | {row["period"] for row in measures}
    for period in _every_month(min(periods), max(periods)):
        held = [row["region"] for row in measures if row["period"] == period]
        if len(held) != len(regions) or set(held) != regions:
            raise Rejected(f"the table has no complete data for {period}")
        for segment, value in table.get(period, {}).items():
            expected = _expected(metric, measures, period, segment)
            if expected is None or abs(value - expected) > metric.tolerance:
                raise Rejected(
                    f"the values are not {metric.label} for {period}; select the plain SUM and "
                    "filter only on month and region"
                )


def _every_month(first: str, last: str) -> list[str]:
    start, end = (int(period[:4]) * 12 + int(period[5:]) - 1 for period in (first, last))
    return [f"{index // 12}-{index % 12 + 1:02d}" for index in range(start, end + 1)]


def _expected(
    metric: Metric, measures: Sequence[dict[str, Any]], period: str, segment: str
) -> Decimal | None:
    return metric.expected(
        {column: _total(measures, period, segment, column) for column in current().measures}
    )


def _total(measures: Sequence[dict[str, Any]], period: str, segment: str, column: str) -> Decimal:
    return sum(
        (
            _decimal(row[column])
            for row in measures
            if row["period"] == period and segment in (ALL, row["region"])
        ),
        Decimal(0),
    )


def _drivers(
    plan: SqlPlan, metric: Metric, top_region: str | None, measures: Sequence[dict[str, Any]]
) -> list[Driver]:
    """How the other measures moved, for the whole scope and for the region that moved most."""
    return [
        Driver(
            metric=label,
            unit=unit,
            segment=segment,
            **_compare(
                _total(measures, plan.focus_period, segment, column),
                _total(measures, plan.baseline_period, segment, column),
            ),
        )
        for segment in (ALL, top_region)
        if segment is not None
        for column, (label, unit) in current().measures.items()
        # A total does not explain itself. Both parts of a ratio do explain the ratio.
        if metric.per or column != metric.column
    ]
