import { diff } from "./diff";

const before = (parts: ReturnType<typeof diff>) =>
  parts.filter((p) => p.kind !== "added").map((p) => p.text).join("");
const after = (parts: ReturnType<typeof diff>) =>
  parts.filter((p) => p.kind !== "removed").map((p) => p.text).join("");

test.each([
  ["", ""],
  ["", "new"],
  ["old", ""],
  ["same text", "same text"],
  ['{\n  "date": "14 March 2026"\n}', '{"date": "2026-03-14"}'],
  ["Hi Ana!\n\nWe will refund you.", "Hi Ana,\n\nThe team will check."],
])("both texts can be rebuilt from the parts (%#)", (a, b) => {
  expect(before(diff(a, b))).toBe(a);
  expect(after(diff(a, b))).toBe(b);
});

test("only the changed word is marked", () => {
  expect(diff("due on Friday", "due on Monday")).toEqual([
    { kind: "same", text: "due on " },
    { kind: "removed", text: "Friday" },
    { kind: "added", text: "Monday" },
  ]);
});
