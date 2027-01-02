# Product

<!-- impeccable:product-schema 1 -->

## Platform

web

## Stack
React, TypeScript and Vite for the interface. FastAPI and MySQL behind it.

## Users
A business manager who knows the business, does not write SQL, and has just seen a number move on a monthly report. They want to know why before their next meeting.

## Product Purpose
Ask a question about a monthly KPI table in plain English and get a number, a comparison and a hypothesis. Success means the manager can repeat the number with confidence and knows that the explanation is a guess.

## Positioning
The model writes the query and the hypothesis. Code calculates every number. A hypothesis that cites a number missing from the facts is rejected before anyone sees it.

## Operating Context
One question at a time, on a laptop, often minutes before a meeting or during one on a shared screen. The demo runs in three minutes.

## Capabilities and Constraints
- One table, `kpi_monthly`: 24 months (2025-01 to 2026-12), four regions (North, South, East, West).
- A switch at the top of the side panel changes to the real shop: 23 months (2010-01 to 2011-11), three regions (UK, Europe, Rest of World), four measures, in pounds.
- Every answer shows the focus value, the baseline value, the change, the percentage change and the SQL. It shows a split by region when the query returns one.
- The hypothesis is always labelled as a hypothesis, with low or medium confidence.
- At most one follow-up query is proposed. Its SQL is visible and it runs only after a click.
- States to design: empty, loading, answer, not covered, model down, rate limited, not configured, session limit, unsafe SQL, bad model output, database down. The user's question stays in the box in every error state.
- A local model can take many seconds to answer, so loading is a state people will look at.
- No login, no saved history, no file upload.

## Brand Commitments
The name is "Ask Your KPIs". No logo or other brand assets exist.

## Evidence on Hand
Two data sets, and the interface always says which one is in use: a made-up company (the default) and the monthly totals of a real British gift shop, from the public data set Online Retail II (CC BY 4.0), credited on screen. There are no customers, testimonials or benchmarks. Do not invent any.

## Product Principles
1. The number comes first, the explanation second.
2. A guess must never look like a fact.
3. Nothing runs without the user knowing.
4. Show the working: the SQL is always one step away.
5. A failure says what happened and keeps what the user typed.

## Accessibility & Inclusion
WCAG 2.1 AA. A rise or fall is never shown by colour alone.
