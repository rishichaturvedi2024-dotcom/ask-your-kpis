// Mirrors specs/001-ask-your-kpis/contracts/api.md. Change that file first.
/** pounds: the server says "currency" and "£". The page turns the two into one unit. */
export type Unit = "currency" | "pounds" | "count" | "percent";

/** sample: the made-up company. shop: the real shop. */
export type DataName = "sample" | "shop";

export interface PeriodValue {
  period: string;
  value: number;
}

export interface Movement {
  segment: string;
  focus: number;
  baseline: number;
  delta: number;
  delta_pct: number | null;
}

export interface Driver extends Movement {
  metric: string;
  unit: Unit;
}

export interface Facts {
  metric: string;
  unit: Unit;
  currency: "$" | "£";
  kind: "sum" | "ratio";
  region: string | null;
  focus: PeriodValue;
  baseline: PeriodValue;
  delta: number;
  delta_pct: number | null;
  by_segment: Movement[];
  drivers: Driver[];
  trend: PeriodValue[];
}

export interface Followup {
  id: string;
  question: string;
  sql: string;
}

export interface Hypothesis {
  text: string;
  confidence: "low" | "medium";
}

export interface Answer {
  kind: "answer" | "not_covered";
  question: string;
  message: string | null;
  facts: Facts | null;
  rows: { period: string; segment: string; value: number }[];
  sql: string | null;
  hypothesis: Hypothesis | null;
  followup: Followup | null;
  usage: { prompt_tokens: number; completion_tokens: number };
}

export type Writer = "model" | "rules";

export interface Health {
  db: "ok" | "down";
  model: "ok" | "down" | "not_configured";
  model_name: string;
  /** Who writes the query and the hypothesis. The online demo has fixed rules and no model. */
  writer: Writer;
  months_covered: { from: string; to: string } | null;
}

export const SERVER_CODES = [
  "invalid_question",
  "unsafe_sql",
  "bad_model_output",
  "model_down",
  "not_configured",
  "rate_limited",
  "session_limit",
  "db_down",
  "followup_gone",
] as const;

/** The contract's codes, plus two the browser needs: no usable reply, and an answer it cannot show. */
export type ProblemCode = (typeof SERVER_CODES)[number] | "unreachable" | "unknown";

export interface Problem {
  code: ProblemCode;
  message: string;
}
