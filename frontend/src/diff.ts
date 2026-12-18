export type Part = { kind: "same" | "removed" | "added"; text: string };

/** Word-by-word difference between two texts, keeping all spaces and line breaks. */
export function diff(before: string, after: string): Part[] {
  const a = before.match(/\s+|\w+|[^\s\w]/g) ?? [];
  const b = after.match(/\s+|\w+|[^\s\w]/g) ?? [];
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
  return parts;
}
