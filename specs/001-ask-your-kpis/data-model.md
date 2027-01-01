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

## Logins
| Login | Rights | Used by |
|---|---|---|
| `kpi_admin` | What seeding needs, on this database only | `db/seed.py` |
| `kpi_reader` | SELECT on `kpi_monthly` | The app and the MCP server |

## In memory only
- **Session counter:** session id to questions asked.
- **Pending follow-up:** id to question and checked plan. Used once, expires after 30 minutes, 200 at most.
