import { useLayoutEffect, useRef, type KeyboardEvent, type Ref } from "react";
import { monthName } from "../format";
import { DATA, DATA_NAMES } from "../data";
import type { DataName, Health } from "../types";
import { Examples } from "./EmptyState";

export const LIMIT = 500;
const SHOW_COUNT_FROM = 400;

/** Counts characters the way the server does, so an emoji is one. */
export const lengthOf = (text: string): number => [...text].length;

interface Props {
  ref: Ref<HTMLTextAreaElement>;
  question: string;
  blocked: boolean;
  data: DataName;
  health: Health | "failed" | null;
  onChange: (text: string) => void;
  onSubmit: () => void;
  onSwitch: (data: DataName) => void;
  /** Left out while the page itself is offering the examples. */
  onPick: ((question: string) => void) | undefined;
}

export function AskBand(props: Props) {
  const { ref, question, blocked, data, health, onChange, onSubmit, onSwitch, onPick } = props;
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
    <header className="rail">
      <div className="rail-inner">
        <div className="rail-top">
          <h1 className="name">Ask Your KPIs</h1>
          <fieldset className="switch">
            <legend className="sr-only">Whose numbers to ask about</legend>
            {DATA_NAMES.map((name) => (
              <label key={name}>
                <input
                  type="radio"
                  name="data"
                  checked={name === data}
                  onChange={() => onSwitch(name)}
                />
                <span>{DATA[name].label}</span>
              </label>
            ))}
          </fieldset>
        </div>
        <form
          ref={form}
          className="ask"
          onSubmit={(event) => {
            event.preventDefault();
            onSubmit();
          }}
        >
          <label htmlFor="question">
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
        {onPick && (
          <section className="rail-examples">
            <h2>Or try one of these</h2>
            <Examples data={data} onPick={onPick} />
          </section>
        )}
        <p className="coverage">{coverage(data, health)}</p>
      </div>
    </header>
  );
}

function coverage(data: DataName, health: Props["health"]): string {
  const { kind } = DATA[data];
  if (health === null) return kind;
  if (health === "failed" || !health.months_covered) return `${kind}, months not available`;
  const { from, to } = health.months_covered;
  return `${kind}, ${monthName(from)} to ${monthName(to)}`;
}
