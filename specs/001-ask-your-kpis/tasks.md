# Tasks: Ask Your KPIs

**Input**: [spec.md](./spec.md), [plan.md](./plan.md), [data-model.md](./data-model.md), [contracts/api.md](./contracts/api.md)
`[P]` can run in parallel. Every task names its test.

## Phase 1: Foundation
- [x] T001 [P] Schema, generator, bootstrap and seed in `db/`. Test: `tests/db/test_generate.py`, `tests/db/test_access.py`
- [x] T002 [P] Four Copilot hooks in `.github/hooks/`. Test: `.github/hooks/scripts/selftest.py`
- [x] T003 [P] Copilot instructions, prompts, Skill, MCP config and CI. Test: every config file parses; the self-test passes

**Checkpoint**: `kpi_reader` cannot write, and every hook blocks what it should.

## Phase 2: User Story 1, why a number moved (P1)
- [x] T004 [US1] `backend/contracts.py`, `errors.py`, `settings.py`. Test: `tests/backend/test_contracts.py`
- [x] T005 [P] [US1] `backend/llm.py`: client, one retry, failures mapped to codes, token logging. Test: `tests/backend/test_llm.py`
- [x] T006 [P] [US1] `backend/facts.py`: comparison, split, drivers, trend, zero baseline, ratios. Test: `tests/backend/test_facts.py`
- [x] T007 [US1] `backend/hypothesis.py`: reject numbers missing from the facts. Test: `tests/backend/test_hypothesis.py`
- [x] T008 [US1] `backend/prompts/`, `service.py`, `main.py`. Test: `tests/backend/test_api.py`
- [x] T009 [US1] Interface: ask, loading, answer, hypothesis label, SQL. Test: `frontend/src/**/*.test.tsx`

## Phase 3: User Story 2, nothing unsafe (P2)
- [x] T010 [US2] `backend/sql_guard.py`. Test: `tests/backend/test_sql_guard.py`
- [x] T011 [US2] `backend/database.py`: read-only transaction, timeout, row cap. Test: `tests/backend/test_database.py`
- [x] T012 [US2] Interface: not covered and every error state, question kept. Test: `frontend/src/**/*.test.tsx`
- [x] T013 [US2] Session limit and question length. Test: `tests/backend/test_api.py`

## Phase 4: User Story 3, the next step (P3)
- [x] T014 [US3] Pending follow-ups: single use, expiry, size cap. Test: `tests/backend/test_followups.py`
- [x] T015 [US3] Interface: proposed follow-up, its SQL, run on click. Test: `frontend/src/**/*.test.tsx`

## Phase 5: Verify and ship
- [x] T016 Hostile SQL and prompt-injection set. Test: `tests/adversarial/`
- [x] T017 Ten fixed questions against the real model. Test: `tests/adversarial/live_questions.py`, run by hand
- [x] T018 Design audit and polish. Test: impeccable detector, screenshots at two widths
- [x] T019 [P] README, demo script, ELI5 guide. Test: fresh clone run from the README

## Dependencies
T001 comes before the live checks in T011 and T017. T004 comes before T005 to T008. T010 and T011 come before T008 can run against real data. T009 needs only the contract, so the interface and the backend can be built in parallel.
