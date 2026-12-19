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

test("a date is replaced as a whole", () => {
  expect(diff('"14 March 2026"', '"2026-03-14"')).toEqual([
    { kind: "same", text: '"' },
    { kind: "removed", text: "14 March 2026" },
    { kind: "added", text: "2026-03-14" },
    { kind: "same", text: '"' },
  ]);
});

test("a changed phrase is marked once", () => {
  expect(diff("We will refund you", "The team can check you")).toEqual([
    { kind: "removed", text: "We will refund" },
    { kind: "added", text: "The team can check" },
    { kind: "same", text: " you" },
  ]);
});

test("a rewritten sentence is marked in one piece, even when one word stayed", () => {
  expect(diff("feat: add refund function", "docs: explain refund amount in cents")).toEqual([
    { kind: "removed", text: "feat" },
    { kind: "added", text: "docs" },
    { kind: "same", text: ": " },
    { kind: "removed", text: "add refund function" },
    { kind: "added", text: "explain refund amount in cents" },
  ]);
});
