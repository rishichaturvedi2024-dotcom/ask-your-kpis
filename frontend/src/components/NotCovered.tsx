import type { DataName } from "../types";
import type { Shown } from "../useAsk";
import { Examples } from "./EmptyState";

interface Props {
  data: DataName;
  shown: Extract<Shown, { kind: "answer" }>;
  onPick: (question: string) => void;
  onEarlier: (() => void) | undefined;
}

export function NotCovered({ data, shown, onPick, onEarlier }: Props) {
  const { question, message } = shown.answer;
  // The online demo says so itself when its rules could not read a word.
  const unread = message?.includes("fixed rules");
  return (
    <div className="grid">
      <section className="main-col panel">
        <h2 className="lead" tabIndex={-1} data-focus="">
          {unread ? "The demo could not read that question" : "Not covered by this table"}
        </h2>
        <p className="asked">You asked: {question}</p>
        <p className="prose big">{message ?? "The KPI table cannot answer that question."}</p>
        <p className="prose">No number was calculated and no guess was made.</p>
        {onEarlier && (
          <button type="button" className="button button-quiet" onClick={onEarlier}>
            Show the earlier answer
          </button>
        )}
      </section>
      <section className="side-col panel">
        <h2>Questions it can answer</h2>
        <Examples data={data} onPick={onPick} />
      </section>
    </div>
  );
}
