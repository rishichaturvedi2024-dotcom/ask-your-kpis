from collections import defaultdict
from datetime import date
from decimal import Decimal

import pytest

from db.generate import REGIONS, KpiRow, generate_rows

FEB_2025, MAR_2025 = date(2025, 2, 1), date(2025, 3, 1)
FEB_2026, MAR_2026 = date(2026, 2, 1), date(2026, 3, 1)
OTHERS = [region for region in REGIONS if region != "West"]


@pytest.fixture(scope="module")
def rows() -> list[KpiRow]:
    return generate_rows()


@pytest.fixture(scope="module")
def by_key(rows):
    return {(row.month, row.region): row for row in rows}


def totals(rows):
    result = defaultdict(Decimal)
    for row in rows:
        result[row.month] += row.revenue
    return result


def test_one_row_per_month_and_region(rows):
    months = [date(year, month, 1) for year in (2025, 2026) for month in range(1, 13)]
    assert len(rows) == 96
    assert {(r.month, r.region) for r in rows} == {(m, g) for m in months for g in REGIONS}


def test_deterministic_and_seeded(rows):
    assert generate_rows() == rows
    assert generate_rows(seed=1) != rows


def test_values_fit_the_columns_and_are_not_negative(rows):
    for row in rows:
        for money in (row.revenue, row.marketing_spend, row.refunds):
            assert 0 <= money < Decimal("1e10")
            assert money.as_tuple().exponent == -2
        for count in row[3:7]:
            assert isinstance(count, int) and count >= 0
        assert row.refunds < row.revenue


def test_revenue_matches_orders_times_order_value(rows):
    for row in rows:
        assert 80 <= row.revenue / row.orders <= 100


def test_active_customers_roll_forward(by_key):
    for (month, region), row in by_key.items():
        if month == date(2025, 1, 1):
            continue
        previous_month = date(month.year - (month.month == 1), (month.month - 2) % 12 + 1, 1)
        before = by_key[previous_month, region]
        assert row.active_customers == (
            before.active_customers + row.new_customers - row.churned_customers
        )


def test_mild_growth(rows):
    total = totals(rows)
    assert 1.0 < total[date(2025, 12, 1)] / total[date(2025, 1, 1)] < 1.4


def test_march_2026_total_falls_12_to_18_percent(rows):
    total = totals(rows)
    assert Decimal("0.12") <= 1 - total[MAR_2026] / total[FEB_2026] <= Decimal("0.18")


def test_west_is_at_least_70_percent_of_the_fall(rows, by_key):
    total = totals(rows)
    west_fall = by_key[FEB_2026, "West"].revenue - by_key[MAR_2026, "West"].revenue
    assert west_fall / (total[FEB_2026] - total[MAR_2026]) >= Decimal("0.70")


def test_west_marketing_orders_and_new_customers_are_down(by_key):
    before, after = by_key[FEB_2026, "West"], by_key[MAR_2026, "West"]
    assert after.marketing_spend < before.marketing_spend * Decimal("0.5")
    assert after.orders < before.orders * 0.7
    assert after.new_customers < before.new_customers * 0.6


@pytest.mark.parametrize("region", OTHERS)
def test_other_regions_stay_flat(by_key, region):
    before, after = by_key[FEB_2026, region], by_key[MAR_2026, region]
    assert abs(after.revenue / before.revenue - 1) <= Decimal("0.03")
    assert abs(after.marketing_spend / before.marketing_spend - 1) <= Decimal("0.03")
    assert abs(after.orders / before.orders - 1) <= 0.02


def test_march_2025_does_not_fall(rows, by_key):
    total = totals(rows)
    assert total[MAR_2025] > total[FEB_2025]
    for region in REGIONS:
        assert by_key[MAR_2025, region].revenue >= by_key[FEB_2025, region].revenue
