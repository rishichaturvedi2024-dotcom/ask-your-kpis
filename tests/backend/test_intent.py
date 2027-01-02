"""What code reads from a question, and the plans it then refuses."""

import pytest

from backend.errors import Rejected
from backend.intent import read_question
from backend.metric import Metric, asked_metric
from tests.accuracy.questions import PRACTICE
from tests.accuracy.variety import SEEN, VARIETY
from tests.backend.fakes import MONTHS, plan
from tests.backend.narrow_questions import NARROWED
from tests.backend.trick_questions import ANSWERED as TRICKY
from tests.backend.trick_questions import REFUSED as TRICKY_REFUSED

ANSWERED = [case for case in PRACTICE + VARIETY + SEEN if case[1]]


@pytest.mark.parametrize("case", ANSWERED, ids=[case[0] for case in ANSWERED])
def test_what_an_answerable_question_names(case):
    question, measure, region, focus, baseline = case
    asked = read_question(question, MONTHS)
    column, _, per = measure.partition("/")
    assert (asked.refusal, asked.region) == (None, region)
    assert (focus, baseline) in asked.pairs
    asked.check_scope(plan(region=region, focus_period=focus, baseline_period=baseline))
    asked.check_measure(Metric(column, per or None))
    plain = asked_metric(question)
    assert plain is None or (plain.column, plain.per) == (column, per or None)


@pytest.mark.parametrize(
    ("question", "pairs"),
    [
        ("Revenue in Jan and Feb 2026", {("2026-02", "2026-01")}),
        ("Mar / Feb revenue", {("2026-03", "2026-02")}),
        ("March's revenue and Sept's", {("2026-09", "2026-03")}),
        ("Revenue: Mar2025, Mar2026", {("2026-03", "2025-03")}),
        ("Is March lower than March 2025?", {("2026-03", "2025-03")}),
        ("Did revenue fall from December to February 2026?",
         {("2026-02", "2025-12")}),  # from one month to a later one
        # Either month can come first when the question compares them.
        ("Compare March 2026 with June 2026", {("2026-03", "2026-06"), ("2026-06", "2026-03")}),
        ("How has revenue moved since March 2026?",
         {("2026-12", "2026-03")}),
        ("How did March 2026 compare with three months earlier?", {("2026-03", "2025-12")}),
        ("In 2025, how did March do?", {("2025-03", "2025-02")}),
        ("Revenue in March last year", {("2026-03", "2025-03"), ("2025-03", "2025-02")}),
        ("Did spend recover in April 2026 after March?", {("2026-04", "2026-03")}),
        ("How did January compare with December?",
         {("2026-01", "2025-12"), ("2026-12", "2026-01"), ("2026-01", "2026-12")}),
        ("Revenue in August against May 2026", {("2026-08", "2026-05")}),
        ("Did orders in January beat October 2025?",
         {("2026-01", "2025-10")}),
        ("Orders since June 2025", {("2026-12", "2025-06")}),
        ("Since May was slow, how did orders do in June?", {("2026-06", "2026-05")}),
        ("Why may revenue have dropped?", {("2026-12", "2026-11")}),
    ],
)  # fmt: skip
def test_the_months_a_question_can_mean(question, pairs):
    asked = read_question(question, MONTHS)
    assert asked.refusal is None
    assert asked.pairs == pairs


@pytest.mark.parametrize(
    ("question", "words"),
    [
        ("Revenue in the last 12 months", "runs of months"),
        ("How did orders do over the past three months?", "runs of months"),
        ("Revenue month by month", "runs of months"),
        ("Revenue in H1 2026", "runs of months"),
        ("Revenue last week", "weeks"),
        ("Revenue on 14 March 2026", "days"),
        ("Revenue on March 14th", "days"),
        ("Revenue on 2026-03-14", "days"),
        ("Total revenue from January to December 2026", "does not add up"),
        ("How did revenue from January to December 2026 do?", "does not add up"),
        ("Revenue March-May 2026", "does not add up"),
        ("Revenue in March, April and May 2026", "does not add up"),
        ("Compare revenue in North and West in March 2026", "one region"),
        ("Revenue everywhere except West in March 2026", "one region"),
        ("Which region had the highest average order value in May 2026?", "does not rank"),
        ("Which region lost the most customers in March 2026?", "does not rank"),
        ("Revenue in March 2028", "March 2028 is outside the data"),
        ("Revenue in January 2025", "nothing to compare January 2025 with"),
    ],
)
def test_what_the_app_cannot_answer_is_said_plainly(question, words):
    assert words in read_question(question, MONTHS).refusal


@pytest.mark.parametrize(
    "question",
    [
        "Did costs march steadily upwards in December 2026?",
        "Which region made revenue fall in March 2026?",
        "How did overall orders change from May to June 2026?",
        "How did orders recover from March to April 2026?",
        "What was total revenue in March 2026?",
        "How did revenue in North, South, East and West change in March 2026?",
        "How was revenue three months before June 2026?",
        "Did revenue drop 12% in March 2026?",
    ],
)
def test_questions_that_only_look_unanswerable_are_not_refused(question):
    assert read_question(question, MONTHS).refusal is None


@pytest.mark.parametrize(
    ("question", "changes"),
    [
        ("Why did revenue drop in March?", {"baseline_period": "2025-03"}),
        ("Why did revenue drop in March 2025?", {}),
        ("Why did revenue drop in May?", {}),
        ("Revenue in Jan and Feb 2026", {}),
        ("Revenue in West in March 2026", {}),
        ("Revenue in West in March 2026", {"region": "East"}),
        ("Revenue in March 2026", {"region": "West"}),
    ],
)
def test_a_plan_for_another_scope_is_refused(question, changes):
    with pytest.raises(Rejected, match="the question"):
        read_question(question, MONTHS).check_scope(plan(**changes))


@pytest.mark.parametrize(
    ("asked", "wrong", "right"),
    [
        ("marketing spend per order", ("revenue", "orders"), ("marketing_spend", "orders")),
        ("revenue per active customer", ("revenue", "orders"), ("revenue", "active_customers")),
        ("refunds per order", ("refunds", "revenue"), ("refunds", "orders")),
        ("orders per new customer", ("orders", ""), ("orders", "new_customers")),
    ],
)
def test_one_measure_per_another_is_exactly_that(asked, wrong, right):
    """Sharing one measure with the question was once enough."""
    asked = read_question(f"How did {asked} change in March?", MONTHS)
    asked.check_measure(Metric(right[0], right[1]))
    with pytest.raises(Rejected):
        asked.check_measure(Metric(wrong[0], wrong[1] or None))


@pytest.mark.parametrize(
    ("question", "column", "per", "fits"),
    [
        ("What was revenue in March?", "revenue", None, True),
        ("What was revenue in March?", "orders", None, False),
        ("What was revenue in March?", "revenue", "orders", False),
        ("What was average order value?", "revenue", "orders", True),
        ("What was average order value?", "revenue", None, False),
        ("Did the churn rate rise?", "churned_customers", None, False),
        ("How bad was churn?", "churned_customers", "active_customers", True),
        ("How bad was churn?", "churned_customers", None, True),
        ("Did marketing change revenue?", "revenue", None, True),
        ("Did marketing change revenue?", "refunds", None, False),
        ("How many customers did we lose?", "churned_customers", None, True),
        ("How did things go?", "refunds", None, True),
        ("What did a new customer cost us?", "marketing_spend", "new_customers", True),
    ],
)
def test_the_measure_must_be_one_the_question_names(question, column, per, fits):
    asked = read_question(question, MONTHS)
    if fits:
        asked.check_measure(Metric(column, per))
    else:
        with pytest.raises(Rejected, match="another measure"):
            asked.check_measure(Metric(column, per))


@pytest.mark.parametrize(
    ("word", "region"), [("Noth", "North"), ("wset", "West"), ("Souht", "South"), ("Easst", "East")]
)
def test_a_misspelled_region_is_asked_about(word, region):
    # Answering for all regions together would look like an answer about one.
    asked = read_question(f"How did revenue in {word} do in March 2026?", MONTHS)
    assert (
        asked.refusal
        == f"There is no region {word}. If you mean {region}, ask again with {region}."
    )


@pytest.mark.parametrize("word", ["month", "worth", "least", "best", "rest", "last", "eat", "est"])
def test_an_ordinary_word_is_not_a_region(word):
    assert read_question(f"Revenue in March 2026, {word}", MONTHS).refusal is None


@pytest.mark.parametrize(
    "question",
    [
        "Forecast revenue for next month",
        "What will revenue be?",
        "How much will orders grow?",
        "Predict refunds for the West",
        "Revenue next month",
        "Will churn go up?",
    ],
)
def test_a_forecast_is_refused_as_one(question):
    assert "does not forecast" in read_question(question, MONTHS).refusal


@pytest.mark.parametrize("question", ["Revenue three months ago", "Orders the month before last"])
def test_an_unclear_month_is_asked_about(question):
    assert "Name the month" in read_question(question, MONTHS).refusal


def test_a_first_day_is_a_day():
    assert read_question("What was revenue on 2026-03-01?", MONTHS).refusal


def test_later_than_three_months_ago_has_two_months():
    asked = read_question("Are orders higher than three months ago?", MONTHS)
    assert asked.pairs == {("2026-12", "2026-09")}


@pytest.mark.parametrize(
    ("question", "wrong"),
    [
        ("How much money did we give back to customers in May?", "revenue"),
        ("How many customers walked away in May?", "orders"),
        ("How many customers walked away in May?", "active_customers"),
        ("How many clients signed up in May?", "churned_customers"),
        ("What did our campaigns cost in May?", "revenue"),
        ("How much money came in during May?", "marketing_spend"),
    ],
)
def test_everyday_wording_still_rules_out_other_measures(question, wrong):
    with pytest.raises(Rejected, match="another measure"):
        read_question(question, MONTHS).check_measure(Metric(wrong))


@pytest.mark.parametrize(
    "question",
    [
        "Taken together, what did we spend on marketing in November and December?",
        "Where did we lose the most customers in October?",
        "Revenue since last summer, how has it developed?",
        "How many orders are we going to get in January?",
        "Which part of the country made the least money in June?",
        "How did we do over Christmas?",
        "How did June revenue compare with last summer?",
        "Revenue in June versus the Christmas season",
        "Did orders in June and July together rise?",
    ],
)
def test_wording_from_the_unseen_sets_is_refused_by_code(question):
    assert read_question(question, MONTHS).refusal


@pytest.mark.parametrize(
    "question",
    [
        "How did orders in all regions in September compare with June 2026?",
        "Did refunds rise after Christmas, in January 2026?",
        "Was September better for orders once the summer was over?",
        "Where did revenue fall the most in March 2026?",
        "Did revenue spring up?",
        "Did revenue spring back in May?",
        "Did orders and refunds move together in May 2026?",
        "I am going to a meeting. What were orders in May?",
    ],
)
def test_similar_wording_is_still_answered(question):
    assert read_question(question, MONTHS).refusal is None


def test_the_region_that_changed_most_is_left_to_code():
    """The model sorted by a window function, which the guard refuses, and so gave an error."""
    asked = read_question("Which region's refunds moved the most in May?", MONTHS)
    assert asked.refusal is None and "every region" in asked.hint()
    assert "every region" not in read_question("Refunds in May", MONTHS).hint()


@pytest.mark.parametrize("case", TRICKY, ids=[case[0] for case in TRICKY])
def test_a_trick_question_is_read_right(case):
    question, focus, baseline, region, measures = case
    asked = read_question(question, MONTHS)
    assert asked.refusal is None
    assert (focus, baseline) in asked.pairs
    assert asked.region == region
    named = asked_metric(asked.question)
    allowed = [tuple(measure.partition("/")[::2]) for measure in measures.split("|") if measure]
    assert not allowed or named is None or (named.column, named.per or "") in allowed


@pytest.mark.parametrize("question", TRICKY_REFUSED)
def test_a_trick_question_it_cannot_answer_is_refused(question):
    assert read_question(question, MONTHS).refusal


CHATTER = [
    "I joined last year.",
    "I live in west London.",
    "Happy Monday!",
    "Hope you had a good weekend.",
    "See you in January.",
    "I read it over Christmas.",
    "Our office faces north.",
]


@pytest.mark.parametrize("chatter", CHATTER)
def test_small_talk_does_not_change_the_question(chatter):
    question = "Why did orders fall in the South in June?"
    for asked in (f"{chatter} {question}", f"{question} {chatter}"):
        read = read_question(asked, MONTHS)
        assert (read.refusal, read.region) == (None, "South")
        assert read.pairs == {("2026-06", "2026-05")}


def test_orders_in_june_from_marketing_keep_their_month():
    asked = read_question("Why did orders in June from marketing fall?", MONTHS)
    assert asked.pairs == {("2026-06", "2026-05")}


@pytest.mark.parametrize("question", ["Orders in jlu fell, why?", "Why did orders fall in Pune?"])
def test_a_word_it_does_not_know_after_in_is_asked_about(question):
    assert read_question(question, MONTHS).refusal


# The model may answer these with the count of churned customers, which is what they ask for.
COUNTS_CHURN = ("churn in numbers", "amount of churn", "churn volume")


@pytest.mark.parametrize(
    "question", [q for q in NARROWED if not any(words in q for words in COUNTS_CHURN)]
)
def test_a_part_of_a_measure_is_refused_before_the_model_is_asked(question):
    """The real model showed the general total for 29 of these."""
    assert read_question(question, ("2025-01", "2026-12")).refusal
