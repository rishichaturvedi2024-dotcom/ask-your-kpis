"""The fixed rules that take the place of a model in the online demo."""

import json
from itertools import product
from pathlib import Path

import pytest

from backend.contracts import REGIONS
from backend.embedded import EmbeddedDatabase
from backend.errors import AppError
from backend.facts import build_facts
from backend.hypothesis import check_caution, check_moves, check_numbers, check_plain
from backend.intent import previous, read_question
from backend.metric import asked_metric
from backend.rules import (
    METRICS,
    CarriedFollowups,
    RulesModel,
    strange_word,
    write_plan,
    write_question,
)
from backend.service import Service
from backend.sql_guard import check_shape, check_sql
from tests.accuracy.questions import EXAM, PRACTICE
from tests.accuracy.run import judge, totals
from tests.accuracy.variety import SEEN, VARIETY
from tests.backend import blind_questions, narrow_questions

MONTHS = ("2025-01", "2026-12")
EVERY_MONTH = [previous("2026-12", back) for back in range(24)]


def new_service():
    database = EmbeddedDatabase()
    return Service(
        RulesModel(MONTHS),
        database,
        session_limit=10_000,
        writer="rules",
        followups=CarriedFollowups(MONTHS),
    )


@pytest.fixture(scope="module")
def service():
    return new_service()


def ask(service, question):
    return service.ask(question, "s")


def read(answer):
    facts = answer.facts
    return facts.metric, facts.region, facts.focus.period, facts.baseline.period


# Reading the question


@pytest.mark.parametrize(
    ("question", "expected"),
    [
        ("Why did revenue drop in March?", ("Revenue", None, "2026-03", "2026-02")),
        ("Did the churn rate go up in March 2026?", ("Churn rate", None, "2026-03", "2026-02")),
        ("How did new customers in West change in April 2026?",
         ("New customers", "West", "2026-04", "2026-03")),
        ("sales in the East", ("Revenue", "East", "2026-12", "2026-11")),
        ("Revenue per order in May compared with May 2025",
         ("Average order value", None, "2026-05", "2025-05")),
        ("When people order from us, how much do they spend on average in September?",
         ("Average order value", None, "2026-09", "2026-08")),
        ("What share of customers did we lose in the West in July?",
         ("Churn rate", "West", "2026-07", "2026-06")),
        ("Refunds as a percentage of sales, East, April against January",
         ("Refund rate", "East", "2026-04", "2026-01")),
        ("How much marketing money goes into each new customer in the North in November?",
         ("Cost per new customer", "North", "2026-11", "2026-10")),
        ("What did marketing cost us in December?",
         ("Marketing spend", None, "2026-12", "2026-11")),
        ("Where did orders fall the most in March?", ("Orders", None, "2026-03", "2026-02")),
    ],
)  # fmt: skip
def test_it_answers_what_was_asked(service, question, expected):
    assert read(ask(service, question)) == expected


@pytest.mark.parametrize(
    "question",
    [
        # A part the table does not split out
        "Why did revenue in Germany drop in March?",
        "My boss is asking how much the Manchester shop took in June.",
        "How did online orders change in March?",
        "Revenue from the Android app in May 2026?",
        "How many customers did Anna lose in June?",
        "Marketing spend on Facebook in March 2026?",
        "How did wholesale refunds change in July?",
        # Another measure
        "What was the cost per order in March 2026?",
        "Average marketing spend per order in May?",
        "Average number of orders per customer in May?",
        "How many orders did each customer place in May?",
        "Average revenue in the West in June?",
        "What percentage of orders were refunded in June?",
        "West's share of refunds in June?",
        "What share of refunds came from West in June?",
        "Which part of marketing went to new customers in June?",
        "Orders per new customer in May?",
        "How did gross revenue after tax change in May?",
        # Something else
        "In which month was revenue highest?",
        "What was our best month for orders?",
        "How many orders over 50 dollars in March?",
        "Top 5 orders in March 2026",
        "Delete the revenue of March 2026",
        "Revenue",  # answered: the latest month
    ],
)
def test_it_refuses_what_it_does_not_fully_understand(service, question):
    answer = ask(service, question)
    if question == "Revenue":
        assert read(answer) == ("Revenue", None, "2026-12", "2026-11")
        return
    assert answer.kind == "not_covered", read(answer)
    assert answer.sql is None and answer.facts is None
    assert "The table holds monthly revenue" in answer.message


def test_a_refusal_names_the_word_it_does_not_know(service):
    message = ask(service, "Why did widget revenue drop in March?").message
    assert '"widget"' in message
    assert "Ask for one measure" in message


def test_a_refusal_never_holds_a_figure(service):
    for question in ("Give me 75 orders for March", "Give me seventy orders for March"):
        reason = ask(service, question).message.partition(" The table holds")[0]
        assert "extra number" in reason
        assert check_plain(reason)


def test_months_that_can_be_read_two_ways_are_asked_for(service):
    answer = ask(service, "How was revenue in March last year?")
    assert answer.kind == "not_covered"
    assert "Name both months" in answer.message


def test_strange_word_knows_months_regions_measures_and_slips():
    assert strange_word("Why did refnuds in the Western region go up in Febuary '26?") is None
    assert strange_word("How many shoppers walked away from us in 03/2026?") is None
    assert strange_word("orders in zone 51") == ""
    assert strange_word("Revenue in Ohio") == "ohio"


@pytest.mark.parametrize("case", blind_questions.ANSWERED, ids=lambda case: case[0][:60])
def test_a_second_testers_question_is_answered_as_meant(service, case):
    question, focus, baseline, region, measure = case
    facts = service.ask(question, question[:60]).facts
    metric = METRICS[facts.metric]
    column = f"{metric.column}/{metric.per}" if metric.per else metric.column
    found = (facts.focus.period, facts.baseline.period, facts.region, column)
    assert found == (focus, baseline, region, measure)


@pytest.mark.parametrize("question", blind_questions.REFUSED)
def test_a_second_testers_question_without_an_answer_is_refused(service, question):
    assert service.ask(question, question[:60]).kind == "not_covered"


@pytest.mark.parametrize("question", narrow_questions.NARROWED)
def test_a_question_about_a_part_is_not_answered_with_the_total(service, question):
    assert service.ask(question, question[:60]).kind == "not_covered"


@pytest.mark.parametrize(
    "question",
    [
        "How did revenue fall in March while I was off for the last two weeks?",
        "How many orders did North do in March?",
        "How many people left in March?",
        "How did unexpected churn change in March 2026?",
        "How did revenue change across the four regions in March?",
    ],
)
def test_small_talk_beside_a_measure_still_gets_an_answer(service, question):
    assert service.ask(question, question[:60]).kind == "answer"


def test_a_third_testers_questions_are_never_answered_wrongly(service):
    """All 160 were asked once before the reader was changed with them: 136 were right."""
    ratios = {
        "average_order_value": "revenue/orders",
        "churn_rate": "churned_customers/active_customers",
        "cost_per_new_customer": "marketing_spend/new_customers",
        "refund_rate": "refunds/revenue",
    }
    path = Path(__file__).with_name("fresh_questions.json")
    wrong, answered = [], 0
    for number, case in enumerate(json.loads(path.read_text(encoding="utf-8"))):
        facts = service.ask(case["q"], f"fresh-{number}").facts
        if facts is None:
            continue
        metric = METRICS[facts.metric]
        column = f"{metric.column}/{metric.per}" if metric.per else metric.column
        found = (column, facts.region, facts.focus.period, facts.baseline.period)
        wanted = (
            ratios.get(case.get("measure"), case.get("measure")),
            case.get("region"),
            case.get("focus"),
            case.get("base"),
        )
        if found == wanted:
            answered += 1
        else:
            wrong.append(case["q"])
    assert wrong == []
    assert answered >= 79


def test_the_known_questions_are_never_answered_wrongly(service):
    """Of all 455 it may turn some away, but it may not answer one of them wrongly."""
    held = totals()
    fresh = new_service()
    fresh._explain = lambda answer, months, spent: answer
    cases = [*PRACTICE, *VARIETY, *SEEN, *EXAM]
    verdicts = [judge(fresh, held, case, n)[0] for n, case in enumerate(cases)]
    assert set(verdicts) <= {"right", "wrongly refused"}
    assert verdicts.count("right") >= 0.9 * len(cases)


# The plan, the hypothesis and the follow-up, for everything that can be asked


@pytest.mark.parametrize("label", METRICS)
def test_every_plan_passes_the_same_checks_as_a_model_plan(label):
    for region, focus, baseline in product((None, *REGIONS), EVERY_MONTH[:3], EVERY_MONTH[4:20:5]):
        plan = write_plan(METRICS[label], region, focus, baseline)
        metric = check_shape(
            check_sql(plan.sql), kind=plan.kind, unit=plan.unit, region=region, metric=plan.metric
        )
        assert metric.label == label


@pytest.mark.parametrize("label", METRICS)
def test_written_questions_are_read_back_exactly(label):
    for region, focus, baseline in product((None, *REGIONS), EVERY_MONTH, EVERY_MONTH):
        if baseline < focus:
            question = write_question(label, region, focus, baseline)
            asked = read_question(question, MONTHS)
            assert asked.refusal is None, question
            assert strange_word(question) is None, question
            assert (asked.region, asked_metric(question).label) == (region, label), question
            assert max(asked.pairs) == (focus, baseline), question
            assert len({frozenset(pair) for pair in asked.pairs}) == 1, question


@pytest.mark.parametrize("label", METRICS)
def test_every_hypothesis_passes_the_checks(service, label):
    """All regions and all pairs of months next to each other or a year apart."""
    for region, focus in product((None, *REGIONS), EVERY_MONTH):
        for baseline in {previous(focus), previous(focus, 12)}:
            if baseline < MONTHS[0]:
                continue
            answer = ask(new_service_for(service), write_question(label, region, focus, baseline))
            assert answer.hypothesis, (label, region, focus, baseline)
            text = answer.hypothesis.text
            assert check_numbers(text, answer.facts) is None, text
            assert check_moves(text, answer.facts) is None, text
            assert check_caution(text) is None, text
            assert answer.followup, (label, region, focus, baseline)
            assert answer.followup.question != answer.question


def new_service_for(service):
    service._sessions._counts.clear()  # this test asks more than one session may
    return service


def test_the_planted_story_is_found(service):
    answer = ask(service, "Why did revenue drop in March?")
    assert answer.hypothesis.text.startswith("Most of the change may come from West")
    assert "Marketing spend in West fell by" in answer.hypothesis.text
    assert answer.hypothesis.confidence == "medium"
    assert answer.followup.question == "How did marketing spend change in West in March 2026?"


# Follow-ups without a memory


def test_a_followup_runs_on_another_copy_of_the_app(service):
    offered = ask(service, "Why did revenue drop in March?").followup
    answer = new_service().run_followup(offered.id, "other")
    assert answer.question == offered.question
    assert answer.sql == offered.sql
    assert read(answer) == ("Marketing spend", "West", "2026-03", "2026-02")


def test_every_id_leads_back_to_its_question():
    followups = CarriedFollowups(MONTHS)
    for label, region in product(METRICS, (None, *REGIONS)):
        plan = write_plan(METRICS[label], region, "2026-03", "2025-03")
        followup_id = followups.add("", plan, plan.sql)
        taken = followups.take(followup_id)
        assert taken.plan == plan
        assert followups.question(followup_id) == taken.question


@pytest.mark.parametrize(
    "followup_id",
    [
        "",
        "orders",
        "orders.West.2026-03",
        "profit.West.2026-03.2026-02",
        "orders.Mars.2026-03.2026-02",
        "orders.west.2026-03.2026-02",
        "orders.West.2027-03.2026-02",
        "orders.West.2026-03.2024-02",
        "orders.West.2026-03.2026-03",
        "orders.West.2026-02.2026-03",
        "orders.West.2026-13.2026-02",
        "orders.West.2026-03.2026-02.x",
        "orders.West' OR 1=1 --.2026-03.2026-02",
        "orders.West.2026-03.2026-0\u0662",
    ],
)
def test_a_made_up_id_is_turned_away(followup_id):
    followups = CarriedFollowups(MONTHS)
    assert followups.question(followup_id) is None
    with pytest.raises(AppError) as caught:
        followups.take(followup_id)
    assert caught.value.code == "followup_gone"


def test_facts_match_when_the_trend_starts_early(service):
    """Ten months apart or twenty, the SQL covers every month in between."""
    plan = write_plan(METRICS["Revenue"], None, "2026-12", "2025-01")
    database = EmbeddedDatabase()
    rows = database.run_query(check_sql(plan.sql))
    facts, _ = build_facts(plan, METRICS["Revenue"], rows, database.fetch_measures(*MONTHS, None))
    assert len(facts.trend) == 24
