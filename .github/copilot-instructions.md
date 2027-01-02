# Ask Your KPIs

A manager asks why a metric moved; the model writes one SELECT; code calculates the number,
the comparison and the regional split; the model adds a labelled hypothesis. Spec: `prd.md`.
Principles: `.specify/memory/constitution.md`, which outranks this file.

## Stack
- Python 3.12+, FastAPI, pydantic, sqlglot, PyMySQL, MySQL 8.4
- React, TypeScript, Vite
- Default model: Ollama `qwen2.5-coder:7b` through an OpenAI-compatible endpoint

## Layout
- `backend/` API, SQL checks, calculations, model access
- `frontend/` React app
- `db/` bootstrap and seed scripts (synthetic data, fixed seed). `db/shop.py` made the real data set, `backend/data/shop_monthly.csv`
- `tests/` pytest suite

## Rules
- Call the model only through the `LLMClient` interface. No direct SDK or HTTP calls elsewhere.
- Code calculates every number. The model never does arithmetic that reaches the screen.
- SQL is a single SELECT on `kpi_monthly`, with a row limit and a timeout, run as `kpi_reader`.
- Logs hold token counts, timings and error codes. Never question text, keys or passwords.
- Lines are at most 100 characters.

## Commands
- Tests: `uv run pytest`
- Lint: `uv run ruff check .`
- Hook checks: `python .github/hooks/scripts/selftest.py`

## Never
- Never write a key or password into a file, or read, print or commit `.env`.
- Never weaken, disable or bypass `.github/hooks/**`, `.vscode/settings.json` or the SQL checks.
- Never grant `kpi_reader` more than SELECT on `kpi_monthly`, or run the app as root or admin.
- Never delete or skip a test to make the suite pass.
- Never force-push, `git reset --hard`, DROP or TRUNCATE.
