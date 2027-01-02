import type { Answer, Health } from "./types";

/** Checks replies before the page relies on them. Extra fields are fine, missing ones are not. */

type Check = (value: unknown) => boolean;

const text: Check = (value) => typeof value === "string";
const number: Check = (value) => typeof value === "number" && Number.isFinite(value);
const orNull =
  (check: Check): Check =>
  (value) =>
    value === null || check(value);
const oneOf =
  (...allowed: string[]): Check =>
  (value) =>
    allowed.includes(value as string);
const list =
  (check: Check): Check =>
  (value) =>
    Array.isArray(value) && value.every(check);
const shape =
  (fields: Record<string, Check>): Check =>
  (value) =>
    typeof value === "object" &&
    value !== null &&
    Object.entries(fields).every(([name, check]) => check((value as Record<string, unknown>)[name]));

const unit = oneOf("currency", "count", "percent");
const period: Check = (value) => typeof value === "string" && /^\d{4}-(0[1-9]|1[0-2])$/.test(value);
const point = shape({ period, value: number });
const move = {
  segment: text,
  focus: number,
  baseline: number,
  delta: number,
  delta_pct: orNull(number),
};

const facts = shape({
  metric: text,
  unit,
  currency: oneOf("$", "£"),
  kind: oneOf("sum", "ratio"),
  region: orNull(text),
  focus: point,
  baseline: point,
  delta: number,
  delta_pct: orNull(number),
  by_segment: list(shape(move)),
  drivers: list(shape({ ...move, metric: text, unit })),
  trend: list(point),
});

const common = { question: text, message: orNull(text) };
const answer = shape({
  ...common,
  kind: oneOf("answer"),
  facts,
  sql: orNull(text),
  hypothesis: orNull(shape({ text, confidence: oneOf("low", "medium") })),
  followup: orNull(shape({ id: text, question: text, sql: text })),
});
const refusal = shape({ ...common, kind: oneOf("not_covered"), facts: orNull(() => false) });

export const isAnswer = (value: unknown): value is Answer => answer(value) || refusal(value);

export const isHealth = shape({
  db: oneOf("ok", "down"),
  model: oneOf("ok", "down", "not_configured"),
  model_name: text,
  writer: oneOf("model", "rules"),
  months_covered: orNull(shape({ from: period, to: period })),
}) as (value: unknown) => value is Health;
