"""Spots questions about a quarter or a whole year. The app only compares single months."""

import re
from difflib import SequenceMatcher

from backend.hypothesis import MONTH_NAME, MONTHS

# No letter may follow, or "decrease" and "marketing" would count as months. "Mar2026" is fine.
NAMES_A_MONTH = re.compile(rf"\b{MONTH_NAME}(?![^\W\d_])", re.IGNORECASE)

_QUARTER = re.compile(
    r"\bq ?[1-4](?:20\d\d)?\b|\b[1-4]q(?:\d\d|20\d\d)?\b|\b(?:20)?\d\dq[1-4]\b"
    r"|\bquar?ter(?:s|ly)?\b|\bqtrs?\b",
    re.IGNORECASE,
)
# "Fell by a quarter" and "a quarter of revenue" are shares. "A quarter of 2026" is not.
_SHARE = re.compile(
    r"\bby (?:(?:almost|nearly|about|around|roughly|over|more than|less than|at least) )?"
    r"(?:a|one|three)[ -]quarters?\b"
    r"|\b(?:a|one|three)[ -]quarters? of (?!(?:(?:the|this|last|a) )?(?:year|20\d\d))",
    re.IGNORECASE,
)
_A_QUARTER = re.compile(r"\b(?:a|one)[ -]quarter\b", re.IGNORECASE)

# 2026, FY26, '26 and "year", but not $2026, 2,026 or 2026.50.
_YEAR = re.compile(
    r"(?<![\d$])(?<!\d[.,])20[1-3]\d(?!\w|[.,]\d)|\bfy ?\d\d\b|(?<!\w)['’]2\d\b"
    r"|\b(?:years?|yrs?|yearly|annual(?:ly)?|ytd)\b",
    re.IGNORECASE,
)
# These compare one month with the same month a year earlier.
_YEAR_APART = re.compile(
    r"\byear[ -](?:over|on)[ -]year\b|\b(?:a|one|1) year (?:ago|earlier|before)\b", re.IGNORECASE
)
# 2026-03, 03/2026, "month 3" and "last month".
_OTHER_MONTH = re.compile(
    r"\b20\d\d[-/.](?:0?[1-9]|1[0-2])\b|\b(?:0?[1-9]|1[0-2])[-/.]20\d\d\b"
    r"|\bmonth (?:0?[1-9]|1[0-2])\b"
    r"|\b(?:this|last|latest|past|previous|current|same|most recent) month\b",
    re.IGNORECASE,
)
# "May" and "march" as verbs: "may have dropped", "may I see", "why may orders", "march on in 2026".
# "Did May have", "May has" and "is March ahead of" are months.
_VERB = re.compile(
    r"(?<!did )(?<!does )(?<!is )(?<!was )(?<!in )(?<!for )"
    r"\bmay (?:have|be|not|also(?! has)|i|we|you|they|it|explain|account)\b"
    r"|\b(?:why|how|what|who|which) (?-i:may)\b(?! 20\d\d)"
    r"|\bmarch (?:on|ahead|upwards?|downwards?) in 20\d\d\b",
    re.IGNORECASE,
)
_WORD = re.compile(r"[^\W\d_]+")


def asks_for_a_longer_period(question: str) -> bool:
    """True for a quarter, or for a year when no month is named."""
    names_a_month = _names_a_month(question)
    rest = _SHARE.sub(" ", question)
    if names_a_month:
        rest = _A_QUARTER.sub(" ", rest)  # "dropped a quarter in March"
    if _QUARTER.search(rest):
        return True
    return not names_a_month and bool(_YEAR.search(_YEAR_APART.sub(" ", question)))


def _names_a_month(question: str) -> bool:
    text = _VERB.sub(" ", question)
    return bool(
        NAMES_A_MONTH.search(text)
        or _OTHER_MONTH.search(text)
        or any(_misspells_a_month(word) for word in _WORD.findall(text.lower()))
    )


def _misspells_a_month(word: str) -> bool:
    """True for "febuary" and "marhc", but not for "match" or "many"."""
    for month in map(str.lower, MONTHS):
        if month != "may" and word[0] == month[0]:
            score = SequenceMatcher(None, word, month).ratio()
            if score > 0.8 or (score == 0.8 and sorted(word) == sorted(month)):
                return True
    return False
