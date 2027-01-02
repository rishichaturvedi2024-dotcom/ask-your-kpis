"""Makes backend/data/shop_monthly.csv, the real data set, from the public file it comes from.

The source is "Online Retail II": every order line of a British online gift shop. Download it from
https://www.kaggle.com/datasets/mashlyn/online-retail-ii-uci and run:

    uv run python -m db.shop path/to/the/download.zip

Only monthly totals go into the project: no customer number, order or product.
"""

import csv
import io
import re
import sys
import zipfile
from collections import defaultdict
from collections.abc import Iterable, Iterator
from decimal import Decimal
from pathlib import Path

OUTPUT = Path(__file__).parents[1] / "backend" / "data" / "shop_monthly.csv"
MEASURES = ("revenue", "orders", "active_customers", "refunds")
# December 2011 stops on the 9th, so November is the last whole month.
FIRST, LAST = "2010-01", "2011-11"

EUROPE = frozenset(
    "EIRE,Germany,France,Netherlands,Spain,Switzerland,Sweden,Denmark,Belgium,Norway,Portugal"
    ",Italy,Finland,Austria,Cyprus,Greece,Poland,Malta,Lithuania,Iceland,Channel Islands"
    ",Czech Republic,European Community".split(",")
)
_PRODUCT = re.compile(r"\d{5}")  # postage, fees and corrections have codes such as POST and M

Row = dict[str, str]


def region_of(country: str) -> str:
    if country == "United Kingdom":
        return "UK"
    return "Europe" if country in EUROPE else "Rest of World"


def monthly(lines: Iterable[Row]) -> list[dict[str, str | int | Decimal]]:
    """One row per month and region. Revenue is what was sold, before refunds are taken off."""
    sums: dict[tuple[str, str, str], Decimal] = defaultdict(Decimal)
    orders: dict[tuple[str, str], set[str]] = defaultdict(set)
    customers: dict[tuple[str, str], set[str]] = defaultdict(set)
    seen: set[tuple[str, ...]] = set()
    for line in lines:
        key = tuple(line.values())
        month, price = line["InvoiceDate"][:7], Decimal(line["Price"])
        if key in seen or not FIRST <= month <= LAST:
            continue
        seen.add(key)  # the two halves of the file share some lines
        if price <= 0 or not _PRODUCT.match(line["StockCode"]):
            continue
        place = (month, region_of(line["Country"]))
        amount = int(line["Quantity"]) * price
        if line["Invoice"].startswith("C"):
            sums[(*place, "refunds")] -= amount
        elif amount > 0:
            sums[(*place, "revenue")] += amount
            orders[place].add(line["Invoice"])
            if line["Customer ID"]:
                customers[place].add(line["Customer ID"])
    return [
        {
            "month": f"{month}-01",
            "region": region,
            "revenue": sums[month, region, "revenue"].quantize(Decimal("0.01")),
            "orders": len(orders[month, region]),
            "active_customers": len(customers[month, region]),
            "refunds": sums[month, region, "refunds"].quantize(Decimal("0.01")),
        }
        for month, region in sorted(orders)
    ]


def read_lines(source: Path) -> Iterator[Row]:
    with zipfile.ZipFile(source) as archive:
        (name,) = archive.namelist()
        with archive.open(name) as raw:
            yield from csv.DictReader(io.TextIOWrapper(raw, "utf-8-sig", errors="replace"))


if __name__ == "__main__":
    rows = monthly(read_lines(Path(sys.argv[1])))
    with OUTPUT.open("w", encoding="utf-8", newline="") as file:
        writer = csv.DictWriter(file, ("month", "region", *MEASURES), lineterminator="\n")
        writer.writeheader()
        writer.writerows(rows)
    print(f"{len(rows)} rows written")
