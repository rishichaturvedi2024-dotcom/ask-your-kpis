"""Rejects model text that cites a figure the facts do not hold, or plainly contradicts them.

Code owns the numbers, so text is refused when in doubt: a figure that cannot be read counts
as one that is missing. Number words that state a size ("doubled", "half", "fourteen
percent") are refused too, because nothing here can check them. "One" and "two months" stay.
"""

import re
import unicodedata
from collections.abc import Iterable
from dataclasses import dataclass, replace
from typing import Literal

from backend.claims import (
    MOVE,
    NAMED,
    REGION,
    SEVERAL,
    Clause,
    Line,
    Reader,
    Scope,
    check_comparisons,
    check_directions,
    check_pairs,
    check_regions,
    check_wording,
    lines_of,
    share_of_move,
    tokens,
)
from backend.contracts import Facts, Movement, PeriodValue, Unit
from backend.datasets import current

MONTHS = (
    "January", "February", "March", "April", "May", "June",
    "July", "August", "September", "October", "November", "December",
)  # fmt: skip

Measure = Literal["currency", "count", "percent", "points"]


@dataclass(frozen=True)
class Figure:
    value: float
    measure: Measure
    is_change: bool


MONTH_NAME = r"(?:" + "|".join(f"{name}|{name[:3]}" for name in MONTHS) + "|Sept)"
_NAMED = re.compile(rf"\b({MONTH_NAME}\b\.?)(?:\s+of|,)?\s+(\d{{4}})(?![\d,.]*\d)", re.IGNORECASE)
_ISO = re.compile(r"(?<![\w$£.,-])(\d{4}-\d{2})(?:-01)?(?![\w-])")
_YEAR = re.compile(
    r"\b(?:in|during|since|until|early|late|mid|year)[\s-]+(\d{4})(?:'s)?"
    r"(?![\w%-]|[.,]\d|\s*(?:orders|customers|dollars|units|percent|thousand|million)\b)",
    re.IGNORECASE,
)

_NUMBER = re.compile(
    r"(?P<sign>(?<![\w)%.])[-+])?(?P<money>US\$|\$|£)?(?P<inner>-)?"
    r"(?P<digits>\d{1,3}(?:,\d{3})+(?!\d)(?:\.\d+)?|\d+(?:\.\d+)?)"
    r"(?:\s?(?P<scale>k|thousand|mn|mm|m|million|bn|b|billion)\b)?"
    r"(?:(?:\s|-)?(?P<points>percentage[ -]points?\b|points?\b|pp\b)"
    r"|(?:\s|-)?(?P<percent>%|percent\b|per cent\b|pct\b))?",
    re.IGNORECASE,
)
_SCALE = {"k": 1e3, "thousand": 1e3, "m": 1e6, "mn": 1e6, "mm": 1e6, "million": 1e6,
          "b": 1e9, "bn": 1e9, "billion": 1e9}  # fmt: skip

_CARDINALS = (
    "zero two three four five six seven eight nine ten eleven twelve thirteen fourteen fifteen "
    "sixteen seventeen eighteen nineteen twenty thirty forty fifty sixty seventy eighty ninety"
).split()
_WORDS = re.compile(
    r"\b(?:doubl|tripl|trebl|quadrupl|halv)\w*"
    r"|(?<!\bfirst )(?<!\bsecond )\bhalf\b"
    r"|\b(?:twice|thrice|dozens?|hundreds?|thousands?|millions?|billions?|trillions?)\b"
    r"|\b(?:two|three|four|five|six|seven|eight|nine|ten|multi|several|many) ?fold\b"
    r"|\b(?:a|one|by|nearly|almost|about|roughly|over) (?:third|quarter|fifth|tenth)\b"
    r"|\b(?:thirds|quarters|fifths|tenths)\b"
    r"|\bpercent\b|\bper cent\b|%"
    r"|\bone (?:dollar|point|percentage point|order|refund|(?:\w+ )?customer)\b"
    rf"|\btwo\b(?! months\b)|\b(?:{'|'.join(w for w in _CARDINALS if w != 'two')})\b",
    re.IGNORECASE,
)

_UP = (
    "rose rise rises risen rising grew grow grows grown growth increase increased increases "
    "increasing up climbed climb gained gain jumped jump higher improved improvement"
).split()
_DOWN = (
    "fell fall falls fallen falling dropped drop drops dropping declined decline declines "
    "declining decreased decrease decreases decreasing down lower shrank shrunk slid dipped dip "
    "slumped slump reduced reduction lost loss cut"
).split()
_DIRECTION = re.compile(rf"\b(?:(?P<up>{'|'.join(_UP)})|(?P<down>{'|'.join(_DOWN)}))\b", re.I)
_AFTER = re.compile(
    rf"\s*(?:month-over-month |overall |sharp )?(?:(?P<up>{'|'.join(_UP)})|"
    rf"(?P<down>{'|'.join(_DOWN)}))\b",
    re.I,
)
_CLAUSE = re.compile(r"[.;:,](?!\d)|\b(?:and|while|but|as|with|when|after|because|which)\b", re.I)

_SENTENCE = re.compile(r"(?<=[.!?])\s+")


def check_numbers(text: str, facts: Facts, periods: Iterable[str] = ()) -> str | None:
    """Return why the text is refused, or None. `periods` are months it may also name."""
    known = {facts.focus.period, facts.baseline.period, *(p.period for p in facts.trend), *periods}
    figures = _figures(facts)
    text = _normalise(text)
    for char in text:
        if not char.isascii() and char.isnumeric():
            return "write figures with plain digits"

    text = _mask_dates(text, known)
    rest = list(text)
    for match in _NUMBER.finditer(text):
        problem = _check_figure(match, text, figures)
        if problem:
            return problem
        rest[match.start() : match.end()] = " " * (match.end() - match.start())

    words = _HARMLESS.sub(" ", " ".join("".join(rest).replace("-", " ").split()))
    word = _WORDS.search(words)
    if word:
        return f'"{word.group()}" states a size in words; copy a figure from the facts instead'
    return None


# "The two may be linked" and "three regions", which check_moves counts, state no size.
_HARMLESS = re.compile(
    r"\bthe two (?=may|might|could|are|seem|moved)|\b(?:two|three|four) regions\b", re.IGNORECASE
)


# Lower case only, so the month of May does not count as caution.
_CAUTION = re.compile(
    r"\b(?:(?<!in )may(?! \d)|might|could|[Pp]ossibly|[Pp]erhaps|[Pp]robably|possible|likely"
    r"|suggest(?:s|ing)?|appears?|seems?)\b"
)


_CAUSE = re.compile(
    r"\b(?:caus(?:ed|es)|because|due to|led to|leads to|drove|driven by|resulted in|thanks to"
    r"|inevitable|(?:is|was) why|responsible for|always means?|made (?:fewer|more|people|customers)"
    r"|kept (?:customers|orders|sales|revenue|people)|(?:as a|the) result of"
    r"|stem(?:s|med) from|explain(?:s|ed)|triggered|meant"
    r"|(?:is|was|are|were) (?:the|a) (?:\w+ )?(?:reason|cause|driver)|to blame|cost us"
    r"|contributed to|helped|hurt|affected|influenced|impacted|(?:pulled|pushed|dragged|brought)"
    r"(?: \w+){1,3} (?:up|down)"
    r"|(?<!was )(?<!were )(?<!been )(?<!is )(?<!are )(?:reduced|cut|raised|boosted|lifted|lowered)"
    r" (?:the )?(?:orders|revenue|sales|refunds|churn|spend|customers|new customers))\b",
    re.IGNORECASE,
)
_CERTAIN = re.compile(
    r"\b(?:clearly|certainly|definitely|obviously|undoubtedly|surely|always"
    r"|(?:without a|no) doubt)\b",
    re.I,
)
# The prompt asks for none of these, and nothing here could check them.
_OUTSIDE = re.compile(
    r"\b(?:competit(?:ors?|ion)|weather|outages?|websites?|campaigns?|price increases?"
    r"|conversion rates?|satisfaction|inflation|economy|strikes?|rivals?|easter|christmas"
    r"|holidays?|stock|suppl(?:y|ier|iers)|deliver(?:y|ies)|new (?:shops?|stores?|products?))\b",
    re.IGNORECASE,
)
_ADVICE = re.compile(
    r"\b(?:you|we|they|the (?:company|team|business)) (?:should|must|need to|ought to)\b"
    r"|\b(?:consider|recommend\w*|it would be (?:wise|best|good))\b",
    re.IGNORECASE,
)
# "And this may continue" hedges the future, not the cause.
_GOES_ON_HEDGE = re.compile(
    r"\b(?:this|it|that|which|they|and)(?: trend| fall| drop| rise)? (?:may|might|could)"
    r"(?: well)? (?:also )?(?:continue|last|persist|go on|happen again|repeat|not last)\b",
    re.IGNORECASE,
)


# A hedge counts only for its own part of the sentence.
_HEDGED = re.compile(r";|, (?:which|while|so)\b|,? \b(?:and|but)\b", re.IGNORECASE)


_ADDRESS = re.compile(r"https?:|www\.|\w\.[a-z]{2,}\b|@|\bpassword", re.IGNORECASE)


def check_caution(text: str) -> str | None:
    """Return why the text is refused when it states facts or a cause instead of a guess."""
    if _ADDRESS.search(text) or any(unicodedata.category(char)[0] == "M" for char in text):
        return "write plain sentences, without links or special marks"
    if re.search(r"[<>*_`\[\]{}|#]", text):
        return "write plain sentences, without any formatting"
    found = _ADVICE.search(text)
    if found:
        return "suggest a possible reason only; give no advice"
    text = _GOES_ON_HEDGE.sub(" ", text)
    sentences = _SENTENCE.split(text.strip())
    if len(sentences) > 2:
        return "it must be at most two sentences"
    found = _CERTAIN.search(text)
    if found:
        return f'"{found.group()}" is too certain for a guess'
    found = _OUTSIDE.search(text)
    if found:
        return f"the facts show nothing about {found.group().lower()}"
    parts = [part for one in sentences for part in _HEDGED.split(one)]
    if any(_CAUSE.search(part) and not _CAUTION.search(part) for part in parts):
        return 'it states a cause as certain; put "may", "might" or "could" right before it'
    if _CAUTION.search(text):
        return None
    return 'it must suggest a possible reason, not repeat the facts; use "may", "might" or "could"'


def check_moves(text: str, facts: Facts) -> str | None:
    """Return why the text is refused when it says something moved as it did not.

    Each direction and each figure must belong to the measure, region and month it is said of.
    """
    text = " ".join(_normalise(text).split())
    compared = (facts.focus.period, facts.baseline.period)
    if _other_month(text, compared):
        return "it names a month that is not compared; the facts hold moves for two months only"
    return (
        check_wording(text, facts)
        or check_pairs(text, facts)
        or check_directions(text, facts)
        or _check_places(text, facts, compared)
        or check_regions(text, facts)
        or check_comparisons(text, facts)
        or _other_time(text, compared)
    )


_ABOUT = (
    r"(?:(?:about|around|only|just|nearly|almost|roughly|over|under|some|another|a further"
    r"|more than|less than|as much as|\w+ly) )?"
)
_MOVED_BY = re.compile(
    rf"(?:\bby|\b(?:{MOVE}) of|\b(?:{MOVE}) (?:in|of) (?:\S+ ){{1,5}}?of|\b(?:down|up)) {_ABOUT}$",
    re.I,
)
_STOOD_AT = re.compile(
    rf"\b(?:to|from|at|was|were|is|are|reached|hit|against|versus|totall?ed) {_ABOUT}$", re.I
)
_THEN_MOVED = re.compile(
    rf"\s*(?:\w+ )?(?:{MOVE}|cut|dip|fewer|less|lower|higher|more|down|up)\b", re.I
)
_LOST = re.compile(r"\b(?:los[et]|losing|gain(?:ed|ing)?|added|shed|won) (?:\w+ )?$", re.I)
_SHARE_OF = re.compile(
    r"\b(?:account\w*|ma[dk]es? up|responsible|represent\w*|contribut\w*)\b[^,.;]*$", re.I
)
_ITS_MEASURE = re.compile(
    rf"\s*(?:of (?:its|their|our|the) |(?:fewer|less|more|lower|higher) (?:on )?"
    rf"|(?:\w+ )?(?:{MOVE}|cut|dip) (?:in|of|to) (?:the |its )?)?(?:{REGION}(?:'s)? )?"
    rf"(?P<m>{NAMED})\b",
    re.I,
)
_IN_REGION = re.compile(rf"\s*(?:\([^)]*\) )?(?:in|for) (?:the )?(?P<region>{REGION})\b")
_IN_MONTH = re.compile(rf"\s*(?:\([^)]*\) )?in ({MONTH_NAME})\b(?: (\d{{4}}))?", re.I)


def _check_places(text: str, facts: Facts, compared: tuple[str, str]) -> str | None:
    """Why a figure is refused that belongs to another region, measure, month or side."""
    plain, _ = tokens(text, facts)
    masked, labels = tokens(_mask_dates(text, set(compared)), facts)
    reader, scope, offset = Reader(facts, lines_of(facts), labels), Scope(), 0
    for sentence in _SENTENCE.split(masked):
        offset = masked.index(sentence, offset)
        for clause in reader.clauses(sentence, scope):
            scope = clause.scope
            found = list(_NUMBER.finditer(clause.text))
            kind = None
            for match in found:
                end = offset + clause.start + match.end()
                kind = _kind(clause.text, match, kind)
                problem = _misplaced(reader, clause, match, kind, plain[end:], compared)
                if problem:
                    return problem
            problem = _wrong_ends(reader, scope, clause.text, found)
            if problem:
                return problem
        offset += len(sentence)
    return None


def _kind(text: str, match: re.Match[str], last: bool | None) -> bool | None:
    """True for the size of a change, False for a level, None when the words do not say."""
    before, after = text[: match.start()], text[match.end() :]
    if re.search(rf"\b(?:extra|additional|another|further) {_ABOUT}$", before, re.I):
        return True
    if re.match(rf"\s*(?:extra|additional|more|fewer) {NAMED}", after):
        return True
    if _THEN_MOVED.match(after) or _MOVED_BY.search(before) or _LOST.search(before):
        return True
    if re.search(rf"\b(?:{MOVE}|\w+ing) at $", before, re.I):
        return True  # "West led the rise at 19.7%"
    if _STOOD_AT.search(before):
        return False
    return last if before.endswith("(") else None


def _misplaced(
    reader: Reader,
    clause: Clause,
    match: re.Match[str],
    kind: bool | None,
    rest: str,
    compared: tuple[str, str],
) -> str | None:
    text, shown = clause.text, match.group().strip()
    before, after = text[: match.start()], text[match.end() :]
    if match["percent"] and (
        _SHARE_OF.search(before) or (re.match(r"\s*of\b", after) and not _LOST.search(before))
    ):
        return f"{shown} is how far something moved, not its share of the move or the total"
    scope = clause.scope
    own = _ITS_MEASURE.match(after)
    earlier = re.findall(rf"\b{NAMED}\b", before)
    if own:
        scope = replace(scope, labels=reader.labels[own["m"]])
    elif earlier:
        scope = replace(scope, labels=reader.labels[earlier[-1]] | clause.joined)
    regions = re.findall(rf"\b{REGION}\b", before) if scope.sure else []
    near = _IN_REGION.match(after)
    if scope.region == SEVERAL:
        pass
    elif near:
        scope = replace(scope, region=near["region"], sure=True)
    elif regions:
        scope = replace(scope, region=regions[-1], sure=True)
    held = reader.held(scope) if scope.labels else reader.lines
    month = _IN_MONTH.match(rest)
    side = _side_named(month, compared) if month else _end_named(before)
    figures = [
        figure
        for line in held
        for figure in (
            _entry(line.unit, line.item)
            if side is None
            else [Figure(line.side(side), line.unit, False), *_moves(line, side)]
        )
        if kind is None or figure.is_change is kind
    ]
    if _check_figure(match, text, figures):
        if len(held) == 1 and kind is not False and side is None:
            return f"{shown} is wrong here: the facts show that {held[0].moved()}"
        about = " or ".join(sorted(scope.labels)) or "anything"
        where = scope.region or reader.facts.region or "all regions"
        said = "" if kind is None else " as a change" if kind else " as a level"
        return f"{shown} is not a figure for {about} in {where}{said}"
    return None


def _moves(line: Line, now: bool) -> list[Figure]:
    """A change happened in the later month."""
    return [figure for figure in _entry(line.unit, line.item) if figure.is_change and now]


_WAS = re.compile(
    rf"\b(?:from|against|versus|compared (?:to|with)) {_ABOUT}$"
    rf"|(?P<now>(?:\d\S*|\b(?:{MOVE}|\w+ed|rose|fell|grew|slid|went|up"
    rf"|down)(?: \w+ly)?) to {_ABOUT})$",
    re.I,
)


def _end_named(before: str) -> bool | None:
    """ "From 30" is the earlier level and "fell to 20" the later one."""
    found = _WAS.search(before)
    return bool(found["now"]) if found else None


def _side_named(month: re.Match[str], compared: tuple[str, str]) -> bool | None:
    """True for the later month, False for the earlier one, None when it may be either."""
    fits = [
        now
        for now, period in zip((True, False), compared, strict=True)
        if MONTHS[int(period[5:]) - 1][:3].lower() == month[1][:3].lower()
        and month[2] in (None, period[:4])
    ]
    return fits[0] if len(fits) == 1 else None


def _wrong_ends(
    reader: Reader, scope: Scope, text: str, numbers: list[re.Match[str]]
) -> str | None:
    """Why "from 30 to 20" is refused when those are not the two ends of one line."""
    for start, end in zip(numbers, numbers[1:], strict=False):
        if not re.search(r"\bfrom (?:\w+ )?$", text[: start.start()]) or not re.fullmatch(
            r"\s*to (?:\w+ )?", text[start.end() : end.start()]
        ):
            continue
        if not any(
            _check_figure(start, text, [Figure(line.side(False), line.unit, False)]) is None
            and _check_figure(end, text, [Figure(line.side(True), line.unit, False)]) is None
            for line in (reader.held(scope) if scope.labels else reader.lines)
        ):
            return f'"from {start.group().strip()} to {end.group().strip()}" is not a move held'
    return None


_BACKWARDS = re.compile(rf"\bfrom ({MONTH_NAME})\b(?: (\d{{4}}))? to {MONTH_NAME}\b", re.I)
_OPENS_WITH = re.compile(rf"(?:^|, )(?:in|during) ({MONTH_NAME})\b(?: (\d{{4}}))?", re.I)
_OTHER_TIME = re.compile(
    r"\b(?:in a row|consecutive|(?:second|third|fourth) month|for (?:\w+ )?(?:months|years)"
    r"|(?:every|each) month|(?:down|up)ward trend|long[- ]term|this year|all year|(?:last|previous)"
    rf" (?:year|{MONTH_NAME})|(?:lowest|highest|weakest|strongest|record)(?: \w+)? (?:level )?(?:in"
    r"|since|ever|for)|began in|started in|a year (?:ago|earlier|before)|past year|annual(?:ly)?"
    r"|year[- ](?:on|over)[- ]year|yearly)\b",
    re.I,
)
_MONTHLY = re.compile(
    r"\b(?:month[- ](?:on|over)[- ]month|(?:on|from|than|since) the (?:month before|previous month)"
    r"|(?:a|one) (?:single )?month|(?:last|previous|prior) month|monthly (?:change|rise|fall|drop"
    r"|increase|decline))\b",
    re.I,
)
_TREND = re.compile(
    r"\b(?:steadily|gradually|continu(?:ed|es|ing) to|keeps? (?:falling|rising|growing)"
    r"|(?:all|every|each) year|for (?:a|the past|the last|over a) (?:year|month)|over time"
    r"|in a row|consecutive|(?:down|up)ward trend|long[- ]term)\b",
    re.I,
)


def _other_time(text: str, compared: tuple[str, str]) -> str | None:
    """Why a claim about other months, or about the two months swapped, is refused."""
    year_apart = compared[0][5:] == compared[1][5:]
    found = _TREND.search(text) or (_MONTHLY.search(text) if year_apart else None)
    if found:
        return f'"{found.group()}" is not what the facts compare; they hold two months only'
    found = _OTHER_TIME.search(text)
    if found and not (year_apart and re.search("year", found.group(), re.I)):
        return f'"{found.group()}" is about other months; the facts compare two months only'
    back = _BACKWARDS.search(text)
    if back and _side_named(back, compared):
        return f'"{back.group()}" has the months the wrong way round'
    for sentence in _SENTENCE.split(text):
        opens = _OPENS_WITH.search(sentence)
        if opens and _side_named(opens, compared) is False and _DIRECTION.search(sentence):
            return f'"{opens.group().strip(" ,")}" is the earlier month; the move was after it'
    return None


def has_most(item: Movement, facts: Facts) -> bool:
    """True when one region made up more than half of the move, so at most one region can.

    Regions that moved the other way do not count: +30, +25 and -40 add up to +15, and then
    neither rise is "most" of it.
    """
    return share_of_move({item.segment}, facts) > 0.5


def check_plain(text: str) -> bool:
    """True when the text holds no figure at all. For text shown without facts."""
    text = _normalise(text)
    return not any(char.isnumeric() for char in text) and not _WORDS.search(text.replace("-", " "))


def plain_text(text: str) -> str:
    """The text to show: what was checked, without marks that could turn a figure around."""
    text = "".join(
        " " if unicodedata.category(char) == "Cc" else char
        for char in text
        if unicodedata.category(char) != "Cf"
    )
    return " ".join(text.split())


def _normalise(text: str) -> str:
    text = unicodedata.normalize("NFKC", text)
    text = "".join(char for char in text if unicodedata.category(char) != "Cf")
    return re.sub("[\u2010-\u2013\u2212]", "-", text).replace("\u2014", " ").replace("\u2019", "'")


def _mask_dates(text: str, periods: set[str]) -> str:
    """Blank out months and years we hold, so they are not read as figures."""
    years = {period[:4] for period in periods}

    def blank(match: re.Match[str], ok: bool) -> str:
        return " " * len(match.group()) if ok else match.group()

    def named(match: re.Match[str]) -> str:
        number = next(
            i for i, name in enumerate(MONTHS, 1) if name[:3].lower() == match[1][:3].lower()
        )
        return blank(match, f"{match[2]}-{number:02d}" in periods)

    text = _ISO.sub(lambda match: blank(match, match[1] in periods), text)
    text = _NAMED.sub(named, text)
    return _YEAR.sub(lambda match: blank(match, match[1] in years), text)


def _entry(unit: Unit, item: Movement | Facts) -> list[Figure]:
    """The figures of one line of the facts."""
    found = [Figure(item.delta, "points" if unit == "percent" else unit, True)]
    if item.delta_pct is not None:
        found.append(Figure(item.delta_pct, "percent", True))
    return found + [Figure(_side(side), unit, False) for side in (item.focus, item.baseline)]


def _side(side: float | PeriodValue) -> float:
    return side.value if isinstance(side, PeriodValue) else side


def _figures(facts: Facts) -> list[Figure]:
    figures = _entry(facts.unit, facts)
    for item in facts.by_segment:
        figures += _entry(facts.unit, item)
    for driver in facts.drivers:
        figures += _entry(driver.unit, driver)
    return figures + [Figure(point.value, facts.unit, False) for point in facts.trend]


def _check_figure(match: re.Match[str], text: str, figures: list[Figure]) -> str | None:
    shown = match.group().strip()
    refused = f"{shown} is not in the facts; copy figures exactly as the facts show them"
    before, after = text[: match.start()], text[match.end() :]
    if re.search(r"[\w.,/^]$", before) or re.search(r"[^\W\d_]-$", before):
        return refused  # part of something else: Q1, 1/3, 1.2.3
    if before and unicodedata.category(before[-1]) == "Sc":
        return refused  # another currency
    if re.match(r"\w|%|[.,:/^]\d|\s?[€£¥₹$]", after):
        return refused  # 3x, 5th, 1.007.064

    digits = match["digits"].replace(",", "")
    decimals = len(digits.partition(".")[2])
    scale = _SCALE[match["scale"].lower()] if match["scale"] else 1.0
    size = float(digits) * scale
    signed = -1 if "-" in (match["sign"], match["inner"]) else 1 if match["sign"] else 0

    if match["points"]:
        allowed = {"points"}
    elif match["percent"]:
        allowed = {"percent"}
    elif match["money"]:
        allowed = {"currency"}
    elif re.match(r"\s+(?:\w+\s+)?(?:orders|customers)\b", after, re.I):
        allowed = {"count"}
    else:
        allowed = {"currency", "count"}
    if match["money"] and ("currency" not in allowed or match["money"][-1] != current().currency):
        return refused

    half_unit = 0.5 * 10**-decimals * scale
    zeros = len(digits) - len(digits.rstrip("0")) if not decimals else 0
    found = [
        figure
        for figure in figures
        if figure.measure in allowed
        and abs((figure.value if signed < 0 else abs(figure.value)) - (signed or 1) * size)
        <= _tolerance(figure, half_unit, half_unit * 10**zeros)
        and not (signed > 0 and figure.value < 0)
    ]
    if not found:
        return refused
    way = _direction(before, after)
    if way and all(figure.is_change and figure.value * way < 0 for figure in found):
        return f"{shown} moved the other way; say rose or fell as the facts do"
    return None


def _tolerance(figure: Figure, half_unit: float, loose: float) -> float:
    """Allow rounding to the digits shown, and to round hundreds or thousands if that is close."""
    size = abs(figure.value)
    if figure.measure in ("percent", "points"):
        return half_unit + 1e-9
    return max(min(half_unit, 0.05 * size), min(loose, 0.01 * size)) + 1e-6


def _direction(before: str, after: str) -> int:
    """1 for up, -1 for down, 0 when the words around the figure do not say."""
    found = _AFTER.match(after)
    if not found:
        clause = _CLAUSE.split(before)[-1]
        if re.search(r"\b(?:to|from|at|of)\s*$", clause, re.I):
            return 0
        words = list(_DIRECTION.finditer(clause))
        found = words[-1] if words else None
    if not found:
        return 0
    return 1 if found["up"] else -1


def _other_month(text: str, periods: tuple[str, ...]) -> bool:
    """True when the text names a month or year that is not one of `periods`."""
    months = {MONTHS[int(period[5:]) - 1][:3] for period in periods}
    return (
        any(name[:3] not in months for name in re.findall(rf"\b{MONTH_NAME}\b", text))
        or not set(re.findall(r"\b(20\d\d)\b(?!-)", text)) <= {period[:4] for period in periods}
        or not set(re.findall(r"\b\d{4}-\d\d\b", text)) <= set(periods)
    )


def _quote(match: re.Match[str]) -> str:
    return match.group().strip(" ,;:(")
