export type Part = { kind: "same" | "removed" | "added"; text: string };

// A date, code or number stays in one piece: "2026-03-14" is never half kept.
const TOKENS = /\s+|\w(?:[\w.:/@#-]*\w)?|[^\s\w]/g;

/** Word-by-word difference between two texts, keeping all spaces and line breaks. */
export function diff(before: string, after: string): Part[] {
  const a = before.match(TOKENS) ?? [];
  const b = after.match(TOKENS) ?? [];
  // common[i][j]: length of the longest common sequence of a[i..] and b[j..].
  const common = Array.from({ length: a.length + 1 }, () => new Uint16Array(b.length + 1));
  for (let i = a.length - 1; i >= 0; i--)
    for (let j = b.length - 1; j >= 0; j--)
      common[i]![j] =
        a[i] === b[j]
          ? common[i + 1]![j + 1]! + 1
          : Math.max(common[i + 1]![j]!, common[i]![j + 1]!);

  const parts: Part[] = [];
  const add = (kind: Part["kind"], text: string) => {
    const last = parts.at(-1);
    if (last?.kind === kind) last.text += text;
    else parts.push({ kind, text });
  };
  let i = 0;
  let j = 0;
  while (i < a.length || j < b.length) {
    if (i < a.length && j < b.length && a[i] === b[j]) {
      add("same", a[i++]!);
      j++;
    } else if (i < a.length && (j === b.length || common[i + 1]![j]! >= common[i]![j + 1]!)) {
      add("removed", a[i++]!);
    } else {
      add("added", b[j++]!);
    }
  }
  return joinPhrases(parts);
}

/**
 * Mark "old phrase" and "new phrase" once each, not word by word. A single word that stayed
 * between two changes joins them, because a rewritten sentence is easier to read in one piece.
 */
function joinPhrases(parts: Part[]): Part[] {
  const result: Part[] = [];
  let removed = "";
  let added = "";
  const push = (kind: Part["kind"], text: string) => {
    const last = result.at(-1);
    if (!text) return;
    if (last?.kind === kind) last.text += text;
    else result.push({ kind, text });
  };
  const finish = () => {
    // A space that ends both phrases did not change, so it stays outside the marks.
    const space = /[^\S\n]+$/.exec(removed)?.[0] ?? "";
    const shared = space && added.endsWith(space) ? space : "";
    push("removed", removed.slice(0, removed.length - shared.length));
    push("added", added.slice(0, added.length - shared.length));
    push("same", shared);
    removed = added = "";
  };
  parts.forEach((part, index) => {
    const between = index > 0 && index < parts.length - 1 && /^[^\S\n]+(\w+[^\S\n]+)?$/.test(part.text);
    if (part.kind === "removed") removed += part.text;
    else if (part.kind === "added") added += part.text;
    else if (between && removed && added) {
      removed += part.text;
      added += part.text;
    } else {
      finish();
      push(part.kind, part.text);
    }
  });
  finish();
  return result;
}
