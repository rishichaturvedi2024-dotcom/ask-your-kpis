"""Read-only access to kpi_monthly as kpi_reader."""

from collections.abc import Iterator
from contextlib import contextmanager
from typing import Any, Protocol

import pymysql
from pymysql.cursors import DictCursor

from backend.contracts import MEASURES
from backend.errors import AppError, Rejected
from backend.settings import Settings
from backend.sql_guard import MAX_ROWS

QUERY_TIMEOUT_MS = 3000
CONNECT_TIMEOUT_S = 3
SOCKET_TIMEOUT_S = 5  # a little over the query timeout, for a server that hangs

# The guard read the SQL under these rules, so the server must too.
_SQL_MODE = "ONLY_FULL_GROUP_BY,STRICT_TRANS_TABLES,NO_ENGINE_SUBSTITUTION"

# Mistakes in the model's SQL, in words it can act on. Anything else means MySQL is not usable.
_SQL_MISTAKES = {
    1052: "a column name is ambiguous; qualify it",
    1054: "a column name does not exist there",
    1055: "every selected column must be in GROUP BY or inside SUM",
    1056: "it groups by an aggregate",
    1064: "it is not valid MySQL",
    1066: "a table alias is used twice",
    1111: "it uses SUM or another aggregate in WHERE",
    1140: "it mixes aggregates with plain columns and has no GROUP BY",
    1222: "its parts return different columns",
    1241: "a subquery returns more than one column",
    1242: "a subquery returns more than one row",
    1248: "a subquery has no alias",
    1292: "a date is not valid",
    1525: "a date is not valid",
    3029: "ORDER BY uses an aggregate without GROUP BY",
    3065: "ORDER BY uses a column that is not selected",
}


class Database(Protocol):
    def run_query(self, sql: str) -> list[dict[str, Any]]:
        """Run SQL that sql_guard returned."""

    def fetch_measures(self, first: str, last: str, region: str | None) -> list[dict[str, Any]]:
        """Every measure from `first` to `last`: one row per month and region, with a `period`."""

    def months_covered(self) -> tuple[str, str] | None:
        """First and last month held, or None when the table is empty."""


class MySqlDatabase:
    def __init__(self, settings: Settings) -> None:
        self._settings = settings

    def run_query(self, sql: str) -> list[dict[str, Any]]:
        # No args: PyMySQL then sends the text as it is, so '%Y-%m' survives.
        return self._fetch(sql, None)

    def fetch_measures(self, first: str, last: str, region: str | None) -> list[dict[str, Any]]:
        sql = (
            "SELECT DATE_FORMAT(month, '%%Y-%%m') AS period, region, "  # noqa: S608 - constants
            + ", ".join(MEASURES)
            + " FROM kpi_monthly WHERE month BETWEEN %s AND %s AND (%s IS NULL OR region = %s)"
        )
        return self._fetch(sql, (f"{first}-01", f"{last}-01", region, region))

    def months_covered(self) -> tuple[str, str] | None:
        row = self._fetch(
            "SELECT DATE_FORMAT(MIN(month), '%Y-%m') AS first, "
            "DATE_FORMAT(MAX(month), '%Y-%m') AS last FROM kpi_monthly",
            None,
        )[0]
        return (row["first"], row["last"]) if row["first"] else None

    def _fetch(self, sql: str, args: tuple[Any, ...] | None) -> list[dict[str, Any]]:
        try:
            with self._read_only() as cursor:
                cursor.execute(sql, args)
                return list(cursor.fetchmany(MAX_ROWS))
        except (pymysql.MySQLError, OSError) as error:
            code = error.args[0] if error.args else None
            if code in _SQL_MISTAKES:
                raise Rejected(f"MySQL refused the query: {_SQL_MISTAKES[code]}") from None
            raise AppError("db_down") from None

    @contextmanager
    def _read_only(self) -> Iterator[DictCursor]:
        settings = self._settings
        connection = pymysql.connect(
            host=settings.db_host,
            port=settings.db_port,
            user=settings.db_reader_user,
            # PyMySQL encodes a str password as latin-1; the server stored it as UTF-8.
            password=settings.db_reader_password.get_secret_value().encode("utf-8"),
            database=settings.db_name,
            charset="utf8mb4",
            connect_timeout=CONNECT_TIMEOUT_S,
            read_timeout=SOCKET_TIMEOUT_S,
            write_timeout=SOCKET_TIMEOUT_S,
            cursorclass=DictCursor,
            autocommit=False,
            local_infile=False,
        )
        try:
            with connection.cursor() as cursor:
                cursor.execute(
                    "SET SESSION sql_mode = %s, SESSION max_execution_time = %s",
                    (_SQL_MODE, QUERY_TIMEOUT_MS),
                )
                cursor.execute("START TRANSACTION READ ONLY")
                yield cursor
        finally:
            connection.close()  # drops the transaction, which wrote nothing
