"""The same synthetic rows inside the app itself, for the online demo, which has no MySQL.

The guarded SQL still runs, on a read-only SQLite table in memory.
"""

import sqlite3
import threading
from typing import Any

from backend.contracts import MEASURES
from backend.errors import Rejected
from backend.sql_guard import COLUMNS, MAX_ROWS, TABLE
from db.generate import generate_rows

_FUNCTIONS = frozenset({"date_format", "sum", "nullif", "coalesce", "round"})


def _date_format(day: str | None, pattern: str) -> str | None:
    if pattern != "%Y-%m":
        raise ValueError("only year and month")
    return day and day[:7]


def _may(action: int, first: str | None, second: str | None, *_: object) -> int:
    """Reading this one table and a few functions, and nothing else."""
    allowed = (
        action == sqlite3.SQLITE_SELECT
        or (action == sqlite3.SQLITE_READ and first == TABLE and second in (*COLUMNS, ""))
        or (action == sqlite3.SQLITE_FUNCTION and second and second.lower() in _FUNCTIONS)
    )
    return sqlite3.SQLITE_OK if allowed else sqlite3.SQLITE_DENY


class EmbeddedDatabase:
    def __init__(self) -> None:
        self._rows = generate_rows()
        self._lock = threading.Lock()
        self._db = sqlite3.connect(":memory:", check_same_thread=False)
        # REAL, also for counts: SQLite would cut off the decimals when it divides whole numbers.
        measures = ", ".join(f"{name} REAL NOT NULL" for name in MEASURES)
        self._db.execute(f"CREATE TABLE {TABLE} (month TEXT, region TEXT, {measures})")
        names = ("month", "region", *MEASURES)
        self._db.executemany(
            f"INSERT INTO {TABLE} ({', '.join(names)}) VALUES ({', '.join('?' * len(names))})",  # noqa: S608 - constants
            [
                (row.month.isoformat(), row.region, *(float(getattr(row, m)) for m in MEASURES))
                for row in self._rows
            ],
        )
        self._db.commit()
        self._db.create_function("DATE_FORMAT", 2, _date_format, deterministic=True)
        self._db.execute("PRAGMA query_only = ON")
        self._db.set_authorizer(_may)

    def run_query(self, sql: str) -> list[dict[str, Any]]:
        try:
            with self._lock:
                cursor = self._db.execute(sql)
                names = [column[0] for column in cursor.description]
                found = cursor.fetchmany(MAX_ROWS)
        except sqlite3.Error:
            raise Rejected("the database refused the query") from None
        # Adding up dollars and cents as REAL leaves a tail such as 0.30000000000000004.
        return [
            {
                name: round(value, 9) if isinstance(value, float) else value
                for name, value in zip(names, row, strict=True)
            }
            for row in found
        ]

    def fetch_measures(self, first: str, last: str, region: str | None) -> list[dict[str, Any]]:
        return [
            {"period": f"{row.month:%Y-%m}", **row._asdict()}
            for row in self._rows
            if first <= f"{row.month:%Y-%m}" <= last and region in (None, row.region)
        ]

    def months_covered(self) -> tuple[str, str]:
        months = [f"{row.month:%Y-%m}" for row in self._rows]
        return min(months), max(months)
