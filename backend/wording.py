"""Brings the many ways people write a month into the few that the question reader knows.

It also leaves out what is not part of the question: small talk in another sentence, people who
are called April, and "may" and "march" as verbs.
"""

import re
from functools import cache

from backend.contracts import REGIONS
from backend.datasets import current, written
from backend.hypothesis import MONTH_NAME
from backend.metric import asked_metric, mentions
from backend.spelling import is_a_slip

# Mar-2025, March/2025, Mar-25, Mar25, March '25 and March 25' are all March of a year.
_JOINED_YEAR = re.compile(rf"\b({MONTH_NAME})(?:[-/]|\.? ?'?)(20\d\d)\b", re.IGNORECASE)
_SHORT_YEAR = re.compile(rf"\b({MONTH_NAME})(?:[-/]| ?'|(?=\d))(2[3-9])\b(?![/-]|'|\d|%)", re.I)
_MARKS = re.compile(r"(?<!\w)[*_`]+(?=\S)|(?<=\S)[*_`]+(?!\w)")  # **March** and _West_
_OPENS_LAST_YEAR = re.compile(r"^(\W*(?:and |so |but )?)last year,? (?=.)", re.IGNORECASE)
_RUN_TOGETHER = re.compile(r"(?<![\d$.,/-])(20[2-9]\d)(0[1-9]|1[0-2])(?![\d,./-])")
_LAST_YEARS = re.compile(rf"\blast year(?:'s)? ({MONTH_NAME})\b(?!,? 20\d\d)", re.IGNORECASE)
_BACK_FROM = re.compile(
    rf"\b({MONTH_NAME}),? (two|three|2|3) years (?:ago|back|earlier)\b", re.IGNORECASE
)
# "October, not March" and "not March but October"
_NOT_MONTH = re.compile(
    rf"(?:,| and| but)? \bnot (?:in |for |about )?{MONTH_NAME}\b(?: 20\d\d)?", re.IGNORECASE
)
# "April from finance asked", "August Schmidt said" and "June wants to know"
_PERSON = re.compile(
    r"(?:\b(?P<before>[\w']+) )?\b(?:April|May|June|August|Jan)\b"
    r"(?= (?:(?!the\b|why\b|how\b)[a-z]+ )?(?:from (?:the )?(?:finance|sales|marketing|accounts"
    r"|accounting|hr|ops|operations|support|it|head office)\b(?! spend)|asked|asks|says|said|wants"
    r"|wanted|told|tells|thinks|thought|mentioned|needs|pointed|noticed|in (?:finance|accounts"
    r"|accounting|hr|ops|support)\b))",
    re.IGNORECASE,
)
_YEAR_SHARED = re.compile(
    rf"\b({MONTH_NAME})( (?:to|and|until|through|or|vs\.?|versus|against|(?:\w+ )?than)(?: in)? )"
    rf"({MONTH_NAME}),?"
    r" (?:of )?last year\b",
    re.IGNORECASE,
)

# "May" and "march" as verbs
_BEFORE_A_MONTH = (
    "in for of during since from to than and vs versus against until till by last this the on with"
    " between or over after before through month early late mid did does is was compare compared "
    "like"
    " throughout before"
).split()
_BEFORE_THE_VERB = (
    "i you we they he she it this that these there which who one some someone people question"
    " questions answer reason"
).split()
_AFTER_THE_VERB = (
    "have be not also i we you they it he she explain account need seem want sound look know"
    " remember recall ask see wonder find get go think say come take make help well just only still"
    " even call require cause fall rise drop grow change increase decrease affect matter mean"
    " depend show tell give already never always sometimes or"
).split()
_AFTER_A_MONTH = re.compile(
    r"(?!need|feed|speed|bleed|proceed|succeed|exceed)\w+ed|was|were|went|fell|rose|did|saw|had"
    r"|has|got|lost|came|grew|compares|looks|goes|20\d\d",
    re.IGNORECASE,
)
_MAY = re.compile(r"(?:\b([\w']+) )?\b([Mm]ay|MAY)\b(?= ([\w']+))?")
_MARCHING = re.compile(r"\bmarch (?:on|ahead|upwards?|downwards?) in 20\d\d\b", re.IGNORECASE)

# "Went south" is a direction and "north of 50,000" is an amount.
_IDIOMS = (
    (re.compile(r"\b(go|goes|going|went|gone|head(?:ed|ing)?) south\b", re.I), r"\1 down"),
    (re.compile(r"\b(?:north|south) of (?=[$\d])", re.I), "about "),
    (re.compile(r"\bnorth star\b|\btrue north\b", re.I), "main"),
    (re.compile(r"\bthings went west\b", re.I), "things went wrong"),
    (re.compile(r"\b(?:Mr|Mrs|Ms|Dr)\.? (?:North|South|East|West)\b"), "they"),
    (
        re.compile(r"\b[A-Z][a-z]+ (?:North|West|East)\b(?= (?:asked|says|said|wants|needs))"),
        "they",
    ),
)
_NEIGHBOUR = re.compile(
    r"\b(?:(?:North|South|East|West)(?:ern)?|Central|Mid|Middle) ?-?(?:[A-Z][a-z]+)\b"
)
_BETWEEN_TWO = re.compile(
    r"\b(?:north|south)[- ]?(?:east|west)(?:ern)?\b|\bmid-?west\b|\bcentral (?:region|area)\b",
    re.IGNORECASE,
)
_PLAIN_AFTER = frozenset(
    "region regions area side orders order revenue sales refunds refund customers customer churn"
    " marketing spend new active churned average aov cac in for and or did do does fall fell rise"
    " rose drop dropped last this compared versus vs against between during from to since".split()
)

_SENTENCE = re.compile(r"(?<=[.?!;])\s+(?=\S)")
_ABBREVIATION = re.compile(r"\b(?:vs|approx|e\.g|i\.e|etc|excl|incl|[A-Z][a-z]{2}|no)\.$")
_ASKS = re.compile(
    r"\?|^\W*(?:and |but |so |also |please |now )*(?:why|how|what|did|do|does|was|were|is|are"
    r"|has|have"
    r"|which|where|when|who|can|could|show|tell|give|compare|explain|find|let|check)\b",
    re.IGNORECASE,
)
# "I need this for the January report: why did ..." and "my boss asked me yesterday why ..."
_THEN_ASKS = re.compile(
    r"(?:[:,;-]|\b(?:asked|asks|asking|know|wonder|wondering|understand|me|us|today|so|but|anyway))"
    r" (?P<ask>(?:why|how|what|explain|did|do|does|was|were)\b)",
    re.IGNORECASE,
)
_CHATTER = re.compile(
    r"\W*(?:i|i'm|i've|my|we|we've|our|it's been|the \w+ (?:report|budget|review) is)\b",
    re.IGNORECASE,
)
_GREETING = re.compile(
    r"\W*(?:hope|happy|have a|see you|let me know|no rush|thanks|thank you|greetings|call me|cheers"
    r"|good (?:morning|afternoon|evening)|regards|hi|hello|sent from)\b",
    re.IGNORECASE,
)
_SETS_THE_SCOPE = re.compile(
    r"\b(?:wants?|need|interested|care|looking|look|mean|asking|focus|talk\w*|compar\w*|only|just"
    r"|data|figures?|numbers?|table|region|month|versus|vs|against)\b",
    re.IGNORECASE,
)
_A_STORY = re.compile(
    r"\b(?:i|we|my|our|us|me|he|she|they|his|her|their|it|this|wants?|asked|asks|says|said"
    r"|discussed|went|opened|raised|launched|started)\b",
    re.IGNORECASE,
)
_SETS_A_MONTH = re.compile(
    r"\b(?:compar\w*|versus|vs|against|than|since|after|before|unlike|from|between|look\w*)\b"
    rf"|^\W*(?:in|during|for|and|so)? ?{MONTH_NAME}\b[^a-z]*$",
    re.IGNORECASE,
)
_LINKS_BACK = re.compile(
    r"\b(?:compar\w*|versus|vs|against|than|that month|then|since|from then|before that)\b", re.I
)


_LETTER = re.compile(r"\b([NSEW])\.? (?=(?:region|area|side|territory)\b)")


def tidy(question: str, last: str) -> str:
    """The same question with plain spaces and quotes, and each month with its year beside it."""
    text = " ".join(_MARKS.sub("", question).split())
    text = text.translate({0x2018: "'", 0x2019: "'", 0x2010: "-", 0x2011: "-", 0x2012: "-",
                           0x2013: "-", 0x2014: " - ", 0x2212: "-"})  # fmt: skip
    names = {name[0]: name for name in REGIONS}
    if current().regions == REGIONS:
        text = _LETTER.sub(lambda match: f"{names[match[1]]} ", text)
    year = int(last[:4])
    text = _RUN_TOGETHER.sub(r"\1-\2", text)
    text = _JOINED_YEAR.sub(r"\1 \2", text)
    text = _SHORT_YEAR.sub(r"\1 20\2", text)
    if re.search(rf"\b{MONTH_NAME}\b", text, re.IGNORECASE):
        text = _OPENS_LAST_YEAR.sub(rf"\1In {year - 1}, ", text)
    text = _YEAR_SHARED.sub(
        lambda match: (
            match.group()
            if match[1][:3].lower() == match[3][:3].lower()
            else f"{match[1]} {year - 1}{match[2]}{match[3]} {year - 1}"
        ),
        text,
    )
    text = _LAST_YEARS.sub(rf"\1 {year - 1}", text)
    return _BACK_FROM.sub(
        lambda match: f"{match[1]} {year - (3 if match[2].lower() in ('three', '3') else 2)}", text
    )


def _sentences(question: str) -> list[str]:
    parts: list[str] = []
    for part in _SENTENCE.split(question):
        if parts and _ABBREVIATION.search(parts[-1]):
            parts[-1] += f" {part}"
        else:
            parts.append(part)
    return parts


def without_chatter(question: str) -> str:
    """The question without sentences such as "I live in west London" and "Happy Monday!".

    "I thought September was quiet. How did revenue do?" keeps its month, which nothing else names.
    """
    parts = _sentences(question)
    rest = " ".join(part for part in parts if not _is_chatter(part))
    # "Did it bring in more than August?" still needs the month it is about.
    dated = _names_two(rest) or (_names_a_month(rest) and not _LINKS_BACK.search(rest))
    plain = " ".join(
        part for part in parts if not _is_chatter(part) or (not dated and _may_set_the_month(part))
    )
    return plain if _names_a_measure(plain) else question


def _names_a_month(text: str) -> bool:
    return bool(re.search(rf"\b{MONTH_NAME}\b", text, re.IGNORECASE))


def _names_a_measure(text: str) -> bool:
    return bool(mentions(text) or asked_metric(text))


def _may_set_the_month(text: str) -> bool:
    if _GREETING.match(text):
        return False
    return _names_a_month(text) or bool(re.match(r"\W*(?:we|our)\b", text, re.IGNORECASE))


def asking_part(question: str) -> str:
    """The part that asks, when the rest only tells a story.

    "We opened a shop in March. Why did orders fall in October?" is not about March. The part is
    used alone only when it names its own measure and month.
    """
    parts = _sentences(question)
    full = [part for part in parts if _ASKS.search(part) and _is_whole(part)]
    found = full[0] if len(full) == 1 else question
    if found != question and any(map(_adds_to_it, parts[parts.index(found) + 1 :])):
        return question
    if found != question and _LINKS_BACK.search(found) and not _names_two(found):
        return question
    for match in _THEN_ASKS.finditer(found):
        opening, rest = found[: match.start()], found[match.start("ask") :]
        refers_back = _LINKS_BACK.search(rest) and not _names_two(rest)
        if (
            _is_whole(rest)
            and not refers_back
            and _A_STORY.search(opening)
            and not _SETS_A_MONTH.search(opening)
        ):
            return rest
    return found


def _adds_to_it(later: str) -> bool:
    """ "Compare it with January." and "In the West, please." belong to the question before."""
    if re.search(r"\bcompar\w*|\b(?:versus|vs|against)\b", later, re.IGNORECASE):
        return True
    if _A_STORY.search(later) or _GREETING.match(later):
        return False
    names_region = re.search(rf"\b(?:{'|'.join(current().regions)})\b", later)
    return bool(names_region or _names_a_month(later) or _names_a_measure(later))


def corrects_itself(question: str) -> bool:
    """ "What was revenue in March? Sorry, I mean April.": both name a month, so one is withdrawn.

    "How much do they spend? I mean in September." only adds the month.
    """
    match = _CORRECTS.search(question)
    if not match:
        return False
    before, after = question[: match.start()], question[match.end() :]
    return any(names(before) and names(after) for names in _PARTS)


_CORRECTS = re.compile(
    r"\b(?:i mean|i meant|no,? wait|wait,? no|scratch that|correction|make that|or rather"
    r"|sorry,? not)\b",
    re.IGNORECASE,
)


def _names_a_region(text: str) -> bool:
    return bool(re.search(rf"\b(?:{'|'.join(current().regions)})\b", text, re.IGNORECASE))


_PARTS = (_names_a_month, _names_a_measure, _names_a_region)


_OWN_REGION = re.compile(
    r"\b(?:run|manage|manager|managing|head|lead|leader|cover|covering|look after|in charge"
    r"|responsible|patch|territory|team|hello from|hi from|calling from|writing from|about)\b",
    re.IGNORECASE,
)


@cache
def _a_region(regions: tuple[str, ...]) -> re.Pattern[str]:
    return re.compile(rf"\b({'|'.join(regions)})\b(?! (?!Region|Team|Side)[A-Z])", re.IGNORECASE)


def region_in_passing(question: str) -> tuple[str, bool] | None:
    """The one region a dropped sentence names, and whether the asker calls it their own.

    "I run the West. How did revenue do?" is about the West. "We opened a shop in the West. How did
    revenue do?" may not be.
    """
    a_region = _a_region(current().regions)
    found = [(part, a_region.findall(part)) for part in _sentences(question)]
    names = {written(name) for _, regions in found for name in regions}
    if len(names) != 1:
        return None
    return names.pop(), any(regions and _OWN_REGION.search(part) for part, regions in found)


def _is_chatter(text: str) -> bool:
    """ "I live in west London" and "Happy Monday!": no measure, and nothing about what to show."""
    return bool(
        (_GREETING.match(text) or _CHATTER.match(text))
        and not _SETS_THE_SCOPE.search(text)
        and not _names_a_measure(text)
        and not text.endswith("?")
    )


def _is_whole(text: str) -> bool:
    return _names_a_measure(text) and _names_a_month(text)


def _names_two(text: str) -> bool:
    return len(re.findall(rf"\b{MONTH_NAME}\b", text, re.IGNORECASE)) > 1


def without_look_alikes(text: str) -> str:
    """Without "may" and "march" as verbs, people called April, and months that are ruled out."""
    text = _PERSON.sub(_someone, _MARCHING.sub(" ", text))
    text = _NOT_MONTH.sub(" ", text) if _names_two(text) else text
    text = _MAY.sub(lambda match: match.group() if _is_month(match) else match[1] or " ", text)
    return " ".join(text.split())


def _someone(match: re.Match[str]) -> str:
    """ "They" for a person. "Orders in June from marketing" has a month."""
    before = match["before"] or ""
    return match.group() if before.lower() in _BEFORE_A_MONTH else f"{before} they".strip()


def _is_month(match: re.Match[str]) -> bool:
    before, following = (match[1] or "").lower(), (match[3] or "").lower()
    if before == "this" and following in ("we", "i", "they", "you"):
        return True
    if not following or not following.isalpha() or _AFTER_A_MONTH.fullmatch(following):
        return True
    if before in _BEFORE_A_MONTH and not (before in ("and", "or", "this") and match[2] == "may"):
        return True
    if before in _BEFORE_THE_VERB or following in _AFTER_THE_VERB:
        return False
    if before in ("why", "how", "what", "who", "which"):
        return match[2] != "may"
    return True


def without_idioms(text: str) -> str:
    for pattern, plain in _IDIOMS:
        text = pattern.sub(plain, text)
    return text


# "Orders in Pune": a name after "in" that is neither a month nor a region.
_IN_A_PLACE = re.compile(rf"\bin (?!{MONTH_NAME}\b)([A-Z][a-z]{{2,}})\b(?! (?:half|quarter))")
_OFFICE = re.compile(r"\b(?:our|the|my) ([A-Z][a-z]{2,}) (?:office|branch|store|shop|site|team)\b")
_NOT_A_PLACE = frozenset(
    "total general short new head main sales finance marketing store the our all any each every"
    " month".split()
)


def other_place(question: str) -> str | None:
    """ "North Carolina" or "Northeast": not one of the four regions, though it holds a name."""
    found = _BETWEEN_TWO.search(question)
    if found:
        return found.group()
    words = re.findall(r"[^\W\d_]+", question)
    if sum(word[0].isupper() for word in words) > len(words) * 0.6:
        return None  # capitals everywhere tell nothing
    for match in _NEIGHBOUR.finditer(question):
        first, _, second = match.group().replace("-", " ").partition(" ")
        known = second.lower() in _PLAIN_AFTER or second in current().regions
        if second and first != "Central" and (known or re.match(MONTH_NAME, second)):
            continue
        return match.group()
    first_words = {name.split()[0].lower() for name in current().regions}
    for match in (*_IN_A_PLACE.finditer(question), *_OFFICE.finditer(question)):
        word = match[1].lower()
        if word in _NOT_A_PLACE or word in _PLAIN_AFTER or mentions(word):
            continue
        if word.removesuffix("ern") in first_words or is_a_slip(word):
            continue
        return match[1]
    return None
