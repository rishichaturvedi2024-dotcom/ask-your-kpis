import { useCallback, useEffect, useRef, useState } from "react";
import { ProblemError, type Client } from "./api";
import type { Answer, Followup, Problem, ProblemCode } from "./types";

export interface ShownAnswer {
  kind: "answer";
  answer: Answer;
  /** Say which question this answers: the box may hold a different one. */
  nameQuestion: boolean;
  /** sent: nobody knows yet, or any more, whether the run finished. */
  followupState: "ready" | "sent" | "used";
  followupProblem: Problem | null;
  /** Only when this answer holds no figures: the last one that did. */
  earlier: ShownAnswer | null;
}

export type Shown =
  | { kind: "empty" }
  | ShownAnswer
  /** earlier: the last answer with figures, from before this question failed. */
  | { kind: "problem"; problem: Problem; question: string; earlier: ShownAnswer | null };

export interface Pending {
  id: number;
  question: string;
  source: "ask" | "followup";
  startedAt: number;
}

const UNREADABLE: Problem = {
  code: "unknown",
  message: "The server sent a reply this page cannot read. Try again.",
};

/** Pressing the button again cannot help with these. */
const USED: ProblemCode[] = ["followup_gone", "session_limit"];

function lastWithFigures(now: Shown): ShownAnswer | null {
  if (now.kind === "empty") return null;
  return now.kind === "answer" && now.answer.facts ? now : now.earlier;
}

/** One request at a time. Only the newest request may change what is on screen. */
export function useAsk(client: Client) {
  const [shown, setShown] = useState<Shown>({ kind: "empty" });
  const [pending, setPending] = useState<Pending | null>(null);
  const latest = useRef(0);
  const controller = useRef<AbortController | null>(null);

  useEffect(
    () => () => {
      latest.current += 1;
      controller.current?.abort();
    },
    [],
  );

  const run = useCallback(
    async (
      source: Pending["source"],
      question: string,
      send: (signal: AbortSignal) => Promise<Answer>,
      onProblem: (problem: Problem) => void,
    ) => {
      controller.current?.abort();
      const own = new AbortController();
      controller.current = own;
      const id = ++latest.current;
      setPending({ id, question, source, startedAt: Date.now() });

      let answer: Answer | null = null;
      let problem: Problem = UNREADABLE;
      try {
        answer = await send(own.signal);
      } catch (error) {
        if (error instanceof ProblemError) problem = error.problem;
      }
      if (id !== latest.current) return;

      setPending(null);
      if (answer) {
        setShown((now) => ({
          kind: "answer",
          answer,
          nameQuestion: source === "followup",
          followupState: "ready",
          followupProblem: null,
          earlier: answer.facts ? null : lastWithFigures(now),
        }));
      } else {
        onProblem(problem);
      }
    },
    [],
  );

  const ask = useCallback(
    (question: string) =>
      run(
        "ask",
        question,
        (signal) => client.ask(question, signal),
        (problem) =>
          setShown((now) => ({
            kind: "problem",
            problem,
            question,
            earlier: lastWithFigures(now),
          })),
      ),
    [client, run],
  );

  const showEarlier = useCallback(
    () =>
      setShown((now) =>
        now.kind !== "empty" && now.earlier ? { ...now.earlier, nameQuestion: true } : now,
      ),
    [],
  );

  const runFollowup = useCallback(
    (followup: Followup) => {
      // It runs once. Whatever replaces this run, the page must not offer it again.
      setShown((now) =>
        now.kind === "answer" ? { ...now, followupState: "sent", followupProblem: null } : now,
      );
      return run(
        "followup",
        followup.question,
        (signal) => client.runFollowup(followup.id, signal),
        (problem) =>
          // The answer on screen is still true, so the failure is shown beside it.
          setShown((now) =>
            now.kind === "answer"
              ? {
                  ...now,
                  followupProblem: problem,
                  followupState: USED.includes(problem.code) ? "used" : "ready",
                }
              : now,
          ),
      );
    },
    [client, run],
  );

  const cancel = useCallback(() => {
    latest.current += 1;
    controller.current?.abort();
    setShown((now) =>
      now.kind === "answer"
        ? { ...now, nameQuestion: true, followupProblem: null }
        : now,
    );
    setPending(null);
  }, []);

  return { shown, pending, ask, runFollowup, cancel, showEarlier };
}
