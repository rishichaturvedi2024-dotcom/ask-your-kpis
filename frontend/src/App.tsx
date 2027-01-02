import { useEffect, useRef, useState } from "react";
import type { Client } from "./api";
import { AnswerView } from "./components/AnswerView";
import { AskBand, LIMIT, lengthOf } from "./components/AskBand";
import { EmptyState } from "./components/EmptyState";
import { Hills } from "./components/Hills";
import { Loading } from "./components/Loading";
import { NotCovered } from "./components/NotCovered";
import { PROBLEM_TITLE, ProblemView } from "./components/ProblemView";
import { DATA, saveData, savedData } from "./data";
import { summary } from "./format";
import type { DataName, Health, Writer } from "./types";
import { useAsk, type Pending, type Shown } from "./useAsk";

/** kept: the box still holds the question that was cancelled. */
type Cancelled = "kept" | "other" | null;

/** How often to ask again while something is down, in milliseconds. */
const RECHECK = 10_000;

export function App({ clients }: { clients: Record<DataName, Client> }) {
  const [data, setData] = useState(savedData);
  const [question, setQuestion] = useState("");
  const [blocked, setBlocked] = useState(false);
  const [cancelled, setCancelled] = useState<Cancelled>(null);
  // Each data set keeps its own last answer, so switching back and forth loses nothing.
  const asked = { sample: useAsk(clients.sample), shop: useAsk(clients.shop) };
  const { shown, pending, ask, runFollowup, cancel, showEarlier } = asked[data];
  const health = useHealth(clients[data], shown);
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

  function switchTo(next: DataName) {
    if (next === data) return;
    if (pending) cancel();
    setBlocked(false);
    setCancelled(null);
    setData(next);
    saveData(next);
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
        data={data}
        health={health}
        onChange={(text) => {
          setQuestion(text);
          setBlocked(false);
        }}
        onSubmit={() => submit(question)}
        onSwitch={switchTo}
        onPick={
          !pending && (shown.kind === "empty" || (shown.kind === "answer" && !shown.answer.facts))
            ? undefined
            : fillAndAsk
        }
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
          <EmptyState data={data} health={health} onPick={fillAndAsk} />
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
            data={data}
            shown={shown}
            onPick={fillAndAsk}
            onEarlier={shown.earlier ? goBack : undefined}
          />
        )}
      </main>
      {(pending || shown.kind !== "answer" || !shown.answer.facts) && <Hills />}
      <footer className="page foot">
        <p>
          {writer === "rules"
            ? "Online demo: fixed rules write the query and the hypothesis, where the full app uses an AI model."
            : writer === "model"
              ? "A model writes the query and the hypothesis."
              : ""}{" "}
          Code calculates every number.{" "}
          {data === "sample" ? "All data is synthetic." : `The data is real: ${DATA.shop.source?.name}.`}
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
  const [known, setKnown] = useState(new Map<Client, Health | "failed">());
  const health = known.get(client) ?? null;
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
    const learn = (found: Health | "failed") =>
      !own.signal.aborted && setKnown((now) => new Map(now).set(client, found));
    client.health(own.signal).then(learn, () => learn("failed"));
    return () => own.abort();
  }, [client, shown, round]);
  return health;
}
