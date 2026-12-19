import type { ButtonHTMLAttributes, ReactNode } from "react";
import { diff } from "./diff";
import { isJson, readable, readDiff, type DiffLine } from "./format";

const LOOKS = {
  main: "bg-blue text-on-blue hover:opacity-88",
  plain: "border border-field bg-sheet text-ink hover:bg-tint",
  quiet: "text-ink underline decoration-field underline-offset-4 hover:decoration-ink",
};

export function Button({
  look = "plain",
  busy,
  className = "",
  children,
  ...props
}: ButtonHTMLAttributes<HTMLButtonElement> & { look?: keyof typeof LOOKS; busy?: boolean }) {
  return (
    <button
      type="button"
      {...props}
      disabled={props.disabled || busy}
      aria-busy={busy}
      className={`min-h-9 rounded-md text-sm font-semibold transition duration-150
        disabled:cursor-not-allowed disabled:opacity-50
        ${look === "quiet" ? "" : "px-3.5"} ${LOOKS[look]} ${className}`}
    >
      {children}
    </button>
  );
}

export const fieldStyle =
  "block w-full rounded-md border border-field bg-sheet px-3 py-2 text-ink placeholder:text-soft";

export function Sheet({ children, className = "" }: { children: ReactNode; className?: string }) {
  return (
    <div className={`rounded-lg bg-sheet text-ink shadow-sheet ${className}`}>{children}</div>
  );
}

export function Problem({ children, onRetry }: { children?: string; onRetry?: () => void }) {
  if (!children) return null;
  return (
    <div
      role="alert"
      className="flex flex-wrap items-center gap-x-4 rounded-md bg-red-tint px-3.5 py-2 text-sm text-ink"
    >
      <p>{children}</p>
      {onRetry && (
        <Button look="quiet" onClick={onRetry}>
          Try again
        </Button>
      )}
    </div>
  );
}

export function Loading({ what }: { what: string }) {
  return (
    <div role="status" className="animate-pulse space-y-3 p-6">
      <span className="sr-only">Loading {what}</span>
      <div className="h-4 w-2/5 rounded bg-tint" />
      <div className="h-4 w-4/5 rounded bg-tint" />
      <div className="h-4 w-3/5 rounded bg-tint" />
    </div>
  );
}

/** The text someone sent, quoted above the answer to it. */
export function Source({ children }: { children: string }) {
  const lines = readDiff(children);
  if (lines) return <CodeChange lines={lines} />;
  return (
    <p className="rounded-md bg-tint px-4 py-3 text-[0.9375rem] leading-relaxed break-words whitespace-pre-wrap">
      {children}
    </p>
  );
}

const SIGNS = { removed: "-", added: "+" };

/** A git diff, as code: one heading per file, signs in their own column. */
function CodeChange({ lines }: { lines: DiffLine[] }) {
  return (
    <div className="space-y-px rounded-md bg-tint px-4 py-3 font-mono text-sm leading-relaxed">
      {lines.map((line, index) => {
        if (line.kind === "file")
          return (
            <p key={index} className="pb-1.5 font-semibold break-words not-first:pt-3">
              {line.text}
            </p>
          );
        const sign = line.kind === "removed" || line.kind === "added" ? SIGNS[line.kind] : "";
        return (
          <div
            key={index}
            className={`grid grid-cols-[1.25rem_minmax(0,1fr)] ${line.kind === "added" ? "" : "text-soft"}`}
          >
            <span className={`font-semibold ${line.kind === "removed" ? "text-red" : "text-blue"}`}>{sign}</span>
            <span className="break-words whitespace-pre-wrap">{line.text}</span>
          </div>
        );
      })}
    </div>
  );
}

/** A model's answer. `partial` is for one that is still arriving. */
export function Answer({ children, partial }: { children: string; partial?: boolean }) {
  const text = readable(children, partial);
  return <p className={text !== children ? codeStyle : styleFor(children)}>{text}</p>;
}

/**
 * A correction as an editor marks it: old words struck out in red, new ones written in blue.
 * `fresh` plays the marks once, right after saving.
 */
export function Markup({ before, after, fresh }: { before: string; after: string; fresh?: boolean }) {
  let mark = 0;
  let [old, now] = [readable(before), readable(after)];
  // When only the spacing was corrected, show exactly that.
  if (old === now) [old, now] = [before, after];
  return (
    <p className={`${styleFor(after)} ${fresh ? "marking" : ""}`}>
      {diff(old, now).map((part, index) => {
        if (part.kind === "same") return <span key={index}>{part.text}</span>;
        const order = { "--i": mark } as React.CSSProperties;
        if (part.kind === "added") mark++;
        return part.kind === "removed" ? (
          <del key={index} className="struck" style={order}>
            {part.text}
          </del>
        ) : (
          <ins key={index} className="written" style={order}>
            {part.text}
          </ins>
        );
      })}
    </p>
  );
}

const answerStyle = "text-[1.0625rem] leading-[1.7] break-words whitespace-pre-wrap";
/** JSON and answers wrapped in a code block are set as code. */
export const styleFor = (text: string) =>
  isJson(text) || text.startsWith("```") ? codeStyle : answerStyle;

const codeStyle = "font-mono text-[0.9375rem] leading-[1.7] break-words whitespace-pre-wrap";

export function Count({ label, have, need }: { label: string; have: number; need: number }) {
  return (
    <div>
      <div className="flex justify-between gap-4 text-sm">
        <span>{label}</span>
        <span className="text-soft">{have < need ? `${have} of ${need}` : `${have}, enough`}</span>
      </div>
      <progress
        aria-label={label}
        value={Math.min(have, need)}
        max={need}
        className="mt-1.5 block h-1.5 w-full appearance-none overflow-hidden rounded-full bg-line
          [&::-moz-progress-bar]:bg-blue [&::-webkit-progress-bar]:bg-line
          [&::-webkit-progress-value]:bg-blue"
      />
    </div>
  );
}

export function Page({ title, intro, children }: { title: string; intro: string; children: ReactNode }) {
  return (
    <div className="mx-auto w-full max-w-4xl space-y-5 px-4 pt-6 pb-16 sm:px-8">
      <header className="pb-1 text-on-desk">
        <h2 className="text-2xl font-semibold">{title}</h2>
        <p className="mt-1 max-w-[62ch] text-on-desk-soft">{intro}</p>
      </header>
      {children}
    </div>
  );
}

export function Key({ children }: { children: string }) {
  return (
    <kbd
      aria-hidden
      className="ml-2 hidden rounded border border-current px-1.5 font-sans text-xs font-medium opacity-70 sm:inline"
    >
      {children}
    </kbd>
  );
}
