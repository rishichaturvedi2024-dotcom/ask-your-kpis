import { isAnswer, isHealth } from "./shape";
import { SERVER_CODES, type Answer, type Health, type Problem, type ProblemCode } from "./types";

export interface Client {
  ask(question: string, signal: AbortSignal): Promise<Answer>;
  runFollowup(id: string, signal: AbortSignal): Promise<Answer>;
  health(signal: AbortSignal): Promise<Health>;
}

export class ProblemError extends Error {
  readonly problem: Problem;
  constructor(code: ProblemCode, message: string) {
    super(message);
    this.problem = { code, message };
  }
}

const unreachable = () =>
  new ProblemError("unreachable", "No usable reply came from the app. Check your connection, then ask again. If you run the app yourself, check that it is started.");

const unreadable = () =>
  new ProblemError("unknown", "The server sent a reply this page cannot read. Try again.");

async function request<T>(
  path: string,
  init: RequestInit,
  fits: (value: unknown) => value is T,
): Promise<T> {
  let response: Response;
  try {
    response = await fetch(path, init);
  } catch {
    throw unreachable();
  }
  const body: unknown = await response.json().catch(() => null);
  const fields = typeof body === "object" && body !== null ? (body as Record<string, unknown>) : null;
  if (!response.ok) {
    const code = SERVER_CODES.find((known) => known === fields?.code);
    if (code && typeof fields?.message === "string") throw new ProblemError(code, fields.message);
    throw unreachable();
  }
  // Not JSON: something other than the app replied, such as a proxy.
  if (!fields) throw unreachable();
  if (!fits(body)) throw unreadable();
  return body;
}

function newId(): string {
  // randomUUID exists only on https and localhost.
  return crypto.randomUUID?.() ?? Array.from(crypto.getRandomValues(new Uint32Array(4))).join("-");
}

let memoryId: string | undefined;

/** One id per browser tab, so a reload does not reset the session's question count. */
function sessionId(): string {
  try {
    const saved = sessionStorage.getItem("session_id") ?? newId();
    sessionStorage.setItem("session_id", saved);
    return saved;
  } catch {
    return (memoryId ??= newId());
  }
}

const post = (body: object, signal: AbortSignal): RequestInit => ({
  method: "POST",
  headers: { "Content-Type": "application/json" },
  body: JSON.stringify(body),
  signal,
});

export const client: Client = {
  ask: (question, signal) =>
    request("/api/ask", post({ question, session_id: sessionId() }, signal), isAnswer),
  runFollowup: (id, signal) =>
    request(
      `/api/followups/${encodeURIComponent(id)}/run`,
      post({ session_id: sessionId() }, signal),
      isAnswer,
    ),
  health: (signal) => request("/api/health", { signal }, isHealth),
};
