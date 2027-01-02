"""How figures are written, for the model and, by the same rules, on screen.

frontend/src/format.ts does the same, so a figure quoted in the hypothesis is also on the page.
"""

from decimal import ROUND_HALF_UP, Decimal
from math import floor, log10

from backend.contracts import Facts, Movement, Unit
from backend.datasets import current
from backend.hypothesis import has_most
from backend.intent import month_name


def rounded(size: float, digits: int) -> Decimal:
    """Half up from the digits the number is written with, as browsers round."""
    return Decimal(repr(float(size))).quantize(Decimal(1).scaleb(-digits), ROUND_HALF_UP)


def rate_digits(focus: float, baseline: float) -> int:
    """One decimal for a rate, or two when one would not add up: 3.0% from 3.0%, down 0.1."""
    change = rounded(abs(focus), 1) - rounded(abs(baseline), 1)
    return 1 if abs(change) == rounded(abs(focus - baseline), 1) else 2


def show(value: float, unit: Unit, digits: int = 1) -> str:
    sign, size = "-" if value < 0 else "", abs(value)
    if unit == "percent":
        return f"{sign}{rounded(size, digits):,f}%"
    places = 0 if size >= 1000 or size == int(size) else 2
    if unit == "count" and 0 < size < 1:
        places = max(2, 2 - floor(log10(size)))  # a small ratio, such as 0.00925
    text = f"{rounded(size, places):,f}"
    while places > 2 and text.endswith("0"):
        text, places = text[:-1], places - 1
    return f"{sign}{current().currency}{text}" if unit == "currency" else f"{sign}{text}"


def _line(
    name: str, unit: Unit, focus: float, baseline: float, delta: float, pct: float | None
) -> str:
    digits = rate_digits(focus, baseline) if unit == "percent" else 1
    now, then = show(focus, unit, digits), show(baseline, unit, digits)
    change = show(abs(delta), unit, digits)
    if delta == 0:
        return f"- {name}: unchanged at {now}"
    if not change.strip("$£%0.,"):
        return f"- {name}: almost unchanged at {now}"
    if unit == "percent":
        change = change.replace("%", " percentage points")
    # "(0.0%)" beside a move would read as no move at all.
    shown = pct is not None and unit != "percent" and round(abs(pct), 1) > 0
    share = f" ({show(abs(pct), 'percent')})" if shown else ""
    way = "rose" if delta > 0 else "fell"
    return f"- {name}: {way} by {change}{share}, from {then} to {now}"


def describe(facts: Facts) -> str:
    """The facts as lines the model can copy figures from."""
    now, then = month_name(facts.focus.period), month_name(facts.baseline.period)
    scope = facts.region or "all regions"
    lines = [
        f"Every line compares {now} with {then}.",
        f"Metric, {scope}:",
        _line(
            facts.metric,
            facts.unit,
            facts.focus.value,
            facts.baseline.value,
            facts.delta,
            facts.delta_pct,
        ),
    ]
    if facts.by_segment:
        lines.append("Same metric by region, largest move first:")
        lines += [_of(move, move.segment, facts.unit) for move in facts.by_segment]
        top = facts.by_segment[0]
        lines.append(
            f"{top.segment} accounts for most of the move."
            if has_most(top, facts)
            else "No region accounts for most of the move."
        )
    for segment in dict.fromkeys(driver.segment for driver in facts.drivers):
        lines.append(f"Other measures, {scope if segment == 'All' else segment}:")
        lines += [
            _of(driver, driver.metric, driver.unit)
            for driver in facts.drivers
            if driver.segment == segment
        ]
    return "\n".join(lines)


def _of(move: Movement, name: str, unit: Unit) -> str:
    return _line(name, unit, move.focus, move.baseline, move.delta, move.delta_pct)
