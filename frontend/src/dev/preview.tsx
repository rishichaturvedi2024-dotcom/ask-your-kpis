// Development only: open /fixtures.html?state=answer on the dev server. Never part of the build.
import { createRoot } from "react-dom/client";
import { App } from "../App";
import { ProblemError, type Client } from "../api";
import type { Answer } from "../types";
import "../styles";
import * as fixtures from "./fixtures";

const ANSWERS: Record<string, Answer> = {
  answer: fixtures.answer,
  bare: fixtures.bare,
  rate: fixtures.rate,
  average: fixtures.average,
  year: fixtures.yearApart,
  flat: fixtures.flat,
  zero: fixtures.zeroBaseline,
  one: fixtures.onePoint,
  shop: fixtures.shopAnswer,
  not_covered: fixtures.notCovered,
};

const state = new URLSearchParams(location.search).get("state") ?? "empty";
const problem = fixtures.PROBLEMS.find((each) => each.code === state);

const client: Client = {
  ask: () => {
    if (problem) return Promise.reject(new ProblemError(problem.code, problem.message));
    const found = ANSWERS[state];
    return found ? Promise.resolve(found) : new Promise(() => {});
  },
  runFollowup: () => Promise.resolve(fixtures.followupAnswer),
  health: () =>
    Promise.resolve(state === "empty_down" ? { ...fixtures.health, model: "down" } : fixtures.health),
};

createRoot(document.getElementById("root")!).render(<App clients={{ sample: client, shop: client }} />);

if (!state.startsWith("empty")) {
  const question = ANSWERS[state]?.question ?? fixtures.answer.question;
  const timer = setInterval(() => {
    const box = document.querySelector("textarea");
    if (!box) return;
    clearInterval(timer);
    Object.getOwnPropertyDescriptor(HTMLTextAreaElement.prototype, "value")!.set!.call(box, question);
    box.dispatchEvent(new Event("input", { bubbles: true }));
    box.form!.requestSubmit();
  }, 20);
}
