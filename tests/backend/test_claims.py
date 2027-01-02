"""Every false statement in a guess must be refused, and true ones must pass."""

import pytest

from backend.claims import check_regions
from backend.embedded import EmbeddedDatabase
from backend.facts import build_facts, months_returned
from backend.hypothesis import check_caution, check_moves, check_numbers
from backend.metric import Metric
from backend.rules import METRICS, write_plan
from backend.sql_guard import check_sql
from tests.backend import guess_sentences_2 as second
from tests.backend.guess_sentences import FACTS, FALSE, TRUE

OTHER = {"New customers per marketing spend": Metric("new_customers", "marketing_spend")}


def facts_of(label, region, focus, baseline):
    database = EmbeddedDatabase()
    metric = (METRICS | OTHER)[label]
    plan = write_plan(metric, region, focus, baseline)
    rows = database.run_query(check_sql(plan.sql))
    measures = database.fetch_measures(*months_returned(plan, rows), region)
    return build_facts(plan, metric, rows, measures)[0]


HELD = {name: facts_of(*asked) for name, asked in (FACTS | second.FACTS).items()}


def refusal(text, facts):
    return check_numbers(text, facts) or check_moves(text, facts) or check_caution(text)


def each(sentences):
    return [(name, text) for (name, _), texts in sentences.items() for text in texts]


@pytest.mark.parametrize(("name", "text"), [*each(FALSE), *second.FALSE])
def test_a_false_guess_is_refused(name, text):
    assert refusal(text, HELD[name])


@pytest.mark.parametrize(("name", "text"), [*each(TRUE), *second.TRUE])
def test_a_true_guess_passes(name, text):
    assert refusal(text, HELD[name]) is None


def test_a_number_of_regions_is_counted():
    """check_numbers once refused every "three regions". Now code counts them."""
    assert refusal("Two regions fell, which may point to weaker demand.", HELD["MAR"]) is None
    assert refusal("Three regions fell, which may point to weaker demand.", HELD["MAR"])


def test_at_most_one_region_has_most_of_the_move():
    """ "Most" is measured against the regions that moved the same way, not against the net."""
    for name in ("JUN", "NEW"):
        passed = [
            region
            for region in ("North", "South", "East", "West")
            if refusal(f"Most of the rise may come from {region}.", HELD[name]) is None
        ]
        assert passed == []


@pytest.mark.parametrize("ratio", ["Churn rate", "Average order value", "Refund rate"])
def test_a_ratio_the_facts_do_not_hold_is_refused(ratio):
    text = f"{ratio} rose, which may be part of the reason."
    assert "no figure for" in refusal(text, HELD["MAR"])


@pytest.mark.parametrize(
    ("text", "leave_out"),
    [
        ("Every region may have lost customers.", "the rest"),
        ("New customers in East and North may have fallen too.", "East, North"),
    ],
)
def test_the_model_is_told_what_to_leave_out_about_one_region(text, leave_out):
    facts = facts_of("Revenue", "West", "2026-03", "2026-02")
    assert check_regions(text, facts) == (
        f"the facts hold only West; say nothing about {leave_out}"
    )
