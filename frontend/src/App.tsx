import { useState } from "react";
import { api, type Task } from "./api";
import { useAction, useData, useHash } from "./hooks";
import { Review } from "./Review";
import { Teach } from "./Teach";
import { Button, fieldStyle, Loading, Problem, Sheet } from "./ui";
import { Versions } from "./Versions";

const PAGES = { teach: "Teach", review: "Review", versions: "Versions" };

export function App() {
  const tasks = useData(api.tasks, "tasks");
  const hash = useHash();
  const [, id, page = "teach"] = /^#\/tasks\/(\d+)(?:\/(\w+))?$/.exec(hash) ?? [];
  const task =
    hash === "#/new"
      ? undefined
      : id
        ? tasks.data?.find((t) => t.id === Number(id))
        : tasks.data?.[0];

  return (
    <div className="on-desk flex h-dvh flex-col md:flex-row">
      <nav
        aria-label="Tasks"
        className="flex shrink-0 items-center gap-1 overflow-x-auto bg-desk-deep px-3 py-2.5 text-on-desk
          md:w-56 md:flex-col md:items-stretch md:overflow-y-auto md:py-5"
      >
        <h1 className="mr-3 flex shrink-0 items-center gap-2.5 px-2 text-lg font-bold md:mr-0 md:mb-6">
          <img src="/icon.svg" alt="" width="26" height="26" className="rounded-md ring-1 ring-on-desk/25" />
          TeachLoop
        </h1>
        {tasks.data?.map((t) => (
          <a
            key={t.id}
            href={`#/tasks/${t.id}/${page in PAGES ? page : "teach"}`}
            aria-current={t.id === task?.id ? "true" : undefined}
            className="shrink-0 rounded-md px-2.5 py-2 whitespace-nowrap text-on-desk-soft transition-colors
              duration-150 hover:bg-desk hover:text-on-desk md:leading-snug md:whitespace-normal
              aria-[current]:bg-desk aria-[current]:font-semibold aria-[current]:text-on-desk"
          >
            {t.title}
          </a>
        ))}
        {tasks.data && tasks.data.length > 0 && (
          <a
            href="#/new"
            className="shrink-0 rounded-md px-2.5 py-2 text-on-desk-soft underline decoration-on-desk-soft/50
              underline-offset-4 hover:text-on-desk md:mt-3"
          >
            New task
          </a>
        )}
      </nav>

      <main className="flex min-h-0 min-w-0 flex-1 flex-col">
        {!tasks.data && (
          <div className="p-4 sm:p-8">
            <Sheet className="mx-auto max-w-2xl">
              <div className={tasks.error ? "p-4" : ""}>
                <Problem onRetry={tasks.reload}>{tasks.error}</Problem>
              </div>
              {!tasks.error && <Loading what="your tasks" />}
            </Sheet>
          </div>
        )}
        {task && (
          <>
            <header className="flex flex-wrap items-end justify-between gap-x-8 gap-y-1 px-4 pt-4 text-on-desk sm:px-8">
              <div className="min-w-0 flex-1 basis-72 pb-2.5">
                <p className="truncate text-lg leading-snug font-semibold">{task.title}</p>
                <p className="truncate text-sm text-on-desk-soft" title={task.instruction}>
                  {task.instruction}
                </p>
              </div>
              <div className="flex gap-1">
                {Object.entries(PAGES).map(([key, name]) => (
                  <a
                    key={key}
                    href={`#/tasks/${task.id}/${key}`}
                    aria-current={key === page ? "page" : undefined}
                    className="border-b-3 border-transparent px-3 pt-2 pb-2.5 text-on-desk-soft transition-colors
                      duration-150 hover:text-on-desk aria-[current]:border-on-desk
                      aria-[current]:font-semibold aria-[current]:text-on-desk"
                  >
                    {name}
                  </a>
                ))}
              </div>
            </header>
            <div className="h-px shrink-0 bg-on-desk/20" />
            {page === "review" ? (
              <div key={task.id} className="min-h-0 flex-1 overflow-y-auto">
                <Review task={task} />
              </div>
            ) : page === "versions" ? (
              <div key={task.id} className="min-h-0 flex-1 overflow-y-auto">
                <Versions task={task} />
              </div>
            ) : (
              <Teach key={task.id} task={task} onTaskChange={tasks.reload} />
            )}
          </>
        )}
        {tasks.data && !task && (
          <NewTask
            first={tasks.data.length === 0}
            missing={Boolean(id)}
            onCreated={async (created) => {
              await tasks.reload();
              location.hash = `#/tasks/${created.id}/teach`;
            }}
          />
        )}
      </main>
    </div>
  );
}

const STARTERS = [
  {
    title: "Email to JSON",
    instruction:
      "Extract the details of this customer email as JSON with the keys name, order_id, request, date and urgent.",
  },
  {
    title: "Job post summary",
    instruction: "Summarise this job post in four lines: Role, Level, Skills and Red flags.",
  },
  { title: "Commit messages", instruction: "Write the commit message for this git diff." },
];

function NewTask(props: {
  first: boolean;
  missing: boolean;
  onCreated: (task: Task) => Promise<void>;
}) {
  const [title, setTitle] = useState("");
  const [instruction, setInstruction] = useState("");
  const creating = useAction();
  return (
    <div className="overflow-y-auto px-4 py-8 sm:px-8 md:py-14">
      <div className="mx-auto grid max-w-5xl gap-x-14 gap-y-8 lg:grid-cols-[1fr_27rem]">
        <header className="text-on-desk">
          <h2 className="max-w-[16ch] text-4xl leading-[1.08] font-bold tracking-[-0.02em] sm:text-5xl">
            What should the model learn to do?
          </h2>
          <p className="mt-5 max-w-[46ch] text-lg text-on-desk-soft">
            Pick one job that turns a text into an answer. You teach it by correcting the answers,
            like an editor would.
          </p>
          <div className="mt-8">
            <p className="text-sm text-on-desk-soft">
              {props.first ? "Start from an example:" : "Or start from an example:"}
            </p>
            <div className="mt-2.5 flex flex-wrap gap-2">
              {STARTERS.map((starter) => (
                <button
                  key={starter.title}
                  type="button"
                  onClick={() => {
                    setTitle(starter.title);
                    setInstruction(starter.instruction);
                  }}
                  className="min-h-9 rounded-md border border-on-desk-soft/60 px-3 text-sm font-semibold
                    transition-colors duration-150 hover:bg-desk-deep"
                >
                  {starter.title}
                </button>
              ))}
            </div>
          </div>
        </header>
        <Sheet>
          <form
            className="space-y-5 p-5 sm:p-7"
            onSubmit={(event) => {
              event.preventDefault();
              void creating.run(async () =>
                props.onCreated(await api.createTask(title, instruction)),
              );
            }}
          >
            <Problem>
              {props.missing
                ? "That task does not exist. Pick another one or create it here."
                : undefined}
            </Problem>
            <label className="block space-y-1.5">
              <span className="text-sm font-semibold">Name</span>
              <input
                required
                maxLength={300}
                value={title}
                onChange={(event) => setTitle(event.target.value)}
                className={fieldStyle}
              />
            </label>
            <label className="block space-y-1.5">
              <span className="text-sm font-semibold">Instruction</span>
              <textarea
                required
                rows={5}
                maxLength={8000}
                value={instruction}
                onChange={(event) => setInstruction(event.target.value)}
                className={`${fieldStyle} resize-y leading-relaxed`}
              />
            </label>
            <Problem>{creating.error}</Problem>
            <Button
              look="main"
              type="submit"
              busy={creating.busy}
              disabled={!title.trim() || !instruction.trim()}
            >
              Create task
            </Button>
            <p className="text-sm text-soft">
              Chat stays on this computer. Training uploads your examples to private Kaggle jobs, so
              do not teach with personal data.
            </p>
          </form>
        </Sheet>
      </div>
    </div>
  );
}
