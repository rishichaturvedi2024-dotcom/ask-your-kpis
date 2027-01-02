"""The data sets the app can answer from, and the one in use for the current request.

Both fill a table of the same name, each in its own database, so the SQL checks are the same. What
differs is here: the regions, the measures, the currency and the words people use for the regions.
"""

import csv
import re
from collections.abc import Iterator
from contextlib import contextmanager
from contextvars import ContextVar
from dataclasses import dataclass
from datetime import date
from decimal import Decimal
from functools import cache
from pathlib import Path
from typing import NamedTuple

from backend.contracts import (
    MEASURES,
    REGIONS,
    Currency,
    DataName,
    ShopPlan,
    SqlPlan,
    Unit,
)


@dataclass(frozen=True)
class Dataset:
    name: DataName
    regions: tuple[str, ...]
    columns: tuple[str, ...]  # the measures it holds
    currency: Currency
    money: str  # "dollars"
    holds: str
    planner: str  # the prompts
    explainer: str
    plan: type[SqlPlan]  # what the model fills in
    counts_every_customer: bool = True
    # Other words for its regions, and places it holds only as a part of one.
    aliases: tuple[tuple[re.Pattern[str], str], ...] = ()
    parts: re.Pattern[str] | None = None

    @property
    def measures(self) -> dict[str, tuple[str, Unit]]:
        return {column: MEASURES[column] for column in self.columns}

    def with_its_names(self, question: str) -> str:
        """The question with "Britain" as "UK": one name for each region."""
        for pattern, name in self.aliases:
            question = pattern.sub(name, question)
        return question

    def listed(self, last: str = "and") -> str:
        return f"{', '.join(self.regions[:-1])} {last} {self.regions[-1]}"


SAMPLE = Dataset(
    name="sample",
    regions=REGIONS,
    columns=tuple(MEASURES),
    currency="$",
    money="dollars",
    holds="The table holds monthly revenue, orders, new, active and churned customers, marketing "
    "spend and refunds, by region",
    planner="planner.md",
    explainer="hypothesis.md",
    plan=SqlPlan,
)

SHOP = Dataset(
    name="shop",
    regions=("UK", "Europe", "Rest of World"),
    columns=("revenue", "orders", "active_customers", "refunds"),
    currency="£",
    money="pounds",
    holds="The table holds monthly revenue, orders, active customers and refunds, by region",
    planner="planner-shop.md",
    explainer="hypothesis-shop.md",
    plan=ShopPlan,
    counts_every_customer=False,  # some orders carry no customer number
    aliases=(
        (re.compile(r"\brest of (?:the )?world\b", re.I), "Rest of World"),
        (
            re.compile(
                r"\b(?:the )?(?:United Kingdom|Great Britain|Britain|British|U\.K\.(?!\w)|GB)"
                r"(?!\w)",
                re.I,
            ),
            "UK",
        ),
        (re.compile(r"\buk\b", re.I), "UK"),
        (re.compile(r"\b(?:mainland |continental )?europe(?:an)?\b", re.I), "Europe"),
    ),
    parts=re.compile(
        r"\b(?:(?-i:US)|[NSEW] (?=region|area|side)|(?:north|south|east|west)(?:ern)?"
        r"|abroad|overseas|international(?:ly)?|domestic"
        r"|exports?|foreign|england|english|scotland|scottish|wales|welsh|northern ireland|london"
        r"|ireland|irish|eire|german[ys]?|france|french|netherlands|holland|dutch|spain|spanish"
        r"|switzerland|swiss|sweden|swedish|denmark|danish|belgium|belgian|norway|norwegian"
        r"|portugal|portuguese|ital(?:y|ian)|finland|finnish|austrian?|cyprus|greece|greek|poland"
        r"|polish|malta|lithuania|iceland|channel islands|czech(?: republic)?|australian?|japan"
        r"(?:ese)?|hong kong|singapore|israel|emirates|uae|usa|u\.s\.a?|united states|america(?:n)?"
        r"|canad(?:a|ian)|brazil|bahrain|saudi arabia|lebanon|south africa|asian?|africa|india)\b",
        re.I,
    ),
)

DATASETS: dict[DataName, Dataset] = {one.name: one for one in (SAMPLE, SHOP)}

_IN_USE: ContextVar[Dataset] = ContextVar("data set", default=SAMPLE)


def current() -> Dataset:
    return _IN_USE.get()


@contextmanager
def using(dataset: Dataset) -> Iterator[None]:
    """Answer from this data set. Requests run side by side, and each keeps its own choice."""
    token = _IN_USE.set(dataset)
    try:
        yield
    finally:
        _IN_USE.reset(token)


def region_pattern() -> re.Pattern[str]:
    """A region of the data set in use: "West", "western"."""
    return _region_pattern(current().regions)


@cache
def _region_pattern(regions: tuple[str, ...]) -> re.Pattern[str]:
    return re.compile(rf"\b({'|'.join(regions)})(?:ern)?\b", re.IGNORECASE)


_WRITTEN = {name.lower(): name for one in DATASETS.values() for name in one.regions}


def written(region: str) -> str:
    """The region's name as the table writes it."""
    return _WRITTEN[region.lower()]


def spoken(region: str) -> str:
    """The region as it stands in a sentence: "in West", "in the UK"."""
    return f"the {region}" if region in ("UK", "Rest of World") else region


class ShopRow(NamedTuple):
    month: date
    region: str
    revenue: Decimal
    orders: int
    active_customers: int
    refunds: Decimal


def shop_rows() -> list[ShopRow]:
    """The real shop's monthly totals. db/shop.py made the file."""
    path = Path(__file__).parent / "data" / "shop_monthly.csv"
    with path.open(encoding="utf-8", newline="") as file:
        return [
            ShopRow(
                date.fromisoformat(line["month"]),
                line["region"],
                Decimal(line["revenue"]),
                int(line["orders"]),
                int(line["active_customers"]),
                Decimal(line["refunds"]),
            )
            for line in csv.DictReader(file)
        ]
