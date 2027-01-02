import { useEffect, useRef, useState } from "react";
import type { Client } from "./api";
import { AnswerView } from "./components/AnswerView";
import { AskBand, LIMIT, lengthOf } from "./components/AskBand";
import { EmptyState } from "./components/EmptyState";
import { Loading } from "./components/Loading";
import { NotCovered } from "./components/NotCovered";
import { PROBLEM_TITLE, ProblemView } from "./components/ProblemView";
import { summary } from "./format";
import type { Health, Writer } from "./types";
import { useAsk, type Pending, type Shown } from "./useAsk";

/** kept: the box still holds the question that was cancelled. */
type Cancelled = "kept" | "other" | null;

/** How often to ask again while something is down, in milliseconds. */
const RECHECK = 10_000;

export function App({ client }: { client: Client }) {
  const [question, setQuestion] = useState("");
  const [blocked, setBlocked] = useState(false);
  const [cancelled, setCancelled] = useState<Cancelled>(null);
  const { shown, pending, ask, runFollowup, cancel, showEarlier } = useAsk(client);
  const health = useHealth(client, shown);
  const writer = health && health !== "failed" ? health.writer : undefined;
  const box = useRef<HTMLTextAreaElement>(null);
  const main = useRef<HTMLElement>(null);

  // When the control that was used has gone from the page, focus moves to the new heading.
  // Focus that is still somewhere, such as in the question box, is left alone.
  const view = pending ?? shown;
  const firstView = useRef(view);
  useEffect(() => {
    if (view === firstView.current || document.activeElement !== document.body) return;
    const target =
      main.current?.querySelector<HTMLElement>("[data-focus='first']") ??
      main.current?.querySelector<HTMLElement>("[data-focus]");
    target?.focus();
  }, [view]);

  function submit(text: string) {
    const asked = text.trim();
    if (!asked || lengthOf(asked) > LIMIT) {
      setBlocked(true);
      box.current?.focus();
      return;
    }
    // A second Enter on the same question would only restart the wait.
    if (pending?.source === "ask" && pending.question === asked) return;
    setBlocked(false);
    setCancelled(null);
    // Put the on-screen keyboard away so the answer is visible.
    if (window.matchMedia?.("(pointer: coarse)").matches) box.current?.blur();
    void ask(asked);
  }

  function goBack() {
    setCancelled(null);
    showEarlier();
  }

  function fillAndAsk(text: string) {
    setQuestion(text);
    submit(text);
  }

  return (
    <>
      <AskBand
        ref={box}
        question={question}
        blocked={blocked}
        health={health}
        onChange={(text) => {
          setQuestion(text);
          setBlocked(false);
        }}
        onSubmit={() => submit(question)}
      />
      <main ref={main} className="page">
        {pending ? (
          <Loading
            key={pending.id}
            pending={pending}
            named={pending.source === "followup" || question.trim() !== pending.question}
            writer={writer}
            onCancel={() => {
              setCancelled(question.trim() === pending.question ? "kept" : "other");
              cancel();
              box.current?.focus();
            }}
          />
        ) : shown.kind === "empty" ? (
          <EmptyState health={health} onPick={fillAndAsk} />
        ) : shown.kind === "problem" ? (
          <ProblemView
            problem={shown.problem}
            failed={question.trim() === shown.question ? null : shown.question}
            onRetry={() => submit(shown.question)}
            onEdit={() => box.current?.focus()}
            onEarlier={shown.earlier ? goBack : undefined}
          />
        ) : shown.answer.facts ? (
          <AnswerView
            shown={shown}
            facts={shown.answer.facts}
            draft={question}
            writer={writer}
            modelName={health === "failed" ? undefined : health?.model_name}
            onRunFollowup={(followup) => {
              setCancelled(null);
              void runFollowup(followup);
            }}
          />
        ) : (
          <NotCovered
            shown={shown}
            onPick={fillAndAsk}
            onEarlier={shown.earlier ? goBack : undefined}
          />
        )}
      </main>
      <footer className="page foot">
        <p>
          {writer === "rules"
            ? "Online demo: fixed rules write the query and the hypothesis, where the full app uses an AI model."
            : writer === "model"
              ? "A model writes the query and the hypothesis."
              : ""}{" "}
          Code calculates every number. All data is synthetic.
        </p>
      </footer>
      <p role="status" className="sr-only">
        {announcement(pending, shown, cancelled, writer)}
      </p>
    </>
  );
}

function announcement(
  pending: Pending | null,
  shown: Shown,
  cancelled: Cancelled,
  writer: Writer | undefined,
): string {
  if (pending) {
    return writer === "model"
      ? "Working on your question. This can take a minute."
      : "Working on your question.";
  }
  if (cancelled === "kept") return "Cancelled. Your question is still in the box.";
  if (cancelled) return "Cancelled.";
  if (shown.kind === "empty") return "";
  const problem = shown.kind === "problem" ? shown.problem : shown.followupProblem;
  if (problem) return `${PROBLEM_TITLE[problem.code]}. ${problem.message}`;
  if (shown.kind !== "answer") return "";
  const { facts, message } = shown.answer;
  return facts ? summary(facts) : `Not covered. ${message ?? ""}`;
}

/** Null while loading. Asked again after each result, and now and then, while something is down. */
function useHealth(client: Client, shown: Shown): Health | "failed" | null {
  const [health, setHealth] = useState<Health | "failed" | null>(null);
  const settled =
    health !== null && health !== "failed" && health.db === "ok" && health.model === "ok";
  const wanted = useRef(true);
  wanted.current = !settled;
  const [round, setRound] = useState(0);
  useEffect(() => {
    if (health === null || settled) return;
    const again = () => document.visibilityState !== "hidden" && setRound((now) => now + 1);
    const timer = setInterval(again, RECHECK);
    document.addEventListener("visibilitychange", again);
    return () => {
      clearInterval(timer);
      document.removeEventListener("visibilitychange", again);
    };
  }, [health, settled]);
  useEffect(() => {
    if (!wanted.current) return;
    const own = new AbortController();
    client.health(own.signal).then(
      (found) => !own.signal.aborted && setHealth(found),
      () => !own.signal.aborted && setHealth("failed"),
    );
    return () => own.abort();
  }, [client, shown, round]);
  return health;
}
