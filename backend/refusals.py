"""Spots a refusal by the model that is not true."""

import re

from backend.hypothesis import MONTH_NAME
from backend.metric import mentions, without_measures

_DENIES = re.compile(r"\b(?:no|not|lacks?|missing|outside|beyond|unavailable)\b|n't\b", re.I)
_A_MONTH = re.compile(rf"\b(?:{MONTH_NAME}|months?|periods?|dates?|20\d\d(?:-\d\d)?)\b", re.I)
_AROUND = re.compile(
    r"\b\w+n't\b|\b(?:there|this|that|the|a|any|our|table|data|dataset|does|do|is|are|no|not"
    r"|lacks?|missing|hold|held|have|contain|include|covers?|covered|in|on|about|for|of|and"
    r"|information|figures?|numbers?|rates?|available|unavailable|tracked|measure|metric|outside"
    r"|beyond|range|within|question|asks?|asked|requested)\b|\W",
    re.IGNORECASE,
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
