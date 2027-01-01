"""Works out from the SQL itself which measure it returns.

The label and unit on screen come from here, never from the model. facts.py then compares the
query's values with our own query for the same columns.
"""

import re
from collections.abc import Mapping
from dataclasses import dataclass
from decimal import Decimal

from sqlglot import exp

from backend.contracts import MEASURES, Kind, Unit
from backend.errors import Rejected

# (numerator, denominator): (usual name, whether it is shown as a percentage)
KNOWN_RATIOS: dict[tuple[str, str], tuple[str, bool]] = {
    ("revenue", "orders"): ("Average order value", False),
    ("churned_customers", "active_customers"): ("Churn rate", True),
    ("refunds", "revenue"): ("Refund rate", True),
    ("marketing_spend", "new_customers"): ("Cost per new customer", False),
}


@dataclass(frozen=True)
class Metric:
    column: str
    per: str | None = None  # the denominator of a ratio
    percent: bool = False
    tolerance: Decimal = Decimal("0.000001")

    @property
    def kind(self) -> Kind:
        return "ratio" if self.per else "sum"

    @property
    def label(self) -> str:
        own = MEASURES[self.column][0]
        if self.per is None:
            return own
        known = KNOWN_RATIOS.get((self.column, self.per))
        return known[0] if known else f"{own} per {MEASURES[self.per][0].lower()}"

    @property
    def unit(self) -> Unit:
        if self.percent:
            return "percent"
        unit = MEASURES[self.column][1]
        # Dollars per dollar is a plain number; so is a count per dollar.
        return "count" if self.per and MEASURES[self.per][1] == "currency" else unit

    def expected(self, totals: Mapping[str, Decimal]) -> Decimal | None:
        """The value the query should return for these column totals."""
        if self.per is None:
            return totals[self.column]
        if totals[self.per] == 0:
            return None
        return totals[self.column] / totals[self.per] * (100 if self.percent else 1)


# Reading the value expression

_SUM_HELP = "for kind sum, value must be SUM(column) of one measure column and nothing else"
_RATIO_HELP = "for kind ratio, value must be SUM(a) / NULLIF(SUM(b), 0), times 100 for a percentage"


def read_metric(value: exp.Expression, kind: Kind) -> Metric:
    """Read the `value` expression of the outer SELECT, or raise Rejected."""
    if isinstance(value, exp.Alias):
        value = value.this
    return _read_sum(value) if kind == "sum" else _read_ratio(value)


def _read_sum(node: exp.Expression) -> Metric:
    node, places = _unwrap(node, _SUM_HELP)
    column = _summed(node, _SUM_HELP)
    if places is None:
        return Metric(column)
    return Metric(column, tolerance=_half(places))


def _read_ratio(node: exp.Expression) -> Metric:
    tolerance = Decimal("0.0001")  # MySQL keeps four more decimals when it divides
    percent = False
    while True:
        node, places = _unwrap(node, _RATIO_HELP)
        if places is not None:
            tolerance = max(tolerance, _half(places) * (100 if percent else 1))
        inner = _without_hundred(node)
        if inner is None:
            break
        if percent:
            raise Rejected(_RATIO_HELP)
        percent, node = True, inner
    if type(node) is not exp.Div:
        raise Rejected(_RATIO_HELP)
    top, bottom = _bare(node.this), _bare(node.expression)
    inner = _without_hundred(top)
    if inner is not None:
        if percent:
            raise Rejected(_RATIO_HELP)
        percent, top = True, _bare(inner)
    if type(bottom) is exp.Nullif:
        if not _is_literal(bottom.expression, 0):
            raise Rejected(_RATIO_HELP)
        bottom = _bare(bottom.this)
    column, per = _summed(top, _RATIO_HELP), _summed(bottom, _RATIO_HELP)

    if column == per:
        raise Rejected(
            f"{MEASURES[column][0]} is a plain total, not a ratio: set kind to sum, segment to "
            f"region and value to SUM({column}), and GROUP BY period, region"
        )
    if percent and MEASURES[column][1] != MEASURES[per][1]:
        raise Rejected("only a rate is multiplied by 100, not dollars per order or customer")
    known = KNOWN_RATIOS.get((column, per))
    if known and known[1] and not percent:
        raise Rejected(f"{known[0]} is a percentage: multiply by 100 and set unit to percent")
    if percent:
        tolerance = max(tolerance, Decimal("0.01"))
    if tolerance > Decimal("0.051"):
        raise Rejected("ROUND keeps too few decimals for a ratio; leave it out")
    return Metric(column, per, percent, tolerance)


def _half(places: int) -> Decimal:
    return Decimal(1).scaleb(-places) / 2 + Decimal("0.000001")


def _bare(node: exp.Expression) -> exp.Expression:
    while type(node) is exp.Paren:
        node = node.this
    return node


def _unwrap(node: exp.Expression, help_text: str) -> tuple[exp.Expression, int | None]:
    """Strip brackets, ROUND and COALESCE(x, 0). Return the fewest decimals ROUND keeps."""
    places: int | None = None
    while True:
        if type(node) is exp.Round:
            decimals = node.args.get("decimals")
            if decimals is None:
                kept = 0
            elif type(decimals) is exp.Literal and decimals.this.isdecimal():
                kept = min(int(decimals.this), 30)
            else:
                raise Rejected(help_text)
            places = kept if places is None else min(places, kept)
        elif type(node) is exp.Coalesce:
            if len(node.expressions) != 1 or not _is_literal(node.expressions[0], 0):
                raise Rejected(help_text)
        elif type(node) is not exp.Paren:
            return node, places
        node = node.this


def _without_hundred(node: exp.Expression) -> exp.Expression | None:
    """The other side of `100 * x` or `x * 100`, or None when it is not that."""
    if type(node) is not exp.Mul:
        return None
    for one, other in ((node.this, node.expression), (node.expression, node.this)):
        if _is_literal(_bare(one), 100):
            return other
    return None


def _is_literal(node: exp.Expression, number: int) -> bool:
    return type(node) is exp.Literal and not node.is_string and Decimal(node.this) == number


def _summed(node: exp.Expression, help_text: str) -> str:
    if type(node) is exp.Sum and type(_bare(node.this)) is exp.Column:
        name = _bare(node.this).name.lower()
        if name in MEASURES:
            return name
    raise Rejected(help_text)


# Comparing with the model's own label

_CUSTOMERS = frozenset({"new_customers", "active_customers", "churned_customers"})
# Tried in order, and each match is removed, so "new customers" is not also "customers".
_MENTIONS: tuple[tuple[re.Pattern[str], frozenset[str]], ...] = tuple(
    (re.compile(rf"\b(?:{pattern})\b", re.I), frozenset(columns))
    for pattern, columns in (
        (r"revenues?|turnover|order value", {"revenue"}),
        (r"sales", {"revenue", "orders"}),
        (r"new customers?|sign-?ups?|acquisitions?|customers acquired", {"new_customers"}),
        (r"active customers?", {"active_customers"}),
        (r"(?:customer )?churn(?:ed)?(?: customers?)?|(?:lost|departed) customers?"
         r"|customers? lost|customers? who left"
         r"|los(?:e|es|ing|t) (?:(?:so|too|any|some|more|fewer|many|our|the) ){0,2}customers?",
         {"churned_customers"}),
        (r"(?:marketing|ad|advertising) (?:spend|spending|costs?|budget)|marketing|spend"
         r"|spending|advertising", {"marketing_spend"}),
        (r"refunds?(?:ed)?", {"refunds"}),
        (r"orders?", {"orders"}),
        (r"customers?", _CUSTOMERS),
    )
)  # fmt: skip
_RATIO_NAMES = (
    (re.compile(r"\baverage order|\border value\b|\baov\b", re.I), ("revenue", "orders")),
    (re.compile(r"\bchurn rate\b", re.I), ("churned_customers", "active_customers")),
    (re.compile(r"\brefund rate\b", re.I), ("refunds", "revenue")),
    (
        re.compile(r"\bcac\b|\bacquisition cost\b|\bcost per (?:new |acqui)", re.I),
        ("marketing_spend", "new_customers"),
    ),
)
_NOT_HELD = re.compile(r"\b(?:profits?|margins?|net|price)\b", re.I)
_RATIO_WORD = re.compile(r"\b(?:average|avg|mean|per|rate|ratio|percentage|aov|cac)\b", re.I)


def check_label(label: str, metric: Metric) -> None:
    """Refuse when the model says one measure and queries another."""
    label = label.replace("_", " ")
    wrong = Rejected(
        f'metric is "{label.strip()[:60]}" but the SQL returns {metric.label}; '
        "make the SQL answer the question"
    )
    if _NOT_HELD.search(label):
        raise wrong
    if metric.per is None:
        if _RATIO_WORD.search(label) or any(
            metric.column not in columns for columns in mentions(label)
        ):
            raise wrong
        return
    for pattern, pair in _RATIO_NAMES:
        if pattern.search(label):
            if pair != (metric.column, metric.per):
                raise wrong
            return
    top, per, bottom = re.sub(r"\s*/\s*", " per ", label).lower().partition(" per ")
    if per:
        right = all(metric.column in columns for columns in mentions(top)) and all(
            metric.per in columns for columns in mentions(bottom)
        )
    else:
        right = all(columns & {metric.column, metric.per} for columns in mentions(label))
    if not right:
        raise wrong


def mentions(label: str) -> list[frozenset[str]]:
    found = []
    for pattern, columns in _MENTIONS:
        label, count = pattern.subn(" ", label)
        if count:
            found.append(columns)
    return found


# Comparing with the question

# Words that can ask for a ratio. Without one, a question about revenue wants the revenue itself.
_ASKS_RATIO = re.compile(
    r"\b(?:average|avg|mean|typical|per|each|every|rate|ratio|percent(?:age)?|share|cost|costs"
    r"|aov|cac|basket|churn)\b|%",
    re.IGNORECASE,
)


def asked_metric(question: str) -> Metric | None:
    """The one measure the question plainly names, or None when the wording leaves it open."""
    question = question.replace("_", " ")
    if _NOT_HELD.search(question):
        return None
    for pattern, (column, per) in _RATIO_NAMES:
        if pattern.search(question):
            return Metric(column, per, KNOWN_RATIOS[(column, per)][1])
    named = mentions(question)
    if len(named) != 1 or len(named[0]) != 1 or _ASKS_RATIO.search(question):
        return None
    return Metric(*named[0])


def fits_question(question: str, metric: Metric) -> bool:
    """False when the question names other measures than the one the SQL returns."""
    question = question.replace("_", " ")
    for pattern, pair in _RATIO_NAMES:
        if pattern.search(question):
            return pair == (metric.column, metric.per)
    named = frozenset().union(*mentions(question))
    if metric.per:
        return bool(_ASKS_RATIO.search(question)) and (
            not named or bool(named & {metric.column, metric.per})
        )
    return not named or metric.column in named
