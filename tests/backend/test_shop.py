"""The real data set: the totals of a British online gift shop, and the switch between the two."""

import csv
import itertools
from collections import Counter
from decimal import Decimal
from pathlib import Path

import pytest
from fastapi.testclient import TestClient

from backend import datasets
from backend.contracts import ShopPlan
from backend.datasets import SAMPLE, SHOP, shop_rows, using
from backend.embedded import shop_database
from backend.errors import AppError
from backend.hypothesis import check_numbers
from backend.intent import previous, read_question, write_question
from backend.online import app, build_service
from backend.rules import METRICS
from backend.service import Service, load_prompt, planner_prompt
from backend.sql_guard import check_sql
from backend.web import create_app
from db.shop import monthly, region_of
from tests.backend.fakes import FakeLLM

MONTHS = ("2010-01", "2011-11")
FILE = Path(datasets.__file__).parent / "data" / "shop_monthly.csv"
HELD = ("Revenue", "Orders", "Active customers", "Refunds", "Average order value", "Refund rate")


@pytest.fixture(scope="module")
def shop():
    return build_service(SHOP)


@pytest.fixture
def client():
    return TestClient(app, base_url="https://ask-your-kpis.example")


_ids = itertools.count()


def ask(service, question):
    return service.ask(question, f"shop-{next(_ids)}")


# The data


def test_the_file_holds_every_month_and_region_and_nothing_about_a_person():
    with FILE.open(encoding="utf-8") as file:
        lines = list(csv.DictReader(file))
    assert set(lines[0]) == {
        "month", "region", "revenue", "orders", "active_customers", "refunds",
    }  # fmt: skip
    assert Counter(line["region"] for line in lines) == dict.fromkeys(SHOP.regions, 23)
    assert (lines[0]["month"], lines[-1]["month"]) == ("2010-01-01", "2011-11-01")


def _line(**changes):
    line = {
        "Invoice": "500001", "StockCode": "85048", "Description": "LAMP", "Quantity": "2",
        "InvoiceDate": "2010-03-05 09:00:00", "Price": "3.50", "Customer ID": "1.0",
        "Country": "United Kingdom",
    }  # fmt: skip
    return line | changes


def test_monthly_totals_leave_out_what_is_not_a_sale():
    lines = [
        _line(),
        _line(),  # the same line twice in the file
        _line(StockCode="22423", Price="10"),  # a second product on the same order
        _line(Invoice="500002", **{"Customer ID": ""}),  # an order without a customer number
        _line(Invoice="500003", StockCode="POST", Price="18"),  # postage
        _line(Invoice="500004", Price="0"),
        _line(Invoice="C500005", Quantity="-1"),  # a cancellation
        _line(Invoice="500006", InvoiceDate="2011-12-02 10:00:00"),  # after the last whole month
    ]
    assert monthly(lines) == [
        {
            "month": "2010-03-01",
            "region": "UK",
            "revenue": Decimal("34.00"),
            "orders": 2,
            "active_customers": 1,
            "refunds": Decimal("3.50"),
        }
    ]


@pytest.mark.parametrize(
    ("country", "region"),
    [
        ("United Kingdom", "UK"),
        ("EIRE", "Europe"),
        ("Germany", "Europe"),
        ("Australia", "Rest of World"),
        ("Unspecified", "Rest of World"),
    ],
)
def test_each_country_has_one_region(country, region):
    assert region_of(country) == region


# Right numbers


@pytest.mark.parametrize("label", HELD)
@pytest.mark.parametrize("region", [None, *SHOP.regions])
def test_every_answer_agrees_with_the_file(shop, label, region):
    metric = METRICS[label]
    totals = {}
    for row in shop_rows():
        if region in (None, row.region):
            held = totals.setdefault(f"{row.month:%Y-%m}", Counter())
            for column in SHOP.columns:
                held[column] += getattr(row, column)
    for focus in sorted(totals)[1:]:
        for baseline in (previous(focus), previous(focus, 12)):
            if baseline not in totals:
                continue
            with using(SHOP):
                question = write_question(label, region, focus, baseline)
            answer = ask(shop, question)
            facts = answer.facts
            assert facts, (question, answer.message)
            assert (facts.metric, facts.region, facts.currency) == (label, region, "£")
            for side, month in ((facts.focus, focus), (facts.baseline, baseline)):
                value = Decimal(totals[month][metric.column])
                if metric.per:
                    value = value / totals[month][metric.per] * (100 if metric.percent else 1)
                assert side.period == month
                assert side.value == pytest.approx(float(value)), question
            assert answer.hypothesis, question
            assert answer.followup, question
            assert {driver.metric for driver in facts.drivers} <= set(HELD)


def test_money_is_in_pounds(shop):
    answer = ask(shop, "Why did revenue drop in December 2010?")
    with using(SHOP):
        assert check_numbers("Revenue fell by £653,981.", answer.facts) is None
        assert check_numbers("Revenue fell by $653,981.", answer.facts)
    assert answer.facts.by_segment[0].segment == "UK"
    assert "from the UK" in answer.hypothesis.text


# Right questions


@pytest.mark.parametrize(
    ("question", "region"),
    [
        ("How did orders in the United Kingdom change in May 2011?", "UK"),
        ("What happened to British revenue in May 2011?", "UK"),
        ("revenue for uk only in may 2011", "UK"),
        ("European orders in June 2011", "Europe"),
        ("revenue in the rest of the world in april 2011", "Rest of World"),
        ("Hi, I run Europe. How did orders do in June 2011?", "Europe"),
        ("How did revenue in every region change in October 2011?", None),
        ("sales went south in January 2011, why?", None),
        ("Can you tell us why revenue fell in January 2011?", None),
    ],
)
def test_regions_are_read_by_their_everyday_names(shop, question, region):
    facts = ask(shop, question).facts
    assert facts and facts.region == region


@pytest.mark.parametrize(
    "question",
    [
        "revenue in Germany in May 2011",
        "revenue in germany in May 2011",
        "How did German revenue change in May 2011?",
        "How did revenue in the North change in March?",
        "Why did West revenue fall in March 2011?",
        "revenue in nort in march",
        "revenue in the eats in march",
        "revenue in Erope in May 2011",
        "revenue abroad in May 2011",
        "revenue outside the UK in May 2011",
        "revenue in UK and Europe in May 2011",
        "revenue in London in May 2011",
        "How did revenue in US change in May 2011?",
        "How did revenue in the US change in May 2011?",
        "How did US revenue change in May 2011?",
        "How did E region do for revenue in May 2011?",
        "revenue in E in May 2011",
        "We opened a shop in Europe. How did orders do in June 2011?",
        "How did revenue change in December 2011?",
        "revenue in January 2010",
        "How did revenue change in March 2026?",
        "How did new customers change in March 2011?",
        "Did the churn rate go up in June 2011?",
        "Why did marketing spend drop in May 2011?",
        "How many customers did we lose in May 2011?",
        "Did our ads raise orders in May 2011?",
        "What was revenue per customer in May 2011?",
        "How did orders per active customer change in May 2011?",
        "How many refunds did we have in May 2011?",
    ],
)
def test_what_the_shop_data_cannot_answer_is_refused(shop, question):
    answer = ask(shop, question)
    assert answer.kind == "not_covered", answer.facts
    for word in ("churned", "marketing spend and refunds", "North, South", "dollars"):
        assert word not in answer.message


def test_a_model_cannot_answer_with_an_average_per_customer():
    sql = (
        "SELECT DATE_FORMAT(month, '%Y-%m') AS period, 'All' AS segment, SUM(revenue) / "
        "NULLIF(SUM(active_customers), 0) AS value FROM kpi_monthly WHERE month BETWEEN "
        "'2010-05-01' AND '2011-05-01' GROUP BY period ORDER BY period"
    )
    wrong = ShopPlan(
        status="answer",
        reason=None,
        metric="Revenue per active customer",
        kind="ratio",
        unit="currency",
        region=None,
        focus_period="2011-05",
        baseline_period="2011-04",
        sql=sql,
    )
    service = Service(FakeLLM(wrong, wrong), shop_database(), dataset=SHOP)
    with pytest.raises(AppError):
        service.ask("How did things change in May 2011?", "one")


def test_a_column_of_the_other_data_is_refused():
    with using(SHOP), pytest.raises(Exception, match="column"):
        check_sql("SELECT SUM(marketing_spend) AS value FROM kpi_monthly")


def test_the_prompts_name_only_what_the_shop_holds():
    planner, explainer = load_prompt(SHOP.planner), load_prompt(SHOP.explainer)
    for word in ("North", "West", "churn", "marketing_spend", "new_customers", "dollar", "2026"):
        assert word not in planner + explainer
    assert "{{" not in planner_prompt(planner, MONTHS)


# The switch


def test_each_request_picks_its_data(client):
    def months(data):
        return client.get(f"/api/health{data}").json()["months_covered"]

    assert months("") == months("?data=sample") == {"from": "2025-01", "to": "2026-12"}
    assert months("?data=shop") == {"from": "2010-01", "to": "2011-11"}
    assert client.get("/api/health?data=other").status_code == 422

    body = {"question": "Why did revenue drop in March?", "session_id": "switch"}
    made_up = client.post("/api/ask", json=body).json()
    real = client.post("/api/ask", json=body | {"data": "shop"}).json()
    again = client.post("/api/ask", json=body | {"data": "sample"}).json()
    assert made_up == again
    assert (made_up["facts"]["focus"]["period"], made_up["facts"]["currency"]) == ("2026-03", "$")
    assert (real["facts"]["focus"]["period"], real["facts"]["currency"]) == ("2011-03", "£")


def test_a_follow_up_stays_with_its_data(client):
    body = {"question": "revenue in the rest of the world in May 2011", "session_id": "stay"}
    followup = client.post("/api/ask", json=body | {"data": "shop"}).json()["followup"]
    path = f"/api/followups/{followup['id']}/run"
    answer = client.post(path, json={"session_id": "stay", "data": "shop"}).json()
    assert answer["question"] == followup["question"]
    assert answer["facts"]["region"] == "Rest of World"
    assert client.post(path, json={"session_id": "stay"}).status_code != 200


def test_an_app_without_the_shop_says_so_instead_of_using_the_other_data():
    alone = TestClient(create_app(build_service(), local_only=False))
    body = {"question": "Why did revenue drop in March?", "session_id": "x", "data": "shop"}
    assert alone.post("/api/ask", json=body).status_code == 404


def test_the_choice_ends_with_the_request():
    ask(build_service(SHOP), "How did orders change in May 2011?")
    assert datasets.current() is SAMPLE


def test_the_made_up_data_does_not_know_the_shop_regions():
    for question in ("How did revenue in Europe change in May 2026?", "UK orders in May 2026"):
        assert ask(build_service(), question).kind == "not_covered"
    assert read_question("revenue in the West in May 2026", ("2025-01", "2026-12")).region == "West"
