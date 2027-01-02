"""Puts right a single slip in the words the question reader looks for.

Without this, "orders in ugust" would quietly become a question about the latest month.
"""

import re
import string
from functools import cache

from backend.contracts import REGIONS
from backend.datasets import current

_MONTHS = (
    "january february march april june july august september october november december".split()
)
_TIME = (
    "year month months last against versus compared compare before earlier week weeks quarter"
    " summer winter autumn spring total forecast predict highest lowest region regions".split()
)
_MEASURES = (
    "revenue turnover takings income sales orders order purchases refunds refund refunded"
    " customers customer clients active churned churn marketing spend spent advertising average"
    " percentage share rate cost basket".split()
)
# Real words one slip away from a word above. They mean what they say.
_REAL = frozenset(
    "match marsh larch parch aprils tune dune jude jane jute rune juno jury duly"
    " near dear bear hear fear tear wear gear pear rear sear ear yea yeah yearn years fast past"
    " list lost lust cast mast vast least blast lasts lash lass mouth moth mouths moths verses"
    " compares weak seek meek peek reek leek geek wee weed weep weeds weeps seeks geeks quarters"
    " quartet summers simmer hummer summed winner winters winder string sprint sprig springs"
    " sparing totals tonal forecasts predicts legion revenues taking makings incomes sale tales"
    " males scales safes salts bales pales ales older border odder ordered borders purchase"
    " purchased defund client actives churns spends send speed upend sent averaged averages"
    " shares shared sharp shape shade shame shore spare stare scare hare shave shake date late"
    " rates rated rare race rage rave rat ate gate hate mate fate grate crate irate rite coast"
    " costs most host post cosy coat cot casket gasket baskets forth worth youth sooth ease easy"
    " beast feast yeast eat eats best test rest nest pest vest wet went wept zest jest lest"
    " welt judy avril augusta augusto marcy marci marc marco marcos marcus marched marches jung"
    " julia julie julian junk pune wales salem dales kate nate costa maya mays"
    " augustin augustus auguste junie monty mont marche marcher shane shara tate sommer arch mach"
    " cos const cont dest inter linter saves slowest overage lowes sharer shire prate chare cast"
    " purchaser purchasers turnovers percentages spelt spendy vales gales".split()
)
_WORD = re.compile(r"[^\W\d_]+")
# "In the eats" and "in the wet" are regions. "What a family eats" is not.
_IN_THE = re.compile(r"\b(?:in|for|from|across)(?: the)? (eats?|est|ast|wet)\b", re.IGNORECASE)


def _slips(word: str) -> set[str]:
    """Every way to type the word with one letter missing, extra, wrong or swapped."""
    cuts = [(word[:index], word[index:]) for index in range(len(word) + 1)]
    return (
        {left + right[1:] for left, right in cuts if right}
        | {left + right[1] + right[0] + right[2:] for left, right in cuts if len(right) > 1}
        | {
            left + new + right[1:]
            for left, right in cuts
            if right
            for new in string.ascii_lowercase
        }
        | {left + new + right for left, right in cuts for new in string.ascii_lowercase}
    )


_SHORT_MONTHS = "jan feb mar apr may jun jul aug sep sept oct nov dec".split()
_SHORT_SLIPS = (
    set().union(*map(_slips, _SHORT_MONTHS))
    - {*_SHORT_MONTHS, *_MONTHS}
    - set(
        "web pay way day van pan bar sun now not nor set sea see act far few all our"
        " aov cac arr mrr".split()
    )
)
# "Jab 2026" and "orders in mai?", where only a month fits.
_FOR_A_MONTH = re.compile(
    r"\b([a-z]{2,5})\.?,? (?:20\d\d|'\d\d)\b|\b(?:in|during) ([a-z]{2,5})\b(?=\W*$)", re.IGNORECASE
)
_TWO_SWAPPED = sorted(
    {name[1] + name[0] + name[2] for name in _SHORT_MONTHS}
    | {name[0] + name[2] + name[1] for name in _SHORT_MONTHS}
)
# "Orders in jlu fell": two letters of a short month swapped, wherever a month can stand.
_SWAPPED = re.compile(
    rf"\b(?:in|during|for|from|to|than|since|until) (?P<month>{'|'.join(_TWO_SWAPPED)})\b",
    re.IGNORECASE,
)
_REGIONS = tuple(f"{name.lower()}{end}" for name in REGIONS for end in ("", "ern"))
_KNOWN = frozenset((*_MONTHS, *_TIME, *_MEASURES, *_REGIONS))
_MEANT: dict[str, str] = {}
_UNCLEAR = {"mai", "maay", "mayy", "mya"}  # and "jule", as close to June as to July
for _word in (*_MONTHS, *_TIME, *_MEASURES):
    for _slip in _slips(_word) - _KNOWN - _REAL:
        if _word in _MONTHS and _MEANT.get(_slip) in _MONTHS:
            _UNCLEAR.add(_slip)
        _MEANT.setdefault(_slip, _word)
_COMPASS_MEANT = {
    slip: name
    for name in REGIONS
    for slip in _slips(name.lower()) - _KNOWN - _REAL - {"ast", "est"}
} | {
    slip: name
    for name in REGIONS
    for slip in _slips(f"{name.lower()}ern") - _KNOWN - {f"{name.lower()}er"}
}


@cache
def _slips_of(regions: tuple[str, ...]) -> dict[str, str]:
    """A slip and the region it means. North and its like stay known, to say there is no such."""
    own = {slip: name for name in regions if len(name) > 2 for slip in _slips(name.lower())}
    return _COMPASS_MEANT | {slip: name for slip, name in own.items() if slip != name.lower()}


def _region_meant() -> dict[str, str]:
    regions = current().regions
    return _COMPASS_MEANT if regions == REGIONS else _slips_of(regions)


def respelled(question: str) -> str:
    """The question with a single slip put right in the words that decide what it asks."""

    def right(match: re.Match[str]) -> str:
        word = match.group().lower()
        meant = None if word in _region_meant() else _MEANT.get(word)
        return meant.capitalize() if meant in _MONTHS else meant or match.group()

    return _WORD.sub(right, question)


def is_a_real_word(word: str) -> bool:
    """Whether the word means what it says, though it is close to a month or a measure."""
    return word in _REAL


def mistyped(words: str) -> frozenset[str]:
    """Every way to type one of the words with a single slip."""
    return frozenset().union(*map(_slips, words.split()))


def is_a_slip(word: str) -> bool:
    """Whether the word is a mistyped month, region or measure."""
    return any(word in slips for slips in (_MEANT, _region_meant(), _UNCLEAR, _SHORT_SLIPS))


def unclear_month(question: str) -> str | None:
    """A word that stands where a month should, or that could be one of two months."""
    words = [word for pair in _FOR_A_MONTH.findall(question) for word in pair]
    swapped = _SWAPPED.search(question)
    if swapped:
        return swapped["month"]
    short = (word for word in words if word.lower() in _SHORT_SLIPS and word.lower() not in _MEANT)
    unclear = (word for word in _WORD.findall(question) if word.lower() in _UNCLEAR)
    return next(short, None) or next(unclear, None)


def misspelled_region(question: str) -> tuple[str, str] | None:
    """The word as typed and the region it is closest to."""
    meant = _region_meant()
    for word in _WORD.findall(question):
        if word.lower() in meant:
            return word, meant[word.lower()]
    match = _IN_THE.search(question)
    return (match[1], "West" if match[1].lower() == "wet" else "East") if match else None
