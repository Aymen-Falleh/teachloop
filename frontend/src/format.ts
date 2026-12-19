// Strings stay whole. The last one may be unfinished while an answer is still arriving.
const JSON_TOKENS = /"(?:[^"\\]|\\.)*"?|[{}[\],:]|[^\s{}[\],:"]+/g;

export function isJson(text: string): boolean {
  if (!/^\s*[{[]/.test(text)) return false;
  try {
    JSON.parse(text);
    return true;
  } catch {
    return false;
  }
}

/** One field per line. Only spaces change, so numbers and text stay exactly as written. */
export function spreadJson(text: string): string {
  let result = "";
  const open: string[] = [];
  // Lists stay on one line unless they hold objects.
  const line = () => "\n" + "  ".repeat(open.filter((bracket) => bracket === "{").length);
  const tokens = text.match(JSON_TOKENS) ?? [];
  tokens.forEach((token, index) => {
    if (token === "{" || token === "[") {
      open.push(token);
      result += token;
      if (token === "{" && tokens[index + 1] !== "}") result += line();
    } else if (token === "}" || token === "]") {
      open.pop();
      result += token === "}" && tokens[index - 1] !== "{" ? line() + token : token;
    } else if (token === ",") {
      result += open.at(-1) === "{" ? token + line() : ", ";
    } else {
      result += token === ":" ? ": " : token;
    }
  });
  return result;
}

/** The form models write: {"name": "Ana", "urgent": false} */
export function joinJson(text: string): string {
  return (text.match(JSON_TOKENS) ?? [])
    .map((token) => (token === "," || token === ":" ? `${token} ` : token))
    .join("");
}

/** How an answer is shown. `partial` is for one that is still arriving. */
export function readable(text: string, partial = false): string {
  return isJson(text) || (partial && /^\s*\{\s*("|$)/.test(text)) ? spreadJson(text) : text;
}

/** Saves an edit in the form the model used, so spacing alone never becomes a lesson. */
export function asWritten(edit: string, original: string): string {
  const oneLine = !original.trim().includes("\n");
  return oneLine && isJson(original) && isJson(edit) ? joinJson(edit) : edit;
}

export type DiffLine = { kind: "file" | "place" | "removed" | "added" | "same"; text: string };

/** The lines of a git diff, with one heading per file. Null when the text is not a diff. */
export function readDiff(text: string): DiffLine[] | null {
  if (!/^--- \S.*\n\+\+\+ \S/m.test(text)) return null;
  const source = text.replace(/\n+$/, "").split("\n");
  const lines: DiffLine[] = [];
  const path = (line: string) => line.slice(4).replace(/^[ab]\//, "").trim();
  for (let i = 0; i < source.length; i++) {
    const line = source[i]!;
    const next = source[i + 1] ?? "";
    if (line.startsWith("--- ") && next.startsWith("+++ ")) {
      const [from, to] = [path(line), path(next)];
      const name =
        from === "/dev/null" ? `${to} (new)`
        : to === "/dev/null" ? `${from} (deleted)`
        : from === to ? to
        : `${from} → ${to}`;
      lines.push({ kind: "file", text: name });
      i++;
    } else if (/^(diff --git|index [0-9a-f]+\.\.)/.test(line)) {
      continue;
    } else if (line.startsWith("@@")) lines.push({ kind: "place", text: line });
    else if (line.startsWith("-")) lines.push({ kind: "removed", text: line.slice(1) });
    else if (line.startsWith("+")) lines.push({ kind: "added", text: line.slice(1) });
    else lines.push({ kind: "same", text: line.replace(/^ /, "") });
  }
  return lines;
}

/** One line that tells examples apart in a list. */
export function headline(text: string): string {
  const lines = readDiff(text);
  if (!lines) return text;
  const file = lines.find((line) => line.kind === "file")!.text;
  const change = lines.find((line) => line.kind === "added" || line.kind === "removed");
  return change ? `${file}: ${change.text.trim()}` : file;
}
