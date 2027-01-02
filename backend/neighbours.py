"""Checks the words right beside a measure, for the fixed rules.

"Normal orders", "orders under review" and "spend on managers" each ask for less than "orders" or
"spend". A word elsewhere in the question may be small talk, but beside the measure it has to be
one of these.
"""

import re

from backend.metric import without_measure_names

_MEASURE, _MONTH, _REGION = "\u0001", "\u0002", "\u0003"
# Said of the whole measure, before or after it.
_ANYWHERE = """
    a about actual actually again all almost also am an and any are around as at be been being both
    but by can could did do does doing down during each either else even ever every exactly finally
    for from generally had has have having here how i if in into is isn it its just kind like look
    looked looking looks maybe me mean month monthly much my next no not now of off ok okay on or
    our out over overall per perhaps please pls plz possibly rather really right s same see since so
    some still such t than thanks that the their them then there these they this those though
    through
    to together too total totals under until up us versus vs was wasn we well were weren what whats
    when where whether which while whole why will with would x yes yet you your between because cuz
    coz cos after before against across within quite very bit lot lots more less fewer many few
    enough so sudden suddenly again compare compared compares comparing comparison
    thx ty tks cheers hey hi hello yo lol mate sir madam team guys folks bro man dear
""".split()
_BEFORE = frozenset(
    _ANYWHERE
    + """
    average avg yoy
    mom who bleeding come coming affect affected affecting acquiring ask asked asking behind
    boost boosted bring
    brought caused cause causing change changed changes changing check checking cut decline decrease
    decreased decreasing describe dip drag dragged drive driving drop dropped dropping drove explain
    fall falling fell figure figures find fix gain gained gave general get getting give given
    growing grow grew growth had happened help helped hit hold hows hurt impact impacted improve
    improved increase increased increasing information info jump keep kept knocked lift lifted lose
    losing lost lower made make making mktg monthly most move moved movement number numbers
    performance pull pulled push pushed raise raised recover reduce reduced report reported rise
    rising say says saw seeing seen shift short show showed showing shows sink slide slow slump
    spike spiked spot spotted stats summary surge swing talking talk tank tell time times trend
    understand update view want wanted wat went wrong wide won winning win notice noticed noticing
    review reviewing discuss explore check confirm level levels volume value amount amounts data
    typical company business regional country region wats basically honestly apparently y d uh um
    er hmm one two reason reasons promotion shoppers run think hey mean people
    higher increasing improving worse better bad good great strong weak steep sharp big huge
    noticeable significant slight small dramatic massive unusual weird strange odd unexpected
    """.split()
) - frozenset("wrong value volume lost good bad better big huge small weak".split())
_AFTER = frozenset(
    _ANYWHERE
    + """
    acting appear base became began behave behaved bounce bounced came cancelled change changed
    changes changing climb climbed come compared count counts dashboard data decline declined
    decrease decreased decreasing develop developed differ differed dip dipped direction doubled
    drop dropped dropping drops ease eased end ended evolve evolved fall fallen falling falls fare
    fared fell figure figures finish finished flat fluctuate gain gained get getting go goes going
    gone goin got grew grow growing grown grows growth halved happen happened happening hold held
    improve improved improving increase increased increases increasing joined jump jumped jumping
    leave leaving left let level levels losses lost low lower high higher marched max measure
    metric move moved movement moves moving number numbers peak peaked perform performance
    placed seem seemed seems expenditure spring sprang sprung once return
    performed performing picked pick plummet plummeted plunge plunged quit rate react reacted
    rebound rebounded recover recovered recovering remain remained report reps result rise risen
    rises rising rocket rose run sag sank shift shifted shoot shot show showed shrank shrink shrunk
    signed sink size skyrocket skyrocketed slid slide slip slipped slow slowed slump slumped soar
    soared spent spike spiked stable stand stay stayed steady stop stopped stood story suffer
    suffered sunk surge surged swing swung take taken tank tanked taking tick ticked trend tumble
    tumbled turn turned use used value vary varied volume walked weaken weakened went who wise
    worse worsen worsened worth better bad badly good great strong strongly weak quickly fast
    sharply slightly steadily dramatically significantly considerably noticeably drastically
    unexpectedly suddenly rapidly gradually slowly massively hugely heavily usually normally
    thing stuff situation picture wrong amount percentage total pick still service money numbers
    company business region regions regional weird weirdly strange strangely odd oddly funny off
    look year yoy lately recently today currently tbh pretty
    """.split()
) - frozenset("service".split())
# "Spend on managers", "orders under review": what follows these says which part is meant.
_NARROWS = frozenset("on under of for from by with without at per among via through to".split())
_WHOLE = frozenset(
    """
    a all any average business company countrywide country each entire every everyone everywhere
    everything here last latest me month months most my now our overall previous prior region
    regions
    regional rise fall drop go increase decrease change move be have total that the their them this
    those these us whole year you your do both same
    """.split()
)
_ARTICLES = frozenset("a an the our their your my all this that these those whole entire".split())
_OTHER_NAMES = re.compile(
    r"\b(?:(?:ads?|adverts?|campaigns?)(?: costs?)?|purchases?|transactions?|takings|income)\b",
    re.IGNORECASE,
)
# "Orders before 10am" are a part of the orders.
_HOURS = re.compile(
    "\u0001 *(?:before|after|at|around|between|by|until|from|since) "
    r"\d{1,2}(?:[:.]\d\d)?(?: ?(?:am|pm)\b| and \d)",
    re.IGNORECASE,
)
_TOKEN = re.compile(r"[^\W\d_]+|[\u0001-\u0003]|[.,;:?!()-]")


def narrowing_word(text: str) -> str | None:
    """A word beside a measure that may ask for a part of it.

    `text` has every month replaced by \\u0002 and every region by \\u0003.
    """
    text = _OTHER_NAMES.sub(_MEASURE, without_measure_names(text, _MEASURE))
    hours = _HOURS.search(text)
    if hours:
        return hours.group().strip("\u0001 ")
    words = _TOKEN.findall(text.lower())
    for at, word in enumerate(words):
        if word != _MEASURE:
            continue
        before, after = words[at - 1] if at else ".", [*words[at + 1 :], ".", "."]
        if _is_word(before) and before not in _BEFORE:
            return before
        if _is_word(after[0]) and after[0] not in _AFTER:
            return after[0]
        if after[0] in _NARROWS:
            rest = [one for one in after[1:] if one not in _ARTICLES]
            if rest and _is_word(rest[0]) and rest[0] not in _WHOLE:
                return rest[0]
    return None


def _is_word(token: str) -> bool:
    return token[0].isalpha()
