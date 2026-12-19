import { cleanup, render, screen } from "@testing-library/react";
import userEvent from "@testing-library/user-event";
import { mistakes, Replay } from "./Replay";
import replay from "./replay.json";

afterEach(cleanup);

test("mistakes are named from the recorded answers", () => {
  const counts = replay.steps.map((step) => [
    mistakes(step.without, step.wanted).length,
    mistakes(step.with, step.wanted).length,
  ]);
  expect(mistakes(replay.steps[0]!.with, replay.steps[0]!.wanted)).toEqual([
    "wrapped in a code block",
    "order_id",
    "request",
  ]);
  // The page says that corrections leave one mistake. The recording must agree.
  expect(counts.slice(1).every(([without, taught]) => taught === 1 && without! >= 3)).toBe(true);
});

test("a visitor can correct every email and start again", async () => {
  const user = userEvent.setup();
  render(<Replay />);
  for (let i = 1; i <= replay.steps.length; i++) {
    expect(screen.getByText(`Email ${i} of 6`)).toBeTruthy();
    expect(Boolean(screen.queryByText("Without them"))).toBe(i > 1);
    await user.click(screen.getByRole("button", { name: "Correct the answer" }));
    expect(document.querySelector("ins.written, del.struck")).toBeTruthy();
    await user.click(screen.getByRole("button", { name: i < 6 ? "Send the next email" : "Start again" }));
  }
  expect(screen.getByText("Email 1 of 6")).toBeTruthy();
});
