---
agent: ask
description: Review the current changes against this project's non-negotiable rules.
---

Review the current changes (or the files I attach) against the six principles in
`.specify/memory/constitution.md`, then `.github/copilot-instructions.md` and `prd.md`. Do not edit anything.

Check each rule and answer pass, fail or not applicable, with file and line:

1. Only a single SELECT on `kpi_monthly` can run, with a row limit and a timeout (FR-3).
2. SQL runs only as `kpi_reader` (FR-4).
3. Code calculates the focus value, baseline, change and percentage (FR-5).
4. The hypothesis is labelled and cites no number missing from the facts (FR-7).
5. A follow-up runs only after a click (FR-8).
6. Token and request limits hold (FR-12).
7. The model is called only through `LLMClient`.
8. No secrets in files; no question text, keys or passwords in logs.
9. Each behaviour change has a test.

Name the constitution principle each failure breaks. Finish with the failures in order of severity and the smallest fix for each.
