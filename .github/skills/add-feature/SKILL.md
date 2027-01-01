---
name: add-feature
description: Add or change a feature in Ask Your KPIs test-first, from its requirement in prd.md through to the README. Use when asked to implement an FR, a screen state, an endpoint or any new behaviour in this repo.
---

# Add a feature

1. **Read the spec.** Find the requirement in `prd.md` (FR-1 to FR-13, the happy path and the
   acceptance walkthrough). Name it. If it is under "Out of scope" or "Later", stop and ask.
2. **Write the test first** in `tests/`. Run `uv run pytest` and see it fail for the expected
   reason. Use a fake `LLMClient`: tests never call a real model. Mark tests that need a real
   server with `@pytest.mark.mysql`.
3. **Implement behind the interface** in `backend/` (UI in `frontend/`).
   - The model is reached only through `LLMClient`.
   - Code calculates the numbers; the model only plans the SELECT and words the hypothesis.
   - SQL passes the single-SELECT check on `kpi_monthly` and runs as `kpi_reader`.
4. **Run the suite:** `uv run pytest` and `uv run ruff check .`. For UI changes, also run
   `npm test` and `npm run build` in `frontend/`. Fix failures; do not skip tests.
5. **Update the README:** what the feature does, how to try it, any new setting. Add new
   settings to `.env.example` with an empty value or a placeholder.
