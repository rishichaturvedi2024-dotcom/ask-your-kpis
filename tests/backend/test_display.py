"""Figures in the text for the model follow the same rules as frontend/src/format.ts."""

import pytest

from backend.display import _line, describe, show
from tests.backend.test_claims import facts_of


@pytest.mark.parametrize(
    ("value", "unit", "shown"),
    [
        (863884.4, "currency", "$863,884"),
        (-143180, "currency", "-$143,180"),
        (89.805, "currency", "$89.81"),
        (0.05, "currency", "$0.05"),
        (1986, "count", "1,986"),
        (0.375, "count", "0.375"),
        (0.009253, "count", "0.00925"),
        (0.25, "percent", "0.3%"),  # half up, as browsers do; Python alone says 0.2
        (12.25, "percent", "12.3%"),
        (14.2176, "percent", "14.2%"),
    ],
)
def test_a_figure_is_rounded_half_up(value, unit, shown):
    assert show(value, unit) == shown


def test_a_small_ratio_keeps_digits_that_count():
    """It once read "from 0.01 to 0.01" for a fall of more than a quarter."""
    label = "New customers per marketing spend"
    text = describe(facts_of(label, "West", "2026-04", "2026-03"))
    assert "fell by 0.00246 (26.6%), from 0.00925 to 0.0068" in text


def test_a_rate_gets_another_decimal_when_one_would_not_add_up():
    text = describe(facts_of("Churn rate", None, "2026-06", "2026-05"))
    assert "Churn rate: fell by 0.06 percentage points, from 3.03% to 2.97%" in text


def test_a_tiny_change_is_not_called_zero_percent():
    line = _line("Orders", "count", 18_770, 18_773, -3, -0.016)
    assert line == "- Orders: fell by 3, from 18,773 to 18,770"
