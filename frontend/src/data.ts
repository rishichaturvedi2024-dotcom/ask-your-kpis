import type { DataName } from "./types";

interface DataSet {
  /** On the switch: whose numbers these are. */
  label: string;
  /** Beside the months. The page always says which numbers are made up. */
  kind: string;
  examples: string[];
  /** What the online demo says about the numbers. */
  demo: string;
  holds: string;
  /** What a reader has to know before repeating a figure. */
  limits?: string;
  source?: { credit: string; name: string; href: string };
}

export const DATA: Record<DataName, DataSet> = {
  sample: {
    label: "Made-up company",
    kind: "Synthetic data",
    examples: [
      "Why did revenue drop in March?",
      "Did the churn rate go up in March 2026?",
      "How did new customers in West change in April 2026?",
    ],
    demo: "The company and its numbers are made up.",
    holds:
      "Revenue, orders, marketing spend, refunds, and new, active and churned customers. One figure a month for North, South, East and West.",
  },
  shop: {
    label: "Real shop",
    kind: "Real sales data",
    examples: [
      "Why did revenue drop in December 2010?",
      "Did the refund rate go up in January 2011?",
      "How did orders in the UK change in September 2011?",
    ],
    demo: "The shop and its sales are real.",
    holds:
      "Revenue, orders, refunds and active customers of a British online gift shop. One figure a month for the UK, Europe and Rest of World.",
    limits:
      "Revenue is before refunds. Active customers leaves out orders that carry no customer number. Nothing here is about one person.",
    source: {
      credit: "Monthly totals worked out from",
      name: "Online Retail II by Daqing Chen, UCI, CC BY 4.0",
      href: "https://archive.ics.uci.edu/dataset/502/online+retail+ii",
    },
  },
};

export const DATA_NAMES = Object.keys(DATA) as DataName[];

const KEY = "data";

/** The choice lasts as long as the browser tab, so a reload does not change the numbers. */
export function savedData(): DataName {
  try {
    return DATA_NAMES.find((name) => name === sessionStorage.getItem(KEY)) ?? "sample";
  } catch {
    return "sample";
  }
}

export function saveData(data: DataName): void {
  try {
    sessionStorage.setItem(KEY, data);
  } catch {
    // Storage is blocked. The switch still works until the page is reloaded.
  }
}
