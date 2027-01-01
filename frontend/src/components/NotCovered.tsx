import type { Shown } from "../useAsk";
import { Examples } from "./EmptyState";

interface Props {
  shown: Extract<Shown, { kind: "answer" }>;
  onPick: (question: string) => void;
}

export function NotCovered({ shown, onPick }: Props) {
  const { question, message } = shown.answer;
  return (
    <div className="grid">
      <section className="main-col">
        <h2 className="lead" tabIndex={-1} data-focus="">
          Not covered by this table
        </h2>
        <p className="asked">You asked: {question}</p>
        <p className="prose big">{message ?? "The KPI table cannot answer that question."}</p>
        <p className="prose">No number was calculated and no guess was made.</p>
      </section>
      <section className="side-col">
        <h2>Questions it can answer</h2>
        <Examples onPick={onPick} />
      </section>
    </div>
  );
}
