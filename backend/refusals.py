"""Spots a refusal by the model that is not true."""

import re

from backend.hypothesis import MONTH_NAME
from backend.metric import mentions, without_measures

_DENIES = re.compile(r"\b(?:no|not|lacks?|missing|outside|beyond|unavailable)\b|n't\b", re.I)
_A_MONTH = re.compile(rf"\b(?:{MONTH_NAME}|months?|periods?|dates?|20\d\d(?:-\d\d)?)\b", re.I)
_SAYS_WHAT_IS_MISSING = re.compile(
    r"(?:this|the|our) (?:kpi )?(?:table|data|dataset|question)\b[^.!?;:]*|"
    r"(?:there is|we have|it has) no [^.!?;:]*|[^.!?;:]*\b(?:outside|not in) the (?:data|table)",
    re.IGNORECASE,
)
_SAYS_MORE = re.compile(
    r"\b(?:because|due|since|but|so|and then|rose|fell|rise|fall|drop\w*|grew|increas\w*"
    r"|decreas\w*|declin\w*|cut|up|down|you|your|please|visit|enter|password)\b|[^\w\s,.'()/-]"
    r"|\w\.\w|\w/\w",
    re.IGNORECASE,
)
_AROUND = re.compile(
    r"\b\w+n't\b|\b(?:there|this|that|the|a|any|our|table|data|dataset|does|do|is|are|no|not"
    r"|lacks?|missing|hold|held|have|contain|include|covers?|covered|in|on|about|for|of|and"
    r"|information|figures?|numbers?|rates?|available|unavailable|tracked|measure|metric|outside"
    r"|beyond|range|within|question|asks?|asked|requested)\b|\W",
    re.IGNORECASE,
)


def is_a_plain_refusal(reason: str) -> bool:
    """True for one short sentence that only says what the table does not hold.

    Anything else a model writes here would look like the app's own statement.
    """
    reason = reason.strip().rstrip(".")
    return (
        len(reason) <= 200
        and bool(_SAYS_WHAT_IS_MISSING.fullmatch(reason))
        and bool(_DENIES.search(reason))
        and not _SAYS_MORE.search(reason)
    )


def denies_what_it_holds(reason: str) -> bool:
    """True for "the table does not hold churn data" and "March is outside the data".

    The table holds every measure, and code has checked the months before the model is asked.
    "It does not hold revenue for Germany" says more than that, so it may be right.
    """
    reason = re.sub(r"\brefund\b", "refunds", reason, flags=re.IGNORECASE)
    if not _DENIES.search(reason) or not (mentions(reason) or _A_MONTH.search(reason)):
        return False
    return not _AROUND.sub("", _A_MONTH.sub(" ", without_measures(reason)))
