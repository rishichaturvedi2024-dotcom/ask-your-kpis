from decimal import Decimal

import pytest

from backend.contracts import MEASURES, REGIONS
from backend.errors import Rejected
from backend.facts import build_facts, months_returned
from backend.metric import Metric
from tests.backend.fakes import FakeDatabase, orders_plan, plan

REVENUE = Metric("revenue")
ORDERS = Metric("orders")


def rows(values):
    """{period: {segment: value}} to query rows."""
    return [
        {"period": period, "segment": segment, "value": value}
        for period, segments in values.items()
        for segment, value in segments.items()
    ]


def regions(north, south, east, west):
    return dict(zip(REGIONS, map(Decimal, (north, south, east, west)), strict=True))


def measures(values, column="revenue", **others):
    """Our own query's rows: `values` in one column, 1 or `others` in the rest."""
    return [
        {"period": period, "region": region} | dict.fromkeys(MEASURES, 1) | {column: value} | others
        for period, segments in values.items()
        for region, value in segments.items()
    ]


TWO = {"2026-02": regions(100, 100, 100, 200), "2026-03": regions(101, 99, 100, 120)}


def test_comparison_split_and_trend():
    three = {"2026-01": regions(1, 2, 3, 4)} | TWO
    facts, checked = build_facts(plan(), REVENUE, rows(three), measures(three))
    assert (facts.focus.value, facts.baseline.value, facts.delta) == (420, 500, -80)
    assert facts.delta_pct == -16
    assert [item.segment for item in facts.by_segment] == ["West", "North", "South", "East"]
    assert (facts.by_segment[0].delta, facts.by_segment[0].delta_pct) == (-80, -40)
    assert [(p.period, p.value) for p in facts.trend] == [
        ("2026-01", 10), ("2026-02", 500), ("2026-03", 420),
    ]  # fmt: skip
    assert len(checked) == 12


def test_planted_story_matches_the_generated_rows():
    database = FakeDatabase()
    facts, _ = build_facts(
        plan(),
        REVENUE,
        database.run_query("revenue"),
        database.fetch_measures("2025-03", "2026-03", None),
    )
    total = sum(row.revenue for row in database.rows if f"{row.month:%Y-%m}" == "2026-03")
    assert facts.focus.value == float(total)
    assert facts.delta < 0
    assert facts.by_segment[0].segment == "West"
    assert len(facts.trend) == 13
    # Revenue is the question, so it does not explain itself.
    assert {(d.segment, d.metric) for d in facts.drivers} == {
        (segment, label)
        for segment in ("All", "West")
        for column, (label, _) in MEASURES.items()
        if column != "revenue"
    }
    spend = next(d for d in facts.drivers if (d.segment, d.metric) == ("West", "Marketing spend"))
    assert spend.delta_pct < -50


def test_region_scope_has_no_split_and_one_set_of_drivers():
    database = FakeDatabase()
    own = database.fetch_measures("2026-02", "2026-03", "West")
    raw = [{"period": r["period"], "segment": "West", "value": r["revenue"]} for r in own]
    facts, _ = build_facts(plan(region="West"), REVENUE, raw, own)
    assert facts.by_segment == []
    assert {driver.segment for driver in facts.drivers} == {"All"}
    march = next(row for row in own if row["period"] == "2026-03")
    assert next(d for d in facts.drivers if d.metric == "Orders").focus == march["orders"]


def test_zero_baseline_has_no_percentage():
    values = {"2026-02": regions(0, 0, 0, 0), "2026-03": regions(1, 2, 3, 1)}
    facts, _ = build_facts(orders_plan(), ORDERS, rows(values), measures(values, "orders"))
    assert (facts.delta, facts.delta_pct) == (7, None)
    assert {item.delta_pct for item in facts.by_segment} == {None}


def test_label_and_unit_come_from_the_column_and_not_the_model():
    lie = plan(metric="Growth", unit="count")
    facts, _ = build_facts(lie, REVENUE, rows(TWO), measures(TWO))
    assert (facts.metric, facts.unit) == ("Revenue", "currency")
    assert "Revenue" not in {driver.metric for driver in facts.drivers}


@pytest.mark.parametrize(
    "change",
    [
        lambda value: value * 2,
        lambda value: value + 50,
        lambda value: value + Decimal("0.01"),
        lambda value: 0,
    ],
)
def test_a_sum_that_differs_from_our_own_query_is_refused(change):
    for period in TWO:
        wrong = {name: dict(found) for name, found in TWO.items()}
        wrong[period]["East"] = change(wrong[period]["East"])
        with pytest.raises(Rejected, match="not Revenue"):
            build_facts(plan(), REVENUE, rows(wrong), measures(TWO))


def test_swapped_regions_are_refused_even_though_the_total_is_right():
    swapped = {period: dict(found) for period, found in TWO.items()}
    march = swapped["2026-03"]
    march["North"], march["West"] = march["West"], march["North"]
    with pytest.raises(Rejected):
        build_facts(plan(), REVENUE, rows(swapped), measures(TWO))


def test_an_all_total_is_compared_with_every_region():
    totals = {period: {"All": sum(found.values())} for period, found in TWO.items()}
    facts, _ = build_facts(plan(), REVENUE, rows(totals), measures(TWO))
    assert facts.delta == -80 and facts.by_segment[0].segment == "West"
    totals["2026-03"]["All"] -= 100
    with pytest.raises(Rejected):
        build_facts(plan(), REVENUE, rows(totals), measures(TWO))


def test_rounding_in_the_query_is_allowed():
    exact = {period: {name: value + Decimal("0.4") for name, value in found.items()}
             for period, found in TWO.items()}  # fmt: skip
    rounded = Metric("revenue", tolerance=Decimal("0.5"))
    facts, _ = build_facts(plan(), rounded, rows(TWO), measures(exact))
    # Every figure shown is the exact one, so rounded regions cannot add up to a wrong total.
    assert (facts.focus.value, facts.baseline.value) == (421.6, 501.6)
    assert facts.by_segment[0].focus == 120.4
    assert facts.trend[-1].value == 421.6
    with pytest.raises(Rejected):
        build_facts(plan(), REVENUE, rows(TWO), measures(exact))


THREE = {"2026-01": regions(5, 6, 7, 8)} | TWO


@pytest.mark.parametrize("region", REGIONS)
def test_a_wrong_month_inside_the_trend_is_refused(region):
    wrong = THREE | {"2026-01": THREE["2026-01"] | {region: Decimal(0)}}
    with pytest.raises(Rejected, match="not Revenue for 2026-01"):
        build_facts(plan(), REVENUE, rows(wrong), measures(THREE))


def test_a_month_the_query_skipped_is_still_in_the_trend():
    wide = {"2025-12": regions(1, 1, 1, 1)} | THREE
    skipped = {period: found for period, found in wide.items() if period != "2026-01"}
    raw = rows(skipped)
    assert months_returned(plan(), raw) == ("2025-12", "2026-03")
    facts, checked = build_facts(plan(), REVENUE, raw, measures(wide))
    assert [(p.period, p.value) for p in facts.trend][:2] == [("2025-12", 4), ("2026-01", 26)]
    assert len(checked) == 12


def test_an_incomplete_month_in_our_own_query_is_refused():
    own = [row for row in measures(THREE) if (row["period"], row["region"]) != ("2026-01", "West")]
    with pytest.raises(Rejected, match="complete data for 2026-01"):
        build_facts(plan(), REVENUE, rows(TWO), own)


def test_missing_rows_in_our_own_query_are_refused():
    with pytest.raises(Rejected, match="complete"):
        build_facts(plan(), REVENUE, rows(TWO), measures(TWO)[:-1])


AOV = Metric("revenue", "orders", tolerance=Decimal("0.0001"))


def test_a_ratio_is_recomputed_from_our_own_totals():
    ratio = plan(kind="ratio", metric="Average order value")
    own = measures(TWO, orders=2)
    good = {"2026-02": {"All": Decimal("62.5")}, "2026-03": {"All": Decimal("52.5")}}
    facts, _ = build_facts(ratio, AOV, rows(good), own)
    assert (facts.metric, facts.focus.value, facts.kind) == ("Average order value", 52.5, "ratio")
    assert {"Revenue", "Orders"} <= {driver.metric for driver in facts.drivers}
    for period in good:
        # An average of the four regional averages is not the average.
        with pytest.raises(Rejected, match="not Average order value"):
            build_facts(ratio, AOV, rows(good | {period: {"All": Decimal("60")}}), own)


def test_a_percent_ratio_is_recomputed_times_one_hundred():
    rate = Metric("refunds", "revenue", percent=True, tolerance=Decimal("0.01"))
    ratio = plan(kind="ratio", metric="Refund rate", unit="percent")
    own = measures(TWO, refunds=5)
    good = {"2026-02": {"All": Decimal("4.0000")}, "2026-03": {"All": Decimal("4.7619")}}
    facts, _ = build_facts(ratio, rate, rows(good), own)
    assert (facts.metric, facts.unit) == ("Refund rate", "percent")
    small = {period: {"All": found["All"] / 100} for period, found in good.items()}
    with pytest.raises(Rejected):
        build_facts(ratio, rate, rows(small), own)


def test_a_ratio_with_a_zero_denominator_is_refused():
    zero = {"2026-02": {"All": 0}, "2026-03": {"All": 0}}
    with pytest.raises(Rejected):
        build_facts(plan(kind="ratio"), AOV, rows(zero), measures(TWO, orders=0))


def test_a_ratio_is_never_split_by_region():
    with pytest.raises(Rejected, match="ratio"):
        build_facts(plan(kind="ratio"), AOV, rows(TWO), measures(TWO))


@pytest.mark.parametrize(
    ("raw", "reason"),
    [
        ([], "no rows"),
        (rows({"2026-03": {"All": 1}}), "2026-02"),
        (rows({"2026-02": {"All": 1}}), "2026-03"),
        (rows({"2026-02": {"All": 1}, "2026-03": {"All": 1}}) * 2, "more than one"),
        (rows({"2026-02": {"All": None}, "2026-03": {"All": 1}}), "number"),
        (rows({"2026-02": {"All": "5"}, "2026-03": {"All": 1}}), "number"),
        (rows({"2026-02": {"All": True}, "2026-03": {"All": 1}}), "number"),
        (rows({"2026-02": {"All": float("nan")}, "2026-03": {"All": 1}}), "finite"),
        (rows({"2026-02": {"All": Decimal("Infinity")}, "2026-03": {"All": 1}}), "finite"),
        (rows({"2026-02": {"Mars": 1}, "2026-03": {"Mars": 1}}), "segment"),
        (rows({"2026-02": {"All": 1, "West": 1}, "2026-03": {"All": 1, "West": 1}}), "not both"),
        (rows({"2026-02": {"West": 1}, "2026-03": {"West": 1}}), "four regions"),
        (rows({"2026-02": regions(1, 1, 1, 1), "2026-03": {"West": 1}}), "same segments"),
        (rows({"Feb": {"All": 1}, "2026-03": {"All": 1}}), "period"),
        ([{"month": "2026-03", "value": 1}], "columns"),
        ([{"period": "2026-03", "segment": "All", "value": 1, "extra": 1}], "columns"),
    ],
)
def test_rows_that_cannot_be_trusted_are_refused(raw, reason):
    with pytest.raises(Rejected, match=reason):
        build_facts(plan(), REVENUE, raw, measures(TWO))


def test_rows_outside_the_region_are_refused():
    values = {"2026-02": {"East": 1}, "2026-03": {"East": 1}}
    with pytest.raises(Rejected, match="West"):
        build_facts(plan(region="West"), REVENUE, rows(values), measures(TWO))


def test_a_month_missing_from_the_table_is_not_a_gap_in_the_trend():
    data = {"2026-01": TWO["2026-02"]} | TWO
    del data["2026-02"]
    jump = plan(baseline_period="2026-01")
    with pytest.raises(Rejected, match="no complete data for 2026-02"):
        build_facts(jump, REVENUE, rows(data), measures(data))
