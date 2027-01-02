"""Pydantic models for specs/001-ask-your-kpis/contracts/api.md."""

import re
from typing import Annotated, Literal, Self

from pydantic import BaseModel, ConfigDict, Field, StringConstraints, model_validator

Region = Literal["North", "South", "East", "West"]
ShopRegion = Literal["UK", "Europe", "Rest of World"]
DataName = Literal["sample", "shop"]  # made-up rows, or the totals of a real shop
Currency = Literal["$", "£"]
Unit = Literal["currency", "count", "percent"]
Kind = Literal["sum", "ratio"]
Writer = Literal["model", "rules"]  # who writes the plan and the hypothesis

# The made-up data. backend/datasets.py holds the regions of the real shop.
REGIONS: tuple[str, ...] = ("North", "South", "East", "West")
ALL = "All"
# column: (label, unit). The order is the order drivers are listed in.
MEASURES: dict[str, tuple[str, Unit]] = {
    "revenue": ("Revenue", "currency"),
    "orders": ("Orders", "count"),
    "new_customers": ("New customers", "count"),
    "active_customers": ("Active customers", "count"),
    "churned_customers": ("Churned customers", "count"),
    "marketing_spend": ("Marketing spend", "currency"),
    "refunds": ("Refunds", "currency"),
}

PERIOD = re.compile(r"\d{4}-(?:0[1-9]|1[0-2])", re.ASCII)


class _Model(BaseModel):
    # Forbidding extras also puts additionalProperties: false in the schema the model sees.
    model_config = ConfigDict(extra="forbid", hide_input_in_errors=True)


# Between the app and the model


class Usage(_Model):
    prompt_tokens: int = 0
    completion_tokens: int = 0

    def __add__(self, other: "Usage") -> "Usage":
        return Usage(
            prompt_tokens=self.prompt_tokens + other.prompt_tokens,
            completion_tokens=self.completion_tokens + other.completion_tokens,
        )


class SqlPlan(_Model):
    status: Literal["answer", "not_covered"]
    reason: str | None
    metric: str
    kind: Kind
    unit: Unit
    region: Region | None
    focus_period: str
    baseline_period: str
    sql: str

    # Checked here and not in the schema: small local models handle plain schemas best.
    @model_validator(mode="after")
    def _answer_is_complete(self) -> Self:
        if self.status == "not_covered":
            return self
        if not self.metric.strip() or len(self.metric) > 60 or re.search(r"\d", self.metric):
            raise ValueError("metric must be a short plain label without digits")
        for name in ("focus_period", "baseline_period"):
            if not PERIOD.fullmatch(getattr(self, name)):
                raise ValueError(f"{name} must look like YYYY-MM")
        if self.focus_period == self.baseline_period:
            raise ValueError("focus_period and baseline_period must be different months")
        if not self.sql.strip():
            raise ValueError("sql must hold one SELECT")
        return self


class ShopPlan(SqlPlan):
    """A plan for the real shop's data."""

    region: ShopRegion | None


class HypothesisDraft(_Model):
    text: str
    confidence: Literal["low", "medium"]
    followup_question: str | None

    @model_validator(mode="after")
    def _text_is_short(self) -> Self:
        if not self.text.strip() or len(self.text) > 600:
            raise ValueError("text must be one or two sentences")
        return self


# Between the app and the browser

SessionId = Annotated[str, StringConstraints(strip_whitespace=True, min_length=1, max_length=100)]


class AskRequest(_Model):
    question: Annotated[str, StringConstraints(strip_whitespace=True, min_length=1, max_length=500)]
    session_id: SessionId
    data: DataName = "sample"


class RunRequest(_Model):
    session_id: SessionId
    data: DataName = "sample"


class Row(_Model):
    period: str
    segment: str
    value: float


class PeriodValue(_Model):
    period: str
    value: float


class Movement(_Model):
    segment: str
    focus: float
    baseline: float
    delta: float
    delta_pct: float | None


class Driver(Movement):
    metric: str
    unit: Unit


class Facts(_Model):
    metric: str
    unit: Unit
    currency: Currency = "$"
    kind: Kind
    region: Region | ShopRegion | None
    focus: PeriodValue
    baseline: PeriodValue
    delta: float
    delta_pct: float | None
    by_segment: list[Movement]
    drivers: list[Driver]
    trend: list[PeriodValue]


class Hypothesis(_Model):
    text: str
    confidence: Literal["low", "medium"]


class Followup(_Model):
    id: str
    question: str
    sql: str


class Answer(_Model):
    kind: Literal["answer", "not_covered"]
    question: str
    message: str | None = None
    facts: Facts | None = None
    rows: list[Row] = []
    sql: str | None = None
    hypothesis: Hypothesis | None = None
    followup: Followup | None = None
    usage: Usage


class MonthsCovered(BaseModel):
    model_config = ConfigDict(populate_by_name=True, serialize_by_alias=True)

    first: str = Field(alias="from")
    last: str = Field(alias="to")


class Health(_Model):
    db: Literal["ok", "down"]
    model: Literal["ok", "down", "not_configured"]
    model_name: str
    writer: Writer
    months_covered: MonthsCovered | None
