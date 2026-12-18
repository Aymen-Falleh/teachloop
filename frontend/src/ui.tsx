import type { ButtonHTMLAttributes, ReactNode } from "react";
import { diff } from "./diff";

const LOOKS = {
  main: "bg-ink text-page hover:opacity-85",
  plain: "border border-field hover:bg-side",
  quiet: "text-soft underline underline-offset-4 decoration-line hover:text-ink",
};

export function Button({
  look = "plain",
  busy,
  children,
  ...props
}: ButtonHTMLAttributes<HTMLButtonElement> & { look?: keyof typeof LOOKS; busy?: boolean }) {
  const padding = look === "quiet" ? "py-1.5" : "px-3.5 py-2";
  return (
    <button
      type="button"
      {...props}
      disabled={props.disabled || busy}
      aria-busy={busy}
      className={`rounded-md text-sm font-semibold transition duration-150 active:translate-y-px
        disabled:cursor-not-allowed disabled:opacity-50 ${padding} ${LOOKS[look]}`}
    >
      {children}
    </button>
  );
}

export const fieldStyle =
  "w-full rounded-md border border-field bg-page px-3 py-2 placeholder:text-soft";

export function Problem({ children, onRetry }: { children?: string; onRetry?: () => void }) {
  if (!children) return null;
  return (
    <div role="alert" className="flex flex-wrap items-center gap-x-4 rounded-md bg-pen-wash px-3.5 py-2 text-sm">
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
    <div role="status" className="animate-pulse space-y-3">
      <span className="sr-only">Loading {what}</span>
      <div className="h-4 w-2/5 rounded bg-side" />
      <div className="h-4 w-4/5 rounded bg-side" />
      <div className="h-4 w-3/5 rounded bg-side" />
    </div>
  );
}

/** A correction as an editor would mark it: old words struck out, new words written in. */
export function Markup({ before, after }: { before: string; after: string }) {
  return (
    <p className="whitespace-pre-wrap break-words leading-relaxed">
      {diff(before, after).map((part, index) => {
        if (part.kind === "removed")
          return (
            <del key={index} className="text-soft decoration-pen decoration-2">
              {part.text}
            </del>
          );
        if (part.kind === "added")
          return (
            <ins key={index} className="rounded-sm bg-pen-wash font-medium text-pen no-underline">
              {part.text}
            </ins>
          );
        return <span key={index}>{part.text}</span>;
      })}
    </p>
  );
}

export function Count({ label, have, need }: { label: string; have: number; need: number }) {
  return (
    <div>
      <div className="flex justify-between text-sm">
        <span>{label}</span>
        <span className="text-soft">
          {have < need ? `${have} of ${need}` : `${have}, enough`}
        </span>
      </div>
      <progress
        aria-label={label}
        value={Math.min(have, need)}
        max={need}
        className="mt-1 block h-1.5 w-full appearance-none overflow-hidden rounded-full bg-line
          [&::-moz-progress-bar]:bg-ink [&::-webkit-progress-bar]:bg-line
          [&::-webkit-progress-value]:bg-ink"
      />
    </div>
  );
}

export function Page({ title, intro, children }: { title: string; intro: string; children: ReactNode }) {
  return (
    <div className="mx-auto w-full max-w-4xl space-y-8 px-5 py-8 sm:px-8">
      <header>
        <h2 className="text-xl font-semibold">{title}</h2>
        <p className="mt-1 max-w-[65ch] text-soft">{intro}</p>
      </header>
      {children}
    </div>
  );
}
