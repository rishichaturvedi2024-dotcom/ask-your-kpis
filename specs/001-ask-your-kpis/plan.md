# Implementation Plan: Ask Your KPIs

**Branch**: `001-ask-your-kpis` | **Date**: 2027-01-01 | **Spec**: [spec.md](./spec.md)

## Summary
A question goes to the model, which returns a structured plan with one SELECT. Code checks the SQL, runs it read-only and calculates the facts. The model then writes a hypothesis from those facts, and code checks its numbers.

## Technical Context
**Language/Version**: Python 3.12+, TypeScript 5
**Primary Dependencies**: FastAPI, pydantic, sqlglot, PyMySQL, openai SDK; React, Vite
**Storage**: MySQL 8.4, one table
**Testing**: pytest with a fake `LLMClient`; Vitest and Testing Library
**Target Platform**: Local machine, current browsers
**Project Type**: Web application
**Performance Goals**: Everything except the model under 500 ms
**Constraints**: Tests run offline; 700 tokens per model call; query timeout 3 s; 200 rows at most
**Scale/Scope**: One user, 96 rows, one screen

## Constitution Check
| Principle | How the design meets it |
|---|---|
| I. Numbers come from code | `facts.py` calculates; `hypothesis.py` rejects unknown numbers |
| II. Model SQL is untrusted | `sql_guard.py`, then `kpi_reader`, a read-only transaction, timeout and row cap |
| III. Secrets on the server | `settings.py` only; errors carry codes, not details |
| IV. Tests gate every task | Each task in `tasks.md` names its test |
| V. One door to the model | `llm.py` holds `LLMClient` and its one implementation |
| VI. PRD is the scope | No login, history or upload |

## Request flow
1. Validate the question and the session limit. `intent` reads the months and the region the question names. It turns away
   what the app cannot answer as "not covered", before any model call: a day, week, quarter, year or run of months, two
   regions, a ranking, or a month outside the data.
2. **Plan** (model call 1): question to `SqlPlan`.
3. `sql_guard` parses and bounds the SQL. The plan must also be for the months, region and measure the question names,
   on the retry too. If it is not, there is no answer.
4. `database` runs it as `kpi_reader`.
5. `facts` checks every row against a fixed query written by us, for every month of the trend. The figures shown, the
   trend and `drivers` all come from that fixed query, so rounding or a skipped month in the model's SQL cannot reach them.
6. **Explain** (model call 2): facts to hypothesis text and one follow-up question.
7. `hypothesis` checks every number against the facts for the region and measure its sentence names, and the direction of
   plain statements. "Most of" needs more than half of the move.
8. **Plan the follow-up** (model call 3) through the same question check and steps 2 and 3 only. It must be about another
   measure. Store it and return its id and SQL. If any part of this step fails, the answer is returned without a follow-up.

A plan that fails validation, the guard or the facts check is retried once with the reason. A hypothesis that fails is retried once; if it fails again, the facts are still shown with `hypothesis: null`.

## Project Structure
```text
backend/
├── main.py            # routes, error mapping, serves frontend/dist when built
├── settings.py        # the only reader of .env
├── contracts.py       # pydantic models from contracts/api.md
├── errors.py          # AppError and its codes
├── llm.py             # LLMClient, OpenAI-compatible implementation
├── sql_guard.py
├── database.py
├── metric.py          # reads the measure and its label from the SQL
├── facts.py
├── hypothesis.py      # number check
├── intent.py          # reads months and region from the question
├── periods.py         # spots questions about anything but single months
├── spelling.py        # puts right one slip in a month, region or measure, or asks
├── refusals.py        # spots a refusal by the model that is not true
├── memory.py          # session counter, pending follow-ups
├── service.py         # the flow above
└── prompts/           # planner.md, hypothesis.md (versioned)
db/                    # schema, generator, bootstrap, seed
frontend/              # React + TypeScript + Vite
tests/
├── db/  ├── backend/  ├── adversarial/  └── accuracy/   # questions with known answers, for the real model
```

**Structure Decision**: a flat `backend` package, because the whole service is about a dozen small modules.
