# PRD: Ask Your KPIs

**Ask Your KPIs helps a business manager find out why a metric moved. They type a question in plain English, the model writes one SELECT query, and they get a number, a comparison and the model's hypothesis marked as a hypothesis. It is done when "Why did revenue drop in March?" returns all three on screen.**

## Problem
Managers see a number move on a monthly report and have to wait for an analyst to find out why. General chatbots answer at once, but they invent numbers.

## User
One kind of user: a manager who knows the business and does not write SQL. Nobody logs in.

## Happy path
1. The manager asks "Why did revenue drop in March?"
2. The model turns the question into one SELECT. The app checks it and runs it with a read-only login.
3. Code calculates the number, the comparison and the split by region.
4. The model writes a hypothesis from those facts. The screen labels it "Hypothesis".
5. The model proposes one follow-up query. It runs only if the manager clicks.

## Functional requirements
- **FR-1** Accept a plain-English question of up to 500 characters.
- **FR-2** Turn the question into a structured plan containing one SELECT on `kpi_monthly`.
- **FR-3** Refuse any SQL that is not a single SELECT on `kpi_monthly`. Apply a row limit and a timeout.
- **FR-4** Run SQL only as `kpi_reader`, which holds SELECT on that one table.
- **FR-5** Show the focus value, the baseline value, the change and the percentage change. Code calculates all four.
- **FR-6** Show the split by region when the query returns one.
- **FR-7** Show a hypothesis, visibly labelled, that cites no number missing from the facts.
- **FR-8** Propose at most one follow-up query, show its SQL, and run it only after a click.
- **FR-9** Show the SQL behind every answer.
- **FR-10** Say "not covered" when the table cannot answer the question.
- **FR-11** Give separate messages for: model down, rate limited, no model configured, database down. Keep the user's text each time.
- **FR-12** Cap tokens per model call and requests per session. Log token counts per call.
- **FR-13** State in the UI that a model wrote the query and the hypothesis.
- **FR-14** Let the user switch between two data sets: the made-up company, which is the default, and a real shop. Say which one is in use, and never show an answer from one under the other.

## Out of scope
Login, roles, single sign-on, multi-tenancy, uploading your own data, more than one table, saved history, scheduled reports, forecasting, mobile apps, cloud hosting.

## Operations and data
- **Made-up data (default):** synthetic, from a fixed-seed generator. 24 months (2025-01 to 2026-12), 4 regions, 7 measures.
- **Real data:** monthly totals of a British online gift shop, made from the public data set "Online Retail II". 23 months (2010-01 to 2011-11), 3 regions, 4 measures, in pounds. It holds no customer, order or product. The totals ship with the app and are read from a read-only copy in memory, so `kpi_reader` keeps its one right on one table.
- **Retention:** questions and answers are not stored. Pending follow-ups live in memory and are lost on restart.
- **Audit history, backup, admin roles:** none. The table can be regenerated with one command.
- **Logs:** token counts, timings and error codes. Never question text, keys or passwords.
- **Hosting:** local machine only.

## Stack
FastAPI, pydantic, sqlglot, PyMySQL, MySQL 8.4, React, TypeScript, Vite. The model sits behind one `LLMClient` interface with one OpenAI-compatible implementation. The default is Ollama running `qwen2.5-coder:7b` locally.

## Acceptance walkthrough (three minutes)
1. Open the app. The empty state shows which months are covered and three example questions.
2. Ask "Why did revenue drop in March?" See the number, the comparison and the split by region.
3. Point out the hypothesis label, then open the SQL.
4. Click the proposed follow-up and see its result.
5. Ask "What is our share price?" and see "not covered".
6. Stop the model, ask again, and see a clear message with the question still in the box.

## Later
Charts over longer ranges, CSV export, several tables, saved questions.
