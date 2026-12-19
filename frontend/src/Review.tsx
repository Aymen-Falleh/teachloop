import { useEffect, useState } from "react";
import { api, type Pair, type Readiness, type Task } from "./api";
import { asWritten, headline, readable } from "./format";
import { useAction, useData } from "./hooks";
import { Button, fieldStyle, Key, Loading, Markup, Page, Problem, Sheet, Source, styleFor } from "./ui";

export function Review({ task }: { task: Task }) {
  const expansions = useData(
    () => api.expansions(task.id),
    task.id,
    (list) => list[0]?.state === "running",
  );
  const latest = expansions.data?.[0];
  // Examples arrive when the teacher finishes, so load everything again at that moment.
  const key = `${task.id} ${latest?.id} ${latest?.state}`;
  const pairs = useData(() => api.pairs(task.id), key);
  const readiness = useData(() => api.readiness(task.id), key);
  const action = useAction();
  const reload = () => Promise.all([pairs.reload(), readiness.reload()]);
  const decide = (pair: Pair, status: "approved" | "rejected", chosen?: string) =>
    action.run(() => api.review(pair.id, status, chosen).then(reload));

  const pending = pairs.data?.filter((pair) => pair.status === "pending") ?? [];
  const decided = pairs.data?.filter((pair) => pair.status !== "pending").reverse() ?? [];
  const counts = readiness.data;
  const next = pending[0];
  const running = latest?.state === "running";

  return (
    <Page
      title="Review examples"
      intro="A larger teacher model writes more examples like your corrections. None of them is used for training before you have checked a sample."
    >
      <Problem onRetry={reload}>{pairs.error ?? readiness.error ?? expansions.error}</Problem>
      <Problem>{action.error}</Problem>
      {!pairs.data && !pairs.error && (
        <Sheet>
          <Loading what="examples" />
        </Sheet>
      )}

      {next && counts && (
        <Decision
          key={next.id}
          pair={next}
          waiting={pending.length}
          counts={counts}
          busy={action.busy}
          onDecide={(status, chosen) => decide(next, status, chosen)}
          onApproveRest={() => action.run(() => api.approveRest(task.id).then(reload))}
        />
      )}

      {pairs.data && !next && (
        <Sheet className="space-y-3 px-5 py-6 sm:px-7">
          <h3 className="text-lg font-semibold">
            {running ? "The teacher is writing examples" : "No examples are waiting"}
          </h3>
          <p className="max-w-[60ch] text-soft">
            {running
              ? "This runs on Kaggle and continues if you leave this page."
              : "The teacher needs at least one correction to work from. Your corrections are uploaded to a private Kaggle job on your account."}
          </p>
          {latest?.state === "failed" && (
            <Problem>{`The last attempt failed: ${latest.reason}`}</Problem>
          )}
          {!running && (
            <Button
              look={decided.some((pair) => pair.source === "teacher") ? "plain" : "main"}
              busy={action.busy}
              disabled={!counts?.corrections}
              onClick={() => action.run(() => api.expand(task.id).then(expansions.reload))}
            >
              Ask the teacher for examples
            </Button>
          )}
        </Sheet>
      )}

      {decided.length > 0 && <Checked pairs={decided} busy={action.busy} onDecide={decide} />}
    </Page>
  );
}

function Decision(props: {
  pair: Pair;
  waiting: number;
  counts: Readiness;
  busy: boolean;
  onDecide: (status: "approved" | "rejected", chosen?: string) => void;
  onApproveRest: () => void;
}) {
  const { pair, counts, busy, onDecide } = props;
  const [edit, setEdit] = useState<string>();
  const editing = edit !== undefined;
  const left = Math.max(0, counts.min_reviewed - counts.reviewed);
  const usable = editing && edit.trim() !== "" && asWritten(edit, pair.chosen).trim() !== pair.rejected;

  useEffect(() => {
    if (editing || busy) return;
    const onKey = (event: globalThis.KeyboardEvent) => {
      const typing = (event.target as HTMLElement).closest?.("input, textarea, select");
      if (typing || event.ctrlKey || event.metaKey || event.altKey || event.repeat) return;
      if (event.key === "a") onDecide("approved");
      else if (event.key === "r") onDecide("rejected");
      else if (event.key === "e") setEdit(readable(pair.chosen));
      else return;
      event.preventDefault();
    };
    addEventListener("keydown", onKey);
    return () => removeEventListener("keydown", onKey);
  });

  return (
    <Sheet className="p-4 sm:p-6">
      <div className="flex flex-wrap items-center justify-between gap-x-6 gap-y-2">
        <h3 className="text-xl font-semibold">Is the new answer right?</h3>
        <div className="flex items-center gap-3 text-sm text-soft">
          <span aria-hidden className="flex gap-1">
            {Array.from({ length: counts.min_reviewed }, (_, i) => (
              <i key={i} className={`h-3 w-1.5 rounded-xs ${i < counts.reviewed ? "bg-blue" : "bg-line"}`} />
            ))}
          </span>
          <span>
            {left > 0 ? `${left} more to check, ` : ""}
            {props.waiting} waiting
          </span>
        </div>
      </div>
      <div className="mt-5 space-y-4">
        <Source>{pair.input}</Source>
        {editing && (
          <textarea
            autoFocus
            aria-label="Better answer"
            value={edit}
            maxLength={8000}
            onChange={(event) => setEdit(event.target.value)}
            onKeyDown={(event) => event.key === "Escape" && setEdit(undefined)}
            className={`${fieldStyle} resize-y [field-sizing:content] ${styleFor(pair.chosen)}`}
          />
        )}
        <div className="px-1">
          <Markup before={pair.rejected} after={edit ?? pair.chosen} />
        </div>
      </div>
      <div className="mt-6 flex flex-wrap items-center gap-3 border-t border-line pt-4">
        {editing ? (
          <>
            <Button
              look="main"
              busy={busy}
              disabled={!usable}
              onClick={() => onDecide("approved", asWritten(edit, pair.chosen))}
            >
              Save and approve
            </Button>
            <Button look="quiet" onClick={() => setEdit(undefined)}>
              Cancel
            </Button>
          </>
        ) : (
          <>
            <Button look="main" aria-keyshortcuts="a" busy={busy} onClick={() => onDecide("approved")}>
              Approve <Key>A</Key>
            </Button>
            <Button aria-keyshortcuts="r" busy={busy} onClick={() => onDecide("rejected")}>
              Reject <Key>R</Key>
            </Button>
            <Button aria-keyshortcuts="e" busy={busy} onClick={() => setEdit(readable(pair.chosen))}>
              Edit <Key>E</Key>
            </Button>
            {left === 0 && (
              <Button look="quiet" className="sm:ml-auto" busy={busy} onClick={props.onApproveRest}>
                Approve the remaining {props.waiting}
              </Button>
            )}
          </>
        )}
      </div>
    </Sheet>
  );
}

const FILTERS = {
  all: { name: "All", test: () => true },
  yours: { name: "Yours", test: (pair: Pair) => pair.source === "human" },
  teacher: { name: "Teacher", test: (pair: Pair) => pair.source === "teacher" },
  rejected: { name: "Left out", test: (pair: Pair) => pair.status === "rejected" },
};
const SOURCES = { human: "Yours", teacher: "Teacher", simulated: "Simulated" };
const STEP = 30;

function Checked(props: {
  pairs: Pair[];
  busy: boolean;
  onDecide: (pair: Pair, status: "approved" | "rejected") => void;
}) {
  const [filter, setFilter] = useState<keyof typeof FILTERS>("all");
  const [limit, setLimit] = useState(STEP);
  const shown = props.pairs.filter(FILTERS[filter].test);
  return (
    <section className="pt-4">
      <div className="flex flex-wrap items-center justify-between gap-x-6 gap-y-2 pb-3 text-on-desk">
        <h3 className="text-lg font-semibold">Checked examples</h3>
        <div role="group" aria-label="Filter examples" className="flex flex-wrap gap-1">
          {Object.entries(FILTERS).map(([key, { name, test }]) => (
            <button
              key={key}
              type="button"
              aria-pressed={key === filter}
              onClick={() => {
                setFilter(key as keyof typeof FILTERS);
                setLimit(STEP);
              }}
              className="min-h-9 rounded-md px-3 text-sm text-on-desk-soft tabular-nums transition-colors duration-150
                hover:text-on-desk aria-pressed:bg-desk-deep aria-pressed:font-semibold aria-pressed:text-on-desk"
            >
              {name} {props.pairs.filter(test).length}
            </button>
          ))}
        </div>
      </div>
      <Sheet className="px-4 sm:px-6">
        {shown.length === 0 && <p className="py-5 text-soft">No examples here.</p>}
        <ul className="divide-y divide-line">
          {shown.slice(0, limit).map((pair) => (
            <li key={pair.id}>
              <details>
                <summary className="flex items-center gap-4 py-3 hover:text-blue">
                  <span className="min-w-0 flex-1 truncate">{headline(pair.input)}</span>
                  <span className="shrink-0 text-sm text-soft">
                    {SOURCES[pair.source]}, {pair.status === "approved" ? "used" : "left out"}
                  </span>
                </summary>
                <div className="space-y-4 pb-5">
                  <Source>{pair.input}</Source>
                  <div className="px-1">
                    <Markup before={pair.rejected} after={pair.chosen} />
                  </div>
                  <Button
                    busy={props.busy}
                    onClick={() =>
                      props.onDecide(pair, pair.status === "approved" ? "rejected" : "approved")
                    }
                  >
                    {pair.status === "approved" ? "Leave out of training" : "Use for training"}
                  </Button>
                </div>
              </details>
            </li>
          ))}
        </ul>
        {shown.length > limit && (
          <div className="border-t border-line py-3">
            <Button look="quiet" onClick={() => setLimit(limit + STEP)}>
              Show {Math.min(STEP, shown.length - limit)} more
            </Button>
          </div>
        )}
      </Sheet>
    </section>
  );
}
