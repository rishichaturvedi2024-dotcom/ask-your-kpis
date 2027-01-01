"""Measures how often the real model and database answer the question that was asked.

Run with: uv run python -m tests.accuracy.run practice
      or: variety, seen or exam in place of practice

Right means: the measure, region and both months that were asked for, with both values equal to
the seeded generator's. Or, when the table cannot answer, a plain "not covered". A wrong number
on screen is counted apart from a question that went unanswered, because it is far worse.
"""

import logging
import sys
import time
from collections import Counter, defaultdict

from backend.contracts import REGIONS
from backend.errors import AppError
from backend.main import build_service
from backend.settings import load_settings
from db.generate import generate_rows
from tests.accuracy.questions import CHURN, EXAM, PRACTICE, REFUND_RATE
from tests.accuracy.variety import SEEN, VARIETY

TARGET = 0.9


def totals():
    held = defaultdict(float)
    for row in generate_rows():
        for name, value in row._asdict().items():
            if name not in ("month", "region"):
                held[f"{row.month:%Y-%m}", row.region, name] = float(value)
    return held


def expected(held, measure, region, period):
    def total(column):
        return sum(held[period, name, column] for name in ([region] if region else REGIONS))

    top, _, bottom = measure.partition("/")
    if not bottom:
        return total(top)
    return total(top) / total(bottom) * (100 if measure in (CHURN, REFUND_RATE) else 1)


def judge(service, held, case, number):
    """Return right, wrong number, wrongly refused, should refuse or failed; and what was seen."""
    question, measure, region, focus, baseline = case
    try:
        # A session of its own each time, so the limit per session does not end the run.
        answer = service.ask(question, f"accuracy-{number}")
    except AppError as error:
        return "failed", error.code
    facts = answer.facts
    if answer.kind == "not_covered":
        return ("right" if measure is None else "wrongly refused"), answer.message
    seen = (
        f"{facts.metric}, {facts.region or 'all'}, {facts.focus.period} against "
        f"{facts.baseline.period}"
    )
    if measure is None:
        return "should refuse", seen
    margin = 0.051 if "/" in measure else 0.011
    right = (facts.region, facts.focus.period, facts.baseline.period) == (region, focus, baseline)
    right = right and all(
        abs(side.value - expected(held, measure, region, side.period)) <= margin
        for side in (facts.focus, facts.baseline)
    )
    return ("right" if right else "wrong number"), seen


def main(name: str) -> int:
    cases = {"practice": PRACTICE, "exam": EXAM, "variety": VARIETY, "seen": SEEN}[name]
    logging.disable(logging.WARNING)
    settings = load_settings()
    service = build_service(settings)
    # The hypothesis has its own checks. Without it a run takes a third of the time.
    service._explain = lambda answer, months, spent: answer
    held, counts, started = totals(), Counter(), time.monotonic()
    for number, case in enumerate(cases):
        verdict, seen = judge(service, held, case, number)
        counts[verdict] += 1
        if verdict != "right":
            print(f"{verdict.upper()}: {case[0]}\n    {seen}", flush=True)
    score = counts["right"] / len(cases)
    print(f"{name}, {settings.llm_model}: {counts['right']} of {len(cases)} right ({score:.0%})")
    print(f"{dict(counts)} in {time.monotonic() - started:.0f} s")
    return 0 if score >= TARGET else 1


if __name__ == "__main__":
    sys.exit(main(sys.argv[1] if len(sys.argv) > 1 else "practice"))
