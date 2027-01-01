"""The fake driver tests run anywhere; the ones marked mysql need the local server."""

import pymysql
import pytest

from backend import database as module
from backend.database import MySqlDatabase
from backend.errors import AppError, Rejected
from backend.service import Service
from backend.settings import Settings, load_settings
from backend.sql_guard import check_sql
from tests.backend.fakes import REVENUE_SQL, FakeLLM, draft, plan


class FakeConnection:
    def __init__(self, rows=(), error=None):
        self.rows, self.error = rows, error
        self.sent, self.closed = [], False

    def cursor(self):
        return self

    def __enter__(self):
        return self

    def __exit__(self, *_):
        return False

    def execute(self, sql, args=None):
        self.sent.append((sql, args))
        if self.error and sql.startswith("SELECT"):
            raise self.error

    def fetchmany(self, size):
        return list(self.rows)[:size]

    def close(self):
        self.closed = True


@pytest.fixture
def connect(monkeypatch):
    def install(**kwargs):
        connection = FakeConnection(**kwargs)

        def fake_connect(**options):
            connection.options = options
            return connection

        monkeypatch.setattr(module.pymysql, "connect", fake_connect)
        return connection, MySqlDatabase(Settings(_env_file=None, db_reader_password="pässword"))

    return install


def test_queries_run_read_only_with_limits(connect):
    connection, database = connect(rows=[{"value": 1}])
    sql = check_sql(REVENUE_SQL)
    assert database.run_query(sql) == [{"value": 1}]
    (setup, values), (transaction, _), sent = connection.sent
    assert "max_execution_time" in setup and 3000 in values
    assert transaction == "START TRANSACTION READ ONLY"
    assert sent == (sql, None)  # the same text, and no interpolation to break '%Y-%m'
    options = connection.options
    assert options["user"] == "kpi_reader"
    assert options["password"] == "pässword".encode()
    assert options["read_timeout"] and options["write_timeout"] and options["connect_timeout"]
    assert not options["local_infile"] and "client_flag" not in options
    assert connection.closed


def test_rows_are_capped_even_without_a_limit(connect):
    _, database = connect(rows=[{"value": n} for n in range(500)])
    assert len(database.run_query("SELECT 1")) == 200


def test_the_drivers_query_binds_its_values(connect):
    connection, database = connect()
    database.fetch_measures("2026-02", "2026-03", "West")
    sql, args = connection.sent[-1]
    assert args == ("2026-02-01", "2026-03-01", "West", "West")
    assert "West" not in sql
    rendered = sql % tuple(repr(arg) for arg in args)
    assert "'%Y-%m'" in rendered


def test_months_covered(connect):
    assert connect(rows=[{"first": "2025-01", "last": "2026-12"}])[1].months_covered() == (
        "2025-01", "2026-12",
    )  # fmt: skip
    assert connect(rows=[{"first": None, "last": None}])[1].months_covered() is None


@pytest.mark.parametrize("code", [1045, 1049, 1142, 1146, 2003, 2006, 2013, 3024])
def test_server_trouble_is_db_down(connect, code):
    connection, database = connect(error=pymysql.OperationalError(code, "user kpi_reader@host"))
    with pytest.raises(AppError) as error:
        database.run_query("SELECT 1")
    assert error.value.code == "db_down"
    assert "kpi_reader" not in error.value.message
    assert connection.closed


@pytest.mark.parametrize("code", [1054, 1055, 1064, 1367, 1582, 1690])
def test_sql_mistakes_go_back_to_the_model(connect, code):
    _, database = connect(error=pymysql.ProgrammingError(code, "near 'secret'"))
    with pytest.raises(Rejected) as error:
        database.run_query("SELECT 1")
    assert "secret" not in error.value.reason


# Live


@pytest.fixture(scope="module")
def live():
    settings = load_settings()
    if not settings.db_reader_password.get_secret_value():
        pytest.skip("no .env with DB_READER_PASSWORD")
    database = MySqlDatabase(settings)
    try:
        if database.months_covered() is None:
            pytest.skip("kpi_monthly is empty")
    except AppError:
        pytest.skip("MySQL server is not reachable")
    return database


@pytest.mark.mysql
def test_live_query_and_drivers(live):
    rows = live.run_query(check_sql(REVENUE_SQL))
    assert len(rows) == 52
    assert set(rows[0]) == {"period", "segment", "value"}
    assert len(live.fetch_measures("2026-02", "2026-03", None)) == 8
    assert len(live.fetch_measures("2025-01", "2026-12", None)) == 96
    assert len(live.fetch_measures("2026-02", "2026-03", "West")) == 2


@pytest.mark.mysql
def test_live_writes_are_refused_by_the_server(live):
    for sql in ("DELETE FROM kpi_monthly", "CREATE TABLE x (a INT)"):
        with pytest.raises(AppError):
            live.run_query(sql)


@pytest.mark.mysql
def test_live_slow_query_is_stopped(live):
    joins = ", ".join(f"kpi_monthly AS t{n}" for n in range(6))
    with pytest.raises(AppError) as error:
        live.run_query(check_sql("SELECT SUM(t0.revenue + t5.revenue) FROM " + joins))  # noqa: S608
    assert error.value.code == "db_down"


RATIOS = {
    "Average order value": "SUM(revenue) / NULLIF(SUM(orders), 0)",
    "Churn rate": "SUM(churned_customers) / SUM(active_customers) * 100",
    "Refund rate": "ROUND(100 * (SUM(refunds) / SUM(revenue)), 2)",
    "Cost per new customer": "SUM(marketing_spend) / SUM(new_customers)",
    "Orders per active customers": "SUM(orders) / SUM(active_customers)",
}


@pytest.mark.mysql
@pytest.mark.parametrize("region", [None, "West"])
@pytest.mark.parametrize("label", RATIOS)
def test_live_ratios_match_our_own_arithmetic(live, label, region):
    sql = (
        f"SELECT DATE_FORMAT(month, '%Y-%m') AS period, 'All' AS segment, {RATIOS[label]} "  # noqa: S608
        "AS value FROM kpi_monthly WHERE month BETWEEN '2025-03-01' AND '2026-03-01' "
        + (f"AND region = '{region}' " if region else "")
        + "GROUP BY period ORDER BY period"
    )
    percent = "percent" if "100" in RATIOS[label] else "currency"
    llm = FakeLLM(plan(metric=label, kind="ratio", unit=percent, region=region, sql=sql), draft())
    answer = Service(llm, live).ask(f"{label} {'in West ' if region else ''}in March 2026?", "s")
    assert answer.facts.metric == label
    assert len(answer.facts.trend) == 13


@pytest.mark.mysql
def test_live_planted_story(live):
    facts = Service(FakeLLM(plan(), draft()), live).ask("Why did revenue drop in March?", "s").facts
    assert round(facts.delta_pct, 1) == -14.2
    assert facts.by_segment[0].segment == "West"
