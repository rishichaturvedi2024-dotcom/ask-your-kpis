import { useEffect, useState } from "react";
import type { Pending } from "../useAsk";
import { Key } from "./Key";

const USUAL = { from: 10, to: 60 };
const END = 90;
const at = (seconds: number) => `${(Math.min(seconds, END) / END) * 100}%`;

/** Shows elapsed time, the only progress the browser truly knows. */
export function Loading({ pending, onCancel }: { pending: Pending; onCancel: () => void }) {
  const [now, setNow] = useState(pending.startedAt);
  useEffect(() => {
    const timer = setInterval(() => setNow(Date.now()), 1000);
    return () => clearInterval(timer);
  }, []);
  const seconds = Math.max(0, Math.floor((now - pending.startedAt) / 1000));
  const slow = seconds > USUAL.to;

  return (
    <div className="grid">
      <section className="main-col">
        <h2 className="lead" tabIndex={-1} data-focus="">
          Working on your question
        </h2>
        {pending.source === "followup" && <p className="asked">Follow-up: {pending.question}</p>}
        <p className="elapsed">
          <b>{seconds}</b> {seconds === 1 ? "second" : "seconds"} so far
        </p>
        <div className="ruler" aria-hidden="true">
          <div className="ruler-track">
            <span
              className="ruler-usual"
              style={{ left: at(USUAL.from), width: at(USUAL.to - USUAL.from) }}
            />
            <span className="ruler-fill" style={{ width: at(seconds) }} />
          </div>
          <span style={{ left: at(USUAL.from) }}>{USUAL.from} s</span>
          <span style={{ left: at(USUAL.to) }}>{USUAL.to} s</span>
        </div>
        <p className="prose" role="status">
          {slow
            ? "This is taking longer than usual. You can keep waiting, or cancel and ask again."
            : `A local model usually needs ${USUAL.from} to ${USUAL.to} seconds. It writes a query, code checks and runs it, then the model writes a hypothesis.`}
        </p>
        <button type="button" className="button button-quiet" onClick={onCancel}>
          Cancel
        </button>
      </section>
      <div className="side-col">
        <Key />
      </div>
    </div>
  );
}
