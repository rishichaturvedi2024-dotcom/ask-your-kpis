import pytest

from backend.contracts import REGIONS
from backend.intent import read_question
from backend.spelling import misspelled_region, respelled, unclear_month
from tests.accuracy.questions import PRACTICE
from tests.accuracy.variety import SEEN, VARIETY
from tests.backend.fakes import MONTHS


@pytest.mark.parametrize(
    ("typed", "meant"),
    [
        ("Orders in ugust", "Orders in August"),
        ("revenue narch vs january", "revenue March vs january"),
        ("Revenue in Marh 2026", "Revenue in March 2026"),
        ("orders in May vs last yaer", "orders in May vs last year"),
        ("October agaonst September", "October against September"),
        ("Revenue last weke", "Revenue last week"),
        ("rfeunds to custmers", "refunds to customers"),
    ],
)
def test_one_slip_is_put_right(typed, meant):
    assert respelled(typed) == meant


@pytest.mark.parametrize(
    "text",
    [
        "Do the numbers match? Is the older border post near the best of the rest?",
        "We lost the most at a fast rate, and the cost of our past sale was fair.",
        "AOV 2025-02",
        "How many orders did Judy, Avril and Augusta handle?",
        "Did Jane hear the winner speak of speed, dates and shapes?",
        "What a family eats on a wet day in the forth week",
    ],
)
def test_real_words_are_left_alone(text):
    assert respelled(text) == text
    assert unclear_month(text) is None
    assert misspelled_region(text) is None


def test_ordinary_questions_are_not_changed_into_others():
    """Every question here was written by a person. None may be stopped as a spelling slip."""
    for question, measure, *_ in PRACTICE + VARIETY + SEEN:
        if measure:
            assert unclear_month(question) is None, question
            assert misspelled_region(question) is None, question


@pytest.mark.parametrize("name", REGIONS)
def test_regions_spelled_right_are_regions(name):
    for word in (name, name.lower(), f"{name}ern", f"{name.lower()}ern"):
        assert misspelled_region(f"Revenue in the {word} in May 2026") is None


@pytest.mark.parametrize(
    ("question", "words"),
    [
        ("refund rate in Nortg in Feb 2026", "no region Nortg"),
        ("Refunds in the Eats in June", "no region Eats"),
        ("How many orders came in during mai", "no month mai"),
        ("Refund rate in Jab 2026 vs Jan 2025", "no month Jab"),
        ("Revenue in jule", "no month jule"),
    ],
)
def test_an_unclear_slip_is_asked_about_and_never_guessed(question, words):
    """A question with a lost month or region would quietly be answered for another one."""
    assert words in read_question(question, MONTHS).refusal
