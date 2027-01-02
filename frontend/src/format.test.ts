import { describe, expect, it } from "vitest";
import { answer, average, flat, rate, zeroBaseline } from "./dev/fixtures";
import { changeParts, direction, rateDigits, formatChange, formatPct, formatTick, formatValue, monthName, sqlLines, steps, summary, tickDigits } from "./format";
import { niceScale } from "./scale";

describe("formatValue", () => {
  it.each([
    [863884.29, "currency", "$863,884"],
    [89.8, "currency", "$89.80"],
    [-12.5, "currency", "-$12.50"],
    [0, "currency", "$0"],
    [9620, "count", "9,620"],
    [0.43, "count", "0.43"],
    [3.29, "percent", "3.3%"],
    // A small ratio, such as orders for each dollar of marketing spend.
    [0.00925, "count", "0.00925"],
    [0.0518, "count", "0.0518"],
    [0.05, "currency", "$0.05"],
  ] as const)("%s as %s is %s", (value, unit, text) => {
    expect(formatValue(value, unit)).toBe(text);
  });
});

describe("sqlLines", () => {
  it("puts one clause on each line and changes nothing but spaces", () => {
    const sql = answer.followup!.sql;
    const lines = sqlLines(sql).split("\n");
    expect(lines.map((line) => line.split(" ")[0])).toEqual(
      ["SELECT", "FROM", "WHERE", "AND", "GROUP", "ORDER", "LIMIT"],
    );
    expect(lines.join(" ")).toBe(sql);
  });

  it("keeps the layout the server sends", () => {
    const sql = "SELECT\n  region\nFROM kpi_monthly\nWHERE\n  month > '2025-01-01'\n  AND region = 'West'";
    expect(sqlLines(sql)).toBe(sql);
  });

  it("leaves quoted values and BETWEEN alone", () => {
    const sql = "SELECT 'a AND b FROM c' WHERE month BETWEEN '2025-01-01' AND '2026-01-01' AND region = 'West'";
    expect(sqlLines(sql).split("\n")).toEqual([
      "SELECT 'a AND b FROM c'",
      "WHERE month BETWEEN '2025-01-01' AND '2026-01-01'",
      "AND region = 'West'",
    ]);
  });
});

describe("changes", () => {
  it("shows a percent metric in points and without a percentage", () => {
    expect(formatChange(-0.36, "percent")).toBe("0.4 points");
    expect(formatPct(-12, "percent")).toBeNull();
    expect(changeParts(rate.facts!)).toEqual({
      change: "Up 0.4 points",
      against: "against 2.9% in February 2026",
    });
  });

  it("never shows a moved figure as 0.0%", () => {
    expect(formatPct(0.02, "count")).toBe("under 0.1%");
    expect(formatPct(null, "count")).toBeNull();
  });

  it("treats a change too small to show as flat", () => {
    expect(direction(0, "count")).toBe("flat");
    expect(direction(-0.02, "percent")).toBe("flat");
    expect(direction(0.004, "currency")).toBe("flat");
    expect(direction(-0.01, "currency")).toBe("down");
  });

  it("shows a small ratio that moved as moved", () => {
    expect(direction(-0.0004, "count")).toBe("down");
    expect(formatChange(-0.0004, "count")).toBe("0.0004");
  });

  it("gives a rate a second decimal when one would not add up", () => {
    expect(rateDigits({ focus: 2.96, baseline: 3.04 })).toBe(2); // 3.0% from 3.0%, down 0.1
    expect(rateDigits({ focus: 3.29, baseline: 2.93 })).toBe(1);
    const facts = {
      ...rate.facts!,
      focus: { period: "2026-03", value: 2.96 },
      baseline: { period: "2026-02", value: 3.04 },
      delta: -0.08,
    };
    expect(summary(facts)).toContain("2.96%. Down 0.08 points against 3.04%");
  });

  it("puts each result into one sentence", () => {
    expect(summary(answer.facts!)).toBe(
      "Revenue, March 2026: $863,884. Down $143,180 (14.2%) against $1,007,064 in February 2026.",
    );
    expect(summary(average.facts!)).toContain("$89.80. Down $0.86 (0.9%) against $90.66");
    expect(summary(flat.facts!)).toContain("No change from 9,620");
    expect(summary(zeroBaseline.facts!)).toContain("Up $5,000 against $0 in February 2026");
  });
});

it("names months", () => {
  expect(monthName("2026-12")).toBe("December 2026");
  expect(monthName("2025-01")).toBe("January 2025");
});

describe("scale", () => {
  it("covers the data on round ticks", () => {
    const { low, high, ticks } = niceScale([863884, 1164717]);
    expect(low).toBeLessThanOrEqual(863884);
    expect(high).toBeGreaterThanOrEqual(1164717);
    expect(ticks.map((tick) => formatTick(tick, "currency"))).toEqual([
      "$800K", "$1M", "$1.2M",
    ]);
  });

  it.each([
    [[89.5, 90, 90.5], "currency", ["$89.50", "$90.00", "$90.50"]],
    [[2.8, 3, 3.2], "percent", ["2.8%", "3.0%", "3.2%"]],
    [[0, 0.25, 0.5], "percent", ["0.00%", "0.25%", "0.50%"]],
    [[80, 90, 100], "currency", ["$80", "$90", "$100"]],
    [[0, 500, 1000, 1500], "count", ["0", "500", "1K", "1.5K"]],
  ] as const)("writes the ticks %j in %s with the same decimals", (ticks, unit, labels) => {
    const digits = tickDigits([...ticks], unit);
    expect(ticks.map((tick) => formatTick(tick, unit, digits))).toEqual(labels);
  });

  it("starts at zero when the data nearly does, and survives equal or zero values", () => {
    expect(niceScale([0, 5000]).low).toBe(0);
    expect(niceScale([100, 1000]).low).toBe(0);
    expect(niceScale([0, 0])).toMatchObject({ low: 0 });
    const same = niceScale([50, 50]);
    expect(same.high).toBeGreaterThan(same.low);
  });
});

describe("steps", () => {
  const facts = answer.facts!;

  it("says for the compared months what the headline says", () => {
    expect(steps(facts).at(-1)).toMatchObject({
      from: "2026-02",
      to: "2026-03",
      way: "down",
      label: "\u221214.2%",
      steepness: 3,
      size: "14.2%",
    });
    expect(steps(facts)).toHaveLength(12);
  });

  it("leaves a gap where a month is missing", () => {
    const trend = facts.trend.filter((point) => point.period !== "2025-08");
    expect(steps({ ...facts, trend }).map((step) => step.to)).not.toContain("2025-09");
  });

  it("gives no percentage from zero", () => {
    const trend = [
      { period: "2025-03", value: 0 },
      { period: "2025-04", value: 500 },
    ];
    expect(steps({ ...facts, trend })[0]).toMatchObject({ way: "up", label: "", size: null });
  });
});
