import pytest

from backend.contracts import Driver, Facts, Movement, PeriodValue
from backend.facts import build_facts
from backend.hypothesis import check_caution, check_moves, check_numbers, check_plain
from backend.metric import Metric
from tests.backend.fakes import FakeDatabase, plan


def facts(**changes):
    values = {
        "metric": "Revenue",
        "unit": "currency",
        "kind": "sum",
        "region": None,
        "focus": PeriodValue(period="2026-03", value=864_061.12),
        "baseline": PeriodValue(period="2026-02", value=1_007_064.37),
        "delta": -143_003.25,
        "delta_pct": -14.2,
        "by_segment": [
            Movement(segment="West", focus=180_250, baseline=320_500, delta=-140_250,
                     delta_pct=-43.7598),
            Movement(segment="East", focus=201_000, baseline=200_000, delta=1_000, delta_pct=0.5),
        ],
        "drivers": [
            Driver(metric="Orders", unit="count", segment="All", focus=9_350, baseline=10_912,
                   delta=-1_562, delta_pct=-14.3145),
            Driver(metric="Churned customers", unit="count", segment="All", focus=612,
                   baseline=590, delta=22, delta_pct=3.7288),
        ],
        "trend": [PeriodValue(period="2025-03", value=910_444),
                  PeriodValue(period="2026-02", value=1_007_064.37),
                  PeriodValue(period="2026-03", value=864_061.12)],
    }  # fmt: skip
    return Facts(**(values | changes))


@pytest.mark.parametrize(
    "text",
    [
        "West may explain the fall.",
        "Revenue was 1,007,064 before.",
        "Revenue was $1,007,064.37 before.",
        "Revenue was $1.01M before.",
        "Revenue was 1.0 million before.",
        "Revenue was about $1,007,000 before.",
        "Revenue was $1,007.1k before.",
        "Revenue moved by -14.2%.",
        "Revenue moved by \u221214.2%.",
        "Revenue fell 14.2%.",
        "Revenue fell 14%, perhaps because of West.",
        "A 14.2% drop could come from West.",
        "Revenue fell by $143,003 (14.2 percent).",
        "Revenue moved -$143,003.",
        "West fell 43.8%, while churned customers rose 3.7%.",
        "West's revenue fell from $320,500 to $180,250.",
        "There were 1,562 fewer orders.",
        "Orders fell to 9,350 in March 2026, from 10,912 in February 2026.",
        "Against 2026-02 the fall is 14.2%.",
        "It was lower in Mar 2025 and during 2025.",
        "One reason may be that the two months differ.",
        "The second half of the region list held steady.",
    ],
)
def test_text_that_quotes_the_facts_passes(text):
    assert check_numbers(text, facts()) is None


@pytest.mark.parametrize(
    "text",
    [
        "Revenue fell 15%.",
        "Revenue fell 14.3% in total for $2M.",
        "Revenue was 1,008,064.",
        "Revenue was $1.02M.",
        "Revenue was $1.00M.",
        "Revenue was about $2 million.",
        "Revenue was 1.007.064.",
        "Revenue was \u20ac1,007,064.",
        "West made up 98% of the fall.",
        "Spend fell 65%.",
        "Revenue fell by 14.2.",
        "Orders were $9,350.",
        "There were 143,003 fewer orders.",
        "Revenue rose 14.2%.",
        "Revenue moved +14.2%.",
        "A 14.2% increase came from West.",
        "Churned customers fell 3.7%.",
        # Words that state a size
        "Revenue nearly doubled.",
        "West lost half its revenue.",
        "West lost a third of its orders.",
        "West lost two-thirds of its orders.",
        "Orders fell threefold.",
        "Revenue fell fourteen percent.",
        "Revenue fell by a million dollars.",
        # Dates are not a way in
        "Revenue fell to 2026.",
        "There were 2,026 complaints.",
        "In 2026 customers complained.",
        "In March 2024 it was the same.",
        "In March 2027 it will recover.",
        "On 15 March 2026 a site outage began.",
        "On 2026-03-15 a site outage began.",
        "It fell in Q1 2026.",
        # Ways to hide a figure
        "Revenue fell \u0661\u0665%.",
        "Revenue fell 1\u200b5%.",
        "Revenue fell \uff11\uff15%.",
        "Revenue fell \u00bd.",
        "Revenue fell 3x.",
        "Revenue fell 1/3.",
        "Revenue fell 1e5.",
    ],
)
def test_text_with_any_other_figure_is_refused(text):
    assert check_numbers(text, facts()) is not None


def test_percent_metrics_keep_points_and_percent_apart():
    rate = facts(
        metric="Churn rate", unit="percent", kind="ratio",
        focus=PeriodValue(period="2026-03", value=4.5),
        baseline=PeriodValue(period="2026-02", value=3.0),
        delta=1.5, delta_pct=50.0, by_segment=[], drivers=[], trend=[],
    )  # fmt: skip
    assert check_numbers("It rose by 1.5 percentage points, from 3.0% to 4.5%.", rate) is None
    assert check_numbers("It rose by 50%.", rate) is None
    assert check_numbers("It rose by 50 percentage points.", rate)
    # 1.5 points is a rise of half, not of 1.5%.
    assert check_numbers("Churn rate rose by 1.5%, which may matter.", rate)


def test_extra_months_can_be_allowed():
    text = "How did orders change in April 2026?"
    assert check_numbers(text, facts())
    assert check_numbers(text, facts(), ["2026-04"]) is None


def test_plain_text_holds_no_figures():
    assert check_plain("The table does not hold share prices")
    assert not check_plain("The share price was $45")
    assert not check_plain("It doubled")


def month(metric, pct, regions=(), everywhere=(), west=(), region=None, period="2026-03", **rest):
    """Facts as the app builds them: drivers for the whole scope, then for the top region.

    Every line starts at 100, so its change is also its percentage.
    """

    def move(pct):
        return {"focus": 100 + pct, "baseline": 100, "delta": pct, "delta_pct": pct}

    return facts(
        metric=metric, region=region, delta=pct, delta_pct=pct, trend=[],
        focus=PeriodValue(period=period, value=100 + pct),
        baseline=PeriodValue(period=f"2026-{int(period[5:]) - 1:02d}", value=100),
        by_segment=[Movement(segment=name, **move(pct)) for name, pct in dict(regions).items()],
        drivers=[
            Driver(metric=name, unit="count", segment=segment, **move(pct))
            for segment, lines in (("All", everywhere), ("West", west))
            for name, pct in dict(lines).items()
        ],
        **rest,
    )  # fmt: skip


MARCH = month(
    "Revenue", -14.2175,
    {"West": -42.895, "North": -1.2391, "East": 1.0434, "South": 0.0905},
    {"Orders": -13.3958, "New customers": -14.5588, "Active customers": -0.1864,
     "Churned customers": 12.0, "Marketing spend": -21.243, "Refunds": -11.2006},
    {"Orders": -42.8654, "New customers": -55.3488, "Active customers": -2.2817,
     "Churned customers": 33.1395, "Marketing spend": -64.4427, "Refunds": -8.833},
)  # fmt: skip
APRIL = month(
    "Revenue", 9.4703,
    {"West": 20.1508, "North": 7.3269, "East": 6.911, "South": 5.0536},
    {"Orders": 9.2412, "New customers": 9.2943, "Active customers": 0.3629,
     "Churned customers": -7.9545, "Marketing spend": 20.1625, "Refunds": 17.8923},
    {"Orders": 19.7382, "New customers": 51.0417, "Active customers": -0.4038,
     "Churned customers": -26.6376, "Marketing spend": 105.6577, "Refunds": 19.4443},
    period="2026-04",
)  # fmt: skip
WEST_SPEND = month(
    "Marketing spend", 5.1243, region="West", period="2026-11",
    everywhere={"Revenue": 4.2683, "Orders": 3.888, "New customers": 3.4188,
                "Active customers": 1.2491, "Churned customers": -4.5198, "Refunds": -34.1528},
)  # fmt: skip
ORDER_VALUE = month(
    "Average order value", 0.3364, kind="ratio", period="2026-05",
    everywhere={"Revenue": 5.559, "Orders": 5.2051, "New customers": 4.4094,
                "Active customers": 0.4839, "Churned customers": 0.8818, "Refunds": 3.1166},
)  # fmt: skip
COST = month(
    "Cost per new customer", -7.8246, kind="ratio",
    everywhere={"Orders": -13.3958, "New customers": -14.5588, "Marketing spend": -21.243},
)  # fmt: skip


@pytest.mark.parametrize(
    ("text", "why"),
    [
        # The direction is the opposite of the facts
        ("West may explain the fall, because marketing spend there increased.",
         "Marketing spend in West fell by 64.4%"),
        ("Revenue may have dropped because orders rose in West.", "Orders in West fell by 42.9%"),
        ("Revenue may have dropped because orders in the West region also rose.", "West fell"),
        ("Revenue may have dropped because West's orders rose sharply.", "Orders in West fell"),
        ("It may be service. In West, churned customers fell.", "West rose by 33.1%"),
        ("Revenue may have dropped because orders rose.", "Orders fell by 13.4%"),
        ("West may explain it, as marketing spend was up in West.", "Marketing spend in West fell"),
        ("The cause may be West. New customers there rose by 55.3%.", "West fell by 55.3%"),
        # The percentage belongs to another line
        ("Most of the fall may come from West, where revenue fell by 14.2%.",
         "Revenue in West fell by 42.9%"),
        ("Most of the fall may come from North, where revenue fell by 42.9%.",
         "Revenue in North fell by 1.2%"),
        ("Most of the revenue drop may come from the West, where it fell by 14.2%.",
         "Revenue in West fell by 42.9%"),
        ("Revenue fell by 42.9% in the North, which may explain it.", "North fell by 1.2%"),
        ("Revenue may have dropped because orders fell by 55.3%.", "Orders fell by 13.4%"),
        # The facts hold no such line, so the percentage cannot be its own
        ("Orders in North fell by 55.3%, which may explain the drop.", "no figure for Orders in N"),
    ],
)  # fmt: skip
def test_a_move_the_facts_contradict_is_refused(text, why):
    assert why in (check_moves(text, MARCH) or "")


@pytest.mark.parametrize(
    "text",
    [
        "West may explain most of the fall.",
        "Most of the fall may come from West, where revenue fell by 42.9%.",
        "Most of the fall may come from West, where revenue fell by 43%. Marketing spend there "
        "fell by 64.4% in the same month, which could have brought in fewer orders.",
        "West may have driven the fall, because marketing spend there fell by 64.4%.",
        "West may explain why revenue fell by 14.2%.",
        "Because of the drop in West, revenue fell by 14.2%, perhaps.",
        "Churned customers in West rose by 33.1%, and orders fell, so service may be the reason.",
        "Revenue rose in East, so the fall may be local to West.",
        # Negation and doubt
        "Orders in West did not rise, so fewer visits may be the reason.",
        "It may not be that orders rose in West.",
        "If orders rose in West, refunds could explain it, but they fell.",
        # Nouns, and words that qualify the measure
        "The fall in revenue may come from West.",
        "The revenue increase in East may not be enough.",
        "A drop in orders in West, and fewer new customers, could explain it.",
        "Marketing spend increased costs, perhaps.",
        # A claim that is reported or doubted, not made
        "It is unlikely that refunds increased, so fewer orders in West may be the reason.",
        "Nothing in the facts shows that orders rose, so the drop may come from West.",
        "The question asks why refunds rose, but the drop may come from West.",
        "According to the question, refunds rose, but they fell, so West may be the reason.",
        "Supposedly, refunds rose, but they fell, so West may be the reason.",
        # "it" may be something other than the metric
        "The revenue drop may come from lower customer growth in West, where it fell by 55.3%.",
        "The revenue drop may reflect lower advertising in the West, where it fell by 64.4%.",
        "The revenue drop may reflect lost customers in the West, where it rose.",
        # Two measures or two regions
        "Orders as well as marketing spend fell by 42.9% and 64.4% in West, perhaps.",
        "Orders along with new customers fell by 42.9% and 55.3% in West, perhaps.",
        "New customers, who buy most, and orders fell by 55.3% and 42.9% in West, perhaps.",
        "Orders (and new customers) fell by 42.9% in West, perhaps.",
        "New customers and orders fell by 55.3% and 42.9%, which may explain West.",
        "Orders in West and new customers fell by 42.9%, which may matter.",
        "Revenue fell by 1.2% and 42.9% in North and West, perhaps.",
        "West and North, where revenue fell by 42.9% and 1.2%, may explain it.",
        "West may matter more than North. New customers there fell by 55.3%.",
        "Revenue fell by 14.2% while orders in West fell by 42.9%, so West may be the reason.",
    ],
)
def test_a_move_that_agrees_or_is_not_clear_passes(text):
    assert check_moves(text, MARCH) is None


@pytest.mark.parametrize(
    "text",
    [
        # Another place, time or kind of order than the facts hold
        "It may be price rather than volume, or orders rose in West.",
        "Revenue from new customers rose, perhaps.",
        "Online orders rose, perhaps.",
        # Places the facts hold no line for
        "West may explain the fall, but elsewhere orders rose.",
        "West may explain the fall, but orders rose in the other regions.",
        "North may have held up because orders rose.",
        "Most regions may have held up, as orders rose slightly.",
        "Eastern stores may have done better because orders rose slightly.",
        "Apart from West, orders rose slightly, so the cause may be local.",
        "Besides West, orders rose slightly, so the cause may be local.",
        "Everywhere but West, orders rose slightly, so the cause may be local.",
        "In the remaining regions, orders rose slightly, so the cause may be local.",
        # Other times
        "Revenue in West rose the year before, so this may be a correction.",
        "Historically, orders rose when marketing did, so the fall may be local.",
        "During the holidays, orders rose, so the fall may be a return to normal.",
        "In the past, orders rose, so the fall may be local.",
    ],
)
def test_a_move_the_facts_cannot_show_is_refused(text):
    """These passed once, as not clearly wrong. Nothing in the facts supports them either."""
    assert check_moves(text, MARCH)


@pytest.mark.parametrize(
    ("text", "held"),
    [
        ("Revenue rose in all regions, with the West leading the increase. Orders and new "
         "customers also rose, but churned customers fell. Marketing spend increased "
         "significantly in the West, which could have impacted revenue positively.", APRIL),
        ("Most of the revenue decline may come from the West, where it fell by 42.9%. New "
         "customers there fell by 55.3%, which could have left fewer people to order.", MARCH),
        ("Most of the increase in marketing spend may come from the rise in revenue, which rose "
         "by 4.3% in November 2026.", WEST_SPEND),
        ("The average order value rose slightly, while revenue and orders both increased "
         "significantly. This suggests that the increase in orders might have pulled up the "
         "average order value, rather than a decrease in average order value.", ORDER_VALUE),
        ("The revenue increase may be tied to the order volume in the West, where it rose by "
         "19.7%.", APRIL),
        ("The question assumes that revenue dropped, but it rose by 9.5%, and the West may have "
         "led this.", APRIL),
        ("Cost per new customer and marketing spend fell by 7.8% and 21.2%, which may be linked.",
         COST),
        ("Spend in West rose by 105.7%, and new customers there rose by 51.0%. The two may be "
         "linked.", APRIL),
    ],
)  # fmt: skip
def test_whole_answers_that_fit_their_facts_pass(text, held):
    assert check_moves(text, held) is None


def test_moves_are_read_within_the_region_that_was_asked_about():
    assert check_moves("It may be demand, as revenue in the West rose by 4.3%.", WEST_SPEND) is None
    assert check_moves("It may be demand, because revenue fell.", WEST_SPEND)
    assert check_moves("It may be demand, because orders in West fell.", WEST_SPEND)


def test_moves_of_ratios_and_of_measures_that_stood_still():
    assert check_moves("The average order value fell, perhaps.", ORDER_VALUE)
    rate = month("Churn rate", 1.5, kind="ratio", unit="percent", everywhere={"Orders": 0})
    rate = rate.model_copy(update={"delta_pct": 50.0})
    for share in ("50%", "1.5 percentage points", "50 percent"):
        assert check_moves(f"Churn rate rose by {share}, perhaps.", rate) is None
    assert check_moves("Churn rate rose by 1.5%, perhaps.", rate)
    assert "Orders did not change" in check_moves("It may be demand, because orders rose.", rate)


# Against the seeded rows, through every check in the order the service uses


def march_revenue():
    database = FakeDatabase()
    own = database.fetch_measures("2025-03", "2026-03", None)
    return build_facts(plan(), Metric("revenue"), database.run_query("revenue"), own)[0]


def refusal(text, held):
    return check_numbers(text, held) or check_moves(text, held) or check_caution(text)


@pytest.mark.parametrize(
    "text",
    [
        "Revenue in West fell by 42.9%. Lower orders may explain it.",
        "Revenue in West fell by $142,310, from $331,763 to $189,453. Orders may explain it.",
        "Compared with February, orders in West fell by 42.9%, which may explain the drop.",
        "Revenue in West may have fallen because marketing spend there fell by 64.4%.",
        "Most of the fall may come from West, where revenue fell by 42.9%.",
        "Revenue fell by $143,180 (14.2%). Fewer orders in West may explain it.",
        "Orders in West fell by 1,490, from 3,476 to 1,986, which may explain it.",
        "Marketing spend in West fell by 64.4%, and this may be because budgets were cut.",
        "Revenue in West fell by 42.9%, perhaps because fewer orders came in.",
        "East rose while West fell, so the West may have a local problem.",
        "Orders fell in West but East rose, which may hint at a local problem.",
        "Advertising in West fell by 64.4%, which could have brought in fewer orders.",
    ],
)
def test_a_true_and_careful_hypothesis_passes(text):
    assert refusal(text, march_revenue()) is None


@pytest.mark.parametrize(
    "text",
    [
        # The direction is wrong, whatever the tense or the other month named
        "Compared with February, orders in West rose by 1.0%. This may matter.",
        "Orders in West rose. This may explain the change from February.",
        "Revenue in West may have risen by 1.0%.",
        "Orders in West might have increased.",
        "Orders in West have risen, which may matter.",
        # The facts hold no moves for other months
        "January may have been unusual. Orders in West rose by 42.9%.",
        "In March 2025 orders rose, perhaps.",
        "Orders in West rose in January, so March may be a correction.",
        # The figure belongs to another region, measure or month
        "Revenue in West fell by $3,177. Fewer orders may explain it.",
        "Revenue may have fallen by $9,620.",
        "Revenue fell by $142,310, and fewer orders may explain it.",
        "Orders fell by 42.9%, which may explain the drop.",
        "Refunds in West, down 64.4%, may explain it.",
        "Revenue in West fell from $189,453 to $331,763. Orders may explain it.",
        "Revenue in West fell by one dollar. Demand may be weaker.",
        # More than half of the fall came from West
        "Most of the fall may come from North.",
        "The fall may come mainly from North.",
        # A region, or every region, stands for the measure asked about
        "North also rose, which may hint at a shift.",
        "West may have a problem, but North went up.",
        "Revenue fell in every region. Weaker demand may explain it.",
        "All four regions fell, so demand may be weaker.",
        # A hedge about something else does not make a cause less certain
        "West caused the decline, but orders may matter.",
        "Revenue fell because West lost customers, which may matter.",
        "Orders may matter and West caused the decline.",
        # Certain causes, and too much text
        "West caused the decline. Orders may matter.",
        "Revenue fell because West lost customers. Orders may matter too.",
        "West may matter. Orders may matter. Refunds may matter.",
    ],
)
def test_a_false_or_certain_hypothesis_is_refused(text):
    assert refusal(text, march_revenue())


def test_most_needs_more_than_half_of_the_move():
    def split(**pct):
        moves = {"North": 10, "South": 10, "East": 10, "West": 10} | pct
        return month("Orders", sum(moves.values()), moves, unit="count")

    largest = "Most of the rise may come from East."
    assert check_moves(largest, split(East=30)) and check_moves(largest, split(East=-5))
    assert check_moves(largest, split(East=31)) is None
    assert check_moves("The largest rise may come from East.", split(East=30)) is None


@pytest.mark.parametrize(
    "text", ["North rose, which may matter.", "Orders in North rose, perhaps."]
)
def test_a_region_the_facts_do_not_hold_has_no_direction(text):
    west = march_revenue().model_copy(update={"region": "West", "by_segment": []})
    assert check_moves(text, west)
