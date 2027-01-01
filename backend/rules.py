"""Plans and hypotheses written by fixed rules, for the online demo, which has no AI model.

It stands behind the same door as a model, so its plans and sentences pass the same checks. It
answers only when it knows every word of the question: "revenue in Germany" must not become
revenue everywhere.
"""

import json
import re
from typing import TypeVar

from pydantic import BaseModel

from backend.contracts import MEASURES, PERIOD, REGIONS, HypothesisDraft, SqlPlan, Usage
from backend.errors import AppError
from backend.hypothesis import check_plain
from backend.intent import (
    asks_which_region,
    previous,
    read_question,
    without_months,
    write_question,
)
from backend.memory import Pending
from backend.metric import (
    KNOWN_RATIOS,
    Metric,
    asked_in_other_words,
    asked_metric,
    without_measure_names,
)
from backend.periods import with_plain_months
from backend.ports import ModelStatus
from backend.spelling import respelled
from backend.sql_guard import check_sql

T = TypeVar("T", bound=BaseModel)
Months = tuple[str, str]

NAME = "built-in rules"

METRICS = {
    metric.label: metric
    for metric in (
        *(Metric(column) for column in MEASURES),
        *(Metric(top, per, percent) for (top, per), (_, percent) in KNOWN_RATIOS.items()),
    )
}

# What may have moved each measure, and whether it moves it the same way or the other way.
_CAUSES: dict[str, dict[str, int]] = {
    "Revenue": {"Orders": 1, "New customers": 1, "Marketing spend": 1},
    "Orders": {"New customers": 1, "Active customers": 1, "Marketing spend": 1},
    "New customers": {"Marketing spend": 1},
    "Active customers": {"New customers": 1, "Churned customers": -1},
    "Churned customers": {"Active customers": 1},
    "Marketing spend": {"New customers": 0},  # moves because of it, so never its cause
    "Refunds": {"Orders": 1, "Revenue": 1},
    "Average order value": {"Revenue": 1, "Orders": -1},
    "Churn rate": {"Churned customers": 1, "Active customers": -1},
    "Refund rate": {"Refunds": 1, "Revenue": -1},
    "Cost per new customer": {"Marketing spend": 1, "New customers": -1},
}

# Every word, apart from measures, months and regions, that the rules know how to read. All of
# them leave the question the same: which measure, where, and which month against which.
_KNOWN = frozenset(
    """
    a about actually again against ago all also altogether am an and another any anything apart
    are area as ask at back bad be been before behind being better between big board boss
    both bounce bounced bring brought business but by came can change changed changes changing
    check climb climbed climbing come comes coming company compare compared compares comparing
    comparison could count curious decline declined declining decrease decreased decreasing did
    didn difference different differ dip dipped dipping do does doesn doing don done down downs
    dramatically drop dropped dropping drops due during each earlier earn else end ended ever
    every everyone everything exactly explain explanation fall fallen falling falls far fell few
    fewer figure figures find fine finish finished first flat for from full gain gained general
    get gets getting give given go goes going gone good got great grew grow growing grown grows
    growth had happen happened happening happens has have having hello help hey hi high higher
    hold holding how however i idea if improve improved improvement improving in increase
    increased increases increasing instead into is isn it its itself jump jumped jumping just
    keep know large last late later latest less let level levels like little ll look looked
    looking looks lot low lower made make many matter maybe me mean meeting month monthly months
    more move moved movement moves moving much my name need new no not now number numbers
    of off ok okay on one only or our out over overall own part people per performance performed
    perform performing please pls plz possible previous prior quick quickly quite rather re
    reason reasons recent recently recover recovered region regional regions report
    reported right rise risen rises rising rose run s same saw say see seem seemed seems seen
    sharp sharply she should show showed shrank shrink since single size slide slid slightly slip
    slipped slow slowed slump slumped small smaller so some something spike spiked start started
    state still stood story sudden suddenly t table taken tell terms than thank thanks that the
    their them then there these they thing things think this those though through to together
    trend true turn two under up ups us use usual ve very versus via vs want wanted was wasn
    way we well went were weren what whats when where whether which while who whole whose why will
    with won wonder wondering worse worsen worsened would year years yes yet you your
    zone across amount came country everywhere value volume dollars dollar usd money rate rates
    ratio average avg bigger above appear asked asking base beat below cheaper collapse collapsed
    cost costs cut cuts d drive driven drives driving drove expensive feel feels felt greatest heard
    hows joined joining kindly lose loses losing lost m moment odd often overview percent percentage
    pick picked placed plus pricier proportion pull put puzzled remind remember send share sold
    reimburse reimbursed gave paid pay paying sent went hand handed returned returning customers
    customer client clients buyer buyers shopper shoppers account accounts land landed acquire
    acquired acquiring attract attracted attracting gaining winning newly join sign signed signing
    time leave leaves leaving left quit quitting cancel canceled cancelled cancelling canceling
    walk walked walking stop stopped stopping buying ordering active currently purchase purchases
    transaction transactions ad ads advert adverts campaign campaigns promotion promotions budget
    after dear says terrible sell sells selling booked booking colleague colleagues finance cfo ceo
    relative stack stacks e g ie
    spending spend spent takings income earnings earn earned earning bringing basket handle handled
    held holding really aov cac feeling away buy bought quiet quieter
    summary surprised sure take taken takes taking tank tanked tell thought told took total totals
    tumble tumbled typical typically update used v wants win winning won worried worth wrong yoy yr
    """.split()
)
# Read only in "which region changed the most". "The best month" is another question.
_MOST = frozenset("most least biggest largest smallest highest lowest fewest greatest".split())
_QUESTION = re.compile(r"<question>(.*?)</question>", re.DOTALL)
_HINTED_REGION = re.compile(rf"region is ({'|'.join(REGIONS)})\b")
_WORD = re.compile(r"[^\W\d_]+")
_REGION = re.compile(rf"\b(?:{'|'.join(REGIONS)})(?:ern)?\b", re.IGNORECASE)
_YEAR = re.compile(r"(?<![\d$.,])(?:20\d\d|'\d\d)(?![\d,]|\.\d)")

GUIDE = "Ask for one measure, in one region or all of them, in one month"
NO_MEASURE = (
    "This online demo runs on fixed rules, and they found no single measure to look up. Name one, "
    "such as revenue, orders or churn rate"
)
TWO_WAYS = (
    "The months in this question can be read in more than one way. Name both months to compare, "
    "each with its year"
)
STRANGE_NUMBER = (
    "This online demo runs on fixed rules, and they cannot use the extra number in the question. "
    f"{GUIDE}"
)


def strange_word(question: str) -> str | None:
    """The first word the rules cannot read, "" for a number, or None when they know it all."""
    text = with_plain_months(respelled(question))
    text = _YEAR.sub(" ", without_months(text))
    text = _REGION.sub(" ", without_measure_names(text))
    known = _KNOWN | _MOST if asks_which_region(question) else _KNOWN
    for word in _WORD.findall(text):
        if word.lower() not in known:
            return word.lower() if check_plain(word) else ""
    return "" if re.search(r"\d", text) else None


def write_sql(metric: Metric, region: str | None, focus: str, baseline: str) -> str:
    first = min(previous(focus, 12), baseline)
    where = f"month BETWEEN '{first}-01' AND '{max(focus, baseline)}-01'"
    if region:
        where += f" AND region = '{region}'"
    if metric.per is None:
        segment, value, group = "region", f"SUM({metric.column})", "period, region"
    else:
        times = "100 * " if metric.percent else ""
        value = f"{times}SUM({metric.column}) / NULLIF(SUM({metric.per}), 0)"
        segment, group = "'All'", "period"
    return (
        f"SELECT DATE_FORMAT(month, '%Y-%m') AS period, {segment} AS segment, {value} AS value "  # noqa: S608 - only names and months checked above
        f"FROM kpi_monthly WHERE {where} GROUP BY {group} ORDER BY period"
    )


def write_plan(metric: Metric, region: str | None, focus: str, baseline: str) -> SqlPlan:
    return SqlPlan(
        status="answer",
        reason=None,
        metric=metric.label,
        kind=metric.kind,
        unit=metric.unit,
        region=region,
        focus_period=focus,
        baseline_period=baseline,
        sql=write_sql(metric, region, focus, baseline),
    )


def _refuse(reason: str) -> SqlPlan:
    return SqlPlan(
        status="not_covered", reason=reason, metric="", kind="sum", unit="count", region=None,
        focus_period="", baseline_period="", sql="",
    )  # fmt: skip


class RulesModel:
    """Takes the place of a model. Costs nothing and always gives the same answer."""

    def __init__(self, months: Months) -> None:
        self._months = months

    def complete_json(
        self, system: str, user: str, schema: type[T], max_tokens: int
    ) -> tuple[T, Usage]:
        found = _QUESTION.search(user)
        question = json.loads(found[1])
        if schema is SqlPlan:
            # The service read the region from every sentence, and passes on the one that asks.
            region = _HINTED_REGION.search(user, found.end())
            return self._plan(question, region and region[1]), Usage()
        return _explain(question, user.partition("\nFACTS\n")[2], self._months), Usage()

    def status(self) -> ModelStatus:
        return "ok"

    def _plan(self, question: str, region: str | None) -> SqlPlan:
        word = strange_word(question)
        if word:
            return _refuse(
                "This online demo runs on fixed rules, and they do not know the word "
                f'"{word[:30]}". {GUIDE}'
            )
        if word == "":
            return _refuse(STRANGE_NUMBER)
        metric = asked_metric(question) or asked_in_other_words(question)
        asked = read_question(question, self._months)
        if metric is None or not asked.pairs:
            return _refuse(NO_MEASURE)
        if len({frozenset(pair) for pair in asked.pairs}) > 1:
            return _refuse(TWO_WAYS)
        focus, baseline = max(asked.pairs)
        return write_plan(metric, region or asked.region, focus, baseline)


# The hypothesis, from the FACTS lines that service.describe writes

_LINE = re.compile(
    r"- (?P<name>[^:]+): (?:(?:almost )?unchanged at .+|(?P<way>rose"
    r"|fell) by (?P<change>\S+(?: percentage "
    r"points)?)(?: \((?P<pct>[\d.,]+%)\))?, from .+)"
)


def _explain(question: str, facts: str, months: Months) -> HypothesisDraft:
    parts: dict[str, list[re.Match[str]]] = {}
    for line in facts.splitlines():
        if line.endswith(":") and not line.startswith("-"):
            parts[line] = lines = []
        elif match := _LINE.fullmatch(line):
            lines.append(match)
    own, *others = parts.items()
    (title, (metric,)) = own
    scope = title.removeprefix("Metric, ").removesuffix(":")
    top = next((lines[0] for name, lines in others if name.startswith("Same metric")), None)
    most = top and f"{top['name']} accounts for most of the move." in facts
    _, moves = others[-1]  # the region that moved most when there is one, else the whole scope

    label, way = metric["name"], metric["way"]
    place = top["name"] if top else scope
    here = way if not top else top["way"]
    there = "across all regions" if place == "all regions" else f"in {place}"
    causes = _CAUSES[label]
    fitting = [
        move
        for move in moves
        if move["way"]
        and (sign := causes.get(move["name"]))
        and here
        and (move["way"] == here) == (sign == 1)
    ]
    cause = max(fitting, key=_percent, default=None)
    own_size = _percent(top or metric)
    if cause and _percent(cause) * 5 < own_size:
        cause = None  # a 1% move does not explain a 15% one

    text = ""
    if top and here:
        size = f" by {top['pct']}" if top["pct"] else ""
        lead = "Most of the change may come from" if most else "The largest move was in"
        text = f"{lead} {place}, where {label.lower()} {here}{size}. "
    both = _both_halves(METRICS[label], moves)
    if here and both:
        one, other = both
        text += (
            f"{one['name']} {there} {one['way']} by {one['pct']}, while {other['name'].lower()} "
            f"{other['way']} by {other['pct']}. The difference could be part of the reason."
        )
        cause = one
    elif cause and cause["pct"]:
        text += (
            f"{cause['name']} {there} {cause['way']} by {cause['pct']}, which could be part of "
            "the reason."
        )
    else:
        text += (
            "No other measure checked here moved in a way that fits, so this may be a normal "
            "change or have a cause outside the table."
        )
    region = None if place == "all regions" else place
    focus, baseline = _months_of(question, months)
    ask = cause["name"] if cause else next(iter(causes))
    return HypothesisDraft(
        text=text,
        confidence="medium" if cause else "low",
        followup_question=write_question(ask, region, focus, baseline),
    )


def _percent(move: re.Match[str]) -> float:
    return float((move["pct"] or "0%")[:-1].replace(",", ""))


def _both_halves(metric: Metric, moves: list[re.Match[str]]) -> list[re.Match[str]] | None:
    """Both measures of a ratio when they moved the same way: then only the gap between counts."""
    names = [MEASURES[column][0] for column in (metric.column, metric.per) if column]
    halves = [move for name in names for move in moves if move["name"] == name and move["pct"]]
    if len(halves) != 2 or halves[0]["way"] != halves[1]["way"]:
        return None
    return halves if _percent(halves[0]) != _percent(halves[1]) else None


def _months_of(question: str, months: Months) -> Months:
    return max(read_question(question, months).pairs)


class CarriedFollowups:
    """Follow-ups whose id says what they ask, such as "orders.West.2026-03.2026-02".

    Online, the click may reach another copy of the app than the one that offered it. Nothing is
    kept, so nothing can run out, and an id can only name a question anyone may ask anyway.
    """

    def __init__(self, months: Months) -> None:
        self._months = months
        self._labels = {label.lower().replace(" ", "-"): label for label in METRICS}

    def add(self, question: str, plan: SqlPlan, sql: str) -> str:
        label = plan.metric.lower().replace(" ", "-")
        return ".".join((label, plan.region or "all", plan.focus_period, plan.baseline_period))

    def put_back(self, followup_id: str, item: Pending) -> None:
        """Nothing to do: taking a follow-up does not use it up."""

    def question(self, followup_id: str) -> str | None:
        found = self._read(followup_id)
        return found and write_question(*found)

    def take(self, followup_id: str) -> Pending:
        found = self._read(followup_id)
        if found is None:
            raise AppError("followup_gone")
        label, region, focus, baseline = found
        plan = write_plan(METRICS[label], region, focus, baseline)
        return Pending(write_question(*found), plan, check_sql(plan.sql), expires_at=0)

    def _read(self, followup_id: str) -> tuple[str, str | None, str, str] | None:
        parts = followup_id.split(".")
        if len(parts) != 4:
            return None
        label, region, focus, baseline = parts
        first, last = self._months
        held = all(PERIOD.fullmatch(one) and first <= one <= last for one in (focus, baseline))
        if label not in self._labels or region not in ("all", *REGIONS):
            return None
        if not held or baseline >= focus:
            return None
        return self._labels[label], None if region == "all" else region, focus, baseline
