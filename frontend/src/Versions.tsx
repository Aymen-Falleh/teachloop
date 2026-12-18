import { useState } from "react";
import { api, sentence, type Task, type Version } from "./api";
import { useAction, useData } from "./hooks";
import { Button, Count, Loading, Page, Problem } from "./ui";

const STATES: Record<Version["state"], string> = {
  training: "Training",
  ready: "Starting",
  live: "In use",
  retired: "Used before",
  rejected: "Not better",
  failed: "Failed",
};

const average = (values: number[]) => values.reduce((sum, v) => sum + v, 0) / values.length;
const percent = (value: number) => `${Math.round(100 * value)}%`;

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
  const training = versions.data?.some((v) => v.state === "training" || v.state === "ready");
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
      intro="A training round makes a new version from your feedback. It replaces the one in use only if it does clearly better on examples it has never seen."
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
        <section className="space-y-4 rounded-md bg-side p-5">
          <h3 className="text-lg font-semibold">
            {training ? "A round is running" : enough ? "Ready for a round" : "Not enough feedback yet"}
          </h3>
          {training ? (
            <p className="max-w-[65ch] text-soft">
              It runs on Kaggle and continues if you close this page. You can keep teaching. New
              corrections are used in the next round.
            </p>
          ) : (
            <>
              <div className="grid gap-4 sm:grid-cols-2 sm:gap-8">
                <Count label="To learn from" have={counts.train} need={counts.min_train} />
                <Count label="To test with" have={counts.heldout} need={counts.min_heldout} />
              </div>
              <p className="max-w-[65ch] text-sm text-soft">
                A round uploads your approved examples to a private Kaggle job on your account. Do
                not include personal data.
              </p>
              <Problem>{starting.error}</Problem>
              <Button
                look="main"
                busy={starting.busy}
                disabled={!enough}
                onClick={() => starting.run(() => api.startRound(task.id).then(versions.reload))}
              >
                Start a training round
              </Button>
            </>
          )}
        </section>
      )}

      <section className="space-y-3">
        <Problem>{switching.error}</Problem>
        {!versions.data && !versions.error && <Loading what="versions" />}
        {versions.data && (
          <ul className="divide-y divide-line border-y border-line">
            {versions.data.map((version) => (
              <li key={version.id} className="grid gap-x-8 gap-y-3 py-5 sm:grid-cols-[11rem_1fr]">
                <div>
                  <h3 className="font-semibold">Version {version.id}</h3>
                  <State live={version.state === "live"}>{STATES[version.state]}</State>
                </div>
                <div className="space-y-3">
                  {version.scores && <Scores scores={version.scores} />}
                  {version.reason && version.state !== "live" && version.state !== "retired" && (
                    <p className="break-words text-sm text-soft">{sentence(version.reason)}</p>
                  )}
                  {version.state === "retired" && use(version.id)}
                </div>
              </li>
            ))}
            <li className="grid gap-x-8 gap-y-3 py-5 sm:grid-cols-[11rem_1fr]">
              <div>
                <h3 className="font-semibold">Original model</h3>
                <State live={!live}>{live ? "Before any training" : "In use"}</State>
              </div>
              {live && use(null)}
            </li>
          </ul>
        )}
      </section>
    </Page>
  );
}

function State({ live, children }: { live: boolean; children: string }) {
  return (
    <p
      className={`mt-1 inline-block rounded text-sm ${
        live ? "bg-good-wash px-2 py-0.5 font-semibold text-good" : "text-soft"
      }`}
    >
      {children}
    </p>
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
  if (!props.confirming)
    return (
      <div>
        <Button onClick={props.onAsk}>Use {props.name}</Button>
      </div>
    );
  return (
    <div className="flex flex-wrap items-center gap-4">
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

/** The gain with its 95% interval. The version is better only if all of it is right of zero. */
function Scores({ scores }: { scores: NonNullable<Version["scores"]> }) {
  const reach = Math.max(0.1, Math.abs(scores.low), Math.abs(scores.high)) * 1.1;
  const x = (value: number) => 150 + (150 * value) / reach;
  const points = (value: number) => `${value > 0 ? "+" : ""}${(100 * value).toFixed(1)}`;
  const color = scores.low > 0 ? "var(--color-good)" : "var(--color-soft)";
  return (
    <div className="space-y-2">
      <p>
        <strong>{percent(average(scores.candidate))}</strong> on {scores.candidate.length} test
        examples, against {percent(average(scores.current))} for the version in use then.
      </p>
      <svg
        viewBox="0 0 300 36"
        className="w-full max-w-sm"
        role="img"
        aria-label={`Gain ${points(scores.gain)} points, likely between ${points(scores.low)} and ${points(scores.high)}`}
      >
        <line x1="0" x2="300" y1="12" y2="12" stroke="var(--color-line)" />
        <line x1="150" x2="150" y1="3" y2="21" stroke="var(--color-field)" />
        <line
          x1={x(scores.low)}
          x2={x(scores.high)}
          y1="12"
          y2="12"
          stroke={color}
          strokeWidth="4"
          strokeLinecap="round"
        />
        <circle cx={x(scores.gain)} cy="12" r="5" fill={color} stroke="var(--color-page)" strokeWidth="2" />
        <text x="150" y="31" textAnchor="middle" fontSize="9" fill="var(--color-soft)">
          no change
        </text>
      </svg>
      <p className="text-sm text-soft">
        Gain {points(scores.gain)} points, likely between {points(scores.low)} and{" "}
        {points(scores.high)}.
      </p>
    </div>
  );
}
