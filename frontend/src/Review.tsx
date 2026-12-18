import { api, type Pair, type Task } from "./api";
import { useAction, useData } from "./hooks";
import { Button, Loading, Markup, Page, Problem } from "./ui";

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

  const pending = pairs.data?.filter((pair) => pair.status === "pending") ?? [];
  const decided = pairs.data?.filter((pair) => pair.status !== "pending").reverse() ?? [];
  const counts = readiness.data;
  const left = counts ? Math.max(0, counts.min_reviewed - counts.reviewed) : 0;
  const next = pending[0];
  const running = latest?.state === "running";

  return (
    <Page
      title="Review examples"
      intro="A larger teacher model writes more examples like your corrections. Nothing it writes is used for training until you have checked a sample."
    >
      <Problem onRetry={reload}>{pairs.error ?? readiness.error ?? expansions.error}</Problem>
      <Problem>{action.error}</Problem>
      {!pairs.data && !pairs.error && <Loading what="examples" />}

      {next && counts && (
        <section className="space-y-4">
          <div className="flex flex-wrap items-baseline justify-between gap-x-6">
            <h3 className="text-lg font-semibold">Is the new answer right?</h3>
            <p className="text-sm text-soft">
              {left > 0 ? `${left} more to check, ` : ""}
              {pending.length} waiting
            </p>
          </div>
          <Example pair={next} />
          <div className="flex flex-wrap items-center gap-3">
            <Button
              look="main"
              busy={action.busy}
              onClick={() => action.run(() => api.review(next.id, "approved").then(reload))}
            >
              Approve
            </Button>
            <Button
              busy={action.busy}
              onClick={() => action.run(() => api.review(next.id, "rejected").then(reload))}
            >
              Reject
            </Button>
            {left === 0 && (
              <Button
                look="quiet"
                busy={action.busy}
                onClick={() => action.run(() => api.approveRest(task.id).then(reload))}
              >
                Approve the remaining {pending.length}
              </Button>
            )}
          </div>
        </section>
      )}

      {pairs.data && !next && (
        <section className="space-y-3">
          <h3 className="text-lg font-semibold">
            {running ? "The teacher is writing examples" : "No examples are waiting"}
          </h3>
          <p className="max-w-[65ch] text-soft">
            {running
              ? "This runs on Kaggle and continues if you leave this page."
              : "The teacher needs at least one correction to work from. Your corrections are uploaded to a private Kaggle job on your account."}
          </p>
          {latest?.state === "failed" && (
            <Problem>{`The last attempt failed: ${latest.reason}`}</Problem>
          )}
          {!running && (
            <Button
              busy={action.busy}
              disabled={!counts?.corrections}
              onClick={() => action.run(() => api.expand(task.id).then(expansions.reload))}
            >
              Ask the teacher for examples
            </Button>
          )}
        </section>
      )}

      {decided.length > 0 && (
        <section>
          <h3 className="text-lg font-semibold">Checked examples</h3>
          <ul className="mt-2 divide-y divide-line border-y border-line">
            {decided.map((pair) => (
              <li key={pair.id}>
                <details>
                  <summary className="flex cursor-pointer gap-4 py-3 hover:bg-side">
                    <span className="min-w-0 flex-1 truncate">{pair.input}</span>
                    <span className="shrink-0 text-sm text-soft">
                      {SOURCES[pair.source]}, {pair.status}
                    </span>
                  </summary>
                  <div className="space-y-3 pb-5">
                    <Example pair={pair} />
                    <Button
                      busy={action.busy}
                      onClick={() =>
                        action.run(() =>
                          api
                            .review(pair.id, pair.status === "approved" ? "rejected" : "approved")
                            .then(reload),
                        )
                      }
                    >
                      {pair.status === "approved" ? "Leave out of training" : "Use for training"}
                    </Button>
                  </div>
                </details>
              </li>
            ))}
          </ul>
        </section>
      )}
    </Page>
  );
}

const SOURCES = { human: "Yours", teacher: "Teacher", simulated: "Simulated" };

function Example({ pair }: { pair: Pair }) {
  return (
    <div className="space-y-4">
      <p className="whitespace-pre-wrap break-words rounded-md bg-side px-4 py-3 text-[0.9375rem]">
        {pair.input}
      </p>
      <Markup before={pair.rejected} after={pair.chosen} />
    </div>
  );
}
