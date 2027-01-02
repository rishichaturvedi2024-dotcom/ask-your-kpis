import { afterEach, describe, expect, it, vi } from "vitest";
import { clients, ProblemError } from "./api";
import * as fixtures from "./dev/fixtures";

const { answer, health, notCovered, shopAnswer, PROBLEMS } = fixtures;
const client = clients.sample;

const signal = new AbortController().signal;
const reply = (status: number, body: string) =>
  vi.stubGlobal("fetch", vi.fn().mockResolvedValue(new Response(body, { status })));
const problemOf = (promise: Promise<unknown>) =>
  promise.then(
    () => null,
    (error: unknown) => (error instanceof ProblemError ? error.problem : error),
  );

afterEach(() => vi.unstubAllGlobals());

describe("client", () => {
  it("sends the question with one session id per tab", async () => {
    vi.stubGlobal(
      "fetch",
      vi.fn().mockImplementation(async () => new Response(JSON.stringify(answer))),
    );
    await client.ask("Why?", signal);
    await client.runFollowup("a/b", signal);
    const calls = vi.mocked(fetch).mock.calls;
    expect(calls[0]![0]).toBe("/api/ask");
    expect(calls[1]![0]).toBe("/api/followups/a%2Fb/run");
    const [first, second] = calls.map((call) => JSON.parse(String(call[1]!.body)));
    expect(first).toEqual({ question: "Why?", session_id: expect.any(String), data: "sample" });
    expect(second).toEqual({ session_id: first.session_id, data: "sample" });
  });

  it.each(PROBLEMS)("passes on $code, with a null question", async (problem) => {
    reply(503, JSON.stringify({ ...problem, question: null }));
    expect(await problemOf(client.ask("Why?", signal))).toEqual(problem);
  });

  it.each([
    ["a failed fetch", () => vi.stubGlobal("fetch", vi.fn().mockRejectedValue(new TypeError()))],
    ["an empty 500 from the proxy", () => reply(500, "")],
    ["a page that is not JSON", () => reply(200, "<html></html>")],
    ["an unknown error body", () => reply(400, '{"detail":"no"}')],
  ])("treats %s as the app not responding", async (_, arrange) => {
    arrange();
    expect(await problemOf(client.health(signal))).toMatchObject({ code: "unreachable" });
  });

  it("accepts every kind of answer the page is designed for", async () => {
    const answers = Object.values(fixtures).filter(
      (each) => typeof each === "object" && "usage" in each && each !== shopAnswer,
    );
    expect(answers.length).toBeGreaterThan(5);
    for (const each of answers) {
      reply(200, JSON.stringify(each));
      expect(await client.ask("Why?", signal)).toEqual(each);
    }
    reply(200, JSON.stringify(health));
    expect(await client.health(signal)).toEqual(health);
  });

  it("asks the real shop's data, and gives its money a pound sign", async () => {
    const sent = { ...shopAnswer, facts: { ...shopAnswer.facts!, unit: "currency" } };
    vi.stubGlobal(
      "fetch",
      vi.fn().mockImplementation(async (path: string) =>
        new Response(JSON.stringify(path.startsWith("/api/health") ? health : sent)),
      ),
    );
    expect(await clients.shop.ask("Why?", signal)).toEqual(shopAnswer);
    expect(await clients.shop.runFollowup("a", signal)).toEqual(shopAnswer);
    await clients.shop.health(signal);
    const calls = vi.mocked(fetch).mock.calls;
    for (const call of calls.slice(0, 2)) {
      expect(JSON.parse(String(call[1]!.body))).toMatchObject({ data: "shop" });
    }
    expect(calls[2]![0]).toBe("/api/health?data=shop");
  });

  const facts = answer.facts!;
  it.each([
    ["an empty object", {}],
    ["empty facts", { ...answer, facts: {} }],
    ["an answer without facts", { ...answer, facts: null }],
    ["a refusal with facts", { ...notCovered, facts }],
    ["no focus value", { ...answer, facts: { ...facts, focus: { period: "2026-03" } } }],
    ["a figure that is text", { ...answer, facts: { ...facts, delta: "-1" } }],
    ["an unknown currency", { ...answer, facts: { ...facts, currency: "€" } }],
    ["an unknown unit", { ...answer, facts: { ...facts, unit: "euro" } }],
    ["a month that is no month", { ...answer, facts: { ...facts, trend: [{ period: "2026-13", value: 1 }] } }],
    ["a broken region", { ...answer, facts: { ...facts, by_segment: [{ segment: "West" }] } }],
    ["a follow-up without SQL", { ...answer, followup: { id: "a", question: "Why?" } }],
  ])("calls a reply with %s unreadable", async (_, body) => {
    reply(200, JSON.stringify(body));
    expect(await problemOf(client.ask("Why?", signal))).toMatchObject({ code: "unknown" });
  });

  it("calls a broken health reply unreadable", async () => {
    reply(200, JSON.stringify({ ...health, months_covered: { from: "2025-01" } }));
    expect(await problemOf(client.health(signal))).toMatchObject({ code: "unknown" });
  });
});
