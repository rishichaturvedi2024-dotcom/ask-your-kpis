# Ask Your KPIs Constitution

## Core Principles

### I. Numbers come from code
Every number on screen is calculated by code from query results. The model may explain numbers; it may not produce them. A hypothesis that cites a number missing from the facts is rejected.

### II. Model SQL is untrusted input
Generated SQL runs only if it parses as one SELECT on `kpi_monthly`. It runs with a row limit, a timeout, and a login that can only SELECT from that table. A follow-up query never runs without a click.

### III. Secrets stay on the server
Secrets live in `.env` and are read by one settings module. They never reach logs, error messages or the browser.

### IV. Tests gate every task
Every task adds or updates a test. The model is mocked in tests, which run offline in under a minute. A failing gate blocks the next task. A test is never weakened to make it pass.

### V. One door to the model
All model calls go through `LLMClient`, which has one implementation. Each call has a token cap, validated output, one retry, and then a clear failure.

### VI. The PRD is the scope
Nothing is built that `prd.md` does not ask for. Data is synthetic, with one exception named in `prd.md`: the monthly totals of a public data set, kept apart from the made-up data and credited on screen. No row about a person, an order or a product enters the project. Question text and personal data are never logged.

## Governance
This file outranks other project documents. An amendment needs a commit that says what changed and why, and a version bump. Reviews check changes against all six principles.

**Version**: 1.1.0 | **Ratified**: 2027-01-01 | **Last Amended**: 2027-01-02
