"""Rejects model text that cites a figure the facts do not hold.

Code owns the numbers, so text is refused when in doubt: a figure that cannot be read counts
as one that is missing. Number words that state a size ("doubled", "half", "fourteen
percent") are refused too, because nothing here can check them. "One" and "two months" stay.
"""

import re
import unicodedata
from collections.abc import Iterable
from dataclasses import dataclass
from typing import Literal

from backend.contracts import Facts, Unit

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
_ISO = re.compile(r"(?<![\w$.,-])(\d{4}-\d{2})(?:-01)?(?![\w-])")
_YEAR = re.compile(
    r"\b(?:in|during|since|until|early|late|mid|year)[\s-]+(\d{4})(?:'s)?"
    r"(?![\w%-]|[.,]\d|\s*(?:orders|customers|dollars|units|percent|thousand|million)\b)",
    re.IGNORECASE,
)

_NUMBER = re.compile(
    r"(?P<sign>(?<![\w)%.])[-+])?(?P<money>US\$|\$)?(?P<inner>-)?"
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

    word = _WORDS.search(" ".join("".join(rest).replace("-", " ").split()))
    if word:
        return f'"{word.group()}" states a size in words; copy a figure from the facts instead'
    return None


# Lower case only, so the month of May does not count as caution.
_CAUTION = re.compile(
    r"\b(?:(?<!in )may(?! \d)|might|could|[Pp]ossibly|[Pp]erhaps|likely|suggests?)\b"
)


def check_caution(text: str) -> str | None:
    """Return why the text is refused when it states facts or a cause instead of a guess."""
    if _CAUTION.search(text):
        return None
    return 'it must suggest a possible reason, not repeat the facts; use "may", "might" or "could"'


def check_plain(text: str) -> bool:
    """True when the text holds no figure at all. For text shown without facts."""
    text = _normalise(text)
    return not any(char.isnumeric() for char in text) and not _WORDS.search(text.replace("-", " "))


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


def _figures(facts: Facts) -> list[Figure]:
    def entry(unit: Unit, item: object) -> list[Figure]:
        level: Measure = "percent" if unit == "percent" else unit
        change: Measure = "points" if unit == "percent" else unit
        found = [Figure(item.delta, change, True)]
        if item.delta_pct is not None:
            found.append(Figure(item.delta_pct, "percent", True))
        for side in (item.focus, item.baseline):
            found.append(Figure(getattr(side, "value", side), level, False))
        return found

    figures = entry(facts.unit, facts)
    for item in facts.by_segment:
        figures += entry(facts.unit, item)
    for driver in facts.drivers:
        figures += entry(driver.unit, driver)
    level: Measure = "percent" if facts.unit == "percent" else facts.unit
    return figures + [Figure(point.value, level, False) for point in facts.trend]


def _check_figure(match: re.Match[str], text: str, figures: list[Figure]) -> str | None:
    shown = match.group().strip()
    refused = f"{shown} is not in the facts; copy figures exactly as the facts show them"
    before, after = text[: match.start()], text[match.end() :]
    if re.search(r"[\w.,/^]$", before) or re.search(r"[^\W\d_]-$", before):
        return refused  # part of something else: Q1, 1/3, 1.2.3
    if before and unicodedata.category(before[-1]) == "Sc":
        return refused  # another currency
    if re.match(r"\w|%|[.,:/^]\d|\s?[€£¥₹]", after):
        return refused  # 3x, 5th, 1.007.064

    digits = match["digits"].replace(",", "")
    decimals = len(digits.partition(".")[2])
    scale = _SCALE[match["scale"].lower()] if match["scale"] else 1.0
    size = float(digits) * scale
    signed = -1 if "-" in (match["sign"], match["inner"]) else 1 if match["sign"] else 0

    if match["points"]:
        allowed = {"points"}
    elif match["percent"]:
        allowed = {"percent", "points"}
    elif match["money"]:
        allowed = {"currency"}
    elif re.match(r"\s+(?:\w+\s+)?(?:orders|customers)\b", after, re.I):
        allowed = {"count"}
    else:
        allowed = {"currency", "count"}
    if match["money"] and "currency" not in allowed:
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
