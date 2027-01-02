import type { Facts, Unit } from "./types";

const MONTHS = [
  "January", "February", "March", "April", "May", "June",
  "July", "August", "September", "October", "November", "December",
];

export type Direction = "down" | "up" | "flat";

/** Months since year zero, so gaps between months stay visible on the chart. */
export const monthIndex = (period: string): number =>
  Number(period.slice(0, 4)) * 12 + Number(period.slice(5, 7)) - 1;

export const monthName = (period: string): string =>
  `${MONTHS[monthIndex(period) % 12] ?? period} ${period.slice(0, 4)}`;

export const monthShort = (period: string): string => monthName(period).slice(0, 3);

const fixed = (size: number, digits: number, least = digits): string =>
  size.toLocaleString("en-US", { minimumFractionDigits: least, maximumFractionDigits: digits });

const SIGN: Record<Unit, string> = { currency: "$", pounds: "£", count: "", percent: "" };

/** One decimal for a rate, or two when one would not add up: 3.0% from 3.0%, down 0.1. */
export function rateDigits({ focus, baseline }: { focus: number; baseline: number }): number {
  const shown = (size: number) => Number(fixed(Math.abs(size), 1).replace(/\D/g, "")); // in tenths
  return Math.abs(shown(focus) - shown(baseline)) === shown(focus - baseline) ? 1 : 2;
}

/** A count below 1 is a small ratio, such as 0.00925, and keeps three digits that count. */
const places = (size: number, unit: Unit): number => {
  if (size >= 1000 || Number.isInteger(size)) return 0;
  return unit === "count" && size < 1 ? Math.max(2, 2 - Math.floor(Math.log10(size))) : 2;
};

/**
 * Same rounding as the figures the model is given (`show` in backend/display.py), so a number
 * quoted in the hypothesis can be found on the screen. `digits` is for a rate only.
 */
export function formatValue(value: number, unit: Unit, digits = 1): string {
  const size = Math.abs(value);
  const sign = value < 0 ? "-" : "";
  if (unit === "percent") return `${sign}${fixed(size, digits)}%`;
  const most = places(size, unit);
  const text = fixed(size, most, Math.min(most, 2));
  return `${sign}${SIGN[unit]}${text}`;
}

/** The size of a change, without its direction. A percent metric moves in points. */
export function formatChange(delta: number, unit: Unit, digits = 1): string {
  return unit === "percent"
    ? `${fixed(Math.abs(delta), digits)} points`
    : formatValue(Math.abs(delta), unit);
}

/** Null when there is no percentage to show: a zero baseline, or a metric already in percent. */
export function formatPct(pct: number | null, unit: Unit): string | null {
  if (pct === null || unit === "percent") return null;
  const size = Math.abs(pct);
  return size > 0 && size < 0.05 ? "under 0.1%" : `${fixed(size, 1)}%`;
}

/** Flat also covers a change too small to show at the precision on screen. */
export function direction(delta: number, unit: Unit, digits = 1): Direction {
  if (!/[1-9]/.test(formatChange(delta, unit, digits))) return "flat";
  return delta < 0 ? "down" : "up";
}

export interface Step {
  from: string;
  to: string;
  way: Direction;
  /** Short enough for the strip under the chart: percent, or points for a rate. */
  label: string;
  /** 0 is flat, 3 is a change of 5% or more. */
  steepness: 0 | 1 | 2 | 3;
  /** The size of the change for the table. Null when the earlier month is zero. */
  size: string | null;
}

/** The change between each two neighbouring months. A missing month leaves a gap, not a guess. */
export function steps(facts: Facts): Step[] {
  const { trend, unit, focus, baseline } = facts;
  const digits = factDigits(facts);
  return trend.slice(1).flatMap((point, i) => {
    const before = trend[i]!;
    if (monthIndex(point.period) - monthIndex(before.period) !== 1) return [];
    const compared = point.period === focus.period && before.period === baseline.period;
    const delta = compared ? facts.delta : point.value - before.value;
    const share = before.value === 0 ? null : (delta / Math.abs(before.value)) * 100;
    // The compared step says exactly what the headline says.
    const pct = compared && unit !== "percent" ? facts.delta_pct : share;
    const shown = unit === "percent" ? delta : pct;
    const text = shown === null ? "" : fixed(Math.abs(shown), unit === "percent" ? digits : 1);
    const moved = /[1-9]/.test(text);
    const sign = !moved ? "" : delta < 0 ? "\u2212" : "+";
    const steep = Math.abs(share ?? 0);
    return [
      {
        from: before.period,
        to: point.period,
        way: direction(delta, unit, digits),
        label: text && `${sign}${text}${unit === "percent" ? "" : "%"}`,
        steepness: !moved ? 0 : steep < 1 ? 1 : steep < 5 ? 2 : 3,
        size: unit === "percent" ? formatChange(delta, unit, digits) : formatPct(pct, unit),
      },
    ];
  });
}

export const WORD: Record<Direction, string> = { down: "Down", up: "Up", flat: "No change" };

/** The region as it stands in a sentence: "in West", "in the UK". Same as in datasets.py. */
export const spoken = (region: string): string =>
  region === "UK" || region === "Rest of World" ? `the ${region}` : region;

export const scopeTitle = (facts: Facts): string =>
  `${facts.metric}${facts.region ? ` in ${spoken(facts.region)}` : ""}, ${monthName(facts.focus.period)}`;

export const factDigits = ({ focus, baseline }: Facts): number =>
  rateDigits({ focus: focus.value, baseline: baseline.value });

/** The change in words, split so the screen can weight its two halves differently. */
export function changeParts(facts: Facts): { change: string; against: string } {
  const digits = factDigits(facts);
  const way = direction(facts.delta, facts.unit, digits);
  const base = `${formatValue(facts.baseline.value, facts.unit, digits)} in ${monthName(facts.baseline.period)}`;
  if (way === "flat") {
    return facts.delta === 0
      ? { change: "No change", against: `from ${base}` }
      : { change: "Almost no change", against: `from ${base}` };
  }
  const pct = formatPct(facts.delta_pct, facts.unit);
  return {
    change: `${WORD[way]} ${formatChange(facts.delta, facts.unit, digits)}${pct ? ` (${pct})` : ""}`,
    against: `against ${base}`,
  };
}

export function summary(facts: Facts): string {
  const { change, against } = changeParts(facts);
  return `${scopeTitle(facts)}: ${formatValue(facts.focus.value, facts.unit, factDigits(facts))}. ${change} ${against}.`;
}

/** One clause per line, for reading. The query is the same: only spaces become line breaks. */
export function sqlLines(sql: string): string {
  // The server usually lays the query out itself.
  if (sql.includes("\n")) return sql;
  let inBetween = false;
  return sql.replace(
    /'(?:[^']|'')*'|\bBETWEEN\b| (?=(FROM|WHERE|AND|GROUP BY|ORDER BY|LIMIT)\b)/g,
    (found, clause?: string) => {
      if (found === "BETWEEN") inBetween = true;
      if (!clause) return found;
      if (clause === "AND" && inBetween) {
        inBetween = false;
        return found;
      }
      return "\n";
    },
  );
}

const trim = (n: number): string => String(Number(n.toFixed(4)));

/** Decimals that every tick on one axis shares, so $91 is not listed beside $91.5. */
export function tickDigits(ticks: number[], unit: Unit): number {
  if (ticks.some((tick) => Math.abs(tick) >= 1000)) return 0;
  const most = Math.max(...ticks.map((tick) => trim(tick).split(".")[1]?.length ?? 0));
  return SIGN[unit] && most === 1 ? 2 : most;
}

/** Short axis label. Ticks are round numbers, so four decimals never hide a digit. */
export function formatTick(value: number, unit: Unit, digits = 0): string {
  const size = Math.abs(value);
  const sign = value < 0 ? "-" : "";
  if (unit === "percent") return `${sign}${digits ? size.toFixed(digits) : trim(size)}%`;
  const [scale, suffix] = size >= 1e9 ? [1e9, "B"] : size >= 1e6 ? [1e6, "M"] : size >= 1e3 ? [1e3, "K"] : [1, ""];
  return `${sign}${SIGN[unit]}${digits ? size.toFixed(digits) : trim(size / scale)}${suffix}`;
}
