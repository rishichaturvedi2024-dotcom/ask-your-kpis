"""Synthetic KPI rows from a fixed seed. Pure: no database, no clock, no files.

The planted story: in March 2026 West cuts marketing spend sharply, its new customers and
orders fall, and total revenue drops against February. The other regions hold steady.
March 2025 rises as the season normally does.
"""

import random
from datetime import date
from decimal import Decimal
from typing import NamedTuple

SEED = 20260301
YEARS = (2025, 2026)
REGIONS = ("North", "South", "East", "West")

# region: (starting active customers, orders per active customer, average order value)
PROFILE = {
    "North": (4200, 0.62, 92.0),
    "South": (3800, 0.60, 88.0),
    "East": (3500, 0.64, 85.0),
    "West": (5200, 0.63, 96.0),
}
SEASON = (0.95, 0.96, 1.01, 1.00, 1.02, 1.01, 0.99, 1.00, 1.02, 1.04, 1.08, 1.11)

SHOCK_MONTH = date(2026, 3, 1)
SHOCK_REGION = "West"
# West demand and spend as a share of normal from the shock month on; 1.0 afterwards.
RECOVERY_MONTHS = (date(2026, 4, 1), date(2026, 5, 1), date(2026, 6, 1), date(2026, 7, 1))
WEST_RECOVERY = dict(zip(RECOVERY_MONTHS, (0.66, 0.74, 0.82, 0.90), strict=True))


class KpiRow(NamedTuple):
    month: date
    region: str
    revenue: Decimal
    orders: int
    new_customers: int
    active_customers: int
    churned_customers: int
    marketing_spend: Decimal
    refunds: Decimal


def _money(value: float) -> Decimal:
    return Decimal(f"{value:.2f}")


def generate_rows(seed: int = SEED) -> list[KpiRow]:
    """Return 96 rows ordered by month, then region as listed in REGIONS."""
    rng = random.Random(seed)  # noqa: S311 - reproducible data, not security

    def jitter(spread: float) -> float:
        return rng.uniform(1 - spread, 1 + spread)

    active = {region: PROFILE[region][0] for region in REGIONS}
    previous: dict[str, KpiRow] = {}
    rows: list[KpiRow] = []

    for month in (date(year, number, 1) for year in YEARS for number in range(1, 13)):
        season = SEASON[month.month - 1]
        for region in REGIONS:
            start_active, frequency, order_value = PROFILE[region]
            west = region == SHOCK_REGION
            recovery = WEST_RECOVERY.get(month, 1.0) if west else 1.0
            shock = west and month == SHOCK_MONTH

            new = round(active[region] * 0.038 * season * recovery * jitter(0.04))
            churned = round(active[region] * 0.030 * jitter(0.04))
            if shock:
                new = round(previous[region].new_customers * 0.45 * jitter(0.03))
                churned = round(previous[region].churned_customers * 1.35 * jitter(0.03))
            active[region] += new - churned

            orders = round(active[region] * frequency * season * recovery * jitter(0.015))
            # Spend follows the planned customer base, not the month's results.
            months_in = (month.year - YEARS[0]) * 12 + month.month - 1
            budget = start_active * frequency * order_value * 0.09 * 1.007**months_in
            spend = budget * season * recovery * jitter(0.03)

            if month == SHOCK_MONTH:
                # Level with February, so the seasonal March rise does not blur the story.
                before = previous[region]
                orders = round(before.orders * (0.57 if west else 1.0) * jitter(0.008))
                spend = float(before.marketing_spend) * (0.35 if west else 1.0) * jitter(0.02)

            revenue = orders * order_value * jitter(0.008)
            row = KpiRow(
                month=month,
                region=region,
                revenue=_money(revenue),
                orders=orders,
                new_customers=new,
                active_customers=active[region],
                churned_customers=churned,
                marketing_spend=_money(spend),
                refunds=_money(revenue * rng.uniform(0.015, 0.03)),
            )
            previous[region] = row
            rows.append(row)
    return rows
