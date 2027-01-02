import { DATA } from "../data";
import type { DataName, Health } from "../types";
import { Arrow } from "./icons";
import { Key } from "./Key";

interface ExamplesProps {
  data: DataName;
  onPick: (question: string) => void;
}

export function Examples({ data, onPick }: ExamplesProps) {
  return (
    <ul className="examples">
      {DATA[data].examples.map((example) => (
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

interface Props extends ExamplesProps {
  health: Health | "failed" | null;
}

export function EmptyState({ data, health, onPick }: Props) {
  const { demo, holds, limits, source } = DATA[data];
  const notice = noticeFor(health);
  return (
    <div className="grid">
      <section className="main-col panel">
        <h2 className="lead" tabIndex={-1} data-focus="">
          Start with one of these, or type your own
        </h2>
        {notice && <p className="notice">{notice}</p>}
        {health && health !== "failed" && health.writer === "rules" && (
          <p className="prose">
            This is the online demo. {demo} Fixed rules write the query here, where the full app uses
            an AI model, so plain questions work best. The app does not store your questions.
          </p>
        )}
        <Examples data={data} onPick={onPick} />
      </section>
      <div className="side-col">
        <Key writer={health && health !== "failed" ? health.writer : undefined} />
        <section className="panel holds">
          <h2>What the table holds</h2>
          <p>{holds}</p>
          {limits && <p className="small">{limits}</p>}
          {source && (
            <p className="small">
              {source.credit} <a href={source.href}>{source.name}</a>.
            </p>
          )}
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
