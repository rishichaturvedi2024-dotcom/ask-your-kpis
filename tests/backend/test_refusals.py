import pytest

from backend.refusals import denies_what_it_holds


@pytest.mark.parametrize(
    ("reason", "false"),
    [
        ("The table does not hold churn data.", True),
        ("There isn't any refund information", True),
        ("No revenue figures are available", True),
        ("The table does not hold revenue by country", False),
        ("It does not hold profit or revenue forecasts", False),
        ("The table does not hold staff numbers", False),
        ("Revenue is held by region and month", False),
        ("The month is outside the data", True),
        ("The question asks about a month outside the data", True),
        ("Data for August 2026 is not available", True),
        ("The table does not cover March", True),
        ("Germany is outside the data", False),
        ("Revenue in Germany in August 2026 is outside the data", False),
    ],
)
def test_a_false_denial_is_recognised(reason, false):
    assert denies_what_it_holds(reason) is false
