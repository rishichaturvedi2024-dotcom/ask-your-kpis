import { render, screen, within } from "@testing-library/react";
import userEvent from "@testing-library/user-event";
import { expect, it } from "vitest";
import { answer, flat, onePoint, yearApart, zeroBaseline } from "../dev/fixtures";
import { TrendChart } from "./TrendChart";

const front = () => screen.queryByTestId("front");

it("draws a falling front between neighbouring months and names the scale's start", () => {
  render(<TrendChart facts={answer.facts!} />);
  expect(front()).toHaveClass("front-down");
  expect(front()).toHaveTextContent("Down 14.2%");
  expect(front()).not.toHaveAttribute("data-spans");
  expect(screen.getByText("Scale starts at $800K, not zero")).toBeVisible();
});

it("draws a rising front", () => {
  render(<TrendChart facts={zeroBaseline.facts!} />);
  expect(front()).toHaveClass("front-up");
  expect(front()).toHaveTextContent("Up $5,000");
  expect(screen.getByText("Scale starts at zero")).toBeVisible();
});

it("covers the whole stretch when the months are apart", () => {
  render(<TrendChart facts={yearApart.facts!} />);
  expect(front()).toHaveAttribute("data-spans", "true");
});

it("has no front when nothing changed", () => {
  render(<TrendChart facts={flat.facts!} />);
  expect(front()).toBeNull();
});

it("replaces a one-month trend with a sentence", () => {
  render(<TrendChart facts={onePoint.facts!} />);
  expect(screen.getByText(/returned only March 2026/)).toBeVisible();
  expect(screen.queryByRole("slider")).toBeNull();
});

it("reads every month by keyboard and in a table", async () => {
  const user = userEvent.setup();
  render(<TrendChart facts={answer.facts!} />);
  const slider = screen.getByRole("slider");
  await user.tab();
  expect(slider).toHaveFocus();
  expect(slider).toHaveAttribute("aria-valuetext", "March 2026: $863,884");
  await user.keyboard("{ArrowLeft}");
  expect(slider).toHaveAttribute("aria-valuetext", "February 2026: $1,007,064");
  await user.keyboard("{Home}{ArrowLeft}");
  expect(slider).toHaveAttribute("aria-valuetext", "March 2025: $976,859");
  await user.click(screen.getByText("Show the monthly figures"));
  expect(within(screen.getByRole("table")).getAllByRole("row")).toHaveLength(14);
});
