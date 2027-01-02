"""Reads which months and which region a question names, so a plan can be held to them.

The model still writes the plan and the SQL. This only stops a correct answer to a different
question. Wording it does not recognise adds no demand, except that a question that names no
month is about the latest one.
"""

import re
from dataclasses import dataclass
from functools import cache
from itertools import product

from backend.contracts import SqlPlan
from backend.datasets import SAMPLE, current, region_pattern, spoken, written
from backend.errors import Rejected
from backend.hypothesis import MONTH_NAME, MONTHS
from backend.metric import (
    MEASURE_WORD,
    Metric,
    asked_in_other_words,
    asked_metric,
    fits_question,
    mentions,
)
from backend.neighbours import narrowing_word
from backend.periods import asks_for_a_longer_period, with_plain_months, without_asides
from backend.spelling import misspelled_region, respelled, unclear_month
from backend.wording import (
    asking_part,
    corrects_itself,
    other_place,
    region_in_passing,
    tidy,
    without_chatter,
    without_idioms,
)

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
    # "Despite last year's rebrand" compares nothing.
    r"\b(?:last|previous|prior|preceding)[ -]y(?:ea)?r\b(?!'s (?!same|figures?|numbers?|levels?"
    rf"|total|results?|one\b|{MONTH_NAME}|{MEASURE_WORD}))"
    r"|\b(?:a|one|1|the) year (?:ago|back|earlier|before|previously|prior)\b|\bon the year\b"
    rf"|\bboth {MONTH_NAME}s\b"
    r"|\byear[ -](?:over|on|to)[ -]year\b|\by[-/ ]?o?[-/ ]?y\b|\bannual (?:change|growth)\b"
    r"|\b(?:vs\.?|versus|against|than|with|to|on) (?:ly|py)\b",
    re.IGNORECASE,
)
_NUMBERS = "one two three four five six seven eight nine ten eleven twelve".split()
_MONTHS_BACK = re.compile(
    rf"\b(\d\d?|{'|'.join(_NUMBERS)}) months? (?:ago|back|earlier|before|prior|previously)\b", re.I
)
_UNCLEAR_MONTH = re.compile(
    r"\bmonth before last\b(?! month)|\b(?:few|couple(?: of)?|some|several) months (?:ago|back)\b",
    re.IGNORECASE,
)
_FORECAST = re.compile(
    r"\b(?:forecast\w*|predict\w*|projections?|projected)\b"
    r"|\b(?:what|how|where|which|when)\b(?: \w+){0,3} will\b|^\W*will (?!you\b|asked|says|said"
    r"|wants)"
    rf"|\bnext (?:year|{MONTH_NAME})\b|\bexpected (?:\w+ )?(?:revenue|sales|orders|refunds|spend)\b"
    r"|\b(?:am|is|are) (?:\w+ ){1,3}(?:going to|heading|headed)\b"
    r"|\b(?:is|are|be) (?:\w+ ){0,3}(?:likely|going|set|due) to (?:be|go|fall|rise|drop|grow"
    r"|increase|decrease|decline|change|improve)\b|\bon track for\b|\bwould\b.*\bif\b"
    r"|\b(?:do|should|can|could) (?:we|you|i) expect\b|\bestimate (?:of|for)\b",
    re.IGNORECASE,
)
_SEASON = re.compile(
    r"\b(?:summer|winter|autumn|last fall|spring(?! (?:up|back))"
    r"|(?:christmas|holiday|festive) (?:season|period)|christmas|xmas|diwali|thanksgiving"
    r"|ramadan|eid|monsoon|(?:the|last|this|next|peak|off) ?-?season|the holidays"
    r"|(?:in|during|over) the fall(?! (?:in|of|for)\b)"
    r"|easter|black friday|cyber monday)\b",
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
    r"\b(?:since|than|versus|vs\.?|against|from|compared (?:with|to)|over)"
    r"(?: it was| they were)?(?: back)?(?: in| for)?(?: the)? $",
    re.IGNORECASE,
)
_NOW = re.compile(r"\b(?:now|today|currently|at present)\b", re.IGNORECASE)
_NEXT_ONE = re.compile(
    r"\b(?:(?:the )?month|right|just|immediately|straight) after(?: the)? $", re.I
)
_AND_THE_NEXT = re.compile(r"\W*(?:and|to) the (?:following|next) month\b", re.IGNORECASE)
_YEARS_BACK = re.compile(r"\b(?:two|three|2|3) years (?:ago|back|earlier|before)\b", re.IGNORECASE)
_UP_WITH = re.compile(r"\b(?:end\w*|ma[dk]es?|making) up\b", re.IGNORECASE)
_SINCE = re.compile(r"\bsince(?: the)?(?: end of| start of| beginning of)? $", re.IGNORECASE)
_PART_OF_THE_CUSTOMERS = re.compile(
    r"\b(?:revenue|sales|turnover|takings|income|orders|purchases|refunds|order value|aov"
    r"|refund rate)(?: \w+)? (?:from|by|to|of|for|among)"
    r" (?:our |the )?(?:new|existing|returning|repeat|active|lost|old|loyal"
    r"|first[ -]time) (?:customers|clients|buyers|shoppers)\b"
    r"|\b(?:been|was|were|stayed) with us\b|\blong[ -](?:standing|term|time) (?:customers"
    r"|clients)\b"
    r"|\bcustomers\b(?: \w+)? (?:c[ao]me|coming|won|returned|reactivated)\b"
    r"(?! (?:to|in|from|by)\b)"
    r"|\b(?:returning|repeat|reactivated|won-back|inactive) customers\b|\bw[io]n back\b"
    r"|\bnot active customers\b|\bjoined and left\b"
    r"|\b(?:new|existing|active|lost|loyal) (?:customers|clients) (?:\w+ )?(?:spen[dt]|spending|buy"
    r"|bought|ordered|left|leave|quit|returned|brought)\b",
    re.IGNORECASE,
)
# "Cancelled orders" are not all orders, and "under budget" needs a budget to compare with.
_KIND_OF_ORDER = re.compile(
    r"\b(?:cancell?ed|returned|back|large|big|small|open|pending|unpaid|failed|late|repeat"
    r"|first(?:[ -]time)?"
    r"|online|bulk) orders\b"
    r"|\borders (?:\w+ )?(?:were|was|got|been|get) (?:cancell?ed|returned|refunded|delayed|late)\b"
    r"|\border cancell?ations?\b|\bhow many (?:orders|sales) (?:did|do) (?:we|you) (?:not|lose"
    r"|miss)\b"
    r"|\borders (?:\w+ )?(?:had|have|has|were|was|with) (?:\w+ )?(?:wrong|problems?|issues?"
    r"|errors?)\b"
    r"|\bhow many orders did (?!we\b|you\b|they\b|the\b|our\b|customers|people|clients"
    r"|north|south|east|west)\w+ \w+",
    re.IGNORECASE,
)
_TARGET = re.compile(
    r"\b(?:against|vs\.?|versus|over|under|above|below|within|beat|hit|meet|met|miss|missed|reach"
    r"|reached|compar\w* (?:to|with)|on)(?: our| the| its)? (?:\w+ )?"
    r"(?:budget|target|plan|goal|quota)s?\b",
    re.IGNORECASE,
)
_OTHER_SPLIT = re.compile(
    r"\b(?:excluding|not counting|net of) (?!north|south|east|west)\w+"
    r"|\b(?:awaiting|pending|unshipped|uninvoiced|unpaid|unfulfilled|free shipping|referrals?)\b"
    r"|\b(?:loyalty|card holders?|agency fees?|(?:to|on|from|via) google|facebook|instagram"
    r"|linkedin|tiktok)\b"
    r"|\b(?:churned|left|leave) because\b|"
    r"\b(?:by|per|each|which|every) (?:country|city|state|store|shop|product|category|channel"
    r"|segment|brand|day|week|hour|person|campaign|team|office|department|device|website|agent"
    r"|employee|supplier|industry|age|gender)\b",
    re.IGNORECASE,
)
_COUNT_OF_REFUNDS = re.compile(
    r"\b(?:how many|number of|count of) refunds\b|\brefund count\b"
    r"|\brefunds?\b.*\b(?:as a (?:number|count)|not (?:in )?(?:dollars|money|value))\b",
    re.IGNORECASE,
)
_PART_OF_A_MONTH = re.compile(
    rf"(?<!as )\b(?:late|early|mid)[ -]{MONTH_NAME}\b"
    rf"|\b(?:at|in|during|for|over) the (?:very )?(?:beginning|start|middle) of"
    rf" (?:the month|{MONTH_NAME})\b"
    r"|^(?!.*\bactive customers\b).*\b(?:at|in) the (?:very )?end of"
    rf" (?:the month|{MONTH_NAME})\b",
    re.IGNORECASE,
)
_NOT_A_LOOKUP = re.compile(
    r"\bhow (?:can|could|should|do|to|would|might)(?: (?:i|we|you))? (?:best )?(?:improve|stop|get"
    r"|increase|reduce|raise|lower|boost|cut|win|keep|fix|prevent|avoid|attract|grow|sell)\b"
    r"|\bshould (?:we|i) (?!worry|be worried|be concerned|expect|know|look|read)|\bwhat should\b"
    r"|\bwhat(?:'s| is| are| does)(?: a| an)? (?:good|bad|normal|healthy)\b"
    r"|\bwhat(?:'s| is) an? (?!sudden)|\bwhat (?:does|do)\b.*\bmean\b|\bdefin(?:e|ition)\b"
    r"|\bhow (?:is|are|was|do|does|did)\b.*\b(?:worked out|calculated?|computed?|measured?)\b"
    r"|\bwho (?:is|are|was|were|runs|leads|manages|owns) (?:the|our|in|my|head|responsible)\b"
    r"|\bhow long (?:did|do|does|is|are|was|were|has|have)\b"
    r"|\bhow (?:fast|quickly|soon) (?:did|do|does) (?:we|\w+ (?:get|got))\b"
    r"|\bmeaning of\b|\bmy (?:order|refund|money|parcel|package|delivery|account)\b"
    r"|\b(?:have|get|want|need|request) (?:a|my) refund\b|\bin order\?",
    re.IGNORECASE,
)
_WORKERS = (
    r"(?:managers?|boss(?:es)?|directors?|executives?|staff|interns?|owners?|ceo|cfo|colleagues?)"
)
_STAFF = re.compile(
    rf"\b{_WORKERS} (?:\w+ )?(?:make|made|earn\w*|got|cost)\b|\bpromotions? of\b"
    r"|\bgot (?:a )?promotions?\b|\bpromoted\b|\b(?:join|joined) (?:the|a|our) (?:meeting|call)\b|"
    r"\b(?:left|leave|joined|join|quit) the (?:company|team|business|firm)\b"
    r"|\b(?:employees?|headcount)\b",
    re.IGNORECASE,
)
# "Orders after June" leaves the month open.
_UNPLACED = re.compile(
    r"\b(?:what|how)\b.*(?<!month )(?<!months )\b(?:after|before)(?: the)? $", re.IGNORECASE
)
_SOME_REGION = re.compile(
    r"\b(?:one|two|three|2|3|my|another|other|a|some|certain|biggest|largest|smallest)"
    r"(?: of (?:the|our)(?: four| 4)?)? (?:regions?|zones?|areas?|territory)\b|\bzone \w+\b",
    re.IGNORECASE,
)
# Nothing in the table says what is normal, and a peak or "the start of the year" is no month.
_VAGUE_BASELINE = re.compile(
    r"\b(?:compar\w*(?: \w+)? (?:with|to)|against|vs\.?|versus|than|since)(?: in| at)? (?:the "
    r"|a |an"
    r" |its |our )?(?:beginning|start|previous peak|last peak|peak|normal month|usual month"
    r"|average month|typical month|best month|worst month|record|rest|everything|whole company)\b",
    re.IGNORECASE,
)
_GROWTH_OF_GROWTH = re.compile(
    r"\bgrowth (?:change|slow|speed|accelerate|decelerate)\w*\b|\bthe growth of\b"
    r"|\b(?:revenue|sales|gross|net|dollar|money|order) churn\b"
    r"|\bchurn\w* in (?:the|their) first (?:month|week|year)\b",
    re.IGNORECASE,
)
_TWO_SIDES = re.compile(
    r"\bhow many (?:\w+ )?(?:ads?|adverts?|campaigns?|promotions?)\b|\bmarketing team\b"
    r"|\b(?:saw|see|watched|clicked|noticed)(?: on)? (?:our|the|an?) (?:ads?|adverts?|campaigns?)\b"
    r"|\b(?:ads?|adverts?|campaigns?|promotions?|marketing)\b (?:\w+ ){0,2}(?:attention|clicks?"
    r"|views"
    r"|worth it|pa(?:y|id) off|effective|perform\w*|work|worked)\b|"
    r"\b(?:make|made|earn\w*)\b.*\bmoney\b.*\bspen[dt]\b"
    r"|\b(?:ads?|adverts?|campaigns?|promotions?|marketing)\b(?: \w+){0,2} (?:bring|brought|earn\w*"
    r"|make|made|generated?|return\w*)\b|\b(?:returns?|results?) (?:on|of|from) (?:our |the )?"
    r"(?:ads?|adverts?|campaigns?|promotions?|marketing|spend)\b",
    re.IGNORECASE,
)
_SPAN = re.compile(r"\s*(?:to|through|thru|until|till|up to|-)\s*", re.IGNORECASE)
_TOTAL = re.compile(
    r"\b(?:total|sum|summed|altogether|combined|cumulative|added up|add up)\b", re.I
)
# "June and July together rise" adds the two. "Move together" does not.
_AS_ONE = re.compile(
    r"(?<!move )(?<!moved )(?<!moving )(?<!go )(?<!regions )\btogether\b|\bboth months\b", re.I
)
_TOGETHER = re.compile(
    rf"\b(?:across|{MONTH_NAME} (?:\+|&)) {MONTH_NAME}\b|\b(?:plus|all told|in all(?! (?:the "
    rf"|four |our )*regions?)|summed up)\b",
    re.IGNORECASE,
)
_CHANGE = re.compile(
    r"\b(?:chang\w*|mov\w*|go|went|gone|r[io]se\w*|rising|f[ae]ll\w*|grow\w*|grew|drop\w*|declin\w*"
    r"|increas\w*|decreas\w*|up|down|differ\w*|compar\w*|climb\w*|shr[aiu]nk\w*|jump\w*|slid\w*"
    r"|improv\w*|worse\w*|dip\w*|recover\w*|rebound\w*|swing|swung|shift\w*|evol\w*|vari(?:ed"
    r"|ation|ance)|los[et]|gain\w*)\b",
    re.IGNORECASE,
)

_COUNTED = re.compile(
    r"one|two|three|four|five|six|seven|eight|nine|ten|eleven|twelve|\w+teen|twenty|thirty|forty"
    r"|fifty|sixty|seventy|eighty|ninety|hundreds?|thousands?|millions?|dozens?",
    re.IGNORECASE,
)
SET_PHRASE = re.compile(
    r"\b(?:the deal (?:with|here)|real quick(?:ly)?|(?<!of the )(?:four|4) regions"
    r"|brand(?=[ -]new)|through the roof|in order to)\b",
    re.IGNORECASE,
)
# "Orders in N" must not become orders everywhere.
COMPASS = re.compile(
    r"(?<!['\u2019.\w])[NSEW]\b(?!\.?[gG]\b)"
    r"|(?<=\bin )[nsew]\b(?!['\u2019])|(?<=\bthe )[nsew]\b(?!['\u2019])"
)
YEAR = re.compile(r"(?<![\d$.,])(?:20\d\d|'\d\d)(?![\d,]|\.\d)")
_LEAVES_OUT = (
    r"\b(?:except|excluding|excl\.?|ex|outside|without|besides|apart from|aside from|other than"
    r"|but not|not in|not|not including|ignoring|leaving out|omitting|minus|less(?! in)|bar|non"
    r"|(?:regions?|all|everywhere|everything|country|company) but)"
    r"[ -](?:for |in |of )?(?:the )?"
)


@cache
def _not_region(regions: tuple[str, ...]) -> re.Pattern[str]:
    return re.compile(rf"{_LEAVES_OUT}(?:{'|'.join(regions)})(?:ern)?\b", re.IGNORECASE)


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


def write_question(label: str, region: str | None, focus: str, baseline: str) -> str:
    """One question that reads back as exactly this measure, region and months."""
    what = f"How did {label[0].lower()}{label[1:]} change"
    where = f" in {spoken(region)}" if region else ""
    if baseline == previous(focus):
        return f"{what}{where} in {month_name(focus)}?"
    return f"{what}{where} from {month_name(baseline)} to {month_name(focus)}?"


def asks_which_region(question: str) -> bool:
    """True for "where did it fall the most", once read_question has let it through."""
    return bool(_RANKS.search(question))


def without_months(text: str, sign: str = " ") -> str:
    """Without the months it names, in words such as "three months ago" too."""
    return _MONTHS_BACK.sub(sign, _MENTION.sub(sign, text))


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


def with_signs(question: str) -> str:
    """The question with a sign for each month and region, as narrowing_word reads it."""
    text = with_plain_months(respelled(without_asides(SET_PHRASE.sub(" ", question))))
    return region_pattern().sub(" \u0003 ", YEAR.sub(" \u0002 ", without_months(text, " \u0002 ")))


# What the table cannot answer, and why. The first match is the one that is told.
_NOT_HELD = (
    (_PART_OF_THE_CUSTOMERS, "The table does not split a measure by kind of customer."),
    (_STAFF, "The table is about customers. It says nothing about the people who work here."),
    (_KIND_OF_ORDER, "The table counts all orders together. It does not split them by kind."),
    (_TARGET, "The table holds no budgets, plans or targets to compare with."),
    (_OTHER_SPLIT, "The table splits its figures by month and region only."),
    (
        _COUNT_OF_REFUNDS,
        "The table holds the value of refunds in dollars, not how many there were.",
    ),
    (
        _NOT_A_LOOKUP,
        "This app shows how a measure changed in one month. It does not give advice or "
        "definitions, and it cannot look up a single order.",
    ),
    (_TWO_SIDES, "The table holds what marketing cost, not what it did or brought in."),
    (_VAGUE_BASELINE, "Name the month to compare with, such as the month before."),
    (
        _GROWTH_OF_GROWTH,
        "The table holds monthly totals and customer churn, not growth or other churn.",
    ),
)


def read_question(question: str, months: Pair) -> Asked:
    """`months` are the first and last month the table holds."""
    _, last = months
    question = current().with_its_names(tidy(question, last))
    refusal = _not_held(question) or _unclear(question)
    if refusal:
        return Asked(question, refusal=refusal)

    told = without_idioms(respelled(question))
    whole = without_chatter(told)
    question = asking_part(whole)
    text = with_plain_months(question)
    if not _MENTION.search(text):  # "Look at March. Why did orders fall?"
        text = with_plain_months(whole)
        question = whole if _MENTION.search(text) else question
    mentions = _read_mentions(text, last)
    refusal = _another_kind(question, whole, bool(mentions), last)
    if refusal:
        return Asked(question, refusal=refusal)

    regions, refusal = _read_regions(question, whole, told)
    refusal = (
        refusal
        or _narrowed(question, whole, bool(regions))
        or _unplaced_month(text, mentions, last)
    )
    if refusal:
        return Asked(question, refusal=refusal)

    pairs = _pairs(text, mentions, last)
    refusal = _outside(pairs, months)
    if refusal:
        return Asked(question, refusal=refusal)
    return Asked(question, region=regions[0] if len(regions) == 1 else None, pairs=pairs)


# The steps of read_question. Each returns why the question is refused, or None.


def _not_held(question: str) -> str | None:
    place = other_place(question) or _part_of_a_region(question)
    if place:
        return f"The table has no figures for {place} alone. Its regions are {current().listed()}."
    why = _measure_not_held(question) or next(
        (why for pattern, why in _NOT_HELD if pattern.search(question)), None
    )
    return why and why.replace("dollars", current().money)


def _part_of_a_region(question: str) -> str | None:
    parts = current().parts
    found = parts and parts.search(without_idioms(question))
    return found.group().strip() if found else None


def _measure_not_held(question: str) -> str | None:
    """A measure only the other data set holds, or an average this one cannot give."""
    held = current()
    if held is SAMPLE:
        return None
    metric = asked_metric(question) or asked_in_other_words(question)
    asked = {metric.column, metric.per or metric.column} if metric else set()
    named = mentions(question)
    if not asked <= set(held.columns) or any(not one & set(held.columns) for one in named):
        return (
            "This data has no marketing spend, no new or lost customers, and no averages per "
            "customer."
        )
    if metric and metric.per == "active_customers" and not held.counts_every_customer:
        return (
            "Some orders in this data carry no customer number, so an average per customer would "
            "be wrong."
        )
    return None


def _unclear(question: str) -> str | None:
    if _SOME_REGION.search(question) and not region_pattern().search(question):
        return f"Name the region you mean: {current().listed('or')}."
    if corrects_itself(question):
        return "This question corrects itself. Ask again with only what you mean."
    region = misspelled_region(question)
    if region:
        word, name = region
        if name not in current().regions:
            return f"There is no region {word}. The regions are {current().listed()}."
        return f"There is no region {word}. If you mean {name}, ask again with {name}."
    word = unclear_month(question)
    return f"There is no month {word}. Name the month you mean." if word else None


def _another_kind(question: str, whole: str, names_a_month: bool, last: str) -> str | None:
    """Forecasts, longer or shorter periods, and rankings."""
    if _FORECAST.search(question) or (_NEXT_MONTH.search(question) and not names_a_month):
        return "This app shows what happened. It does not forecast."
    if (
        _PART_OF_A_MONTH.search(question)
        or asks_for_a_longer_period(question if names_a_month else whole)
        or (_SEASON.search(question) and (not names_a_month or _WITH_A_SEASON.search(question)))
    ):
        return (
            "This app compares single months, not days, weeks, quarters, whole years or runs of "
            f"months. Ask about one month, such as {month_name(last)}."
        )
    if _RANKS.search(question) and (
        not _CHANGE.search(_UP_WITH.sub(" ", question)) or _COUNTS_CUSTOMERS.search(question)
    ):
        return (
            "This app does not rank regions. It shows how much each region changed between two "
            "months. Ask about one region, or how a measure changed in all regions."
        )
    return None


_EVERYWHERE = re.compile(r"\b(?:overall|in total|everywhere|all regions)\b", re.IGNORECASE)


def _read_regions(question: str, whole: str, told: str) -> tuple[list[str], str | None]:
    """The regions the question is about, and why it is refused."""
    found = region_pattern().findall(question)
    if not found and not _EVERYWHERE.search(question):
        found = region_pattern().findall(whole)
        passing = None if found else region_in_passing(told)
        if passing and not passing[1]:
            return [], (
                f"This question mentions {passing[0]} in passing. Say whether you want "
                f"{passing[0]} or all regions."
            )
        found = [passing[0]] if passing else found
    regions = sorted({written(name) for name in found})
    if _not_region(current().regions).search(question) or (
        1 < len(regions) < len(current().regions)
    ):
        return regions, (
            "This app answers for one region or for all regions together. Ask about one region "
            "at a time."
        )
    return regions, None


def _narrowed(question: str, whole: str, names_a_region: bool) -> str | None:
    """A word beside the measure that asks for a part of it."""
    word = narrowing_word(with_signs(question if asked_metric(question) else whole))
    if word is None and not names_a_region and (compass := COMPASS.search(question)):
        word = compass.group()
    if not word:
        return None
    if _COUNTED.fullmatch(word):
        return "The app cannot use the extra number in the question."
    return (
        f'The app cannot tell what "{word[:30]}" adds to the question. Ask for one measure by '
        "itself."
    )


_MONTH_IN_FIGURES = re.compile(r"(?<![\d/])(?:0[1-9]|1[0-2])/2[3-9](?![\d/])")
_LAST_BUT_ONE = re.compile(r"\blast month but one\b", re.IGNORECASE)


def _unplaced_month(text: str, mentions: list["_Mention"], last: str) -> str | None:
    """Months that cannot be told for sure, or more than the two that can be compared."""
    before = text[: mentions[0].start] if len(mentions) == 1 else ""
    vague = not mentions and (
        _UNCLEAR_MONTH.search(text) or (_MONTHS_BACK.search(text) and not _COMPARES.search(text))
    )
    unplaced = _UNPLACED.search(before) and not _NEXT_ONE.search(before)
    if _LAST_BUT_ONE.search(text) or vague or (len(mentions) == 1 and unplaced):
        return f"Name the month you mean, such as {month_name(previous(last))}."
    if _MONTH_IN_FIGURES.search(text):
        return "Write the month as a word, such as March 2025."
    if len(mentions) > 2 or _adds_up(text, mentions):
        return (
            "This app compares two months. It does not add up several. Ask how a measure changed "
            f"from one month to another, such as {month_name(previous(last))} to "
            f"{month_name(last)}."
        )
    return None


def _outside(pairs: frozenset[Pair], months: Pair) -> str | None:
    """Why no reading of the months lies within the data."""
    first, last = months
    if not any(first <= focus <= last for focus, _ in pairs):
        return f"{month_name(max(pairs)[0])} is outside the data." if pairs else None
    if not any(first <= baseline <= last for _, baseline in pairs):
        focus, baseline = max(pairs)
        return (
            f"There is nothing to compare {month_name(focus)} with: {month_name(baseline)} is "
            "outside the data."
        )
    return None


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

    rest = _MENTION.sub(" ", text)
    alone = {int(year) for year in _BARE_YEAR.findall(rest)}
    compared = _WITH_A_YEAR.search(rest)
    shared = alone.pop() if len(alone) == 1 and not compared else None
    _name_far_years(text, found, shared or int(last[:4]), last)
    mentions: list[_Mention] = []
    for index, (start, end, month, year) in enumerate(found):
        years = {year} if year else _years(index, found, last, shared, text)
        periods = frozenset(f"{one}-{month:02d}" for one in years)
        periods = frozenset(one for one in periods if one <= last) or periods
        if not any(periods & earlier.periods for earlier in mentions):
            mentions.append(_Mention(start, end, periods))
    return mentions


_WITH_A_YEAR = re.compile(
    r"\b(?:(?:than|with|against|versus|vs\.?|to)(?: in)?|same month(?: in| of)?) 20\d\d",
    re.IGNORECASE,
)
_TO = re.compile(r"\s*,? ?(?:to|until|into|through)(?: the)?\s*", re.IGNORECASE)
_THAN_IN = re.compile(
    r".*\bthan(?: it was| they were)?(?: back)?(?: in| for| during)?(?: the)?\s*", re.I
)
_ON = re.compile(r"\W*(?:on|over|vs\.?|versus|against)\W*", re.IGNORECASE)
_BESIDE = re.compile(
    r".*\b(?:to|with|versus|vs\.?|against|than|on|over)(?: the)?\W*(?:last|previous|prior)\s*",
    re.IGNORECASE,
)


def _name_far_years(text: str, found: list, year: int, last: str) -> None:
    """Give a month its year where two months without one lie on both sides of New Year.

    "From December to January" and "January lower than in November" go back to the year before,
    and "March against last March" is the same month a year apart.
    """
    for index in range(len(found) - 1):
        one, two = found[index], found[index + 1]
        between = text[one[1] : two[0]]
        beside = (
            _BESIDE.fullmatch(between)
            or _ON.fullmatch(between)
            or (
                re.match(r"\W*before\b", text[two[1] :], re.IGNORECASE)
                and re.search(r"\bthe\s*$", between, re.IGNORECASE)
            )
        )
        if one[2] == two[2] and not two[3] and beside:
            held = one[3] or year - (one[2] > int(last[5:]))
            found[index], found[index + 1] = (*one[:3], held), (*two[:3], held - 1)
        elif _TO.fullmatch(between) and one[2] > two[2] and not one[3]:
            held = two[3] or year - (two[2] > int(last[5:]))
            found[index], found[index + 1] = (*one[:3], held - 1), (*two[:3], held)
        elif _THAN_IN.fullmatch(between) and two[2] > one[2] and not two[3]:
            held = one[3] or year - (one[2] > int(last[5:]))
            found[index], found[index + 1] = (*one[:3], held), (*two[:3], held - 1)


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
            # "October against May 2025" can also share the year.
            return {other[3] + later, max(other[3], usual)}
        if other[3]:  # "Jan and Feb 2026", "December to February 2026"
            return {other[3], other[3] - 1} if month > other[2] else {other[3]}
    for other in reversed(found[:index]):
        if other[3] and re.search(r"\bfrom(?: the)? $", text[: found[index][0]], re.IGNORECASE):
            return {other[3] - (month > other[2])}  # "March 2025, a change from February"
        if other[3]:
            return {other[3], other[3] + 1}
    if not shared and month == 12 and any(other[2] == 1 for other in found[:index]):
        return {usual, usual - 1}  # "January against December"
    return {shared or usual}


def _adds_up(text: str, mentions: list[_Mention]) -> bool:
    """True for "from January to June in total": a run of months, not a comparison."""
    if len(mentions) != 2:
        return False
    total = _TOTAL.search(text)
    # "How did total revenue change from May to June" compares two totals.
    plain = (
        total and total.group().lower() == "total" and not re.search(r"\bin total\b", text, re.I)
    )
    if total and not (plain and (_CHANGE.search(text) or _COMPARES.search(text))):
        return True
    if _AS_ONE.search(text) or (_TOGETHER.search(text) and not _CHANGE.search(text)):
        return True
    between = text[mentions[0].end : mentions[1].start]
    opens = re.search(r"\bbetween (?:the )?$", text[: mentions[0].start], re.IGNORECASE)
    return bool(_SPAN.fullmatch(between) or opens) and not _CHANGE.search(text)


def _pairs_of_one(
    text: str, mention: _Mention, last: str, back: int, counted: bool
) -> frozenset[Pair]:
    """What one named month is compared with. `counted`: the text says "two months ago"."""
    if counted and mention.periods == {previous(last, back)}:
        back = 1  # "in October, two months ago"
    since = {(last, period) for period in mention.periods if period != last}
    if since and _SINCE.search(text[: mention.start]):
        return frozenset(since)  # from that month until now
    pairs = {(focus, previous(focus, back)) for focus in mention.periods}
    if back == 12 and re.match(r"\W*(?:of )?last y(?:ea)?r\b", text[mention.end :], re.I):
        # "March last year" can be the month asked about.
        pairs |= {(previous(focus, 12), previous(focus, 13)) for focus in mention.periods}
    opening, ending = text[: mention.start], text[mention.end :]
    if _NEXT_ONE.search(opening) or _AND_THE_NEXT.match(ending):
        return frozenset((previous(one, -1), one) for one in mention.periods)
    if _YEARS_BACK.search(text):
        return frozenset((one, previous(one, 24)) for one in mention.periods)
    if since and _NOW.search(text) and _BASELINE_NEXT.search(opening):
        return frozenset(since)
    rest = _MENTION.sub(" ", text)
    other_years = set(_BARE_YEAR.findall(rest))
    if other_years and _WITH_A_YEAR.search(rest):  # "March compared with 2025"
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
        return _pairs_of_one(text, mentions[0], last, back, bool(steps))

    pairs = set()
    for one, other in product(*(mention.periods for mention in mentions)):
        pairs.add((max(one, other), min(one, other)))
        # "Compare March with June" can be read either way round.
        if one < other and _COMPARES.search(text):
            pairs.add((one, other))
    return frozenset(pairs)
