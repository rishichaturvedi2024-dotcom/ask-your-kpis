import { afterEach, describe, expect, it, vi } from "vitest";
import { client, ProblemError } from "./api";
import { answer, PROBLEMS } from "./dev/fixtures";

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
    expect(first).toEqual({ question: "Why?", session_id: expect.any(String) });
    expect(second).toEqual({ session_id: first.session_id });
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
});
