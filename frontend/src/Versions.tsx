import { useState } from "react";
import { api, sentence, type Task, type Version } from "./api";
import { useAction, useData } from "./hooks";
import { Button, Count, Loading, Markup, Page, Problem, Sheet, Source } from "./ui";

const STATES: Record<Version["state"], string> = {
  training: "Training",
  ready: "Starting",
  live: "In use",
  retired: "Used before",
  rejected: "Not better, so not used",
  failed: "Failed",
};

const average = (values: number[]) => values.reduce((sum, v) => sum + v, 0) / values.length;
const percent = (value: number) => `${Math.round(100 * value)}%`;
const points = (value: number) => `${value > 0 ? "+" : ""}${(100 * value).toFixed(1)}`;

/** The server stores UTC times without saying so. */
export function since(time: string, now = Date.now()): string {
  const minutes = Math.floor((now - Date.parse(`${time.replace(" ", "T")}Z`)) / 60000);
  if (!(minutes >= 1)) return "just now";
  if (minutes < 60) return minutes === 1 ? "1 minute ago" : `${minutes} minutes ago`;
  const hours = Math.floor(minutes / 60);
  if (hours < 24) return hours === 1 ? "1 hour ago" : `${hours} hours ago`;
  const days = Math.floor(hours / 24);
  return days === 1 ? "yesterday" : `${days} days ago`;
}

export function Versions({ task }: { task: Task }) {
  const versions = useData(
    () => api.versions(task.id),
    task.id,
    (list) => list.some((v) => v.state === "training" || v.state === "ready"),
  );
  const readiness = useData(() => api.readiness(task.id), task.id);
  const starting = useAction();
  const switching = useAction();
  const [confirming, setConfirming] = useState<number | null>();

  const live = versions.data?.find((v) => v.state === "live");
  const training = versions.data?.find((v) => v.state === "training" || v.state === "ready");
  const counts = readiness.data;
  const enough =
    counts && counts.train >= counts.min_train && counts.heldout >= counts.min_heldout;

  const use = (id: number | null) => (
    <UseButton
      name={id === null ? "the original model" : `version ${id}`}
      confirming={confirming === id}
      busy={switching.busy}
      onAsk={() => setConfirming(id)}
      onCancel={() => setConfirming(undefined)}
      onConfirm={() =>
        switching.run(async () => {
          await api.rollback(task.id, id);
          setConfirming(undefined);
          await versions.reload();
        })
      }
    />
  );

  return (
    <Page
      title="Versions"
      intro="A training round turns your corrections into a new version. It takes over only if it does clearly better on examples it has never seen."
    >
      <Problem
        onRetry={() => {
          void versions.reload();
          void readiness.reload();
        }}
      >
        {versions.error ?? readiness.error}
      </Problem>

      {counts && versions.data && (
        <Sheet className="space-y-4 p-5 sm:p-6">
          <h3 className="text-xl font-semibold">
            {training
              ? "A round is running"
              : enough
                ? "Ready for a round"
                : "Not enough feedback yet"}
          </h3>
          {training ? (
            <p className="max-w-[60ch] text-soft">
              Started {since(training.created_at)}. It runs on Kaggle and continues if you close this
              page. You can keep teaching: new corrections count for the next round.
            </p>
          ) : (
            <>
              <div className="grid gap-4 sm:grid-cols-2 sm:gap-10">
                <Count label="To learn from" have={counts.train} need={counts.min_train} />
                <Count label="To test with" have={counts.heldout} need={counts.min_heldout} />
              </div>
              <Problem>{starting.error}</Problem>
              <div className="flex flex-wrap items-center gap-x-6 gap-y-3">
                <Button
                  look="main"
                  busy={starting.busy}
                  disabled={!enough}
                  onClick={() => starting.run(() => api.startRound(task.id).then(versions.reload))}
                >
                  Start a training round
                </Button>
                <p className="min-w-0 flex-1 basis-72 text-sm text-soft">
                  This uploads your approved examples to a private Kaggle job on your account. Do not
                  include personal data.
                </p>
              </div>
            </>
          )}
        </Sheet>
      )}

      <Problem>{switching.error}</Problem>
      {!versions.data && !versions.error && (
        <Sheet>
          <Loading what="versions" />
        </Sheet>
      )}
      {versions.data && (
        <ol className="space-y-3" aria-label="All versions, newest first">
          {versions.data.map((version) => (
            <li key={version.id}>
              <Sheet className="grid gap-x-8 gap-y-4 p-5 sm:grid-cols-[10.5rem_minmax(0,1fr)] sm:p-6">
                <div>
                  <h3 className="text-xl font-semibold">Version {version.id}</h3>
                  <State live={version.state === "live"}>{STATES[version.state]}</State>
                  <p className="mt-1 text-sm text-soft">Made {since(version.created_at)}</p>
                </div>
                <div className="min-w-0 space-y-4">
                  {version.scores && <Scores scores={version.scores} />}
                  {version.reason && version.state === "failed" && (
                    <p className="break-words text-soft">{sentence(version.reason)}</p>
                  )}
                  {version.state === "rejected" && (
                    <p className="text-soft">
                      {sentence(version.reason ?? "")} More corrections make both the training and
                      the test stronger.
                    </p>
                  )}
                  {version.scores?.examples && version.scores.examples.length > 0 && (
                    <Changes scores={version.scores} />
                  )}
                  {(version.state === "retired" || version.state === "live") && (
                    <div className="flex flex-wrap items-center gap-x-5 gap-y-2">
                      {version.state === "retired" && use(version.id)}
                      <a
                        href={`/api/versions/${version.id}/export`}
                        download
                        className="inline-flex min-h-9 items-center text-sm font-semibold underline decoration-field
                          underline-offset-4 hover:decoration-ink"
                      >
                        Download the model file
                      </a>
                    </div>
                  )}
                </div>
              </Sheet>
            </li>
          ))}
          <li>
            <Sheet className="flex flex-wrap items-center justify-between gap-4 p-5 sm:p-6">
              <div>
                <h3 className="text-xl font-semibold">Original model</h3>
                <State live={!live}>{live ? "Before any training" : "In use"}</State>
              </div>
              {live && use(null)}
            </Sheet>
          </li>
        </ol>
      )}
    </Page>
  );
}

function State({ live, children }: { live: boolean; children: string }) {
  return live ? (
    <p className="mt-1.5 inline-flex items-center gap-1.5 rounded bg-blue px-2 py-0.5 text-sm font-semibold text-on-blue">
      <svg viewBox="0 0 12 12" width="11" height="11" aria-hidden fill="none" stroke="currentColor" strokeWidth="2">
        <path d="M1.5 6.5 4.5 9.5 10.5 2.5" />
      </svg>
      {children}
    </p>
  ) : (
    <p className="mt-1 text-sm text-soft">{children}</p>
  );
}

function UseButton(props: {
  name: string;
  confirming: boolean;
  busy: boolean;
  onAsk: () => void;
  onCancel: () => void;
  onConfirm: () => void;
}) {
  if (!props.confirming) return <Button onClick={props.onAsk}>Use {props.name}</Button>;
  return (
    <div className="flex flex-wrap items-center gap-x-4 gap-y-2">
      <p className="text-sm">New messages will go to {props.name}.</p>
      <Button look="main" busy={props.busy} onClick={props.onConfirm}>
        {props.busy ? "Switching" : "Switch"}
      </Button>
      <Button look="quiet" disabled={props.busy} onClick={props.onCancel}>
        Cancel
      </Button>
    </div>
  );
}

/** Both scores on one scale, then the gain with its 95% interval in words. */
function Scores({ scores }: { scores: NonNullable<Version["scores"]> }) {
  const before = average(scores.current);
  const after = average(scores.candidate);
  const better = scores.low > 0;
  const rows = [
    { name: "Before", value: before, color: "bg-field" },
    { name: "After", value: after, color: better ? "bg-blue" : "bg-ink" },
  ];
  return (
    <div className="space-y-3">
      <dl className="space-y-1.5">
        {rows.map((row) => (
          <div key={row.name} className="grid grid-cols-[3.5rem_1fr_3rem] items-center gap-3">
            <dt className="text-sm text-soft">{row.name}</dt>
            <div aria-hidden className="h-2.5 rounded-r bg-tint">
              <div className={`h-full rounded-r ${row.color}`} style={{ width: percent(row.value) }} />
            </div>
            <dd className="text-right text-lg leading-none font-semibold tabular-nums">
              {percent(row.value)}
            </dd>
          </div>
        ))}
      </dl>
      <p className="text-sm text-soft">
        {points(scores.gain)} points on {scores.candidate.length} test examples, likely between{" "}
        {points(scores.low)} and {points(scores.high)}.
      </p>
    </div>
  );
}

/** Each test example with the answer before and after, marked against the wanted answer. */
function Changes({ scores }: { scores: NonNullable<Version["scores"]> }) {
  const rows = scores.examples!.map((example, i) => ({
    ...example,
    change: scores.candidate[i]! - scores.current[i]!,
  }));
  const better = rows.filter((row) => row.change > 0).length;
  const worse = rows.filter((row) => row.change < 0).length;
  return (
    <details>
      <summary className="inline-block py-1 text-sm font-semibold underline decoration-field underline-offset-4 hover:decoration-ink">
        Compare the answers: {better} better, {worse} worse, {rows.length - better - worse} the same
      </summary>
      <ul className="mt-3 divide-y divide-line border-y border-line">
        {rows.map((row, index) => (
          <li key={index} className="space-y-3 py-4">
            <p
              className={`text-sm font-semibold ${row.change > 0 ? "text-blue" : row.change < 0 ? "text-red" : "text-soft"}`}
            >
              {row.change > 0 ? "Better" : row.change < 0 ? "Worse" : "The same score"}
            </p>
            <Source>{row.input}</Source>
            <div className="grid gap-x-8 gap-y-3 px-1 lg:grid-cols-2">
              <Answer title="Before" text={row.before} wanted={row.wanted} />
              <Answer title="After" text={row.after} wanted={row.wanted} />
            </div>
          </li>
        ))}
      </ul>
    </details>
  );
}

function Answer({ title, text, wanted }: { title: string; text: string; wanted: string }) {
  return (
    <div className="min-w-0">
      <p className="text-sm text-soft">
        {title}
        {text === wanted ? ", exactly right" : ", marked against your answer"}
      </p>
      <Markup before={text} after={wanted} />
    </div>
  );
}
