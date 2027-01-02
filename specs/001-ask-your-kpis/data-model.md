# Data model

## Table `kpi_monthly`
Primary key `(month, region)`. Every column is NOT NULL. 96 rows: 2025-01 to 2026-12, four regions.

| Column | Type | Meaning | Adds up across regions |
|---|---|---|---|
| month | DATE | First day of the month | |
| region | VARCHAR(20) | North, South, East, West | |
| revenue | DECIMAL(12,2) | Sales in US dollars | yes |
| orders | INT | Orders placed | yes |
| new_customers | INT | Customers who joined | yes |
| active_customers | INT | Customers active at month end | yes, within one month only |
| churned_customers | INT | Customers who left | yes |
| marketing_spend | DECIMAL(12,2) | US dollars | yes |
| refunds | DECIMAL(12,2) | US dollars | yes |

**Planted story:** in March 2026 revenue falls against February, mostly in West, in the month West's marketing spend was cut.

## Table `kpi_monthly` of the real shop
The same table name in a second database, which lives in memory and is read-only. `backend/data/shop_monthly.csv` fills it: 23 months (2010-01 to 2011-11) in 3 regions, 69 rows.

| Column | Meaning |
|---|---|
| month | First day of the month |
| region | UK, Europe (with Ireland), Rest of World (with orders that name no country) |
| revenue | Sales in British pounds, before refunds |
| orders | Invoices with at least one sale |
| active_customers | Customers who ordered that month. Orders without a customer number are not counted, so averages per customer are refused |
| refunds | Value of cancelled lines in British pounds, in the month they were cancelled |

**Source:** [Online Retail II](https://archive.ics.uci.edu/dataset/502/online+retail+ii) by Daqing Chen, UCI Machine Learning Repository, CC BY 4.0, [10.24432/C5CG6D](https://doi.org/10.24432/C5CG6D), downloaded from [Kaggle](https://www.kaggle.com/datasets/mashlyn/online-retail-ii-uci).

**What `db/shop.py` does to its 1,067,371 lines:** drops lines that appear twice, leaves out postage, fees and corrections (codes that do not start with five digits) and lines without a price, and stops at November 2011, because December ends on the 9th. December 2009 is in the file but not in the table, which starts with a whole year.

**Worth knowing:** in January 2011 one cancelled order of about £77,000 makes up most of the refunds.

## Logins
| Login | Rights | Used by |
|---|---|---|
| `kpi_admin` | What seeding needs, on this database only | `db/seed.py` |
| `kpi_reader` | SELECT on `kpi_monthly` | The app and the MCP server |

## In memory only
- **Session counter:** session id to questions asked.
- **Pending follow-up:** id to question and checked plan. Used once, expires after 30 minutes, 200 at most.
