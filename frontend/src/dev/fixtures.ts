// Shaped like specs/001-ask-your-kpis/contracts/api.md. Figures come from the seeded table.
import type { Answer, Driver, Facts, Health, Movement, Problem, Unit } from "../types";

const move = (segment: string, focus: number, baseline: number): Movement => ({
  segment,
  focus,
  baseline,
  delta: focus - baseline,
  delta_pct: baseline === 0 ? null : ((focus - baseline) / Math.abs(baseline)) * 100,
});

const driver = (
  metric: string,
  unit: Unit,
  segment: string,
  focus: number,
  baseline: number,
): Driver => ({ metric, unit, ...move(segment, focus, baseline) });

function makeFacts(
  given: Pick<Facts, "metric" | "unit" | "kind" | "trend"> & Partial<Facts>,
  baselineIndex = given.trend.length - 2,
): Facts {
  const focus = given.trend.at(-1)!;
  const baseline = given.trend[baselineIndex] ?? { period: "2026-02", value: focus.value };
  const { delta, delta_pct } = move("All", focus.value, baseline.value);
  return { currency: "$", region: null, focus, baseline, delta, delta_pct, by_segment: [], drivers: [], ...given };
}

const months = (from: string, values: number[]) =>
  values.map((value, i) => {
    const at = Number(from.slice(0, 4)) * 12 + Number(from.slice(5)) - 1 + i;
    return { period: `${Math.floor(at / 12)}-${String((at % 12) + 1).padStart(2, "0")}`, value };
  });

const DRIVERS: Driver[] = [
  driver("Orders", "count", "All", 9620, 11108),
  driver("New customers", "count", "All", 581, 680),
  driver("Active customers", "count", "All", 18738, 18773),
  driver("Churned customers", "count", "All", 616, 550),
  driver("Marketing spend", "currency", "All", 70352.51, 89328.55),
  driver("Refunds", "currency", "All", 18309.39, 20618.83),
  driver("Orders", "count", "West", 1986, 3476),
  driver("New customers", "count", "West", 96, 215),
  driver("Active customers", "count", "West", 5696, 5829),
  driver("Churned customers", "count", "West", 229, 172),
  driver("Marketing spend", "currency", "West", 10375.44, 29179.53),
  driver("Refunds", "currency", "West", 4647.22, 5097.48),
];

const REVENUE = [
  976858.78, 973704.58, 998831.15, 998633.17, 989299.47, 1000296.14, 1036080.56, 1073316.59,
  1114202.34, 1164717.52, 1002118.58, 1007063.9, 863884.29,
];

const SQL =
  "SELECT DATE_FORMAT(month, '%Y-%m') AS period, region AS segment, SUM(revenue) AS value FROM kpi_monthly WHERE month BETWEEN '2025-03-01' AND '2026-03-01' GROUP BY period, region ORDER BY period LIMIT 200";

const BASE = { message: null, rows: [], usage: { prompt_tokens: 1900, completion_tokens: 260 } };

export const answer: Answer = {
  ...BASE,
  kind: "answer",
  question: "Why did revenue drop in March?",
  facts: makeFacts({
    metric: "Revenue",
    unit: "currency",
    kind: "sum",
    trend: months("2025-03", REVENUE),
    by_segment: [
      move("West", 189453.21, 331762.76),
      move("North", 253203.97, 256380.83),
      move("East", 204400.41, 202289.7),
      move("South", 216826.7, 216630.61),
    ],
    drivers: DRIVERS,
  }),
  sql: SQL,
  hypothesis: {
    text: "Most of the fall may come from West, where revenue fell by 42.9%. Marketing spend there fell by 64.4% in the same month, which could have brought in fewer orders.",
    confidence: "medium",
  },
  followup: {
    id: "f1",
    question: "How did marketing spend change in West in April 2026?",
    sql: "SELECT DATE_FORMAT(month, '%Y-%m') AS period, region AS segment, SUM(marketing_spend) AS value FROM kpi_monthly WHERE month BETWEEN '2025-04-01' AND '2026-04-01' AND region = 'West' GROUP BY period, region ORDER BY period LIMIT 200",
  },
};

export const followupAnswer: Answer = {
  ...BASE,
  kind: "answer",
  question: answer.followup!.question,
  facts: makeFacts({
    metric: "Marketing spend",
    unit: "currency",
    kind: "sum",
    region: "West",
    trend: months("2025-12", [33103.4, 28854.12, 29179.53, 10375.44, 21337.89]),
    by_segment: [move("West", 21337.89, 10375.44)],
    drivers: [
      driver("Revenue", "currency", "All", 227629.53, 189453.21),
      driver("Orders", "count", "All", 2378, 1986),
      driver("New customers", "count", "All", 145, 96),
    ],
  }),
  sql: answer.followup!.sql,
  hypothesis: {
    text: "Spend in West rose by 105.7%, and new customers there rose by 51.0%. The two may be linked.",
    confidence: "low",
  },
  followup: null,
};

/** No hypothesis, no follow-up, no split: everything optional is missing. */
export const bare: Answer = { ...answer, hypothesis: null, followup: null, sql: SQL };

const withFacts = (facts: Facts): Answer => ({ ...answer, question: facts.metric, facts });

export const rate: Answer = withFacts(
  makeFacts({
    metric: "Churn rate",
    unit: "percent",
    kind: "ratio",
    trend: months("2025-03", [2.98, 3.01, 2.97, 3.0, 2.93, 2.96, 2.99, 2.95, 2.94, 2.91, 3.05, 2.93, 3.29]),
    drivers: DRIVERS,
  }),
);

export const average: Answer = withFacts(
  makeFacts({
    metric: "Average order value",
    unit: "currency",
    kind: "ratio",
    trend: months("2025-03", [90.85, 91.08, 90.47, 90.98, 90.8, 90.68, 90.98, 91.09, 90.56, 90.96, 90.8, 90.66, 89.8]),
  }),
);

export const yearApart: Answer = withFacts(
  makeFacts({ metric: "Revenue", unit: "currency", kind: "sum", trend: months("2025-03", REVENUE) }, 0),
);

export const flat: Answer = withFacts(
  makeFacts({
    metric: "Orders",
    unit: "count",
    kind: "sum",
    trend: months("2025-12", [9800, 9720, 9620, 9620]),
    by_segment: [move("North", 5000, 5000), move("West", 4620, 4620)],
  }),
);

export const zeroBaseline: Answer = withFacts(
  makeFacts({
    metric: "Refunds",
    unit: "currency",
    kind: "sum",
    trend: months("2025-12", [1200, 800, 0, 5000]),
  }),
);

export const onePoint: Answer = withFacts(
  makeFacts({
    metric: "Revenue",
    unit: "currency",
    kind: "sum",
    trend: months("2026-03", [863884.29]),
    baseline: { period: "2026-02", value: 1007063.9 },
    delta: -143179.61,
    delta_pct: -14.2175,
  }),
);

export const notCovered: Answer = {
  ...BASE,
  kind: "not_covered",
  question: "What is our share price?",
  message:
    "The table does not hold share prices. The table holds monthly revenue, orders, new, active and churned customers, marketing spend and refunds, by region, from January 2025 to December 2026.",
  facts: null,
  sql: null,
  hypothesis: null,
  followup: null,
};

export const health: Health = {
  db: "ok",
  model: "ok",
  model_name: "qwen2.5-coder:7b",
  writer: "model",
  months_covered: { from: "2025-01", to: "2026-12" },
};

/** The real shop, as the page holds it: api.ts has turned the unit into pounds. */
export const shopAnswer: Answer = {
  ...BASE,
  kind: "answer",
  question: "Why did revenue drop in December 2010?",
  facts: makeFacts({
    metric: "Revenue",
    unit: "pounds",
    currency: "£",
    kind: "sum",
    trend: months("2010-09", [878222.61, 1036680.0, 1429553.47, 775572.23]),
    by_segment: [
      move("UK", 680414.19, 1202127.12),
      move("Europe", 88210.04, 199384.55),
      move("Rest of World", 6948.0, 28041.8),
    ],
    drivers: [driver("Orders", "count", "UK", 1365, 2374)],
  }),
  sql: SQL,
  hypothesis: {
    text: "Most of the change may come from the UK, where revenue fell by 43.4%. Orders in the UK fell by 42.5%, which could be part of the reason.",
    confidence: "medium",
  },
  followup: {
    id: "orders.UK.2010-12.2010-11",
    question: "How did orders change in the UK in December 2010?",
    sql: SQL,
  },
};

export const shopHealth: Health = {
  ...health,
  months_covered: { from: "2010-01", to: "2011-11" },
};

export const PROBLEMS: Problem[] = [
  { code: "invalid_question", message: "Type a question of 1 to 500 characters." },
  {
    code: "unsafe_sql",
    message: "The model wrote a query that is not allowed, so it was not run. Try rewording the question.",
  },
  {
    code: "bad_model_output",
    message: "The model did not return a usable answer. Try again, or name the metric and the month.",
  },
  { code: "model_down", message: "The model is not responding. Start it, then ask again." },
  {
    code: "not_configured",
    message: "No usable model is set up. Check the LLM settings in .env and that the model is installed.",
  },
  {
    code: "rate_limited",
    message: "The model provider is asking for a pause. Wait a minute and try again.",
  },
  {
    code: "session_limit",
    message: "This session has used all its questions. Open the page in a new tab to ask more.",
  },
  { code: "db_down", message: "The database is not responding. Start MySQL, then ask again." },
  {
    code: "followup_gone",
    message: "This follow-up has already run or has expired. Ask a new question.",
  },
];
