"""Works out from the SQL itself which measure it returns.

The label and unit on screen come from here, never from the model. facts.py then compares the
query's values with our own query for the same columns.
"""

import re
from collections.abc import Callable, Mapping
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
        (r"revenues?|turnover|top[- ]line|order value", {"revenue"}),
        (r"sales", {"revenue", "orders"}),
        (r"new customers?|newly (?:acquired|won|signed) customers?|sign-?ups?|acquisitions?"
         r"|customers acquired", {"new_customers"}),
        (r"active customers?", {"active_customers"}),
        (r"(?:customers? )?churn(?:ed)?(?: customers?)?|(?:lost|departed) customers?"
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
    (
        re.compile(
            r"\baverage order(?!s? per\b)|\border value\b|\baov\b|\bbasket (?:size|value)\b"
            r"|\border size\b|\bsize of (?:our |the |an )?orders?\b",
            re.I,
        ),
        ("revenue", "orders"),
    ),
    (re.compile(r"\bchurn rate\b", re.I), ("churned_customers", "active_customers")),
    (re.compile(r"\brefund rate\b", re.I), ("refunds", "revenue")),
    (
        re.compile(
            r"\bcac\b|\bacquisition costs?\b|\bcost per (?:new|acquisition|acquired)\b", re.I
        ),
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


# The words a measure's name can start with.
MEASURE_WORD = (
    r"(?:revenue|turnover|takings|income|sales|orders?|refunds?|customers?|churn\w*|active|new"
    r"|marketing|ad|advertising|spend|average|aov|cac|cost)"
)


def mentions(label: str) -> list[frozenset[str]]:
    found = []
    for pattern, columns in _MENTIONS:
        label, count = pattern.subn(" ", label)
        if count:
            found.append(columns)
    return found


def without_measures(text: str, sign: str = "") -> str:
    for pattern, _ in _MENTIONS:
        text = pattern.sub(f" {sign} ", text)
    return text


def named_measures(text: str, metric: str, swap: Callable[[frozenset[str]], str]) -> str:
    """The text with each measure it names replaced by `swap(the labels it can stand for)`.

    `metric` is the label asked about. When that is a ratio, "the rate" and "churn" can mean it.
    """
    plain = {label for label, _ in MEASURES.values()}
    if metric not in plain:
        text = re.sub(rf"\b(?:{re.escape(metric)}|(?<=the )r(?:ate|atio))\b",
                      lambda _: swap(frozenset({metric})), text, flags=re.I)  # fmt: skip
    for pattern, columns in _RATIO_NAMES:
        label = KNOWN_RATIOS[columns][0]
        whole = re.compile(rf"(?:{pattern.pattern})(?:\w* ?(?:value|customers?)\b)?", re.I)
        text = whole.sub(lambda _, one=label: swap(frozenset({one})), text)
    for pattern, columns in _MENTIONS:
        names = {MEASURES[column][0] for column in columns}
        if metric == "Churn rate" and columns == {"churned_customers"}:
            names.add(metric)  # "churn" alone
        text = pattern.sub(lambda _, held=frozenset(names): swap(held), text)
    return text


# Comparing with the question

# Words that can ask for a ratio. Without one, a question about revenue wants the revenue itself.
_ASKS_RATIO = re.compile(
    r"\b(?:average|avg|(?<!i )mean|typical|per|(?:each|every)(?! (?:\w+ )?regions?)"
    r"|rate|ratio|percent(?:age)?|share|cost|costs"
    r"|aov|cac|basket|churn|part of|portion|proportion|fraction)\b|%",
    re.IGNORECASE,
)


# Everyday wording for a measure, replaced by the measure's own name. Tried in order.
_PEOPLE = r"(?:customers?|custs?|clients?|buyers?|shoppers?|people|accounts?)"
_FEW = r"(?: [\w']+){0,3}"
_EVERYDAY: tuple[tuple[re.Pattern[str], str], ...] = tuple(
    (re.compile(rf"\b(?:{pattern})\b", re.IGNORECASE), f" {name} ")
    for pattern, name in (
        # Money going back, before money coming in
        (rf"money back|reimburse\w*"
         rf"|(?:g[ia]ve|given|giving|pay|paid|paying|sent|send|went|go|goes|hand|handed)"
         rf"{_FEW} back(?: out)?(?: to{_FEW} {_PEOPLE})?"
         rf"|return(?:ed|ing)?{_FEW} money(?: to {_PEOPLE})?", "refunds"),
        (rf"costs? of (?:acquiring|winning|getting|gaining|landing|attracting)(?: a| our| new)*"
         rf" {_PEOPLE}|(?:cost|costs|pay|paid|spend|spent){_FEW}{_FEW}"
         rf" (?:win|get|gain|land|acquire|attract)"
         rf"{_FEW} new {_PEOPLE}|(?:marketing|ad|advertising) (?:spend|spending|costs?) per new"
         rf" {_PEOPLE}|(?:winning|getting|acquiring) a new {_PEOPLE}", "cost per new customer"),
        (rf"(?:expensive|costly|pricey|cheap|cheaper|dear|dearer) (?:for us )?to (?:win|get"
         rf"|gain|land"
         rf"|acquire|attract)(?: an?| our| more)? new {_PEOPLE}"
         rf"|(?:each|every|a|one) new {_PEOPLE} costs?(?: us)?", "cost per new customer"),
        (rf"total order value|value of (?:all |our |the )*orders"
         rf"|(?:customer|client|shopper) (?:spend|spending)(?! on)"
         rf"|{_PEOPLE} (?:\w+ )?(?:spend|spent|spending)(?! on)", "revenue"),
        # Customers who come, who go and who stay
        (rf"{_PEOPLE}(?: do| did)?(?: we| you)?(?: still)? (?:have|had|are|were) left", "active"
         " customers"),
        (rf"(?:new|first[- ]time|newly won) {_PEOPLE}|{_PEOPLE}{_FEW} (?:join\w*|sign\w* up)"
         rf"|{_PEOPLE}{_FEW} for the first time|sign(?:ed|ing)? ups?|customer acquisition(?! cost)"
         rf"|(?:win|won|gain|gained|gaining|attract|attracted|acquire|acquired){_FEW} {_PEOPLE}"
         rf"|{_PEOPLE} did{_FEW} (?:win|gain|attract|acquire)", "new customers"),
        (rf"(?:lose|loses|losing|lost){_FEW} {_PEOPLE}|{_PEOPLE} loss(?:es)?"
         rf"|{_PEOPLE} (?:did|do|are|were){_FEW} (?:lose|losing)"
         rf"|{_PEOPLE}{_FEW} (?:(?<!were )(?<!are )left|leav\w+|quit\w*|cancel\w*|lost"
         rf"|walk\w* away|walk\w* out|go elsewhere|went elsewhere|stop\w* (?:buying|ordering))",
         "churned customers"),
        (rf"active {_PEOPLE}|{_PEOPLE}{_FEW} (?:still|currently) active", "active customers"),
        # Orders, spend and revenue
        (r"purchases?|transactions?", "orders"),
        (r"(?:our |the )?(?:ads?|adverts?|campaigns?|promotions?)(?: (?:spend|spending|costs?"
         r"|budget))?", "marketing spend"),
        (r"(?<=we )(?:ma[dk]e|earn(?:ed|ing)?|take|took|bring in|brought in)"
         r"(?: (?:more|less|any|much|as|so|the|enough))* money", "revenue"),
        (rf"takings|income|earnings|(?:how much|money){_FEW} (?:earn\w*|make|made|took|take|taken"
         rf"|bring in|brought in|c[ao]me in|coming in)", "revenue"),
        (r"clients?|custs?|buyers?|shoppers?", "customers"),
    )
)  # fmt: skip
# "Refunds to customers" is not a question about how many customers there are.
_ASIDE = re.compile(r"\b(?:to|from|by|for|with)(?: (?:our|the|these))? customers\b", re.IGNORECASE)


def _in_own_words(question: str) -> str:
    """The question with everyday wording replaced by the names of the measures."""
    question = question.replace("_", " ").replace("\u2019", "'")
    for pattern, name in _EVERYDAY:
        question = pattern.sub(name, question)
    return _ASIDE.sub(" ", " ".join(question.split()))


def without_measure_names(question: str, sign: str = "") -> str:
    """What is left without the names of measures, or with `sign` in place of each.

    Everyday wording for them stays.
    """
    for pattern, _ in _RATIO_NAMES:
        question = pattern.sub(f" {sign} ", question)
    return without_measures(question, sign)


def asked_metric(question: str) -> Metric | None:
    """The one measure the question plainly names, or None when the wording leaves it open."""
    question = _in_own_words(question)
    if _NOT_HELD.search(question):
        return None
    for pattern, (column, per) in _RATIO_NAMES:
        if pattern.search(question):
            return Metric(column, per, KNOWN_RATIOS[(column, per)][1])
    named = mentions(question)
    if len(named) != 1 or len(named[0]) != 1 or _ASKS_RATIO.search(question):
        return None
    return Metric(*named[0])


_SALES = frozenset({"revenue", "orders"})
_PER = re.compile(r"\b(?:per|for each|for every|each|every)\b", re.IGNORECASE)
_PART = re.compile(r"\b(?:percent(?:age)?|share|part|portion|proportion|fraction)\b|%", re.I)
# "West's share of refunds" is about a region, not about refunds against revenue.
_PART_OF_ITSELF = re.compile(
    r"\b(?:share|part|portion|proportion|fraction|percent(?:age)?|%) of"
    r"(?: (?:all|the|our|total|these|those))* (?:churn|lost|refund|new|active|orders|marketing)",
    re.IGNORECASE,
)
_COUNTS = re.compile(
    r"\b(?:how many|number of|count|total|customers?|numbers?|volume|amount)\b", re.IGNORECASE
)
_TYPICAL = re.compile(r"\b(?:average|avg|mean|typical|usual)\b", re.IGNORECASE)
_WORTH = re.compile(r"\b(?:worth|value|size)\b", re.IGNORECASE)
_MARKETING = re.compile(r"\b(?:marketing|ads?|advert\w*)\b", re.IGNORECASE)


def asked_in_other_words(question: str) -> Metric | None:
    """What a question means by "sales", "revenue per order" or "the share of customers we lost".

    Only for the fixed rules. A model is free to read these in its own way.
    """
    original, question = question, _in_own_words(question)
    if _NOT_HELD.search(question):
        return None
    found = mentions(question)
    named = frozenset().union(*found)
    if not _ASKS_RATIO.search(re.sub(r"\bcosts?\b", " ", question, flags=re.IGNORECASE)):
        if found == [_SALES]:  # the money, not the number of orders
            return Metric("revenue")
        # "What did marketing cost us"
        return Metric("marketing_spend") if found == [frozenset({"marketing_spend"})] else None
    if re.search(r"\bchurn\b(?! (?:count|numbers?|total))", question, re.IGNORECASE) and (
        found == [frozenset({"churned_customers"})] and not _COUNTS.search(question)
    ):
        return Metric("churned_customers", "active_customers", percent=True)
    # "Spend per order" is what customers spend, not what marketing does.
    paid = "marketing_spend" in named and not _MARKETING.search(question)
    top, per, bottom = _halves(question)
    if per:
        above, below = (frozenset().union(*mentions(half)) for half in (top, bottom))
        if below == {"orders"} and ("revenue" in above or (paid and above == {"marketing_spend"})):
            return Metric("revenue", "orders")
        if below == {"new_customers"} and above == {"marketing_spend"}:
            return Metric("marketing_spend", "new_customers")
        return None
    if _PART.search(question):
        if _PART_OF_ITSELF.search(original):
            return None
        if "churned_customers" in named and named <= _CUSTOMERS:
            return Metric("churned_customers", "active_customers", percent=True)
        against = named - {"refunds"}
        if "refunds" in named and (not against or "revenue" in against) and against <= _SALES:
            return Metric("refunds", "revenue", percent=True)
        return None
    if _TYPICAL.search(question) and "orders" in named:
        others = named - {"orders"}
        if (others == {"marketing_spend"} and paid) or (not others and _WORTH.search(question)):
            return Metric("revenue", "orders")
    return None


def _halves(question: str) -> tuple[str, str, str]:
    match = _PER.search(question)
    if not match:
        return question, "", ""
    return question[: match.start()], match.group(), question[match.end() :]


def fits_question(question: str, metric: Metric) -> bool:
    """False when the question names other measures than the one the SQL returns."""
    question = _in_own_words(question)
    for pattern, pair in _RATIO_NAMES:
        if pattern.search(question):
            return pair == (metric.column, metric.per)
    top, per, bottom = _halves(question)
    if per.lower() == "per":
        beside = (re.split(r"[.?!;,]", top)[-1], re.split(r"[.?!;,]", bottom)[0])
        above, below = (frozenset().union(*mentions(half)) for half in beside)
        if above == {"marketing_spend"} and not _MARKETING.search(question):
            above |= {"revenue"}  # "spend per order" is what customers spend
        if above and below:
            return metric.column in above and metric.per in below
    named = frozenset().union(*mentions(question))
    if metric.per:
        return bool(_ASKS_RATIO.search(question)) and (
            not named or bool(named & {metric.column, metric.per})
        )
    return not named or metric.column in named
