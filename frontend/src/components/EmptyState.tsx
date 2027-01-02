import type { Health } from "../types";
import { Arrow } from "./icons";
import { Key } from "./Key";

export const EXAMPLES = [
  "Why did revenue drop in March?",
  "Did the churn rate go up in March 2026?",
  "How did new customers in West change in April 2026?",
];

export function Examples({ onPick }: { onPick: (question: string) => void }) {
  return (
    <ul className="examples">
      {EXAMPLES.map((example) => (
        <li key={example}>
          <button type="button" onClick={() => onPick(example)}>
            <span>{example}</span>
            <Arrow />
          </button>
        </li>
      ))}
    </ul>
  );
}

interface Props {
  health: Health | "failed" | null;
  onPick: (question: string) => void;
}

export function EmptyState({ health, onPick }: Props) {
  const notice = noticeFor(health);
  return (
    <div className="grid">
      <section className="main-col">
        <h2 className="lead" tabIndex={-1} data-focus="">
          Start with one of these, or type your own
        </h2>
        {notice && <p className="notice">{notice}</p>}
        {health && health !== "failed" && health.writer === "rules" && (
          <p className="prose">
            This is the online demo. The company and its numbers are made up. Fixed rules write the
            query here, where the full app uses an AI model, so plain questions work best. The app
            does not store your questions.
          </p>
        )}
        <Examples onPick={onPick} />
      </section>
      <div className="side-col">
        <Key writer={health && health !== "failed" ? health.writer : undefined} />
        <section>
          <h2>What the table holds</h2>
          <p>
            Revenue, orders, marketing spend, refunds, and new, active and churned customers. One
            figure a month for North, South, East and West.
          </p>
        </section>
      </div>
    </div>
  );
}

function noticeFor(health: Props["health"]): string | null {
  if (health === null) return null;
  if (health === "failed") return "The app is not responding, so questions will fail for now.";
  if (health.db === "down") return "The database is not responding, so questions will fail for now.";
  if (health.model === "down") return "The model is not responding, so questions will fail for now.";
  if (health.model === "not_configured") return "No model is set up, so questions will fail for now.";
  return null;
}
