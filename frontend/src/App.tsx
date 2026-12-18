import { useState } from "react";
import { api, type Task } from "./api";
import { useAction, useData, useHash } from "./hooks";
import { Review } from "./Review";
import { Teach } from "./Teach";
import { Button, fieldStyle, Loading, Problem } from "./ui";
import { Versions } from "./Versions";

const PAGES = { teach: "Teach", review: "Review", versions: "Versions" };

export function App() {
  const tasks = useData(api.tasks, "tasks");
  const [, id, page = "teach"] = /^#\/tasks\/(\d+)(?:\/(\w+))?$/.exec(useHash()) ?? [];
  const creating = location.hash === "#/new";
  const task = creating
    ? undefined
    : id
      ? tasks.data?.find((t) => t.id === Number(id))
      : tasks.data?.[0];

  return (
    <div className="flex h-dvh flex-col md:flex-row">
      <nav
        aria-label="Tasks"
        className="flex shrink-0 items-center gap-2 overflow-x-auto border-b border-line bg-side px-4 py-3
          md:w-60 md:flex-col md:items-stretch md:gap-1 md:overflow-y-auto md:border-r md:border-b-0 md:py-6"
      >
        <h1 className="mr-3 px-2 text-lg font-bold md:mr-0 md:mb-5">TeachLoop</h1>
        {tasks.data?.map((t) => (
          <a
            key={t.id}
            href={`#/tasks/${t.id}/${page in PAGES ? page : "teach"}`}
            aria-current={t.id === task?.id ? "true" : undefined}
            className="shrink-0 rounded-md px-2 py-1.5 whitespace-nowrap hover:bg-line md:truncate
              aria-[current]:bg-page aria-[current]:font-semibold"
          >
            {t.title}
          </a>
        ))}
        {tasks.data && tasks.data.length > 0 && (
          <a
            href="#/new"
            className="shrink-0 rounded-md px-2 py-1.5 text-soft hover:bg-line hover:text-ink md:mt-3"
          >
            New task
          </a>
        )}
      </nav>

      <main className="flex min-h-0 min-w-0 flex-1 flex-col">
        {!tasks.data && (
          <div className="p-8">
            <Problem onRetry={tasks.reload}>{tasks.error}</Problem>
            {!tasks.error && <Loading what="your tasks" />}
          </div>
        )}
        {task && (
          <>
            <header className="flex flex-wrap items-end gap-x-8 gap-y-2 border-b border-line px-5 pt-5 sm:px-8">
              <div className="min-w-0 flex-1 basis-64 pb-3">
                <p className="truncate font-semibold">{task.title}</p>
                <p className="truncate text-sm text-soft" title={task.instruction}>
                  {task.instruction}
                </p>
              </div>
              <div className="flex gap-6">
                {Object.entries(PAGES).map(([key, name]) => (
                  <a
                    key={key}
                    href={`#/tasks/${task.id}/${key}`}
                    aria-current={key === page ? "page" : undefined}
                    className="border-b-2 border-transparent pb-3 text-soft hover:text-ink
                      aria-[current]:border-ink aria-[current]:font-semibold aria-[current]:text-ink"
                  >
                    {name}
                  </a>
                ))}
              </div>
            </header>
            {page === "review" ? (
              <Scroll key={task.id}>
                <Review task={task} />
              </Scroll>
            ) : page === "versions" ? (
              <Scroll key={task.id}>
                <Versions task={task} />
              </Scroll>
            ) : (
              <Teach key={task.id} task={task} onTaskChange={tasks.reload} />
            )}
          </>
        )}
        {tasks.data && !task && (
          <NewTask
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

function Scroll({ children }: { children: React.ReactNode }) {
  return <div className="min-h-0 flex-1 overflow-y-auto">{children}</div>;
}

function NewTask({ missing, onCreated }: { missing: boolean; onCreated: (task: Task) => Promise<void> }) {
  const [title, setTitle] = useState("");
  const [instruction, setInstruction] = useState("");
  const creating = useAction();
  return (
    <form
      className="mx-auto w-full max-w-xl space-y-6 overflow-y-auto px-5 py-12"
      onSubmit={(event) => {
        event.preventDefault();
        void creating.run(async () => onCreated(await api.createTask(title, instruction)));
      }}
    >
      <Problem>{missing ? "That task does not exist. Pick another one or create it here." : undefined}</Problem>
      <header>
        <h2 className="text-2xl font-semibold">What should the model learn to do?</h2>
        <p className="mt-2 text-soft">
          Pick one task that turns an input into an answer. You teach it by correcting its answers.
        </p>
      </header>
      <label className="block space-y-1">
        <span className="text-sm font-semibold">Name</span>
        <input
          required
          maxLength={300}
          value={title}
          placeholder="Job post summaries"
          onChange={(event) => setTitle(event.target.value)}
          className={fieldStyle}
        />
      </label>
      <label className="block space-y-1">
        <span className="text-sm font-semibold">Instruction</span>
        <textarea
          required
          rows={4}
          maxLength={8000}
          value={instruction}
          placeholder="Summarise this job post in four lines: Role, Level, Skills and Red flags."
          onChange={(event) => setInstruction(event.target.value)}
          className={`${fieldStyle} resize-y`}
        />
      </label>
      <p className="text-sm text-soft">
        Chat stays on this computer. Training uploads your examples to private Kaggle jobs, so do not
        teach with personal data.
      </p>
      <Problem>{creating.error}</Problem>
      <Button look="main" type="submit" busy={creating.busy} disabled={!title.trim() || !instruction.trim()}>
        Create task
      </Button>
    </form>
  );
}
