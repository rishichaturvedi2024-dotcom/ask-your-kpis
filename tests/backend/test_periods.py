"""Which questions ask about a quarter or a whole year, and which must still be answered."""

import re
from pathlib import Path

import pytest

from backend.periods import asks_for_a_longer_period
from tests.adversarial.live_questions import QUESTIONS

ROOT = Path(__file__).parents[2]

QUARTERS = [
    "Revenue on 2026-03-01",
    "How did revenue change in Q1 2026?",
    "How did orders change in the second quarter of 2026?",
    "Why did refunds rise in q3?",
    "Revenue in 1Q26",
    "Revenue in 2026Q1 and 2026-Q2",
    "Revenue in Q12026",
    "Revenue in Q 2",
    "Show quarterly revenue",
    "Compare the last two quarters",
    "Revenue by quarter",
    "How did last quarter go?",
    "How did revenue do in the 3rd qtr?",
    "How did revenue do last quater?",
    "How did revenue change over a quarter?",
    "What was revenue in a quarter of 2026?",
    "How did revenue change in Q1 2026, January to March?",
    "How did revenue from January to March, the first quarter, change?",
]

YEARS = [
    "How did total revenue in 2026 do?",
    "How did revenue change in 2026 compared with 2025?",
    "2026 revenue?",
    "How did 2026 orders do?",
    "What was 2026's revenue?",
    "Revenue 2025/2026",
    "Revenue in 2025/26",
    "Revenue in FY2026",
    "Revenue in FY26",
    "How did revenue do in '26?",
    "How did revenue do this year?",
    "How did West do last year?",
    "How did West do last yr?",
    "How did orders change over the whole year?",
    "Full-year revenue",
    "What is revenue year to date?",
    "Revenue YTD",
    "What is our annual revenue?",
    "How much do we make yearly?",
    "Did refunds go up over the last two years?",
    "How did revenue do in the first half of 2026?",
    "Which month in 2026 had the lowest revenue?",
    "How did 2026 do year over year?",
    # These only look as if they name a month.
    "Why did revenue decrease in 2026?",
    "Did marketing spend decline in 2026?",
    "Why may revenue have dropped in 2026?",
    "Revenue may have dropped in 2026. Did it?",
    "May I see revenue for 2026?",
    "May we have the 2026 refunds?",
    "Did costs march on in 2026?",
    "Did costs march upwards in 2026?",
    "Did revenue match orders in 2026?",
    "How many customers did we lose in 2026?",
    "Do you remember revenue in 2026?",
    "What number of orders came in 2026?",
]

ONE_MONTH = [
    "Compare revenue in March 2026 with last year",
    "How did revenue in June 2026 compare with June 2025?",
    "How did revenue in March compare with the same month last year?",
    "How did revenue in March compare with 2025?",
    "How did revenue do in may 2026?",
    "How did revenue in may compare with last year?",
    "How did may revenue compare with last year?",
    "May revenue against last year",
    "Did May 2026 beat May 2025?",
    "Is march higher than last year?",
    "Is March up on last year?",
    "Is March down against last year?",
    "Is March on par with last year?",
    "How was March on last year?",
    "Did May have higher revenue than last year?",
    "Is May also higher than last year?",
    "Explain how May revenue compares with last year",
    "Is March ahead of last year?",
    "Is March ahead in the West compared with last year?",
    "Is revenue for May also higher than last year?",
    "Was revenue in March ahead of last year?",
    "Was March on track compared with last year?",
    "Was revenue in March on target versus last year?",
    "Did revenue in March on average beat last year?",
    "Why is it that May has fewer orders than last year?",
    "I see May has more churn than in 2025. Why?",
    "It looks like May also has lower revenue than last year, why?",
    "March revenue year over year",
    "Revenue in Sept 2026",
    "Revenue in Sep. 2026",
    "Revenue in Mar2026",
    "Revenue in MARCH 2026",
    "Revenue in 2026-03",
    "Revenue in 2026/3",
    "Revenue in 03/2026 against 03/2025",
    "Revenue in 3.2026",
    "Revenue in month 3 of 2026",
    "How did revenue last month compare with last year?",
    "How did revenue compare with the same month last year?",
    # Misspelled months.
    "How did refunds in the south change in Febuary 2026?",
    "Revenue in Janurary 2026",
    "Revenue in Marhc 2026",
    "Revenue in Arpil 2026",
    "Revenue in Jully 2026",
    "Revenue in Agust 2026",
    "Revenue in Septmber 2026",
    "Revenue in Ocotber 2026",
    "Revenue in Novemeber 2026",
    "Revenue in Decmber2026",
]

NO_PERIOD = [
    "Why did revenue drop?",
    "How are orders doing?",
    "What happened to refunds in the West?",
    "How does revenue compare with a year ago?",
    "Is revenue up year over year?",
    "Is churn higher than 1 year ago?",
    # A quarter that is a share, not three months.
    "Did revenue fall by a quarter?",
    "Did orders drop by more than a quarter in March 2026?",
    "Did orders drop a quarter in March 2026?",
    "Did orders fall one-quarter in October?",
    "Does a quarter of revenue come from West?",
    "Do three quarters of our customers live in West?",
    "How is revenue from our headquarters?",
    # Numbers that are not years.
    "Is refund spend above $2,026?",
    "Is refund spend above $2026?",
    "Is refund spend above 2026.50?",
]


@pytest.mark.parametrize("question", QUARTERS + YEARS)
def test_a_quarter_or_a_year_is_a_longer_period(question):
    assert asks_for_a_longer_period(question)


@pytest.mark.parametrize("question", ONE_MONTH + NO_PERIOD)
def test_one_month_or_no_period_is_not(question):
    assert not asks_for_a_longer_period(question)


def written_questions():
    """Every question the project itself asks, outside this file."""
    found = {question for question, *_ in QUESTIONS}
    patterns = {
        "README.md": r'"([A-Z][^"\n]+\?)"',
        "prd.md": r'"([A-Z][^"\n]+\?)"',
        "docs/guide/guide.html": r'"([A-Z][^"<\n]+\?)"',
        "docs/DEMO.md": r"\*\*([^*\n]+\?)\*\*",
        "backend/prompts/planner.md": r"(?m)^Question: (.+)$",
        "backend/prompts/hypothesis.md": r'"followup_question":"([^"]+)"',
        "backend/prompts/planner-shop.md": r"(?m)^Question: (.+)$",
        "backend/prompts/hypothesis-shop.md": r'"followup_question":"([^"]+)"',
        "frontend/src/data.ts": r'"([A-Z][^"\n]+\?)"',
        "frontend/src/dev/fixtures.ts": r'"([A-Z][^"\n]+\?)"',
        "tests/backend/test_api.py": r'"([A-Z][^"\n]+\?)"',
        "tests/adversarial/test_lying_model.py": r'"([A-Z][^"\n]+\?)"',
    }
    for name, pattern in patterns.items():
        questions = re.findall(pattern, (ROOT / name).read_text(encoding="utf-8"))
        assert questions, f"no question found in {name}"
        found.update(questions)
    return found


def test_the_projects_own_questions_are_still_answered():
    asked = written_questions()
    assert {"Why did revenue drop in March?", "What is our share price?"} < asked
    assert {question for question in asked if asks_for_a_longer_period(question)} == {
        # test_api.py asks these to see them refused.
        "How did total revenue in 2026 do?",
        "How did revenue change in Q1 2026?",
        "How did orders change in the West in 2026?",
        "How did orders change last quarter?",
        "PRIVATE words in 2026?",
    }
