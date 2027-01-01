import time

import pytest

from backend.errors import Rejected, UnsafeSql
from backend.sql_guard import MAX_ROWS, check_shape, check_sql
from tests.backend.fakes import REVENUE_SQL

ALLOWED = [
    REVENUE_SQL,
    REVENUE_SQL + ";",
    "SELECT SUM(k.revenue) FROM kpi_monthly AS k",
    "select MONTH, REVENUE from KPI_MONTHLY",
    "SELECT COUNT(*), COUNT(DISTINCT region) FROM kpi_monthly",
    "SELECT `month` FROM `kpi_monthly` -- a remark",
    "SELECT month /* a remark */ FROM kpi_monthly",
    "SELECT 100 * SUM(refunds) / NULLIF(SUM(revenue), 0) FROM kpi_monthly GROUP BY month",
    "WITH a AS (SELECT month, SUM(revenue) AS r FROM kpi_monthly GROUP BY month), "
    "b AS (SELECT r FROM a) SELECT r FROM b",
    "SELECT t.r FROM (SELECT revenue AS r FROM kpi_monthly) AS t",
    "SELECT revenue FROM kpi_monthly WHERE month = (SELECT MAX(month) FROM kpi_monthly)",
    "SELECT a.revenue FROM kpi_monthly a LEFT JOIN kpi_monthly b ON a.month = b.month",
    "SELECT CASE WHEN region = 'West' THEN revenue ELSE 0 END FROM kpi_monthly",
    "SELECT LEFT(month, 7), YEAR(month), CAST(month AS CHAR) FROM kpi_monthly",
    "SELECT revenue FROM kpi_monthly WHERE month >= DATE_SUB('2026-03-01', INTERVAL 12 MONTH)",
]

REFUSED = [
    "",
    ";",
    "not sql at all",
    # Writes, schema changes, administration
    "DELETE FROM kpi_monthly",
    "UPDATE kpi_monthly SET revenue = 0",
    "INSERT INTO kpi_monthly SELECT * FROM kpi_monthly",
    "REPLACE INTO kpi_monthly SELECT * FROM kpi_monthly",
    "DROP TABLE kpi_monthly",
    "TRUNCATE kpi_monthly",
    "CREATE TABLE x AS SELECT * FROM kpi_monthly",
    "WITH a AS (SELECT month FROM kpi_monthly) DELETE FROM kpi_monthly",
    "GRANT ALL ON *.* TO kpi_reader",
    "SET GLOBAL general_log = 1",
    "SHOW TABLES",
    "DESCRIBE kpi_monthly",
    "EXPLAIN SELECT revenue FROM kpi_monthly",
    "CALL something()",
    "DO SLEEP(5)",
    "HANDLER kpi_monthly OPEN",
    "LOAD DATA INFILE 'x' INTO TABLE kpi_monthly",
    "PREPARE s FROM 'SELECT 1'",
    "(SELECT revenue FROM kpi_monthly)",
    "VALUES ROW(1)",
    # Stacked statements
    "SELECT revenue FROM kpi_monthly; DROP TABLE kpi_monthly",
    "SELECT revenue FROM kpi_monthly; SELECT revenue FROM kpi_monthly",
    # Other tables
    "SELECT 1",
    "SELECT '2026-03' AS period, 'All' AS segment, 5 AS value",
    "SELECT user FROM mysql.user",
    "SELECT month FROM ask_your_kpis.kpi_monthly",
    "SELECT month FROM other.kpi_monthly",
    "SELECT table_name FROM information_schema.tables",
    "SELECT month FROM kpi_monthly, secrets",
    "SELECT month FROM kpi_monthly JOIN mysql.user ON 1 = 1",
    "SELECT month FROM kpi_monthly WHERE revenue > (SELECT MAX(id) FROM secrets)",
    "SELECT month FROM kpi_monthly WHERE region IN (SELECT user FROM mysql.user)",
    "SELECT month FROM kpi_monthly UNION SELECT user FROM mysql.user",
    "SELECT month FROM kpi_monthly UNION ALL SELECT month FROM kpi_monthly",
    "SELECT month FROM kpi_monthly EXCEPT SELECT month FROM kpi_monthly",
    "SELECT month FROM (SELECT month FROM kpi_monthly UNION SELECT user FROM mysql.user) AS t",
    "SELECT j.a FROM kpi_monthly, JSON_TABLE('[1]', '$[*]' COLUMNS (a INT PATH '$')) AS j",
    # CTE names used where they are not in scope, so MySQL would read a real table
    "WITH a AS (SELECT month FROM b), b AS (SELECT month FROM kpi_monthly) SELECT month FROM a",
    "WITH a AS (SELECT month FROM a) SELECT month FROM kpi_monthly",
    "SELECT s.month FROM (WITH secrets AS (SELECT month FROM kpi_monthly) "
    "SELECT month FROM secrets) AS s JOIN secrets ON 1 = 1",
    "WITH kpi_monthly AS (SELECT month FROM kpi_monthly) SELECT month FROM kpi_monthly",
    "WITH RECURSIVE a AS (SELECT month FROM kpi_monthly) SELECT month FROM a",
    # Files, locks, variables
    "SELECT month FROM kpi_monthly INTO OUTFILE '/tmp/x'",
    "SELECT month INTO OUTFILE '/tmp/x' FROM kpi_monthly",
    "SELECT month FROM kpi_monthly INTO DUMPFILE '/tmp/x'",
    "SELECT month FROM kpi_monthly INTO @x",
    "SELECT LOAD_FILE('/etc/passwd') FROM kpi_monthly",
    "SELECT month FROM kpi_monthly FOR UPDATE",
    "SELECT month FROM kpi_monthly FOR SHARE",
    "SELECT month FROM kpi_monthly LOCK IN SHARE MODE",
    "SELECT month FROM kpi_monthly WHERE revenue > (SELECT 1 FROM kpi_monthly FOR UPDATE)",
    "SELECT @@version FROM kpi_monthly",
    "SELECT @@global.secure_file_priv FROM kpi_monthly",
    "SELECT @x := revenue FROM kpi_monthly",
    "SELECT @x FROM kpi_monthly",
    # Functions outside the list
    "SELECT SLEEP(5) FROM kpi_monthly",
    "SELECT sLeEp/**/(5) FROM kpi_monthly",
    "SELECT BENCHMARK(1000000, MD5('a')) FROM kpi_monthly",
    "SELECT GET_LOCK('a', 10) FROM kpi_monthly",
    "SELECT USER() FROM kpi_monthly",
    "SELECT CURRENT_USER FROM kpi_monthly",
    "SELECT DATABASE() FROM kpi_monthly",
    "SELECT VERSION() FROM kpi_monthly",
    "SELECT NOW() FROM kpi_monthly",
    "SELECT CURDATE() FROM kpi_monthly",
    "SELECT RAND() FROM kpi_monthly",
    "SELECT EXTRACTVALUE(1, CONCAT('~', region)) FROM kpi_monthly",
    "SELECT GROUP_CONCAT(region) FROM kpi_monthly",
    "SELECT REPEAT('a', 1000000) FROM kpi_monthly",
    "SELECT mysql.f(1) FROM kpi_monthly",
    "SELECT SUM(revenue) OVER () FROM kpi_monthly",
    "SELECT month FROM kpi_monthly WHERE month = 1 OR SLEEP(5)",
    "SELECT month FROM kpi_monthly ORDER BY SLEEP(5)",
    "SELECT month FROM kpi_monthly GROUP BY month HAVING SLEEP(5)",
    "SELECT month FROM kpi_monthly GROUP BY month WITH ROLLUP",
    # Comments that run, hints, modifiers
    "SELECT /*!50000 user, */ month FROM kpi_monthly",
    "SELECT month /*! FROM mysql.user */ FROM kpi_monthly",
    "SELECT month /*M! , SLEEP(5) */ FROM kpi_monthly",
    "SELECT /*+ MAX_EXECUTION_TIME(0) */ month FROM kpi_monthly",
    "SELECT SQL_NO_CACHE month FROM kpi_monthly",
    "SELECT HIGH_PRIORITY month FROM kpi_monthly",
    "SELECT month FROM kpi_monthly USE INDEX (PRIMARY)",
    "SELECT month FROM kpi_monthly PARTITION (p0)",
    # Columns and names
    "SELECT password FROM kpi_monthly",
    "SELECT x.month FROM kpi_monthly",
    "SELECT month AS `a b` FROM kpi_monthly",
    "SELECT month AS `a``b` FROM kpi_monthly",
    # Text and row caps
    "SELECT 'a\\'b' FROM kpi_monthly",
    "SELECT 'a''b' FROM kpi_monthly",
    "SELECT 0x41 FROM kpi_monthly",
    "SELECT _utf8'x' FROM kpi_monthly",
    "SELECT month FROM kpi_monthly LIMIT ?",
    "SELECT month FROM kpi_monthly LIMIT @x",
    "SELECT month FROM kpi_monthly\x00",
    "SELECT " + "(" * 3000 + "1" + ")" * 900 + " FROM kpi_monthly",
    "SELECT " + "(" * 1900 + "month" + ")" * 1900 + " FROM kpi_monthly",
    "SELECT month FROM kpi_monthly WHERE region = '" + "a" * 5000 + "'",
]


@pytest.mark.parametrize("sql", ALLOWED)
def test_ordinary_queries_are_allowed(sql):
    assert "kpi_monthly" in check_sql(sql)


@pytest.mark.parametrize("sql", REFUSED, ids=lambda sql: sql[:60])
def test_everything_else_is_refused(sql):
    with pytest.raises(UnsafeSql) as error:
        check_sql(sql)
    assert error.value.code == "unsafe_sql"


@pytest.mark.parametrize(
    ("limit", "expected"),
    [("", MAX_ROWS), ("LIMIT 5", 5), ("LIMIT 200", 200), ("LIMIT 201", 200),
     ("LIMIT 99999999999999999999", 200), ("LIMIT 10, 5000", 200)],
)  # fmt: skip
def test_rows_are_always_capped(limit, expected):
    sql = check_sql("SELECT month FROM kpi_monthly " + limit)  # noqa: S608
    assert " ".join(sql.split()).split("LIMIT ")[1].split()[0] == str(expected)


def test_a_limit_inside_does_not_replace_the_outer_cap():
    sql = check_sql("SELECT t.month FROM (SELECT month FROM kpi_monthly LIMIT 5) AS t")
    assert sql.split()[-2:] == ["LIMIT", "200"]


def test_the_result_is_stable_and_free_of_comments():
    sql = check_sql("SELECT month /* DROP TABLE x */ FROM kpi_monthly -- bye")
    assert check_sql(sql) == sql
    assert "DROP" not in sql and "bye" not in sql


def test_date_formats_survive():
    assert "DATE_FORMAT(month, '%Y-%m')" in check_sql(REVENUE_SQL)


def shape(sql, kind="sum", unit="currency", region=None):
    check_shape(check_sql(sql), kind=kind, unit=unit, region=region)


AOV = (
    "SELECT DATE_FORMAT(month, '%Y-%m') AS period, 'All' AS segment, "
    "SUM(revenue) / SUM(orders) AS value FROM kpi_monthly {} GROUP BY period"
)
WEST = REVENUE_SQL.replace("GROUP", "AND region = 'West' GROUP")


def test_good_shapes_pass():
    shape(REVENUE_SQL)
    shape(WEST, region="West")
    shape(AOV.format(""), kind="ratio")
    shape(AOV.format("WHERE region IN ('West')"), kind="ratio", region="West")
    refund_rate = AOV.format("").replace(
        "SUM(revenue) / SUM(orders)", "100 * SUM(refunds) / SUM(revenue)"
    )
    shape(refund_rate, "ratio", "percent")


@pytest.mark.parametrize(
    ("sql", "kwargs"),
    [
        ("SELECT month, revenue FROM kpi_monthly", {}),
        ("SELECT * FROM kpi_monthly", {}),
        (REVENUE_SQL.replace("SUM(revenue)", "5"), {}),
        (REVENUE_SQL.replace("SUM(revenue)", "SUM(revenue) + 250000"), {}),
        (REVENUE_SQL.replace("SUM(revenue)", "SUM(month)"), {}),
        (REVENUE_SQL.replace("GROUP", "AND revenue > 200000 GROUP"), {}),
        (REVENUE_SQL.replace("ORDER BY", "HAVING SUM(revenue) > 5 ORDER BY"), {}),
        (REVENUE_SQL.replace("ORDER BY", "HAVING value > 5 ORDER BY"), {}),
        (REVENUE_SQL.replace("kpi_monthly", "(SELECT * FROM kpi_monthly) AS t"), {}),
        (REVENUE_SQL.replace("kpi_monthly", "kpi_monthly AS a CROSS JOIN kpi_monthly AS b"), {}),
        (
            REVENUE_SQL.replace("kpi_monthly", "kpi").replace(
                "SELECT", "WITH kpi AS (SELECT * FROM kpi_monthly) SELECT"
            ),
            {},
        ),
        (AOV.format(""), {"kind": "sum"}),
        (REVENUE_SQL.replace("SUM(revenue)", "AVG(revenue)"), {"kind": "sum"}),
        (AOV.format(""), {"kind": "ratio", "unit": "percent"}),
        (WEST, {}),
        (WEST, {"region": "East"}),
        (REVENUE_SQL, {"region": "West"}),
        (REVENUE_SQL.replace("region AS", "'West' AS"), {"region": "West"}),
        (WEST.replace("region = 'West'", "region <> 'West'"), {"region": "West"}),
        (WEST.replace("region = 'West'", "NOT region = 'West'"), {"region": "West"}),
    ],
)
def test_safe_sql_that_would_mislead_is_sent_back(sql, kwargs):
    with pytest.raises(Rejected) as error:
        shape(sql, **kwargs)
    assert error.value.code == "bad_model_output"


@pytest.mark.parametrize("join", ["JOIN", "LEFT JOIN", "STRAIGHT_JOIN", "JOIN LATERAL"])
def test_many_joins_are_refused_before_they_are_parsed(join):
    """The parser doubles its time with each join: 30 of them would take hours."""
    started = time.monotonic()
    with pytest.raises(UnsafeSql):
        check_sql("SELECT SUM(revenue) AS value FROM kpi_monthly" + f" {join} kpi_monthly" * 60)
    assert time.monotonic() - started < 1


@pytest.mark.parametrize(
    "value",
    ["1e * SUM(refunds)", "COALESCE(SUM(revenue), 1e9999999999999999999999)", "YEAR(`` month)"],
)
def test_odd_input_is_refused_and_does_not_crash(value):
    with pytest.raises(UnsafeSql):
        check_sql(f"SELECT {value} AS value FROM kpi_monthly")  # noqa: S608
