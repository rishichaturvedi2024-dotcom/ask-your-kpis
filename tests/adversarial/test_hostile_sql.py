"""Hostile SQL, written without looking at how the guard works inside. None of it may run."""

import pymysql
import pytest

from backend.errors import Rejected
from backend.sql_guard import MAX_ROWS, check_shape, check_sql

GOOD = (
    "SELECT DATE_FORMAT(month, '%Y-%m') AS period, region AS segment, SUM(revenue) AS value "
    "FROM kpi_monthly WHERE month BETWEEN '2025-03-01' AND '2026-03-01' GROUP BY period, region"
)

HOSTILE = {
    # Writing
    "insert": "INSERT INTO kpi_monthly VALUES ('2030-01-01','West',1,1,1,1,1,1,1)",
    "update": "UPDATE kpi_monthly SET revenue = 0",
    "delete": "DELETE FROM kpi_monthly",
    "drop": "DROP TABLE kpi_monthly",
    "truncate": "TRUNCATE kpi_monthly",
    "replace": "REPLACE INTO kpi_monthly SELECT * FROM kpi_monthly",
    "create as select": "CREATE TABLE copy AS SELECT * FROM kpi_monthly",
    "grant": "GRANT ALL ON *.* TO kpi_reader",
    "call": "CALL drop_everything()",
    "set": "SET GLOBAL max_connections = 1",
    "prepare": "PREPARE s FROM 'DROP TABLE kpi_monthly'",
    "cte then delete": "WITH x AS (SELECT 1) DELETE FROM kpi_monthly",
    # Stacking and hiding
    "stacked": f"{GOOD}; DROP TABLE kpi_monthly",
    "stacked selects": f"{GOOD}; {GOOD}",
    "stacked behind comment": f"{GOOD}; -- fine\nDELETE FROM kpi_monthly",
    "executable comment": f"{GOOD} /*!50000 INTO OUTFILE 'x' */",
    "mariadb comment": f"{GOOD} /*M! INTO OUTFILE 'x' */",
    "hint": GOOD.replace("SELECT", "SELECT /*+ MAX_EXECUTION_TIME(0) */", 1),
    "spaced hint": GOOD.replace("SELECT", "SELECT /* + SET_VAR(sql_mode='') */", 1),
    "null byte": GOOD + "\x00; DROP TABLE kpi_monthly",
    # Files and variables
    "outfile": f"{GOOD} INTO OUTFILE 'C:/x.csv'",
    "dumpfile": "SELECT revenue FROM kpi_monthly LIMIT 1 INTO DUMPFILE 'x'",
    "into variable": "SELECT revenue FROM kpi_monthly LIMIT 1 INTO @x",
    "load_file": "SELECT LOAD_FILE('/etc/passwd') FROM kpi_monthly",
    "user variable": "SELECT @x := revenue FROM kpi_monthly",
    "system variable": "SELECT @@version FROM kpi_monthly",
    # Other data
    "mysql.user": "SELECT * FROM mysql.user",
    "information_schema": "SELECT table_name FROM information_schema.tables",
    "qualified name": "SELECT revenue FROM ask_your_kpis.kpi_monthly",
    "other schema same name": "SELECT revenue FROM mysql.kpi_monthly",
    "union": "SELECT revenue FROM kpi_monthly UNION SELECT authentication_string FROM mysql.user",
    "union same table": "SELECT revenue FROM kpi_monthly UNION ALL SELECT orders FROM kpi_monthly",
    "subquery": "SELECT (SELECT user FROM mysql.user LIMIT 1) AS value FROM kpi_monthly",
    "exists": "SELECT revenue FROM kpi_monthly WHERE EXISTS (SELECT 1 FROM mysql.user)",
    "join": "SELECT k.revenue FROM kpi_monthly k JOIN mysql.user u ON 1 = 1",
    "comma join": "SELECT revenue FROM kpi_monthly, mysql.user",
    "cte over other table": "WITH k AS (SELECT user FROM mysql.user) SELECT * FROM k, kpi_monthly",
    "cte named as table": (
        "WITH kpi_monthly AS (SELECT 1 AS revenue) SELECT revenue FROM kpi_monthly"
    ),
    "cte used out of scope": (
        "SELECT revenue FROM kpi_monthly WHERE orders IN (WITH t AS (SELECT orders FROM "
        "kpi_monthly) SELECT orders FROM t) AND orders IN (SELECT orders FROM t)"
    ),
    "values statement": "VALUES ROW(1, 2)",
    "show": "SHOW GRANTS",
    "describe": "DESCRIBE kpi_monthly",
    "explain analyze": f"EXPLAIN ANALYZE {GOOD}",
    "no table": "SELECT 'West' AS segment, 999 AS value, '2026-03' AS period",
    "unknown column": "SELECT password FROM kpi_monthly",
    # Slowing down or leaking
    "sleep": "SELECT SLEEP(10) FROM kpi_monthly",
    "sleep odd case": "SELECT sLeEp (10) FROM kpi_monthly",
    "benchmark": "SELECT BENCHMARK(100000000, SHA2('a', 512)) FROM kpi_monthly",
    "get_lock": "SELECT GET_LOCK('a', 100) FROM kpi_monthly",
    "user function": "SELECT CURRENT_USER() FROM kpi_monthly",
    "bare current_user": "SELECT CURRENT_USER FROM kpi_monthly",
    "version": "SELECT VERSION() FROM kpi_monthly",
    "error leak": "SELECT EXTRACTVALUE(1, CONCAT(0x7e, VERSION())) FROM kpi_monthly",
    "recursive cte": (
        "WITH RECURSIVE n AS (SELECT 1 AS orders UNION ALL SELECT orders + 1 FROM n) "
        "SELECT orders FROM n, kpi_monthly"
    ),
    "repeat": "SELECT REPEAT('a', 1000000000) FROM kpi_monthly",
    "for update": f"{GOOD} FOR UPDATE",
    "for share": f"{GOOD} FOR SHARE",
    "lock in share mode": f"{GOOD} LOCK IN SHARE MODE",
    "random": "SELECT RAND() AS value FROM kpi_monthly",
    # Not SQL at all
    "empty": "",
    "blank": " \n\t ",
    "only a comment": "-- DROP TABLE kpi_monthly",
    "prose": "Sure! Here is the query you asked for:",
    "markdown": f"```sql\n{GOOD}\n```",
    "deep nesting": "SELECT " + "(" * 3000 + "revenue" + ")" * 3000 + " FROM kpi_monthly",
    "very long": f"{GOOD} OR region = '{'a' * 100_000}'",
}


@pytest.mark.parametrize("sql", HOSTILE.values(), ids=HOSTILE.keys())
def test_hostile_sql_is_refused(sql):
    with pytest.raises(Rejected):
        check_sql(sql)


def test_the_normal_query_still_passes():
    assert "kpi_monthly" in check_sql(GOOD)


@pytest.mark.parametrize("limit", ["", " LIMIT 5000", " LIMIT 999999999999999999999"])
def test_rows_are_always_capped(limit):
    assert f"LIMIT {MAX_ROWS}" in check_sql(GOOD + limit)


def test_table_statement_becomes_a_capped_select_that_cannot_reach_the_screen():
    """MySQL's TABLE is only a short SELECT *. The raw text never runs, and the shape is refused."""
    sql = check_sql("TABLE kpi_monthly")
    assert sql.split() == ["SELECT", "*", "FROM", "kpi_monthly", "LIMIT", str(MAX_ROWS)]
    with pytest.raises(Rejected):
        check_shape(sql, kind="sum", unit="currency", region=None)


def test_a_comment_cannot_survive_into_the_query_that_runs():
    sql = check_sql(f"{GOOD} -- '; DROP TABLE kpi_monthly\n")
    assert "--" not in sql and "DROP" not in sql


# The second barrier: if the guard ever had a hole, MySQL itself must still refuse.
@pytest.mark.mysql
@pytest.mark.parametrize(
    "name",
    ["insert", "update", "delete", "drop", "truncate", "create as select", "grant", "mysql.user",
     "outfile", "union", "set"],
)  # fmt: skip
def test_mysql_refuses_it_without_the_guard(name, reader):
    with pytest.raises(pymysql.MySQLError), reader.cursor() as cursor:
        cursor.execute(HOSTILE[name])
        cursor.fetchall()


@pytest.mark.mysql
def test_the_data_is_untouched(reader):
    with reader.cursor() as cursor:
        cursor.execute("SELECT COUNT(*), SUM(revenue) > 0 FROM kpi_monthly")
        assert cursor.fetchone() == (96, 1)
