"""Reads which months and which region a question names, so a plan can be held to them.

The model still writes the plan and the SQL. This only stops a correct answer to a different
question. Wording it does not recognise adds no demand, except that a question that names no
month is about the latest one.
"""

import re
from dataclasses import dataclass
from itertools import product

from backend.contracts import REGIONS, SqlPlan
from backend.errors import Rejected
from backend.hypothesis import MONTH_NAME, MONTHS
from backend.metric import Metric, asked_metric, fits_question
from backend.periods import asks_for_a_longer_period, with_plain_months
from backend.spelling import misspelled_region, respelled, unclear_month

Pair = tuple[str, str]  # focus month, baseline month

_MENTION = re.compile(
    r"\b(?P<y1>20\d\d)[-/.](?P<m1>0?[1-9]|1[0-2])(?:-\d\d)?\b"
    r"|\b(?P<m2>0?[1-9]|1[0-2])[-/.](?P<y2>20\d\d)\b"
    r"|\bmonth (?P<m3>0?[1-9]|1[0-2])(?: of (?P<y3>20\d\d))?\b"
    rf"|\b(?P<name>{MONTH_NAME})(?![^\W\d_])(?:\.|'s)?(?:,? of|,)? ?(?P<y4>20\d\d|'\d\d)?(?!\d)"
    r"|\b(?P<latest>(?:this|last|latest|past|current|most recent) month)\b",
    re.IGNORECASE,
)
_BARE_YEAR = re.compile(r"(?<![\d$.,/-])20\d\d(?![\d/-]|[.,]\d)")
_YEAR_BACK = re.compile(
    r"\b(?:last|previous|prior|preceding) y(?:ea)?r\b"
    r"|\b(?:a|one|1|the) year (?:ago|earlier|before)\b"
    r"|\byear[ -](?:over|on)[ -]year\b|\byoy\b",
    re.IGNORECASE,
)
_NUMBERS = "one two three four five six seven eight nine ten eleven twelve".split()
_MONTHS_BACK = re.compile(
    rf"\b(\d\d?|{'|'.join(_NUMBERS)}) months? (?:ago|earlier|before|prior|previously)\b", re.I
)
_UNCLEAR_MONTH = re.compile(r"\bmonth before last\b(?! month)", re.IGNORECASE)
_FORECAST = re.compile(
    r"\b(?:forecast\w*|predict\w*|projections?|projected)\b"
    r"|\b(?:what|how|where|which|when)\b(?: \w+){0,3} will\b|^\W*will (?!you\b)"
    r"|\b(?:am|is|are) (?:\w+ ){1,3}(?:going to|heading|headed)\b"
    r"|\b(?:do|should|can|could) (?:we|you|i) expect\b|\bestimate (?:of|for)\b",
    re.IGNORECASE,
)
_SEASON = re.compile(
    r"\b(?:summer|winter|autumn|spring(?! (?:up|back))"
    r"|(?:christmas|holiday|festive) (?:season|period)|christmas"
    r"|easter|black friday)\b",
    re.IGNORECASE,
)
# "June against last summer", but not "after Christmas, in January".
_WITH_A_SEASON = re.compile(
    rf"\b(?:than|against|versus|vs|to|compar\w* with|since|over|during|in|and)"
    rf"(?: the| last| this)*\.? {_SEASON.pattern}",
    re.IGNORECASE,
)
_NEXT_MONTH = re.compile(r"\b(?:next|coming|upcoming|following) months?\b", re.IGNORECASE)
_COMPARES = re.compile(
    r"\b(?:compar\w*|versus|vs|against|than|differ\w*|beat|with)\b|/", re.IGNORECASE
)
# The month that follows is the one compared with: "since March", "against March".
_BASELINE_NEXT = re.compile(
    r"\b(?:since|than|versus|vs\.?|against|from|compared (?:with|to)|over)(?: in| for)?(?: the)? $",
    re.IGNORECASE,
)
_SINCE = re.compile(r"\bsince(?: the)?(?: end of| start of| beginning of)? $", re.IGNORECASE)
_SPAN = re.compile(r"\s*(?:to|through|thru|until|till|up to|-)\s*", re.IGNORECASE)
_TOTAL = re.compile(
    r"\b(?:total|sum|summed|altogether|combined|cumulative|added up|add up)\b", re.I
)
# "June and July together rise" adds the two. "Move together" does not.
_AS_ONE = re.compile(r"(?<!move )(?<!moved )(?<!moving )(?<!go )\btogether\b|\bboth months\b", re.I)
_TOGETHER = re.compile(
    r"\b(?:plus|all told|in all(?! (?:the |four |our )*regions?)|summed up)\b",
    re.IGNORECASE,
)
_CHANGE = re.compile(
    r"\b(?:chang\w*|mov\w*|go|went|gone|r[io]se\w*|rising|f[ae]ll\w*|grow\w*|grew|drop\w*|declin\w*"
    r"|increas\w*|decreas\w*|up|down|differ\w*|compar\w*|climb\w*|shr[aiu]nk\w*|jump\w*|slid\w*"
    r"|improv\w*|worse\w*|dip\w*|recover\w*|rebound\w*|swing|swung|shift\w*|los[et]|gain\w*)\b",
    re.IGNORECASE,
)

_REGION = re.compile(rf"\b({'|'.join(REGIONS)})(?:ern)?\b", re.IGNORECASE)
_NOT_REGION = re.compile(
    rf"\b(?:except|excluding|outside|without|besides|apart from|other than|but not|not in|not)"
    rf"(?: for| in| of)?(?: the)? (?:{'|'.join(REGIONS)})(?:ern)?\b",
    re.IGNORECASE,
)
_RANKS = re.compile(
    r"\brank\w*\b.*\bregions?\b|\b(?:which|what) regions?\b|\b(?:best|worst|top|bottom|strongest"
    r"|weakest|biggest|smallest)[ -](?:\w+ )?regions?\b|\bregions? (?:with|had|has|have) the\b"
    r"|\b(?:which|what) (?:part|area|corner) of (?:the|our) (?:country|business"
    r"|company|market|map)\b"
    r"|\b(?:where|who)\b.*\b(?:most|least|fewest|highest|lowest|best|worst|biggest|smallest"
    r"|strongest|weakest|greatest)\b",
    re.IGNORECASE,
)
# "Lost the most customers" ranks a count. It does not ask how a measure changed.
_COUNTS_CUSTOMERS = re.compile(r"\b(?:los[et]|gain\w*|w[io]n|got)\b.*\bcustomers\b", re.IGNORECASE)


def previous(period: str, back: int = 1) -> str:
    index = int(period[:4]) * 12 + int(period[5:]) - 1 - back
    return f"{index // 12}-{index % 12 + 1:02d}"


def month_name(period: str) -> str:
    return f"{MONTHS[int(period[5:]) - 1]} {period[:4]}"


@dataclass(frozen=True)
class Asked:
    """What the question names. `refusal` is ready to show, and then nothing else counts."""

    question: str
    refusal: str | None = None
    region: str | None = None
    pairs: frozenset[Pair] | None = None  # None: the wording leaves the months open

    def check_scope(self, plan: SqlPlan) -> None:
        """Refuse a plan for other months or another region than the question names."""
        if self.pairs is not None and (plan.focus_period, plan.baseline_period) not in self.pairs:
            wanted = " or ".join(
                f"focus_period {focus} and baseline_period {baseline}"
                for focus, baseline in sorted(self.pairs)
            )
            raise Rejected(f"the question asks for other months: use {wanted}")
        if plan.region != self.region:
            raise Rejected(
                f"the question is about {self.region}, so region must be {self.region}"
                if self.region
                else "the question names no region, so region must be null and the SQL must "
                "return every region"
            )

    def check_measure(self, metric: Metric) -> None:
        if not fits_question(self.question, metric):
            raise Rejected(
                f"the SQL returns {metric.label}, but the question asks for another measure"
            )

    def hint(self) -> str:
        """What code already knows, for the model to copy into its plan."""
        lines = [f"region is {self.region}" if self.region else "region is null"]
        if self.pairs and len(self.pairs) == 1:
            ((focus, baseline),) = self.pairs
            lines += [f"focus_period is {focus}", f"baseline_period is {baseline}"]
        metric = asked_metric(self.question)
        if metric:
            lines += [f"metric is {metric.label}", f"kind is {metric.kind}"]
        found = "Code read this from the question: " + ", ".join(lines) + "."
        if _RANKS.search(self.question):
            found += (
                " Return every region for every month, with ORDER BY period and no LIMIT. "
                "Code finds which region changed the most."
            )
        return found


def read_question(question: str, months: Pair) -> Asked:
    """`months` are the first and last month the table holds."""
    first, last = months

    def refused(why: str) -> Asked:
        return Asked(question, refusal=why)

    region = misspelled_region(question)
    if region:
        word, name = region
        return refused(f"There is no region {word}. If you mean {name}, ask again with {name}.")
    word = unclear_month(question)
    if word:
        return refused(f"There is no month {word}. Name the month you mean.")
    question = respelled(question)
    text = with_plain_months(question)
    mentions = _read_mentions(text, last)
    if _FORECAST.search(question) or (_NEXT_MONTH.search(question) and not mentions):
        return refused("This app shows what happened. It does not forecast.")
    if asks_for_a_longer_period(question) or (
        _SEASON.search(question) and (not mentions or _WITH_A_SEASON.search(question))
    ):
        return refused(
            "This app compares single months, not days, weeks, quarters, whole years or runs of "
            f"months. Ask about one month, such as {month_name(last)}."
        )
    if _RANKS.search(question) and (
        not _CHANGE.search(question) or _COUNTS_CUSTOMERS.search(question)
    ):
        return refused(
            "This app does not rank regions. It shows how much each region changed between two "
            "months. Ask about one region, or how a measure changed in all regions."
        )
    regions = {name.capitalize() for name in _REGION.findall(question)}
    if _NOT_REGION.search(question) or 1 < len(regions) < len(REGIONS):
        return refused(
            "This app answers for one region or for all regions together. Ask about one region "
            "at a time."
        )

    if not mentions and (
        _UNCLEAR_MONTH.search(text) or (_MONTHS_BACK.search(text) and not _COMPARES.search(text))
    ):
        return refused(f"Name the month you mean, such as {month_name(previous(last))}.")
    if len(mentions) > 2 or _adds_up(text, mentions):
        return refused(
            "This app compares two months. It does not add up several. Ask how a measure changed "
            f"from one month to another, such as {month_name(previous(last))} to "
            f"{month_name(last)}."
        )
    pairs = _pairs(text, mentions, last)
    if pairs and not any(first <= focus <= last for focus, _ in pairs):
        return refused(f"{month_name(max(pairs)[0])} is outside the data.")
    if pairs and not any(first <= baseline <= last for _, baseline in pairs):
        focus, baseline = max(pairs)
        return refused(
            f"There is nothing to compare {month_name(focus)} with: {month_name(baseline)} is "
            "outside the data."
        )
    region = next(iter(regions)) if len(regions) == 1 else None
    return Asked(question, region=region, pairs=pairs)


@dataclass(frozen=True)
class _Mention:
    start: int
    end: int
    periods: frozenset[str]  # the months it can mean


def _read_mentions(text: str, last: str) -> list[_Mention]:
    """The different months the question names, in order."""
    found: list[tuple[int, int, int, int | None]] = []  # start, end, month, year
    for match in _MENTION.finditer(text):
        if match["latest"]:
            month, year = int(last[5:]), int(last[:4])
        elif match["name"]:
            short = match["name"][:3].capitalize()
            month = next(i for i, name in enumerate(MONTHS, 1) if name.startswith(short))
            year = int(match["y4"].replace("'", "20")) if match["y4"] else None
        else:
            month = int(match["m1"] or match["m2"] or match["m3"])
            held = match["y1"] or match["y2"] or match["y3"]
            year = int(held) if held else None
        found.append((match.start(), match.end(), month, year))

    alone = {int(year) for year in _BARE_YEAR.findall(_MENTION.sub(" ", text))}
    shared = alone.pop() if len(alone) == 1 and not _COMPARES.search(text) else None
    mentions: list[_Mention] = []
    for index, (start, end, month, year) in enumerate(found):
        years = {year} if year else _years(index, found, last, shared, text)
        periods = frozenset(f"{one}-{month:02d}" for one in years)
        periods = frozenset(one for one in periods if one <= last) or periods
        if not any(periods & earlier.periods for earlier in mentions):
            mentions.append(_Mention(start, end, periods))
    return mentions


def _years(index: int, found: list, last: str, shared: int | None, text: str) -> set[int]:
    """The years a month can belong to when it is named without one."""
    month = found[index][2]
    usual = int(last[:4]) - (month > int(last[5:]))
    if any(other[2] == month and other[3] for other in found):
        return {usual}  # "March against March 2025"
    for other in found[index + 1 :]:
        if other[3] and _COMPARES.search(text[found[index][1] : other[0]]):
            # A month without a year is its latest one: "January against October 2025".
            later = month <= other[2] and f"{other[3] + 1}-{month:02d}" <= last
            return {other[3] + later}
        if other[3]:  # "Jan and Feb 2026", "December to February 2026"
            return {other[3], other[3] - 1} if month > other[2] else {other[3]}
    for other in reversed(found[:index]):
        if other[3]:
            return {other[3], other[3] + 1}
    if not shared and month == 12 and any(other[2] == 1 for other in found[:index]):
        return {usual, usual - 1}  # "January against December"
    return {shared or usual}


def _adds_up(text: str, mentions: list[_Mention]) -> bool:
    """True for "from January to June in total": a run of months, not a comparison."""
    if len(mentions) != 2:
        return False
    if _TOTAL.search(text):
        return True
    if _AS_ONE.search(text) or (_TOGETHER.search(text) and not _CHANGE.search(text)):
        return True
    between = text[mentions[0].end : mentions[1].start]
    opens = re.search(r"\bbetween (?:the )?$", text[: mentions[0].start], re.IGNORECASE)
    return bool(_SPAN.fullmatch(between) or opens) and not _CHANGE.search(text)


def _pairs(text: str, mentions: list[_Mention], last: str) -> frozenset[Pair]:
    steps = _MONTHS_BACK.search(text)
    back = 1
    if steps:
        word = steps[1].lower()
        back = int(word) if word.isdigit() else _NUMBERS.index(word) + 1
    elif _YEAR_BACK.search(text):
        back = 12

    if not mentions:
        return frozenset({(last, previous(last, back))})

    if len(mentions) == 1:
        mention = mentions[0]
        since = {(last, period) for period in mention.periods if period != last}
        if since and _SINCE.search(text[: mention.start]):
            return frozenset(since)  # from that month until now
        pairs = {(focus, previous(focus, back)) for focus in mention.periods}
        if back == 12 and re.match(r"\W*(?:of )?last y(?:ea)?r\b", text[mention.end :], re.I):
            # "March last year" can be the month asked about.
            pairs |= {(previous(focus, 12), previous(focus, 13)) for focus in mention.periods}
        other_years = set(_BARE_YEAR.findall(_MENTION.sub(" ", text)))
        if other_years and _COMPARES.search(text):  # "March compared with 2025"
            apart = {
                (focus, f"{year}{focus[4:]}")
                for focus in mention.periods
                for year in other_years
                if year != focus[:4]
            }
            pairs = apart or pairs
        if _BASELINE_NEXT.search(text[: mention.start]):
            pairs |= {(last, period) for period in mention.periods if period != last}
        return frozenset(pairs)

    pairs = set()
    for one, other in product(*(mention.periods for mention in mentions)):
        pairs.add((max(one, other), min(one, other)))
        # "Compare March with June" can be read either way round.
        if one < other and _COMPARES.search(text):
            pairs.add((one, other))
    return frozenset(pairs)
