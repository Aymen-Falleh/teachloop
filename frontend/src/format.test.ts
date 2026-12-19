import { asWritten, headline, joinJson, readable, readDiff, spreadJson } from "./format";

const compact = '{"name": "Ana, {Lee}", "tags": ["a", "b"], "total": 1.10, "note": null}';

test("JSON gets one field per line and nothing but spaces changes", () => {
  const spread = '{\n  "name": "Ana, {Lee}",\n  "tags": ["a", "b"],\n  "total": 1.10,\n  "note": null\n}';
  expect(readable(compact)).toBe(spread);
  expect(readable(spread)).toBe(spread);
  expect(joinJson(spread)).toBe(compact);
});

test.each(["{}", "[]", '{"a": {}}', '[{"a": 1}, {"b": [2]}]', '{"q": "say \\"hi\\""}'])(
  "spreading and joining %s keeps it the same",
  (text) => {
    expect(JSON.parse(spreadJson(text))).toEqual(JSON.parse(text));
    expect(joinJson(spreadJson(text))).toBe(text);
  },
);

test("plain text and broken JSON are left alone", () => {
  for (const text of ["Hi Ana,\n\nthanks!", '{"name": ', "{curly} words", "fix: add, remove"])
    expect(readable(text)).toBe(text);
});

test("an answer that is still arriving already has its lines", () => {
  expect(readable('{"name": "Ana", "id": "X', true)).toBe('{\n  "name": "Ana",\n  "id": "X');
});

test("an edit is saved in the form the model used", () => {
  expect(asWritten(readable(compact), compact)).toBe(compact);
  expect(asWritten('{\n  "a": 1\n}', '{\n  "a": 2\n}')).toBe('{\n  "a": 1\n}');
  expect(asWritten("not json", compact)).toBe("not json");
});

test("a diff is read as files and changes", () => {
  const text = "--- a/src/cart.py\n+++ b/src/cart.py\n@@ -1 +1 @@\n def total():\n-    return 0\n+    return 1\n";
  expect(readDiff(text)).toEqual([
    { kind: "file", text: "src/cart.py" },
    { kind: "place", text: "@@ -1 +1 @@" },
    { kind: "same", text: "def total():" },
    { kind: "removed", text: "    return 0" },
    { kind: "added", text: "    return 1" },
  ]);
  expect(headline(text)).toBe("src/cart.py: return 0");
  expect(readDiff("--- /dev/null\n+++ b/a.md\n+Hi")![0]!.text).toBe("a.md (new)");
});

test("an email with dashes is not a diff", () => {
  expect(readDiff("Hello\n--- \nAna\n+++ thanks")).toBeNull();
  expect(headline("Hello")).toBe("Hello");
});
