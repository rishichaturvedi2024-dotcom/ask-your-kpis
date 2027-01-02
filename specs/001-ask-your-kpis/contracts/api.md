# Contracts (frozen)

Change this file first, then the code. Periods are `YYYY-MM` strings. Numbers are JSON numbers.

## Between the app and the model
```text
LLMClient.complete_json(system: str, user: str, schema: type[BaseModel], max_tokens: int)
  -> tuple[BaseModel, Usage]
Usage      { prompt_tokens: int, completion_tokens: int }

SqlPlan    { status: "answer" | "not_covered",
             reason: str | null,               # set when not_covered
             metric: str,                      # plain label, e.g. "Revenue"
             kind: "sum" | "ratio",
             unit: "currency" | "count" | "percent",
             region: "North" | "South" | "East" | "West" | null,   # shop: "UK" | "Europe" | "Rest of World"
             focus_period: str, baseline_period: str,
             sql: str }
HypothesisDraft { text: str, confidence: "low" | "medium", followup_question: str | null }
```
**SQL result columns:** `period` (`YYYY-MM`), `segment` (region name or `All`), `value`.
It should return the 13 months ending at the focus month where they exist, and must include both compared months.
`sum` may return one row per region. `ratio` must return only `All`.

## Between the app and the browser
```text
POST /api/ask                 { question, session_id, data? }  -> Answer
POST /api/followups/{id}/run  { session_id, data? }            -> Answer
GET  /api/health?data=sample                                   -> Health
data: "sample" | "shop"                # the made-up company (default), or the real shop

Answer {
  kind: "answer" | "not_covered",
  question: str,
  message: str | null,                 # not_covered: why, and what the table holds
  facts: Facts | null,
  rows: [{ period, segment, value }],
  sql: str | null,
  hypothesis: { text, confidence } | null,
  followup: { id, question, sql } | null,
  usage: Usage
}
Facts {
  metric, unit, kind, region,
  currency: "$" | "£",                 # the sign for unit "currency"
  focus:    { period, value },
  baseline: { period, value },
  delta: number,
  delta_pct: number | null,            # percent, null when the baseline is 0
  by_segment: [{ segment, focus, baseline, delta, delta_pct }],   # largest move first
  drivers:    [{ metric, unit, segment, focus, baseline, delta, delta_pct }],
  trend:      [{ period, value }]      # totals, oldest first
}
Health { db: "ok" | "down", model: "ok" | "down" | "not_configured",
         model_name: str,
         writer: "model" | "rules",        # rules: the online demo, which has no model
         months_covered: { from, to } | null }
```
`metric` and `unit` are worked out by code from the SQL, never taken from the model. Both compared values must match our own query for the same column.

`drivers` covers the other measures for the whole scope (`segment: "All"`), plus the region that moved most.

## Errors
Body: `{ code, message, question }`. `message` is ready to show and holds no internal detail. `question` is null when it is not known.

An unexpected server error is sent as `bad_model_output`. An unknown address, a wrong method or a host name other than localhost (not checked in the online copy) is sent as `invalid_question` with its own HTTP status.

| code | HTTP | When |
|---|---|---|
| invalid_question | 422 | Empty or over 500 characters. A body over 16,000 bytes gets 413 |
| unsafe_sql | 422 | The guard refused the query twice |
| bad_model_output | 502 | Invalid output twice |
| model_down | 503 | Cannot reach the model, or it timed out |
| not_configured | 503 | No model configured, or the model is not installed |
| rate_limited | 429 | The provider said to slow down |
| session_limit | 429 | This session used its questions |
| db_down | 503 | Cannot reach MySQL, or the query timed out |
| followup_gone | 410 | Already run, expired or unknown |
