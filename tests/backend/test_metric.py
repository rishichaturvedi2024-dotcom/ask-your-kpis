import pytest
import sqlglot

from backend.errors import Rejected
from backend.metric import KNOWN_RATIOS, asked_metric, check_label, denies_a_measure, read_metric


def read(value, kind="sum"):
    tree = sqlglot.parse_one(f"SELECT {value} AS value FROM kpi_monthly", dialect="mysql")  # noqa: S608
    return read_metric(tree.expressions[0], kind)


@pytest.mark.parametrize(
    "value",
    ["SUM(orders)", "SUM(kpi_monthly.orders)", "(SUM(orders))", "ROUND(SUM(orders), 2)",
     "COALESCE(SUM(orders), 0)", "ROUND(IFNULL(SUM(orders), 0))"],
)  # fmt: skip
def test_a_sum_is_named_after_its_column(value):
    metric = read(value)
    assert (metric.column, metric.label, metric.unit, metric.kind) == (
        "orders", "Orders", "count", "sum",
    )  # fmt: skip


@pytest.mark.parametrize(
    "value",
    ["SUM(revenue) * 2", "SUM(revenue) + 50", "SUM(revenue) - SUM(refunds)", "SUM(revenue * 2)",
     "SUM(DISTINCT revenue)", "MAX(revenue)", "COUNT(*)", "revenue", "-SUM(revenue)", "5",
     "COALESCE(SUM(revenue), 7)", "ROUND(SUM(revenue), -3)", "ABS(SUM(revenue))",
     "SUM(CASE WHEN region = 'West' THEN revenue ELSE 0 END)", "SUM(month)",
     "SUM(revenue) / SUM(orders)"],
)  # fmt: skip
def test_a_sum_of_anything_else_is_refused(value):
    with pytest.raises(Rejected):
        read(value)


@pytest.mark.parametrize(
    ("value", "label", "unit"),
    [
        ("SUM(revenue) / SUM(orders)", "Average order value", "currency"),
        ("ROUND(SUM(revenue) / NULLIF(SUM(orders), 0), 2)", "Average order value", "currency"),
        ("100 * SUM(churned_customers) / NULLIF(SUM(active_customers), 0)", "Churn rate",
         "percent"),
        ("SUM(churned_customers) / SUM(active_customers) * 100.0", "Churn rate", "percent"),
        ("ROUND(100 * (SUM(refunds) / SUM(revenue)), 1)", "Refund rate", "percent"),
        ("COALESCE(SUM(marketing_spend) / SUM(new_customers), 0)", "Cost per new customer",
         "currency"),
        ("SUM(orders) / SUM(active_customers)", "Orders per active customers", "count"),
        ("SUM(revenue) / SUM(marketing_spend)", "Revenue per marketing spend", "count"),
        ("SUM(orders) / SUM(marketing_spend)", "Orders per marketing spend", "count"),
    ],
)  # fmt: skip
def test_a_ratio_is_named_after_its_columns(value, label, unit):
    metric = read(value, "ratio")
    assert (metric.label, metric.unit, metric.kind) == (label, unit, "ratio")


@pytest.mark.parametrize(
    "value",
    ["SUM(revenue)", "AVG(revenue)", "AVG(revenue) / AVG(orders)", "SUM(revenue / orders)",
     "2 * SUM(revenue) / SUM(orders)", "100 * SUM(revenue) / SUM(orders)",
     "100 * (100 * SUM(refunds) / SUM(revenue))", "100 * (100 * SUM(refunds)) / SUM(revenue)",
     "100 * ROUND(100 * SUM(refunds) / SUM(revenue), 2)",
     "SUM(refunds) / SUM(revenue)", "SUM(churned_customers) / SUM(active_customers)",
     "SUM(revenue) / SUM(revenue)", "SUM(revenue) / NULLIF(SUM(orders), 5)",
     "SUM(revenue) / 12", "ROUND(SUM(refunds) / SUM(revenue), 2) * 100",
     "ROUND(SUM(revenue) / SUM(orders), 0)", "SUM(revenue) / SUM(orders) + 1"],
)  # fmt: skip
def test_any_other_ratio_is_refused(value):
    with pytest.raises(Rejected):
        read(value, "ratio")


REVENUE = "SUM(revenue)"
AOV = "SUM(revenue) / SUM(orders)"
PER_CUSTOMER = "SUM(orders) / SUM(active_customers)"


@pytest.mark.parametrize(
    ("label", "value", "kind"),
    [
        ("Revenue", REVENUE, "sum"),
        ("Total revenue in West", REVENUE, "sum"),
        ("Sales", REVENUE, "sum"),
        ("Sales", "SUM(orders)", "sum"),
        ("Growth", REVENUE, "sum"),
        ("new_customers", "SUM(new_customers)", "sum"),
        ("Customers", "SUM(active_customers)", "sum"),
        ("Customer churn", "SUM(churned_customers)", "sum"),
        ("Marketing", "SUM(marketing_spend)", "sum"),
        ("Average order value", AOV, "ratio"),
        ("AOV", AOV, "ratio"),
        ("Revenue per order", AOV, "ratio"),
        ("Orders per customer", PER_CUSTOMER, "ratio"),
        ("Orders / active customers", PER_CUSTOMER, "ratio"),
        ("Customer churn rate", "100 * SUM(churned_customers) / SUM(active_customers)", "ratio"),
    ],
)
def test_labels_that_agree_pass(label, value, kind):
    check_label(label, read(value, kind))


@pytest.mark.parametrize(
    ("label", "value", "kind"),
    [
        ("Revenue", "SUM(orders)", "sum"),
        ("Orders", REVENUE, "sum"),
        ("New customers", "SUM(active_customers)", "sum"),
        ("Customers", REVENUE, "sum"),
        ("Revenue after refunds", REVENUE, "sum"),
        ("Net revenue", REVENUE, "sum"),
        ("Profit", REVENUE, "sum"),
        ("Average order value", REVENUE, "sum"),
        ("Churn rate", "SUM(churned_customers)", "sum"),
        ("Average order value", PER_CUSTOMER, "ratio"),
        ("Churn rate", AOV, "ratio"),
        ("Cost per new customer", AOV, "ratio"),
        ("Customers per order", PER_CUSTOMER, "ratio"),
        ("Marketing efficiency", AOV, "ratio"),
        ("Profit per order", AOV, "ratio"),
    ],
)
def test_a_label_for_another_measure_is_refused(label, value, kind):
    with pytest.raises(Rejected, match="make the SQL answer the question"):
        check_label(label, read(value, kind))


def test_every_known_ratio_accepts_its_own_name():
    for (top, bottom), (name, percent) in KNOWN_RATIOS.items():
        value = f"{'100 * ' if percent else ''}SUM({top}) / SUM({bottom})"
        check_label(name, read(value, "ratio"))


@pytest.mark.parametrize(
    ("question", "label"),
    [
        ("Were orders in August 2026 higher than last year?", "Orders"),
        ("are we losing more customers in the south in september?", "Churned customers"),
        ("Did we lose so many customers in March?", "Churned customers"),
        ("Why did ad spend collapse in March?", "Marketing spend"),
        ("How did average order value move in May 2026?", "Average order value"),
        ("Did the churn rate rise in June 2026?", "Churn rate"),
        # Open wording: the model decides, and the checks after it still hold
        ("How did sales do in May 2026?", None),
        ("How many customers did we have in May 2026?", None),
        ("Did orders and refunds move together in May 2026?", None),
        ("How much revenue came from each order in May 2026?", None),
        ("How did net revenue do in May 2026?", None),
        ("What happened in March 2026?", None),
    ],
)
def test_the_measure_is_read_only_when_it_is_plain(question, label):
    metric = asked_metric(question)
    assert (metric and metric.label) == label


def test_a_measure_divided_by_itself_gets_a_usable_correction():
    with pytest.raises(Rejected, match=r"Orders is a plain total.*value to SUM\(orders\)"):
        read("SUM(orders) / NULLIF(SUM(orders), 0)", "ratio")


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
    ],
)
def test_a_false_denial_is_recognised(reason, false):
    assert denies_a_measure(reason) is false
