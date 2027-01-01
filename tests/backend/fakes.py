"""A fake model and a fake database. Nothing here opens a connection."""

from decimal import Decimal

from backend.contracts import HypothesisDraft, SqlPlan, Usage
from backend.errors import AppError
from db.generate import generate_rows

MONTHS = ("2025-01", "2026-12")
REVENUE_SQL = (
    "SELECT DATE_FORMAT(month, '%Y-%m') AS period, region AS segment, SUM(revenue) AS value "
    "FROM kpi_monthly WHERE month BETWEEN '2025-03-01' AND '2026-03-01' "
    "GROUP BY period, region ORDER BY period"
)
ORDERS_SQL = REVENUE_SQL.replace("revenue", "orders")


def plan(**changes) -> SqlPlan:
    values = {
        "status": "answer",
        "reason": None,
        "metric": "Revenue",
        "kind": "sum",
        "unit": "currency",
        "region": None,
        "focus_period": "2026-03",
        "baseline_period": "2026-02",
        "sql": REVENUE_SQL,
    }
    return SqlPlan(**(values | changes))


def orders_plan(**changes) -> SqlPlan:
    return plan(**({"metric": "Orders", "unit": "count", "sql": ORDERS_SQL} | changes))


def not_covered(reason="The table does not hold share prices") -> SqlPlan:
    return plan(
        status="not_covered", reason=reason, metric="", focus_period="", baseline_period="", sql=""
    )


def draft(text="West may explain most of the fall.", followup=None) -> HypothesisDraft:
    return HypothesisDraft(text=text, confidence="medium", followup_question=followup)


class FakeLLM:
    """Replies from a script, in order. An exception in the script is raised."""

    def __init__(self, *script, status="ok"):
        self.script = list(script)
        self.calls = []
        self._status = status

    def complete_json(self, system, user, schema, max_tokens):
        self.calls.append({"system": system, "user": user, "schema": schema})
        reply = self.script.pop(0)
        if isinstance(reply, Exception):
            raise reply
        assert isinstance(reply, schema), f"the service asked for {schema.__name__}"
        return reply, Usage(prompt_tokens=10, completion_tokens=5)

    def status(self):
        return self._status


class FakeDatabase:
    """Holds the real synthetic rows, and answers REVENUE_SQL and ORDERS_SQL shaped queries."""

    def __init__(self):
        self.rows = generate_rows()
        self.ran = []
        self.down = False
        self.months = MONTHS
        self.reply = None

    def _check(self):
        if self.down:
            raise AppError("db_down")

    def months_covered(self):
        self._check()
        return self.months

    def run_query(self, sql):
        self._check()
        self.ran.append(sql)
        if isinstance(self.reply, Exception):
            raise self.reply
        if self.reply is not None:
            return self.reply
        column = "orders" if "orders" in sql else "revenue"
        return [
            {
                "period": f"{row.month:%Y-%m}",
                "segment": row.region,
                "value": Decimal(getattr(row, column)),
            }
            for row in self.rows
            if "2025-03" <= f"{row.month:%Y-%m}" <= "2026-03"
        ]

    def fetch_measures(self, focus, baseline, region):
        self._check()
        return [
            {"period": f"{row.month:%Y-%m}", **row._asdict()}
            for row in self.rows
            if f"{row.month:%Y-%m}" in (focus, baseline) and region in (None, row.region)
        ]
