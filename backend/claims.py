"""Ties each direction and figure in a guess to one line of the facts, or refuses it.

Measures are first swapped for short tokens, so "higher marketing spend", "the rise in orders"
and "churned customers fell" all become one pattern. A sentence is then read clause by clause. A
clause without a measure or a region of its own continues the one before it.
"""

import re
from collections.abc import Iterator
from dataclasses import dataclass, replace

from backend.contracts import ALL, Facts, Movement, PeriodValue, Unit
from backend.datasets import DATASETS, current, written
from backend.metric import named_measures

Item = Movement | Facts
NO_LINE = "the facts hold no figure for"


@dataclass(frozen=True)
class Line:
    """One line of the facts. `region` is None for the whole company."""

    name: str
    region: str | None
    unit: Unit
    item: Item

    def side(self, now: bool) -> float:
        value = self.item.focus if now else self.item.baseline
        return value.value if isinstance(value, PeriodValue) else value

    def moved(self) -> str:
        name = f"{self.name} in {self.region}" if self.region else self.name
        if self.item.delta == 0:
            return f"{name} did not change"
        way = "rose" if self.item.delta > 0 else "fell"
        if self.unit == "percent":
            return f"{name} {way} by {abs(self.item.delta):.1f} percentage points"
        pct = self.item.delta_pct
        return f"{name} {way}" + ("" if pct is None else f" by {abs(pct):.1f}%")


def lines_of(facts: Facts) -> list[Line]:
    lines = [Line(facts.metric, facts.region, facts.unit, facts)]
    lines += [Line(facts.metric, one.segment, facts.unit, one) for one in facts.by_segment]
    return lines + [
        Line(one.metric, facts.region if one.segment == ALL else one.segment, one.unit, one)
        for one in facts.drivers
    ]


# Words for a direction. Each set holds the forms one pattern needs.

_UP_VERB = (
    r"rose|risen|rises?|rising|grew|grown|grows?|growing|increas(?:ed|es|ing|e)|climb(?:ed|ing|s)?"
    r"|jump(?:ed|ing|s)?|surg(?:ed|ing|es)|soared|improv(?:ed|ing|es)|recover(?:ed|ing|s)"
    r"|rebounded|spiked|swelled|ballooned|ticked up|shot up|picked up"
    r"|raised|boosted|lifted|strengthened|expanded|went up|gone up|going up|up|higher"
)
_DOWN_VERB = (
    r"fell|fallen|falls?|falling|drop(?:ped|ping|s)?|declin(?:ed|ing|es|e)|decreas(?:ed|ing|es|e)"
    r"|shr[aiu]nk(?:ing|s)?|slid|dipp(?:ed|ing)|slump(?:ed|ing|s)?|plunged|tumbled|collapsed|sank"
    r"|eased|slipped|sagged|dwindled|softened|slowed"
    r"|cut|reduced|lowered|weakened|halted|went down|gone down|going down"
    r"|down|lower"
)
_FLAT_VERB = (
    r"(?:(?:was|were|is|are|stayed|remained|held|been|staying|remaining|holding) )(?:\w+ly )?"
    r"(?P<flat{n}>unchanged|stable|flat|steady|constant|the same)"
    r"|(?P<still{n}>(?:did not|didn't|not|has not|have not) (?:change|move|changed"
    r"|moved)\b(?! much))"
)
_UP_NOUN = r"rise|increase|growth|gain|jump|climb|surge|improvement|recovery|uptick|boost"
_DOWN_NOUN = r"fall|drop|decline|decrease|reduction|cut|dip|loss|slump|slide|shrinkage|cutback"
_UP_WORD = r"higher|more|greater|stronger|rising|growing|increas(?:ed|ing)|improved|larger|raised"
_DOWN_WORD = (
    r"lower|fewer|less|weaker|falling|declining|decreas(?:ed|ing)|reduced|smaller|shrinking"
    r"|dropping|softer"
)
_FLAT_WORD = r"stable|steady|flat|unchanged|constant"
MOVE = r"fall|drop|decline|decrease|reduction|loss|rise|increase|growth|gain|jump|move|change"

NAMED = r"Mq[a-z]"
# The regions of every data set, so a name from the other one is seen and refused.
REGION = rf"(?:{'|'.join(name for one in DATASETS.values() for name in one.regions)})"
_ANY = r"(?:every region|each region|all (?:of the )?(?:four )?regions|all four)"
_IN = rf"(?: there| (?:in|for|across|from|within|at) (?:the )?(?:{REGION}(?: region)?|{_ANY}))"
_FILL = (
    rf"(?:{_IN}| (?:also|both|all|there|itself|then|even|only|just|then|still|overall|numbers"
    rf"|levels"
    r"|figures|\w+ly|may|might|could|must|would|has|have|had|was|were|is|are|been|be|being|to"
    r"|seem|seems|seen|did|do|does))"
)
_LINK = (
    r"(?:the |its |their |our |a |an |some |any |overall |total |number of |level of |levels of )"
)

_ADJECTIVE = re.compile(
    rf"\b(?:(?P<up>{_UP_WORD})|(?P<down>{_DOWN_WORD})|(?P<flat>{_FLAT_WORD}))"
    rf"(?: (?:overall|total|on"
    rf"|and \w+er))*(?: {REGION}(?:'s)?)? {_LINK}?(?P<m>{NAMED})\b(?! per\b)",
    re.I,
)
_NOUN = re.compile(
    rf"\b(?:(?P<up>{_UP_NOUN})|(?P<down>{_DOWN_NOUN})) (?:in|of|to) {_LINK}*(?:{REGION}(?:'s)? )?"
    rf"(?P<m>{NAMED})\b(?! per\b)",
    re.I,
)
_NOUN_AFTER = re.compile(
    rf"(?<!per )\b(?P<m>{NAMED}) (?:(?P<up>{_UP_NOUN})"
    rf"|(?P<down>{_DOWN_NOUN}))\b(?! {_LINK}?{NAMED})",
    re.I,
)
_VERB = re.compile(
    rf"(?<!per )\b(?P<m>{NAMED})(?! per\b)(?P<fill>{_FILL}*?)(?P<no> not|n't| never)?{_FILL}*?"
    rf" (?:(?P<up>{_UP_VERB})|(?P<down>{_DOWN_VERB})|{_FLAT_VERB.format(n='')})\b"
    rf"(?! {_LINK}?(?:{REGION}(?:'s)? )?{NAMED})(?! (?:costs|prices|demand|interest|loyalty))",
    re.I,
)
# "Lower spend reduced orders": the verb moves what follows it.
_MOVES = re.compile(
    rf"\b(?:(?P<up>raised|increased|boosted|lifted|improved|gained|added|won|grew)"
    rf"|(?P<down>reduced|cut|lowered|decreased|weakened|lost)) "
    rf"{_LINK}?(?:{REGION}(?:'s)? )?(?P<m>{NAMED})\b(?! per\b)",
    re.I,
)
_GOES_ON = re.compile(
    rf"^\W*(?:(?:it|they|these|this|that|both|all|where|when)\b)?{_FILL}*"
    rf" ?(?:(?P<up>{_UP_VERB})|(?P<down>{_DOWN_VERB})|{_FLAT_VERB.format(n='')})\b"
    rf"(?! {_LINK}?{NAMED})",
    re.I,
)
_BARE = re.compile(
    rf"(?<!in )(?<!in the )(?<!from )(?<!for )\b(?P<region>{REGION})(?: region)?{_FILL}*?"
    rf"(?P<no> not|n't| never)?{_FILL}*?"
    rf" (?:(?P<up>{_UP_VERB})|(?P<down>{_DOWN_VERB})|{_FLAT_VERB.format(n='')})\b"
    rf"(?! {_LINK}?(?:{REGION}(?:'s)? )?{NAMED})",
    re.I,
)
# A region that owns what its clause says: "in West", "West's orders", "West saw more orders".
_PLACED = re.compile(
    rf"\b(?:in|for|across|from|within|at) (?:the )?{REGION}\b(?!,? (?:and|or) (?:the )?{REGION})"
    rf"|\b{REGION}(?:'s)? {NAMED}|\b{REGION}'s\b"
    rf"|\b{REGION}(?: region)?(?: \w+ly| also| alone| may| might| could| have| has)* (?:saw|seen"
    rf"|sees"
    r"|had|lost|gained|added|spent|won|made|reached|got|needed)\b",
)
_LISTED = re.compile(rf"\b{REGION}(?: region)?(?:,|,? (?:and|or|&)) (?:the )?{REGION}\b")
_TWO_FIGURES = re.compile(r"\d%? and (?:by )?[$£]?\d")  # "fell by 42.9% and 55.3%"
_SAYS = re.compile(rf"\d|\b(?:{_UP_VERB}|{_DOWN_VERB}|{_FLAT_VERB.format(n='')})\b", re.I)
# What follows is a premise or a denial, not a claim of the guess itself.
_PREMISE = re.compile(
    r"\b(?:if(?! anything)|unless|whether|premise|unlikely|supposedly|assum\w+"
    r"|the question (?:says|asks|claims|states)|according to"
    r"|nothing in the (?:facts|data|figures)|not be)\b",
    re.I,
)
_NOT_SO = re.compile(r"\b(?:no|not|without|never|nor|neither|rather than|instead of)\b|n't\b", re.I)

_CUT = re.compile(
    r"[;:,](?!\d)|\b(?:while|but|as|with|when|after|because|since|although|though|which|so"
    r"|whereas|and|that|suggesting|indicating|possibly|perhaps|despite|compared"
    r"|(?:due|linked|tied|related) to|explained by|stem from|come from)\b"
    r"|\b(?=where\b)",
    re.I,
)
_SENTENCE = re.compile(r"(?<=[.!?])\s+")


SEVERAL = "several regions"


@dataclass(frozen=True)
class Scope:
    """What a clause is about.

    `region` is None for the whole company and SEVERAL when the words leave it open. `sure` is
    False when the region is only carried over, so the whole company may be meant as well.
    """

    labels: frozenset[str] = frozenset()
    region: str | None = None
    sure: bool = False


@dataclass(frozen=True)
class Clause:
    text: str
    start: int
    scope: Scope
    before: Scope  # of the clause before this one
    joined: frozenset[str] = frozenset()  # "orders and refunds fell": measures listed just before


@dataclass(frozen=True)
class Reader:
    facts: Facts
    lines: list[Line]
    labels: dict[str, frozenset[str]]  # what each token stands for

    def held(self, scope: Scope) -> list[Line]:
        """The lines a claim can be about. Empty when the facts hold none."""
        own = [line for line in self.lines if line.name in scope.labels]
        if self.facts.region:
            return own if scope.region in (None, SEVERAL, self.facts.region) else []
        if scope.region == SEVERAL:
            return own
        exact = [line for line in own if line.region == scope.region]
        if scope.sure or scope.region is None:
            return exact
        return exact + [line for line in own if line.region is None]

    def clauses(self, sentence: str, scope: Scope) -> Iterator[Clause]:
        start, waiting = 0, frozenset()
        listed = [match.span() for match in _LISTED.finditer(sentence)]
        pair = _TWO_FIGURES.search(sentence)
        cuts = [(match.start(), match.end()) for match in _CUT.finditer(sentence)]
        for stop, following in [*cuts, (len(sentence), len(sentence))]:
            text = sentence[start:stop]
            if text.strip():
                before, scope = scope, self._scope(text, scope)
                in_list = any(a < stop and start < b for a, b in listed)
                if in_list or ((listed or pair) and not _PLACED.search(text)):
                    scope = replace(scope, region=SEVERAL)
                named = self._named(text)
                yield Clause(text, start, scope, before, waiting if named else frozenset())
                if named and not _SAYS.search(text):
                    waiting |= named
                elif named:
                    scope = replace(scope, labels=scope.labels | waiting)
                    waiting = frozenset()
            start = following

    def _named(self, text: str) -> frozenset[str]:
        found = re.findall(rf"\b{NAMED}\b", text)
        return frozenset().union(*(self.labels[token] for token in found))

    def _scope(self, text: str, before: Scope) -> Scope:
        regions = list(dict.fromkeys(re.findall(rf"\b{REGION}\b", text)))
        own = self._named(text)
        labels = own or before.labels
        if re.search(
            rf"\b(?:overall|company-wide|in total|total|{_ANY}|the company)\b", text, re.I
        ):
            return Scope(labels, None, True)
        if len(regions) == 1:
            if not own and _BARE.search(text):
                labels = frozenset({self.facts.metric})
            # "West may explain why revenue fell" is not about revenue in West.
            return Scope(labels, regions[0], not own or bool(_PLACED.search(text)))
        if regions:
            return Scope(labels, SEVERAL)
        if re.search(r"\b(?:there|its|where|their)\b", text, re.I) and before.region:
            return Scope(labels, before.region, before.region != SEVERAL)
        return Scope(labels, before.region)


def tokens(text: str, facts: Facts) -> tuple[str, dict[str, frozenset[str]]]:
    """The text with each measure swapped for a token, and what the tokens stand for."""
    labels: dict[str, frozenset[str]] = {}
    text = re.sub(rf"\b{REGION}\b", lambda match: written(match.group()), text, flags=re.I)

    def swap(names: frozenset[str]) -> str:
        token = f"Mq{chr(ord('a') + len(labels) % 26)}"
        labels[token] = names
        return token

    return named_measures(text, facts.metric, swap), labels


# Wording that turns a claim round or hides what it is about. Asking for plainer words is safer
# than reading it: "every region except West fell" makes a claim about three regions.
_ROUNDABOUT = re.compile(
    r"\b(?:except(?:ing)?|excluding|apart from|aside from|other than|nothing but|no region but"
    r"|(?:the )?rest of the (?:company|business|country)|elsewhere|outside (?:of )?(?:the )?"
    rf"{REGION}|(?:only|sole) region|respectively|so did|did the same|as did|likewise"
    r"|not true|untrue|wrong to say|never stopped|held its level|(?:all|every) regions? but"
    r"|no (?:sign|evidence|proof)|(?:got|getting|gets|became) (?:worse|better)"
    r"|held up|outperform\w*|underperform\w*|fastest|slowest"
    r"|(?:spent|had|has) the (?:most|least|fewest|highest|lowest)"
    r"|(?:large|big|small|good) (?:part|share|portion))\b",
    re.I,
)
_LEFT = re.compile(
    r"\b(?:(\d[\d,]*) customers (?:left|quit|walked)|los[et] (\d[\d,]*) customers)\b", re.I
)
_HUGE = re.compile(r"\b(?:surged|soared|plunged|collapsed|plummeted|spiked|shot up)\b", re.I)
_TINY = re.compile(
    r"\b(?:slightly|a little|marginally|a touch|a bit|barely)\b(?! (?:more|less|\w+er)\b)", re.I
)


def check_wording(text: str, facts: Facts) -> str | None:
    """Why wording is refused that the checks below cannot hold to one line of the facts."""
    found = _ROUNDABOUT.search(text)
    if found:
        return f'"{found.group()}" cannot be checked; say plainly which measure moved, and where'
    lines = lines_of(facts)
    for found in _LEFT.finditer(text):
        number = float((found[1] or found[2]).replace(",", ""))
        churned = [line for line in lines if line.name == "Churned customers"]
        if not any(number in (line.side(True), line.side(False)) for line in churned):
            return f'"{found.group()}" is not the number of customers who left'
    text, labels = tokens(text, facts)
    reader, scope = Reader(facts, lines, labels), Scope()
    for sentence in _SENTENCE.split(text):
        for clause in reader.clauses(sentence, scope):
            scope = clause.scope
            for pattern, fits in ((_HUGE, lambda pct: pct >= 10), (_TINY, lambda pct: pct < 5)):
                found = pattern.search(clause.text)
                if not found:
                    continue
                labelled = scope.labels or frozenset({facts.metric})
                held = reader.held(replace(scope, labels=labelled))
                if not any(fits(abs(line.item.delta_pct or 0)) for line in held):
                    return f'"{found.group()}" does not fit the size of the move in the facts'
    return None


_NAME_PAIR = re.compile(
    rf"\b(?P<one>{NAMED}|{REGION}) and (?P<two>{NAMED}|{REGION})\b[^.;]*?"
    r"(?P<first>\d[\d,]*(?:\.\d+)?)%? and (?:by )?[$£]?(?P<second>\d[\d,]*(?:\.\d+)?)"
)


def check_pairs(text: str, facts: Facts) -> str | None:
    """Why "spend and orders fell by 42.9% and 64.4%" is refused when it is the other way round."""
    text, labels = tokens(text, facts)
    lines = lines_of(facts)
    for match in _NAME_PAIR.finditer(text):
        place = re.search(rf"\b{REGION}\b", match.group())
        for name, figure in ((match["one"], match["first"]), (match["two"], match["second"])):
            if name in labels:
                region = facts.region or (place and place.group())
                held = [
                    one
                    for one in lines
                    if one.name in labels[name] and (not region or one.region in (region, None))
                ]
            else:
                held = [line for line in lines if line.region == name]
            if not any(_has(line, figure) for line in held):
                return "give each figure right after its own measure and region"
    return None


def _has(line: Line, figure: str) -> bool:
    places = len(figure.partition(".")[2])
    held = (line.item.delta, line.item.delta_pct, line.side(True), line.side(False))
    return any(
        value is not None and abs(abs(value) - float(figure.replace(",", ""))) <= 0.51 / 10**places
        for value in held
    )


def check_directions(text: str, facts: Facts) -> str | None:
    """Why a move is refused that went another way in the facts."""
    text, labels = tokens(text, facts)
    reader = Reader(facts, lines_of(facts), labels)
    scope = Scope()
    for sentence in _SENTENCE.split(text):
        excused = 0  # a premise covers its own clause and the one it opens
        for clause in reader.clauses(sentence, scope):
            scope = clause.scope
            excused = 2 if _PREMISE.search(clause.text) else excused - 1
            if excused > 0:
                continue
            problem = _clause_directions(reader, clause) or _bare(reader, clause)
            if problem:
                return problem
    return None


def _clause_directions(reader: Reader, clause: Clause) -> str | None:
    text, taken = clause.text, set()
    for pattern in (_ADJECTIVE, _MOVES, _NOUN, _VERB, _NOUN_AFTER):
        for match in pattern.finditer(text):
            if (match["m"], pattern is _VERB) in taken or (
                pattern is _VERB and _ends_a_noun(text, match)
            ):
                continue
            taken.add((match["m"], pattern is _VERB))
            denied = bool(_NOT_SO.search(" ".join(text[: match.start()].split()[-3:])))
            denied |= bool(match.groupdict().get("no"))
            scope = replace(clause.scope, labels=reader.labels[match["m"]])
            own = re.findall(rf"\b{REGION}\b", match.group())
            if len(own) == 1:
                scope = replace(scope, region=own[0], sure=True)
            problem = _disagrees(reader, scope, match, denied)
            if problem:
                return problem
    if re.search(rf"\b(?:{NAMED}|{REGION})\b", text):
        return None
    match = _GOES_ON.search(text)
    if match and clause.before.labels:
        return _disagrees(reader, clause.scope, match, bool(_NOT_SO.search(match.group())))
    return None


def _ends_a_noun(text: str, match: re.Match[str]) -> bool:
    """True for "the rise in orders fell short": the verb is not about the orders."""
    return bool(re.search(rf"\b(?:{MOVE}|{_UP_NOUN}|{_DOWN_NOUN}) (?:in|of) $",
                          text[: match.start()], re.I))  # fmt: skip


def _bare(reader: Reader, clause: Clause) -> str | None:
    """ "North rose" is about the measure asked about, unless its clause names another."""
    match = _BARE.search(clause.text)
    if not match or re.search(rf"\b{NAMED}\b", clause.text[: match.end()]):
        return None
    region = match["region"]
    if reader.facts.region and region != reader.facts.region:
        return f'"{_quote(match)}" is not in the facts, which hold only {reader.facts.region}'
    scope = Scope(frozenset({reader.facts.metric}), region, True)
    return _disagrees(reader, scope, match, bool(match["no"]))


def _disagrees(reader: Reader, scope: Scope, match: re.Match[str], denied: bool) -> str | None:
    if not scope.labels:
        return None
    held = reader.held(scope)
    said = _readable(_quote(match), reader.labels)
    if not held:
        name = " or ".join(sorted(scope.labels))
        return f'"{said}" is wrong: {NO_LINE} {name}{f" in {scope.region}" if scope.region else ""}'
    if any(_fits(match, line) is not denied for line in held):
        return None
    return f'"{said}" is wrong: the facts show that {held[0].moved()}'


def _fits(match: re.Match[str], line: Line) -> bool:
    groups = match.groupdict()
    if groups.get("up"):
        return line.item.delta > 0
    if groups.get("down"):
        return line.item.delta < 0
    pct = line.item.delta if line.unit == "percent" else line.item.delta_pct
    if pct is None:
        return line.item.delta == 0
    word = (groups.get("flat") or "unchanged").lower()
    return abs(pct) < (0.05 if word in ("unchanged", "the same") else 1)


def _quote(match: re.Match[str]) -> str:
    return " ".join(match.group().split()).strip(" ,;:(")


def _readable(text: str, labels: dict[str, frozenset[str]]) -> str:
    return re.sub(rf"\b{NAMED}\b", lambda m: " or ".join(sorted(labels[m.group()])).lower(), text)


# Which regions moved most, least, or the same way

_GROUP = re.compile(
    rf"\b(?P<only>only |just )?(?P<who>{_ANY}|(?:(?:the|all) )*(?:other|remaining|rest of the)"
    rf"(?: \w+)? regions|the others|everywhere|(?:two|three|four|one|both) regions?"
    rf"|across the board"
    rf"|{REGION}(?:,? (?:and )?{REGION})+)(?: (?:also|both|all|each|even|saw|had|lost|gained|a"
    rf"|an|may|have"
    rf"|in|{NAMED}|\w+ly))*?"
    rf" (?:(?P<up>{_UP_VERB}|{_UP_NOUN}|gained)|(?P<down>{_DOWN_VERB}|{_DOWN_NOUN}|lost))\b"
    rf"|\b(?:(?P<up2>{_UP_VERB})|(?P<down2>{_DOWN_VERB}))(?: \w+ly)?(?: by \S+)? (?:in "
    rf"|across )?(?P<only2>only |just )?"
    rf"(?:in )?(?P<who2>{_ANY}|(?:the )?other regions|everywhere|across the board"
    rf"|(?:two|three|one) regions?|{REGION}(?:,? (?:and )?{REGION})*(?P<only3> only| alone)?)\b",
    re.I,
)
_ONLY = re.compile(
    rf"\b(?:only|just) (?:in )?(?P<who>{REGION})(?: region)? (?:(?P<up>{_UP_VERB})"
    rf"|(?P<down>{_DOWN_VERB}))",
    re.I,
)
_COUNT = {"one": 1, "both": 2, "two": 2, "three": 3, "four": 4}


def check_regions(text: str, facts: Facts) -> str | None:
    """Why a statement about several regions, or about the largest move, is refused."""
    text, labels = tokens(text, facts)
    if facts.region:
        others = set(re.findall(rf"\b{REGION}\b", text)) - {facts.region}
        whole = re.search(rf"\b(?:{_ANY}|across the company|company-wide|everywhere)\b", text, re.I)
        if others or whole:
            rest = _list(others) if others else "the rest"
            return f"the facts hold only {facts.region}; say nothing about {rest}"
    for sentence in _SENTENCE.split(text):
        for match in _GROUP.finditer(sentence):
            problem = _group(match, sentence, facts, labels)
            if problem:
                return problem
        for match in _ONLY.finditer(sentence):
            if len(_moving(facts, bool(match["up"]))) != 1:
                return f'"{_quote(match)}" is wrong: other regions moved that way too'
        problem = _superlative(sentence, facts, labels) or _most(sentence, facts, labels)
        if problem:
            return problem
    return None


def _moving(facts: Facts, up: bool) -> set[str]:
    return {one.segment for one in facts.by_segment if (one.delta > 0 if up else one.delta < 0)}


def _own_measure(text: str, facts: Facts, labels: dict[str, frozenset[str]]) -> bool:
    named = [labels[token] for token in re.findall(rf"\b{NAMED}\b", text)]
    return all(facts.metric in names for names in named)


def _group(
    match: re.Match[str], sentence: str, facts: Facts, labels: dict[str, frozenset[str]]
) -> str | None:
    who = (match["who"] or match["who2"]).lower()
    up = bool(match["up"] or match["up2"])
    only = match["only"] or match["only2"] or match["only3"]
    named = {name for name in current().regions if name.lower() in who}
    if named and len(named) < 2 and not only:
        return None
    if "all regions" in who and re.search(
        r"\bby (?:\w+ )?[$£\d]", match.group() + sentence[match.end() :][:12], re.I
    ):
        return None  # "fell by 14.2% across all regions" is the total, and its figure is checked
    clause = _CUT.split(sentence[: match.start()])[-1] + match.group()
    wrong = f'"{_readable(_quote(match), labels)}" is wrong'
    if not facts.by_segment:
        return f"{wrong}: the facts hold no figures by region"
    if not _own_measure(clause, facts, labels):
        if named and not only:
            return None  # each region's own line is checked with its measure
        return f"{wrong}: {NO_LINE} that measure in every region"
    moving = _moving(facts, up)
    if only:
        return None if moving == named else f"{wrong}: {_list(moving)} moved that way"
    if named:
        asked = named
    elif who.split()[0] in _COUNT and who != "all four":
        return None if len(moving) == _COUNT[who.split()[0]] else f"{wrong}: count the regions"
    elif "other" in who or "remaining" in who or "rest" in who:
        asked = set(current().regions) - set(re.findall(rf"\b{REGION}\b", sentence))
    else:
        asked = set(current().regions)
    against = asked - moving
    return f"{wrong}: see {facts.metric} in {_list(against)}" if against else None


def _list(names: set[str]) -> str:
    return ", ".join(sorted(names)) or "no region"


_STEEP = re.compile("sharpest|steepest|strongest|worst", re.I)
_BIG = r"(?:largest|biggest|sharpest|steepest|greatest|strongest|most significant|highest|worst)"
_SMALL = r"(?:smallest|slightest|least)"
_TOP = re.compile(
    rf"\b(?P<region>{REGION})(?: region)?(?:'s)?(?:,? \w+){{0,3}}? (?:(?P<big>{_BIG})"
    rf"|(?P<small>{_SMALL}))"
    rf" (?:\w+ )?(?P<what>{MOVE})\b(?P<of> (?:in|of) [^,.;]*)?"
    rf"|\b(?:(?P<big2>{_BIG})|(?P<small2>{_SMALL})) (?:\w+ )?(?P<what2>{MOVE})"
    rf"(?P<of2> in {NAMED})?(?: \w+){{0,3}}? (?:in|from|by|with)(?: the)? (?P<region2>{REGION})\b",
    re.I,
)
_LED = re.compile(rf"\b(?P<region>{REGION})(?: region)? (?:led|leads|leading|drove)\b", re.I)
_OF_ALL = re.compile(
    rf"\b(?:the most|{_BIG} \w+) (?:of|among) (?:any|all)(?: the)?(?: other)? measures?\b"
    rf"|\b(?:the most|{_BIG} \w+) of any measure\b",
    re.I,
)


def _superlative(sentence: str, facts: Facts, labels: dict[str, frozenset[str]]) -> str | None:
    if _OF_ALL.search(sentence):
        return "do not rank measures against each other; the facts do not"
    for match in _TOP.finditer(sentence):
        region = match["region"] or match["region2"]
        wrong = f'"{_readable(_quote(match), labels)}" is wrong'
        if not facts.by_segment:
            return f"{wrong}: the facts hold no figures by region"
        if not _own_measure(match["of"] or match["of2"] or "", facts, labels):
            return f"{wrong}: {NO_LINE} that measure in every region"
        what = (match["what"] or match["what2"]).lower()
        if what in ("move", "change"):
            among = facts.by_segment
        else:
            way = 1 if re.fullmatch("rise|increase|growth|gain|jump", what) else -1
            among = [one for one in facts.by_segment if one.delta * way > 0]
        best = max if match["big"] or match["big2"] else min
        sizes = [lambda one: abs(one.delta)]
        if _STEEP.search(match.group()):
            sizes.append(lambda one: abs(one.delta_pct or 0))
        if region not in {best(among, key=size).segment for size in sizes if among}:
            return f"{wrong}: compare the regions in the facts"
    for match in _LED.finditer(sentence):
        if facts.by_segment and _own_measure(sentence[match.start() : match.end()], facts, labels):
            same = [one for one in facts.by_segment if one.delta * facts.delta > 0]
            if not same or match["region"] != same[0].segment:
                return f'"{_quote(match)}" is wrong: compare the regions in the facts'
    return None


_PART = re.compile(
    rf"\b(?:(?P<all>almost all|nearly all|all|the whole|nearly the whole|almost the whole|entirely"
    rf"|solely|the entire)|(?P<most>most|the majority|the bulk|much)|(?P<few>only a (?:small|minor)"
    r" part|little))"
    rf"(?: of)?(?: the| this| that| its| it)?(?: \w+)? ?(?P<what>{MOVE}|it\b|due\b|because\b|in\b"
    rf"|down to\b)(?P<of> (?:in|of) {_LINK}?{NAMED})?"
    r"|\b(?P<mostly>mostly|mainly|largely|primarily|chiefly|main (?:driver|cause|reason|factor))\b"
    r"|\b(?P<evenly>spread evenly|evenly spread)\b",
    re.I,
)


def _most(sentence: str, facts: Facts, labels: dict[str, frozenset[str]]) -> str | None:
    """Why "most of the fall" is refused for a region that did not make up more than half."""
    regions = set(re.findall(rf"\b{REGION}\b", sentence))
    for match in _PART.finditer(sentence):
        if match["evenly"]:
            return "the move was not spread evenly; say which region moved most"
        if (
            not regions
            or not facts.by_segment
            or not _own_measure(match["of"] or "", facts, labels)
        ):
            continue
        if _NOT_SO.search(" ".join(sentence[: match.start()].split()[-6:])):
            continue
        part = share_of_move(regions, facts)
        names = " and ".join(sorted(regions))
        if match["few"]:
            if part > 0.5:
                return f"{names} accounts for most of the move"
        elif part <= (0.9 if match["all"] else 0.5):
            return f'{names} does not account for most of the move; say "the largest move" at most'
    return None


def share_of_move(regions: set[str], facts: Facts) -> float:
    """The part of the move these regions made up, among all that moved the same way."""
    same = {one.segment: abs(one.delta) for one in facts.by_segment if one.delta * facts.delta > 0}
    return sum(same.get(name, 0) for name in regions) / sum(same.values()) if same else 0


_THAN = re.compile(
    rf"\b(?:(?P<up>{_UP_VERB})|(?P<down>{_DOWN_VERB}))(?: by)?(?: far| much| even)?"
    r" (?:(?P<more>more|faster|further|harder)|(?P<less>less|slower)) than\b",
    re.I,
)
_LEVELS = re.compile(
    rf"\b(?:more|fewer|higher|lower|less) {NAMED}(?:{_IN})? than {_LINK}?{REGION}\b", re.I
)


def check_comparisons(text: str, facts: Facts) -> str | None:
    """Why "orders fell more than revenue" is refused when it did not."""
    text, labels = tokens(text, facts)
    lines = lines_of(facts)
    for sentence in _SENTENCE.split(text):
        if _LEVELS.search(sentence):
            return "do not compare the size of two regions; the facts compare two months"
        for match in _THAN.finditer(sentence):
            after = _CUT.split(sentence[match.end() :])[0]
            before = _CUT.split(sentence[: match.start()])[-1]
            shared = re.findall(rf"\b{REGION}\b", before + after)
            one = _line(before, shared, last=True, facts=facts, labels=labels, lines=lines)
            two = _line(after, shared, last=False, facts=facts, labels=labels, lines=lines)
            wrong = f'"{_quote(match)}" is wrong: compare the percentages in the facts'
            if not one or not two:
                return wrong
            sizes = [(one.item.delta_pct, two.item.delta_pct)]
            if one.name == two.name:
                sizes.append((one.item.delta, two.item.delta))
            bigger = bool(match["more"])
            if not any(
                a is not None and b is not None and (abs(a) > abs(b)) is bigger for a, b in sizes
            ):
                return wrong
    return None


def _line(text, shared, *, last, facts, labels, lines) -> Line | None:
    named = re.findall(rf"\b{NAMED}\b", text)
    regions = re.findall(rf"\b{REGION}\b", text)
    names = labels[named[-1 if last else 0]] if named else frozenset({facts.metric})
    region = regions[-1 if last else 0] if regions else shared[0] if named and shared else None
    for line in lines:
        if line.name in names and line.region == (facts.region or region):
            return line
    return None
