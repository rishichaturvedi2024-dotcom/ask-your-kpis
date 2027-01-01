import { useLayoutEffect, useRef, type KeyboardEvent, type Ref } from "react";
import { monthName } from "../format";
import type { Health } from "../types";

export const LIMIT = 500;
const SHOW_COUNT_FROM = 400;

/** Counts characters the way the server does, so an emoji is one. */
export const lengthOf = (text: string): number => [...text].length;

interface Props {
  ref: Ref<HTMLTextAreaElement>;
  question: string;
  blocked: boolean;
  health: Health | "failed" | null;
  onChange: (text: string) => void;
  onSubmit: () => void;
}

export function AskBand({ ref, question, blocked, health, onChange, onSubmit }: Props) {
  const form = useRef<HTMLFormElement>(null);
  const length = lengthOf(question.trim());
  const over = length > LIMIT;
  const note = over
    ? `Too long by ${length - LIMIT}. Shorten it to ${LIMIT} characters.`
    : blocked && length === 0
      ? "Type a question first."
      : "";

  // The box grows with the question, so all of it stays readable.
  useLayoutEffect(() => {
    const box = form.current?.querySelector("textarea");
    if (!box) return;
    const fit = () => {
      box.style.height = "auto";
      box.style.height = `${box.scrollHeight}px`;
    };
    fit();
    window.addEventListener("resize", fit);
    return () => window.removeEventListener("resize", fit);
  }, [question]);

  function onKeyDown(event: KeyboardEvent) {
    if (event.key !== "Enter" || event.shiftKey || event.nativeEvent.isComposing) return;
    event.preventDefault();
    onSubmit();
  }

  return (
    <header className="band">
      <div className="band-inner">
        <div className="band-top">
          <h1 className="name">Ask Your KPIs</h1>
          <p>{coverage(health)}</p>
        </div>
        <form
          ref={form}
          className="ask"
          onSubmit={(event) => {
            event.preventDefault();
            onSubmit();
          }}
        >
          <label htmlFor="question" className="sr-only">
            Your question about a monthly KPI
          </label>
          <textarea
            ref={ref}
            id="question"
            rows={1}
            value={question}
            placeholder="Ask why a number moved"
            enterKeyHint="send"
            aria-invalid={note !== ""}
            aria-describedby="question-note question-count"
            onChange={(event) => onChange(event.target.value)}
            onKeyDown={onKeyDown}
          />
          <button type="submit" className="button">
            Ask
          </button>
        </form>
        <div className="ask-notes" data-open={note !== "" || length >= SHOW_COUNT_FROM}>
          <p id="question-note" role="status">
            {note}
          </p>
          <p id="question-count">
            {length >= SHOW_COUNT_FROM && `${length} of ${LIMIT} characters`}
          </p>
        </div>
      </div>
    </header>
  );
}

function coverage(health: Props["health"]): string {
  if (health === null) return "Synthetic data";
  if (health === "failed" || !health.months_covered) return "Synthetic data, months not available";
  const { from, to } = health.months_covered;
  return `Synthetic data, ${monthName(from)} to ${monthName(to)}`;
}
