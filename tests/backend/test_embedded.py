"""The online demo's own copy of the rows: same figures as MySQL holds, and read-only."""

import sqlite3
from concurrent.futures import ThreadPoolExecutor
from decimal import Decimal

import pytest

from backend.contracts import MEASURES, REGIONS
from backend.embedded import EmbeddedDatabase
from backend.errors import Rejected
from backend.intent import previous
from backend.rules import METRICS, write_sql
from backend.sql_guard import check_sql
from db.generate import generate_rows

MONTHS = sorted({f"{row.month:%Y-%m}" for row in generate_rows()})


@pytest.fixture(scope="module")
def database():
    return EmbeddedDatabase()


def own_sum(column, region, period):
    return sum(
        Decimal(getattr(row, column))
        for row in generate_rows()
        if f"{row.month:%Y-%m}" == period and region in (None, row.region)
    )


def test_it_covers_the_same_months(database):
    assert database.months_covered() == ("2025-01", "2026-12")


@pytest.mark.parametrize("region", [None, *REGIONS])
@pytest.mark.parametrize("label", METRICS)
def test_every_measure_matches_a_sum_done_by_hand(database, label, region):
    metric = METRICS[label]
    rows = database.run_query(check_sql(write_sql(metric, region, "2026-03", "2026-02")))
    assert {row["period"] for row in rows} == {m for m in MONTHS if "2025-03" <= m <= "2026-03"}
    for row in rows:
        place = region if row["segment"] == "All" else row["segment"]
        wanted = own_sum(metric.column, place, row["period"])
        if metric.per:
            wanted = wanted / own_sum(metric.per, place, row["period"])
            wanted *= 100 if metric.percent else 1
        assert abs(Decimal(str(row["value"])) - wanted) < Decimal("0.0000001")


def test_sums_of_cents_have_no_tail(database):
    rows = database.run_query(write_sql(METRICS["Refunds"], "West", "2026-12", "2025-01"))
    assert all(len(str(row["value"]).partition(".")[2]) <= 2 for row in rows)


def test_measures_are_the_exact_rows(database):
    rows = database.fetch_measures("2026-02", "2026-03", "West")
    assert [row["period"] for row in rows] == ["2026-02", "2026-03"]
    assert all(row["region"] == "West" for row in rows)
    held = next(
        r for r in generate_rows() if f"{r.month:%Y-%m}" == "2026-03" and r.region == "West"
    )
    assert all(rows[1][name] == getattr(held, name) for name in MEASURES)
    assert len(database.fetch_measures("2025-01", "2026-12", None)) == 96


@pytest.mark.parametrize(
    "sql",
    [
        "INSERT INTO kpi_monthly (month, region) VALUES ('2027-01-01', 'West')",
        "UPDATE kpi_monthly SET revenue = 0",
        "DELETE FROM kpi_monthly",
        "DROP TABLE kpi_monthly",
        "CREATE TABLE other (a)",
        "PRAGMA query_only = OFF",
        "ATTACH ':memory:' AS other",
        "VACUUM INTO 'copy.db'",
        "SELECT name FROM sqlite_master",
        "SELECT load_extension('x')",
        "SELECT randomblob(1000000000)",
        "WITH RECURSIVE a(n) AS (SELECT 1 UNION ALL SELECT n + 1 FROM a) SELECT n FROM a",
    ],
)
def test_it_only_reads_this_table_even_without_the_guard(database, sql):
    with pytest.raises(Rejected):
        database.run_query(sql)
    assert len(database.run_query("SELECT month FROM kpi_monthly")) == 96


def test_a_broken_query_says_nothing_about_the_database(database):
    with pytest.raises(Rejected) as caught:
        database.run_query("SELECT secret FROM kpi_monthly")
    assert "secret" not in caught.value.reason
    assert not isinstance(caught.value.__cause__, sqlite3.Error)


def test_many_threads_get_the_same_answer(database):
    sql = write_sql(METRICS["Revenue"], None, "2026-12", previous("2026-12"))
    with ThreadPoolExecutor(16) as pool:
        found = list(pool.map(lambda _: database.run_query(sql), range(200)))
    assert all(rows == found[0] for rows in found)
