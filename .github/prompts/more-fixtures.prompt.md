---
agent: agent
description: Add more test fixtures for SQL refusal, model replies and KPI calculations.
---

Add test fixtures under `tests/`, following the style of the existing tests. Read `prd.md`
first and look at what is already covered so nothing is duplicated.

- SQL that must be refused: stacked statements, comments, mixed case, other tables,
  `INTO OUTFILE`, `FOR UPDATE`, unions and subqueries that reach other tables.
- Model replies: valid plan, not covered, malformed JSON, missing fields, and a hypothesis
  that cites a number absent from the facts.
- Calculations: zero baseline, negative change, missing month, single region.
- Questions: empty, exactly 500 characters, 501 characters.

Use synthetic data only (2025-01 to 2026-12, 4 regions), no real secrets and no live model.
Run `uv run pytest` and report any fixture that exposes a bug instead of changing the
expectation to hide it.
