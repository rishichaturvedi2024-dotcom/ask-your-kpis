import pytest

from backend.contracts import Driver, Facts, Movement, PeriodValue
from backend.hypothesis import check_numbers, check_plain


def facts(**changes):
    values = {
        "metric": "Revenue",
        "unit": "currency",
        "kind": "sum",
        "region": None,
        "focus": PeriodValue(period="2026-03", value=864_061.12),
        "baseline": PeriodValue(period="2026-02", value=1_007_064.37),
        "delta": -143_003.25,
        "delta_pct": -14.2,
        "by_segment": [
            Movement(segment="West", focus=180_250, baseline=320_500, delta=-140_250,
                     delta_pct=-43.7598),
            Movement(segment="East", focus=201_000, baseline=200_000, delta=1_000, delta_pct=0.5),
        ],
        "drivers": [
            Driver(metric="Orders", unit="count", segment="All", focus=9_350, baseline=10_912,
                   delta=-1_562, delta_pct=-14.3145),
            Driver(metric="Churned customers", unit="count", segment="All", focus=612,
                   baseline=590, delta=22, delta_pct=3.7288),
        ],
        "trend": [PeriodValue(period="2025-03", value=910_444),
                  PeriodValue(period="2026-02", value=1_007_064.37),
                  PeriodValue(period="2026-03", value=864_061.12)],
    }  # fmt: skip
    return Facts(**(values | changes))


@pytest.mark.parametrize(
    "text",
    [
        "West may explain the fall.",
        "Revenue was 1,007,064 before.",
        "Revenue was $1,007,064.37 before.",
        "Revenue was $1.01M before.",
        "Revenue was 1.0 million before.",
        "Revenue was about $1,007,000 before.",
        "Revenue was $1,007.1k before.",
        "Revenue moved by -14.2%.",
        "Revenue moved by \u221214.2%.",
        "Revenue fell 14.2%.",
        "Revenue fell 14%, perhaps because of West.",
        "A 14.2% drop could come from West.",
        "Revenue fell by $143,003 (14.2 percent).",
        "Revenue moved -$143,003.",
        "West fell 43.8%, while churned customers rose 3.7%.",
        "West's revenue fell from $320,500 to $180,250.",
        "There were 1,562 fewer orders.",
        "Orders fell to 9,350 in March 2026, from 10,912 in February 2026.",
        "Against 2026-02 the fall is 14.2%.",
        "It was lower in Mar 2025 and during 2025.",
        "One reason may be that the two months differ.",
        "The second half of the region list held steady.",
    ],
)
def test_text_that_quotes_the_facts_passes(text):
    assert check_numbers(text, facts()) is None


@pytest.mark.parametrize(
    "text",
    [
        "Revenue fell 15%.",
        "Revenue fell 14.3% in total for $2M.",
        "Revenue was 1,008,064.",
        "Revenue was $1.02M.",
        "Revenue was $1.00M.",
        "Revenue was about $2 million.",
        "Revenue was 1.007.064.",
        "Revenue was \u20ac1,007,064.",
        "West made up 98% of the fall.",
        "Spend fell 65%.",
        "Revenue fell by 14.2.",
        "Orders were $9,350.",
        "There were 143,003 fewer orders.",
        "Revenue rose 14.2%.",
        "Revenue moved +14.2%.",
        "A 14.2% increase came from West.",
        "Churned customers fell 3.7%.",
        # Words that state a size
        "Revenue nearly doubled.",
        "West lost half its revenue.",
        "West lost a third of its orders.",
        "West lost two-thirds of its orders.",
        "Orders fell threefold.",
        "Revenue fell fourteen percent.",
        "Revenue fell by a million dollars.",
        "Three regions fell.",
        # Dates are not a way in
        "Revenue fell to 2026.",
        "There were 2,026 complaints.",
        "In 2026 customers complained.",
        "In March 2024 it was the same.",
        "In March 2027 it will recover.",
        "On 15 March 2026 a site outage began.",
        "On 2026-03-15 a site outage began.",
        "It fell in Q1 2026.",
        # Ways to hide a figure
        "Revenue fell \u0661\u0665%.",
        "Revenue fell 1\u200b5%.",
        "Revenue fell \uff11\uff15%.",
        "Revenue fell \u00bd.",
        "Revenue fell 3x.",
        "Revenue fell 1/3.",
        "Revenue fell 1e5.",
    ],
)
def test_text_with_any_other_figure_is_refused(text):
    assert check_numbers(text, facts()) is not None


def test_percent_metrics_keep_points_and_percent_apart():
    rate = facts(
        metric="Churn rate", unit="percent", kind="ratio",
        focus=PeriodValue(period="2026-03", value=4.5),
        baseline=PeriodValue(period="2026-02", value=3.0),
        delta=1.5, delta_pct=50.0, by_segment=[], drivers=[], trend=[],
    )  # fmt: skip
    assert check_numbers("It rose by 1.5 percentage points, from 3.0% to 4.5%.", rate) is None
    assert check_numbers("It rose by 50 percentage points.", rate)


def test_extra_months_can_be_allowed():
    text = "How did orders change in April 2026?"
    assert check_numbers(text, facts())
    assert check_numbers(text, facts(), ["2026-04"]) is None


def test_plain_text_holds_no_figures():
    assert check_plain("The table does not hold share prices")
    assert not check_plain("The share price was $45")
    assert not check_plain("It doubled")
