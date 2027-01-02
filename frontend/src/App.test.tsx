import { act, render, screen, waitFor, within } from "@testing-library/react";
import userEvent from "@testing-library/user-event";
import { beforeEach, describe, expect, it, vi } from "vitest";
import { App } from "./App";
import { ProblemError, type Client } from "./api";
import { DATA } from "./data";
import * as fixtures from "./dev/fixtures";
import type { Answer } from "./types";

const EXAMPLES = DATA.sample.examples;
const QUESTION = "Why did revenue drop in March?";

function setup(overrides: Partial<Client> = {}) {
  const client = {
    ask: vi.fn<Client["ask"]>().mockResolvedValue(fixtures.answer),
    runFollowup: vi.fn<Client["runFollowup"]>().mockResolvedValue(fixtures.followupAnswer),
    health: vi.fn<Client["health"]>().mockResolvedValue(fixtures.health),
    ...overrides,
  };
  const shop = {
    ask: vi.fn<Client["ask"]>().mockResolvedValue(fixtures.shopAnswer),
    runFollowup: vi.fn<Client["runFollowup"]>(),
    health: vi.fn<Client["health"]>().mockResolvedValue(fixtures.shopHealth),
  };
  render(<App clients={{ sample: client, shop }} />);
  return { client, shop, user: userEvent.setup() };
}

const box = () => screen.getByRole("textbox", { name: /your question/i });
const bigNumber = () => screen.queryByText("$863,884", { selector: ".number *" });
const heading = (name: string | RegExp) => screen.findByRole("heading", { name });
const fail = (code: (typeof fixtures.PROBLEMS)[number]["code"]) =>
  new ProblemError(code, fixtures.PROBLEMS.find((each) => each.code === code)?.message ?? "No reply");

async function show(answer: Answer) {
  const runFollowup = vi.fn<Client["runFollowup"]>().mockResolvedValue(fixtures.followupAnswer);
  const result = { ...setup({ ask: vi.fn().mockResolvedValue(answer), runFollowup }), runFollowup };
  await result.user.type(box(), `${QUESTION}{Enter}`);
  await waitFor(() => expect(screen.queryByText(/so far/)).not.toBeInTheDocument());
  return result;
}

beforeEach(() => sessionStorage.clear());

describe("empty", () => {
  it("shows the covered months and examples that fill the box and ask", async () => {
    const reply = { ...fixtures.rate, question: EXAMPLES[1]! };
    const { client, user } = setup({ ask: vi.fn().mockResolvedValue(reply) });
    expect(await screen.findByText("Synthetic data, January 2025 to December 2026")).toBeVisible();
    for (const example of EXAMPLES) expect(screen.getByRole("button", { name: example })).toBeVisible();
    await user.click(screen.getByRole("button", { name: EXAMPLES[1] }));
    expect(box()).toHaveValue(EXAMPLES[1]);
    expect(client.ask).toHaveBeenCalledExactlyOnceWith(EXAMPLES[1], expect.any(AbortSignal));
    // The button that was pressed is gone, so focus lands on the result.
    expect(await heading("Churn rate, March 2026")).toHaveFocus();
    expect(screen.queryByText(/^Answer to:/)).not.toBeInTheDocument();
  });

  it.each([
    [{ ...fixtures.health, db: "down", months_covered: null }, /database is not responding/],
    [{ ...fixtures.health, model: "down" }, /model is not responding/],
    [{ ...fixtures.health, model: "not_configured" }, /No model is set up/],
  ] as const)("warns early when a part is down", async (health, text) => {
    setup({ health: vi.fn().mockResolvedValue(health) });
    expect(await screen.findByText(text)).toBeVisible();
  });

  it("says so when the server cannot be reached", async () => {
    setup({ health: vi.fn().mockRejectedValue(fail("unreachable" as never)) });
    expect(await screen.findByText(/app is not responding/)).toBeVisible();
    expect(screen.getByText("Synthetic data, months not available")).toBeVisible();
  });
});

describe("the question box", () => {
  it("refuses an empty question without asking", async () => {
    const { client, user } = setup();
    await user.click(screen.getByRole("button", { name: "Ask" }));
    expect(screen.getByText("Type a question first.")).toBeVisible();
    expect(box()).toHaveFocus();
    expect(client.ask).not.toHaveBeenCalled();
  });

  it("counts near the limit and refuses 501 characters", async () => {
    const { client, user } = setup();
    await user.click(box());
    await user.paste("a".repeat(399));
    expect(screen.queryByText(/of 500 characters/)).not.toBeInTheDocument();
    await user.paste("a".repeat(101));
    expect(screen.getByText("500 of 500 characters")).toBeVisible();
    await user.paste("a");
    expect(screen.getByText(/Too long by 1/)).toBeVisible();
    await user.keyboard("{Enter}");
    expect(client.ask).not.toHaveBeenCalled();
    await user.keyboard("{Backspace}{Enter}");
    expect(client.ask).toHaveBeenCalledOnce();
  });
});

describe("loading", () => {
  it("shows elapsed time and can be cancelled, which drops the late answer", async () => {
    let finish!: (answer: Answer) => void;
    const ask = vi.fn<Client["ask"]>(() => new Promise((resolve) => (finish = resolve)));
    const { user } = setup({ ask });
    await user.type(box(), `${QUESTION}{Enter}`);
    expect(await heading("Working on your question")).toBeVisible();
    expect(screen.getByText(/so far/)).toHaveTextContent("0 seconds so far");
    expect(screen.queryByText(/%/)).not.toBeInTheDocument();
    // One voice: the wait is announced once, not by two live regions.
    const spoken = screen.getAllByRole("status").filter((each) => each.textContent);
    expect(spoken.map((each) => each.textContent)).toEqual([
      "Working on your question. This can take a minute.",
    ]);
    await user.click(screen.getByRole("button", { name: "Cancel" }));
    expect(ask.mock.calls[0]![1].aborted).toBe(true);
    await act(async () => finish(fixtures.answer));
    expect(bigNumber()).not.toBeInTheDocument();
    expect(box()).toHaveValue(QUESTION);
    expect(box()).toHaveFocus();
  });

  it("ignores an older answer once a newer question is asked", async () => {
    const finish: ((answer: Answer) => void)[] = [];
    const ask = vi.fn<Client["ask"]>(() => new Promise((resolve) => finish.push(resolve)));
    const { user } = setup({ ask });
    await user.type(box(), "First{Enter}");
    await user.keyboard("{Enter}");
    expect(ask).toHaveBeenCalledOnce();
    await user.clear(box());
    await user.type(box(), "Second{Enter}");
    await act(async () => finish[1]!(fixtures.flat));
    await act(async () => finish[0]!(fixtures.answer));
    expect(await heading("Orders, March 2026")).toBeVisible();
    expect(bigNumber()).not.toBeInTheDocument();
  });
});

describe("answer", () => {
  it("gives the answer first, then the graph, and announces the result", async () => {
    await show(fixtures.answer);
    const text = document.querySelector("main")!.textContent!;
    const order = ["$863,884", "Down $143,180 (14.2%)", "Hypothesis, not a measurement", "Revenue by month", "Where it moved", "against its own February 2026 figure", "Suggested follow-up", "Show the SQL behind this answer", "What else moved"];
    const places = order.map((part) => text.indexOf(part));
    expect(places).not.toContain(-1);
    expect(places).toEqual([...places].sort((a, b) => a - b));
    expect(screen.getByText(/^Revenue, March 2026: \$863,884\. Down/)).toHaveAttribute("role", "status");
    expect(screen.getByText(/^Medium confidence/)).toBeVisible();
    expect(screen.getByText(/A model writes the query and the hypothesis/)).toBeVisible();
    expect(box()).toHaveValue(QUESTION);
    expect(box()).toHaveFocus();
  });

  it("names its question once the box holds another one", async () => {
    const { user } = await show(fixtures.answer);
    expect(screen.queryByText(/^Answer to:/)).not.toBeInTheDocument();
    await user.clear(box());
    await user.type(box(), "October orders?");
    expect(screen.getByText(`Answer to: ${QUESTION}`)).toBeVisible();
  });

  it("shows the split and the other measures with words for direction", async () => {
    await show(fixtures.answer);
    const west = within(screen.getByRole("main")).getAllByRole("listitem")[0]!;
    expect(west).toHaveTextContent("WestDown $142,31042.9%");
    const spend = screen.getByRole("row", { name: /Marketing spend/ });
    expect(spend).toHaveTextContent("Down 64.4%");
    expect(spend).toHaveTextContent("$29,180 to $10,375");
  });

  it("keeps the SQL one step away and copies it", async () => {
    const { user } = await show(fixtures.bare);
    const sql = document.querySelector("pre")!;
    expect(sql).toHaveTextContent(fixtures.bare.sql!);
    expect(sql).not.toBeVisible();
    await user.click(screen.getByText("Show the SQL behind this answer"));
    expect(sql).toBeVisible();
    await user.click(screen.getByRole("button", { name: "Copy SQL" }));
    expect(await navigator.clipboard.readText()).toBe(fixtures.bare.sql);
    expect(await screen.findByText("Copied")).toBeVisible();
  });

  it("draws no bar for a region that did not move", async () => {
    await show(fixtures.flat);
    const west = screen.getByText("West").closest("li")!;
    expect(west).toHaveTextContent("WestNo change");
    expect(west.querySelector("[class^='bar-']")).toBeNull();
  });

  it("stands without a hypothesis or a follow-up", async () => {
    await show(fixtures.bare);
    expect(bigNumber()).toBeVisible();
    expect(await heading("No hypothesis this time")).toBeVisible();
    expect(screen.queryByText("Suggested follow-up")).not.toBeInTheDocument();
  });

  it("explains a missing split and a missing percentage", async () => {
    await show(fixtures.zeroBaseline);
    expect(screen.getByText("The query did not return a split by region.")).toBeVisible();
    expect(screen.getByText(/earlier figure is zero/)).toBeVisible();
    expect(document.body).not.toHaveTextContent(/null|NaN|Infinity/);
  });

  it("describes a rate in points and never splits it", async () => {
    await show(fixtures.rate);
    expect(screen.getByText("Up 0.4 points", { selector: "b" })).toBeVisible();
    expect(screen.getByText(/those cannot be added up/)).toBeVisible();
  });

  it("renders server text as text", async () => {
    await show({
      ...fixtures.answer,
      hypothesis: { text: "<img src=x onerror=alert(1)>", confidence: "low" },
    });
    expect(screen.getByText("<img src=x onerror=alert(1)>")).toBeVisible();
    expect(document.querySelector("img")).toBeNull();
  });

  it("says what the table holds when a question is not covered", async () => {
    await show(fixtures.notCovered);
    expect(await heading("Not covered by this table")).toBeVisible();
    expect(screen.getByText(fixtures.notCovered.message!)).toBeVisible();
    expect(box()).toHaveValue(QUESTION);
  });
});

describe("errors", () => {
  const titles = new Set<string>();

  it.each(fixtures.PROBLEMS)("$code has its own title and keeps the question", async (problem) => {
    const { user } = setup({ ask: vi.fn().mockRejectedValue(fail(problem.code)) });
    await user.type(box(), `${QUESTION}{Enter}`);
    const message = await screen.findByText(problem.message);
    expect(message).toBeVisible();
    const title = within(screen.getByRole("main")).getByRole("heading").textContent!;
    expect(titles).not.toContain(title);
    titles.add(title);
    expect(box()).toHaveValue(QUESTION);
  });

  it("names the failed question once the box holds another, and retries that one", async () => {
    const ask = vi.fn<Client["ask"]>().mockRejectedValue(fail("model_down"));
    const { user } = setup({ ask });
    await user.type(box(), `${QUESTION}{Enter}`);
    expect(await screen.findByText(/still in the box/)).toBeVisible();
    await user.clear(box());
    await user.type(box(), "October orders?");
    expect(screen.getByText(`You asked: ${QUESTION}`)).toBeVisible();
    expect(screen.queryByText(/still in the box/)).not.toBeInTheDocument();
    await user.click(screen.getByRole("button", { name: "Ask again" }));
    expect(ask.mock.calls[1]![0]).toBe(QUESTION);
    expect(box()).toHaveValue("October orders?");
  });

  it("asks again with the text in the box", async () => {
    const ask = vi.fn<Client["ask"]>().mockRejectedValueOnce(fail("model_down"));
    ask.mockResolvedValue(fixtures.answer);
    const { user } = setup({ ask });
    await user.type(box(), `${QUESTION}{Enter}`);
    await user.click(await screen.findByRole("button", { name: "Ask again" }));
    expect(await heading("Revenue, March 2026")).toBeVisible();
    expect(ask).toHaveBeenCalledTimes(2);
    expect(ask.mock.calls[1]![0]).toBe(QUESTION);
  });
});

describe("follow-up", () => {
  const run = () => screen.getByRole("button", { name: "Run follow-up" });

  it("shows its question and SQL and runs only when clicked", async () => {
    const { runFollowup, user } = await show(fixtures.answer);
    const { question, sql, id } = fixtures.answer.followup!;
    expect(screen.getByText(question)).toBeVisible();
    const shownSql = screen.getAllByLabelText("SQL query").find((block) => block.closest("details")!.open)!;
    expect(shownSql).toBeVisible();
    expect(shownSql).toHaveTextContent(sql);
    expect(run().compareDocumentPosition(shownSql)).toBe(Node.DOCUMENT_POSITION_FOLLOWING);
    expect(runFollowup).not.toHaveBeenCalled();
    await user.click(run());
    expect(runFollowup).toHaveBeenCalledExactlyOnceWith(id, expect.any(AbortSignal));
    expect(await heading("Marketing spend in West, April 2026")).toHaveFocus();
    expect(screen.getByText(`Answer to: ${question}`)).toBeVisible();
    expect(screen.getByText(/covers West only/)).toBeVisible();
    expect(box()).toHaveValue(QUESTION);
  });

  it("can run again after db_down and keeps the first answer", async () => {
    const { runFollowup, user } = await show(fixtures.answer);
    runFollowup.mockRejectedValue(fail("db_down"));
    await user.click(run());
    expect(await heading("The database is down")).toHaveFocus();
    expect(bigNumber()).toBeVisible();
    expect(run()).toBeEnabled();
    expect(screen.getByText(/It gave no answer yet/)).toBeVisible();
    expect(screen.queryByText(/Not run yet/)).not.toBeInTheDocument();
  });

  it("is never said to be unused once it has failed, even after another question", async () => {
    const { client, runFollowup, user } = await show(fixtures.answer);
    expect(screen.getByText(/Not run yet/)).toBeVisible();
    runFollowup.mockRejectedValue(fail("db_down"));
    await user.click(run());
    vi.mocked(client.ask).mockReturnValue(new Promise(() => {}));
    await user.type(box(), " again{Enter}");
    await user.click(screen.getByRole("button", { name: "Cancel" }));
    expect(screen.getByText(/It gave no answer yet/)).toBeVisible();
    expect(screen.queryByText(/Not run yet/)).not.toBeInTheDocument();
  });

  it.each(["followup_gone", "session_limit"] as const)(
    "is used up after %s",
    async (code) => {
      const { runFollowup, user } = await show(fixtures.answer);
      runFollowup.mockRejectedValue(fail(code));
      await user.click(run());
      expect(await screen.findByText(/cannot be run again/)).toBeVisible();
      expect(screen.queryByRole("button", { name: "Run follow-up" })).not.toBeInTheDocument();
    },
  );

  it("can run again after a server error, which leaves it in place", async () => {
    const { runFollowup, user } = await show(fixtures.answer);
    runFollowup.mockRejectedValue(fail("bad_model_output"));
    await user.click(run());
    expect(await heading("No usable answer came back")).toHaveFocus();
    expect(run()).toBeEnabled();
    expect(screen.queryByText(/cannot be run again/)).not.toBeInTheDocument();
  });

  it("is not offered again after a cancelled run", async () => {
    const { runFollowup, user } = await show(fixtures.answer);
    runFollowup.mockReturnValue(new Promise(() => {}));
    await user.click(run());
    await user.click(screen.getByRole("button", { name: "Cancel" }));
    expect(bigNumber()).toBeVisible();
    expect(screen.getByText(/You stopped this after it was sent/)).toBeVisible();
    expect(screen.queryByRole("button", { name: "Run follow-up" })).not.toBeInTheDocument();
  });

  it("is not offered again when another question took its place", async () => {
    const { client, runFollowup, user } = await show(fixtures.answer);
    runFollowup.mockReturnValue(new Promise(() => {}));
    await user.click(run());
    vi.mocked(client.ask).mockReturnValue(new Promise(() => {}));
    await user.clear(box());
    await user.type(box(), "October orders?{Enter}");
    await user.click(screen.getByRole("button", { name: "Cancel" }));
    expect(bigNumber()).toBeVisible();
    expect(screen.queryByRole("button", { name: "Run follow-up" })).not.toBeInTheDocument();
  });
});

describe("an earlier answer", () => {
  it("can be brought back after a later question fails, twice in a row too", async () => {
    const { client, user } = await show(fixtures.answer);
    vi.mocked(client.ask).mockRejectedValue(fail("bad_model_output"));
    await user.clear(box());
    await user.type(box(), "October orders?{Enter}");
    await user.click(await screen.findByRole("button", { name: "Ask again" }));
    await user.click(await screen.findByRole("button", { name: "Show the earlier answer" }));
    expect(bigNumber()).toBeVisible();
    expect(screen.getByText(`Answer to: ${QUESTION}`)).toBeVisible();
  });

  it("can be brought back from a question the table does not cover, and later ones", async () => {
    const { client, user } = await show(fixtures.answer);
    vi.mocked(client.ask).mockResolvedValueOnce(fixtures.notCovered);
    await user.clear(box());
    await user.type(box(), "What is our share price?{Enter}");
    expect(await screen.findByRole("button", { name: "Show the earlier answer" })).toBeVisible();
    vi.mocked(client.ask).mockRejectedValueOnce(fail("db_down"));
    await user.type(box(), "?{Enter}");
    await screen.findByRole("button", { name: "Ask again" });
    await user.click(screen.getByRole("button", { name: "Show the earlier answer" }));
    expect(bigNumber()).toBeVisible();
  });

  it("is not offered when there was none", async () => {
    const { user } = setup({ ask: vi.fn().mockRejectedValue(fail("model_down")) });
    await user.type(box(), `${QUESTION}{Enter}`);
    expect(await screen.findByRole("button", { name: "Ask again" })).toBeVisible();
    expect(screen.queryByRole("button", { name: /earlier/ })).not.toBeInTheDocument();
  });
});

describe("when the app is down", () => {
  it("asks again by itself, and takes the warning away", async () => {
    vi.useFakeTimers({ shouldAdvanceTime: true });
    try {
      const health = vi.fn<Client["health"]>().mockRejectedValueOnce(fail("unreachable"));
      health.mockResolvedValue(fixtures.health);
      setup({ health });
      expect(await screen.findByText(/The app is not responding, so/)).toBeVisible();
      expect(screen.queryByText(/A model/)).not.toBeInTheDocument();
      await act(() => vi.advanceTimersByTimeAsync(11_000));
      expect(screen.queryByText(/The app is not responding, so/)).not.toBeInTheDocument();
      await act(() => vi.advanceTimersByTimeAsync(60_000));
      expect(health).toHaveBeenCalledTimes(2);
    } finally {
      vi.useRealTimers();
    }
  });
});

describe("the online demo, where fixed rules write", () => {
  const health = vi.fn<Client["health"]>();
  const online = (overrides: Partial<Client> = {}) => {
    health.mockResolvedValue({ ...fixtures.health, writer: "rules", model_name: "fixed rules" });
    return setup({ health, ...overrides });
  };

  it("says so on the start page and in the footer", async () => {
    online();
    expect(await screen.findByText(/This is the online demo/)).toBeVisible();
    expect(screen.getByText(/fixed rules write the query and the hypothesis/)).toBeVisible();
    expect(screen.queryByText(/A model/)).not.toBeInTheDocument();
    expect(screen.getByText(/written by fixed rules/)).toBeVisible();
  });

  it("promises no wait for a model", async () => {
    const { user } = online({ ask: vi.fn().mockReturnValue(new Promise(() => {})) });
    await screen.findByText(/This is the online demo/);
    await user.type(box(), `${QUESTION}{Enter}`);
    expect(screen.getByText(/takes a second or two/)).toBeVisible();
    expect(screen.queryByText(/local model/)).not.toBeInTheDocument();
  });

  it("names the rules, not a model, beside the hypothesis and the SQL", async () => {
    const { user } = online();
    await screen.findByText(/This is the online demo/);
    await user.type(box(), `${QUESTION}{Enter}`);
    expect(await screen.findByText(/Written by fixed rules from the figures/)).toBeVisible();
    expect(screen.queryByText(/Written by a model/)).not.toBeInTheDocument();
  });
});

describe("the switch", () => {
  const pick = (name: string) => screen.getByRole("radio", { name });

  it("starts with the made-up data and asks the real shop once it is picked", async () => {
    const { client, shop, user } = setup();
    expect(pick("Made-up company")).toBeChecked();
    expect(shop.health).not.toHaveBeenCalled();
    await user.click(pick("Real shop"));
    expect(pick("Real shop")).toBeChecked();
    expect(await screen.findByText("Real sales data, January 2010 to November 2011")).toBeVisible();
    expect(screen.queryByText(/synthetic/i)).not.toBeInTheDocument();
    expect(screen.getByRole("link", { name: /Online Retail II/ })).toHaveAttribute(
      "href",
      "https://archive.ics.uci.edu/dataset/502/online+retail+ii",
    );
    await user.click(screen.getByRole("button", { name: DATA.shop.examples[0] }));
    expect(await screen.findByText("£775,572", { selector: ".number *" })).toBeVisible();
    expect(document.querySelector("main")).not.toHaveTextContent("$");
    expect(client.ask).not.toHaveBeenCalled();
  });

  it("keeps the last answer of each data set, and never shows one under the other", async () => {
    const { client, user } = setup();
    await user.type(box(), `${QUESTION}{Enter}`);
    expect(await heading("Revenue, March 2026")).toBeVisible();
    await user.click(pick("Real shop"));
    expect(bigNumber()).not.toBeInTheDocument();
    expect(box()).toHaveValue(QUESTION);
    expect(pick("Real shop")).toHaveFocus();
    await user.click(pick("Made-up company"));
    expect(bigNumber()).toBeVisible();
    expect(client.ask).toHaveBeenCalledOnce();
  });

  it("drops a question that is still running", async () => {
    let finish!: (answer: Answer) => void;
    const ask = vi.fn<Client["ask"]>(() => new Promise((resolve) => (finish = resolve)));
    const { user } = setup({ ask });
    await user.type(box(), `${QUESTION}{Enter}`);
    await user.click(pick("Real shop"));
    expect(ask.mock.calls[0]![1].aborted).toBe(true);
    await act(async () => finish(fixtures.answer));
    expect(bigNumber()).not.toBeInTheDocument();
    expect(await heading(/Start with one of these/)).toBeVisible();
  });

  it("remembers the choice when the page is reloaded", async () => {
    sessionStorage.setItem("data", "shop");
    const { client } = setup();
    expect(pick("Real shop")).toBeChecked();
    expect(await screen.findByText(/^Real sales data, January 2010/)).toBeVisible();
    expect(client.health).not.toHaveBeenCalled();
  });
});
