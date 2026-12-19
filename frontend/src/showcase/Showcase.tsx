import type { CSSProperties, ReactNode } from "react";
import { Sheet, Source } from "../ui";
import { dpo, REPO, round, tasks, teacherEmails } from "./data";
import { Replay } from "./Replay";

const percent = (value: number) => `${Math.round(value * 100)}%`;
const exact = (value: number) => `${(value * 100).toFixed(1)}%`;

const linkOnDesk =
  "font-semibold underline decoration-on-desk-soft/70 underline-offset-4 hover:decoration-on-desk";

export function Showcase() {
  return (
    <div className="on-desk bg-desk text-on-desk">
      <header className="mx-auto flex max-w-6xl items-center justify-between gap-6 px-4 py-5 sm:px-8">
        <p className="flex items-center gap-2.5 text-lg font-bold">
          <img src="./icon.svg" alt="" width="28" height="28" className="rounded-md ring-1 ring-on-desk/25" />
          TeachLoop
        </p>
        <nav aria-label="Page" className="flex gap-6">
          <a href="#results" className={`${linkOnDesk} max-sm:hidden`}>
            Results
          </a>
          <a href={REPO} className={linkOnDesk}>
            Source code
          </a>
        </nav>
      </header>

      <main>
        <section className="mx-auto max-w-6xl px-4 pt-6 pb-9 sm:px-8 md:pt-10">
          <h1
            className="marking max-w-[13ch] text-[clamp(2.75rem,7.4vw,5.25rem)] leading-[0.98] font-extrabold tracking-[-0.035em]"
            aria-label="Teach a model by correcting it"
          >
            <span aria-hidden>
              Teach a model by <Struck>prompting</Struck> <Written>correcting</Written> it
            </span>
          </h1>
          <p className="mt-6 max-w-[50ch] text-lg leading-relaxed text-on-desk-soft sm:text-xl">
            Small language models run on your own laptop, but often get your task wrong. Here you fix
            their answers, like an editor. The model uses each fix from the next message on, and later
            trains on them.
          </p>
        </section>

        <section aria-label="Try it" className="mx-auto max-w-6xl scroll-mt-6 px-4 pb-24 sm:px-8">
          <Replay />
        </section>

        <section className="bg-desk-deep py-20 sm:py-28">
          <div className="mx-auto max-w-6xl px-4 sm:px-8">
            <Title>What happens to a correction</Title>
            <ol className="mt-12 grid gap-x-12 gap-y-14 md:grid-cols-2">
              <Stage title="It helps at once">
                <p>
                  Your fix goes into the next prompt as a worked example, with any rule you wrote. In
                  one recorded session, 5 of the first 7 answers needed a correction. Near the end it
                  was 5 of 23.
                </p>
              </Stage>
              <Stage title="A larger model writes more like it">
                <p>
                  Thirty corrections are too few to train on. A 7B model turned them into{" "}
                  {round.teacherExamples} new examples, such as this one:
                </p>
                <Sheet className="mt-4 p-3">
                  <Source>{teacherEmails[0]!}</Source>
                </Sheet>
                <p className="mt-4">
                  Nothing is used before a sample of {round.checked} has been checked.
                </p>
              </Stage>
              <Stage title="Training runs on a free GPU">
                <p>
                  The 1.5B model learns from them on Kaggle while you keep chatting with the current
                  version. The result is a file of 9 MB that sits on top of the original model.
                </p>
              </Stage>
              <Stage title="It has to beat the version in use">
                <p>
                  Every fifth correction is kept for testing and never trained on. If the new version
                  is not clearly better on those, nothing changes. If it is, new messages go to it,
                  and one click goes back.
                </p>
              </Stage>
            </ol>
          </div>
        </section>

        <section className="mx-auto max-w-6xl px-4 py-20 sm:px-8 sm:py-28">
          <Title>The first version was worse, and the app refused it</Title>
          <p className="mt-5 max-w-[60ch] text-lg leading-relaxed text-on-desk-soft">
            One full round, from {round.messages} messages and {round.corrections} scripted
            corrections. These are the scores on 40 emails that no version had seen.
          </p>
          <Sheet className="mt-10 p-5 sm:p-9">
            <ul className="space-y-7">
              {round.scores.map((row, index) => (
                <li key={row.name} className="grid gap-x-8 gap-y-2 md:grid-cols-[15rem_1fr_9rem] md:items-center">
                  <div>
                    <p className="text-lg font-semibold">{row.name}</p>
                    <p className="text-sm text-soft">{row.note}</p>
                  </div>
                  <Bar value={row.score} color={["bg-field", "bg-red", "bg-blue"][index]!} />
                  <p>
                    <span className="text-2xl font-bold">{(row.score * 100).toFixed(row.score === 0.965 ? 1 : 0)}%</span>
                    <span className="block text-sm text-soft">{row.right} of 40 fully right</span>
                  </p>
                </li>
              ))}
            </ul>
            <p className="mt-8 max-w-[68ch] border-t border-line pt-5 text-soft">
              The score is the share of correct fields. Version 2 is probably better than no training:
              the likely gain is between −1 and +7.5 points.
            </p>
          </Sheet>
        </section>

        <section className="bg-sheet py-20 text-ink sm:py-28">
          <div className="mx-auto grid max-w-6xl gap-x-16 gap-y-10 px-4 sm:px-8 lg:grid-cols-[1fr_1.1fr]">
            <div>
              <h2 className="text-4xl leading-[1.05] font-bold tracking-[-0.02em] sm:text-5xl">
                <span className="struck-over text-soft">DPO</span>
                <span className="sr-only"> (struck out)</span>
                <br />
                was the plan
              </h2>
              <div className="mt-6 max-w-[54ch] space-y-4 text-lg leading-relaxed text-soft">
                <p>
                  The project was built around DPO, a method that learns from pairs of a better and a
                  worse answer. The loss is implemented from scratch and gives the same numbers as the
                  standard library.
                </p>
                <p>
                  Then the tests came in. With DPO the model stopped writing customer names, because many
                  of the worse answers had an invented one. It had learned to avoid names, not to
                  avoid inventing them.
                </p>
                <p className="text-ink">
                  A gentler version did no harm later, but no good either. So it is switched off, and
                  the app trains on the corrected answers directly.
                </p>
              </div>
            </div>
            <div className="space-y-10 self-center">
              {dpo.map((row) => (
                <div key={row.data}>
                  <p className="font-semibold">{row.data}</p>
                  <dl className="mt-3 space-y-3">
                    <Row name="Without DPO" value={row.sft} color="bg-blue" />
                    <Row name="With DPO" value={row.withDpo} color="bg-red" />
                  </dl>
                </div>
              ))}
              <p className="text-sm text-soft">
                Correct fields on 40 unseen emails, average of two training runs each.
              </p>
            </div>
          </div>
        </section>

        <section id="results" className="mx-auto max-w-6xl px-4 py-20 sm:px-8 sm:py-28">
          <Title>Better on average, and clearly on two tasks</Title>
          <p className="mt-5 max-w-[60ch] text-lg leading-relaxed text-on-desk-soft">
            Training from 50 simulated corrections per task, compared with a careful prompt that has
            rules and five worked examples. Over all tasks the score rises from 92.8% to 95.8%.
          </p>
          <Sheet className="mt-10 overflow-x-auto px-5 py-3 sm:px-9 sm:py-6">
            <table className="w-full text-left">
              <thead className="text-sm text-soft">
                <tr>
                  <th className="py-3 pr-4 font-medium">Task</th>
                  <th className="py-3 pr-4 text-right font-medium">Prompt</th>
                  <th className="py-3 text-right font-medium sm:pr-14">Trained</th>
                  <th className="py-3 font-medium max-sm:hidden">Result</th>
                </tr>
              </thead>
              <tbody className="divide-y divide-line border-t border-line">
                {tasks.map((task) => (
                  <tr key={task.name}>
                    <th scope="row" className="py-4 pr-4 font-semibold">
                      {task.name}
                      <span className="block text-sm font-normal text-soft sm:hidden">
                        {task.clear ? "Training wins" : "No clear difference"}
                      </span>
                    </th>
                    <td className="py-4 pr-4 text-right text-lg tabular-nums">{exact(task.prompt)}</td>
                    <td
                      className={`py-4 text-right text-lg tabular-nums sm:pr-14 ${task.clear ? "font-bold text-blue" : ""}`}
                    >
                      {exact(task.trained)}
                    </td>
                    <td className={`py-4 max-sm:hidden ${task.clear ? "font-semibold text-blue" : "text-soft"}`}>
                      {task.clear ? "Training wins" : "No clear difference"}
                    </td>
                  </tr>
                ))}
              </tbody>
            </table>
            <div className="border-t border-line py-5 text-soft">
              <p className="max-w-[68ch]">
                Average of two training runs on 30 new examples per task. They were opened only after
                the training method had been chosen. “No clear difference” means the gain is too small
                to prove with so few examples.
              </p>
            </div>
          </Sheet>
        </section>

        <section className="mx-auto max-w-6xl px-4 pb-20 sm:px-8 sm:pb-28">
          <Title>The app</Title>
          <div className="mt-10 grid gap-x-8 gap-y-12 lg:grid-cols-12">
            <Shot
              className="lg:col-span-8"
              src="./teach.webp"
              alt="The Teach page: a corrected commit message with feat struck out and docs written in, and a rule in the margin"
            >
              Corrections are marked in the answer. The rule that came with one stays in its margin.
            </Shot>
            <Shot
              className="lg:col-span-8 lg:col-start-5"
              src="./versions.webp"
              alt="The Versions page: version 1 in use, with 35 percent before training and 78 percent after"
            >
              Every version with its test result. This one learned to write commit messages. A judge
              model compared its answers with the wanted ones on 10 examples kept for testing.
            </Shot>
          </div>
        </section>

        <section className="bg-desk-deep py-20 sm:py-28">
          <div className="mx-auto grid max-w-6xl gap-x-16 gap-y-14 px-4 sm:px-8 md:grid-cols-2">
            <div>
              <Title>What it cannot show yet</Title>
              <ul className="mt-7 space-y-4 text-lg leading-relaxed text-on-desk-soft">
                <li>All corrections were simulated. No one outside the project has used it.</li>
                <li>The test sets are small, with 10 to 40 examples each.</li>
                <li>The scores for texts check style and format, not whether an answer is true.</li>
                <li>It runs on your own computer and has no login.</li>
              </ul>
            </div>
            <div>
              <Title>How it is built</Title>
              <dl className="mt-7 space-y-4 text-lg leading-relaxed">
                <Part name="Training">PyTorch and LoRA, on two free Kaggle GPUs</Part>
                <Part name="Models">Qwen2.5 with 1.5B to learn and 7B to write examples</Part>
                <Part name="On the laptop">llama.cpp without a GPU, switching versions without losing an answer</Part>
                <Part name="App">FastAPI, SQLite, React and TypeScript</Part>
              </dl>
            </div>
          </div>
        </section>
      </main>

      <footer className="mx-auto flex max-w-6xl flex-wrap items-baseline justify-between gap-x-10 gap-y-4 px-4 py-14 sm:px-8">
        <p className="text-on-desk-soft">Made by Aymen Falleh</p>
        <p className="flex flex-wrap gap-x-7 gap-y-2">
          <a href={REPO} className={linkOnDesk}>
            Source code
          </a>
          <a href={`${REPO}/blob/main/docs/results/README.md`} className={linkOnDesk}>
            All results and their limits
          </a>
        </p>
      </footer>
    </div>
  );
}

function Title({ children }: { children: ReactNode }) {
  return (
    <h2 className="max-w-[20ch] text-3xl leading-[1.1] font-bold tracking-[-0.02em] sm:text-[2.75rem]">
      {children}
    </h2>
  );
}

/* On the green desk the pencil needs lighter leads than on white paper. */
function Struck({ children }: { children: string }) {
  return (
    <span className="struck-over text-on-desk-soft" style={{ "--mark": "#ff7a6b" } as CSSProperties}>
      {children}
    </span>
  );
}

function Written({ children }: { children: string }) {
  return (
    <span
      className="written written-late font-extrabold! text-[#a9c4ff]!"
      style={{ backgroundImage: "linear-gradient(#a9c4ff, #a9c4ff)", backgroundSize: "100% 0.055em" }}
    >
      {children}
    </span>
  );
}

function Shot(props: { src: string; alt: string; className: string; children: ReactNode }) {
  return (
    <figure className={props.className}>
      <img
        src={props.src}
        alt={props.alt}
        width="1600"
        height="1000"
        loading="lazy"
        className="h-auto w-full rounded-lg shadow-sheet ring-1 ring-on-desk/20"
      />
      <figcaption className="mt-3 max-w-[58ch] text-on-desk-soft">{props.children}</figcaption>
    </figure>
  );
}

function Stage({ title, children }: { title: string; children: ReactNode }) {
  return (
    <li className="border-t border-on-desk/25 pt-5">
      <h3 className="text-xl font-semibold">{title}</h3>
      <div className="mt-3 max-w-[54ch] leading-relaxed text-on-desk-soft">{children}</div>
    </li>
  );
}

function Bar({ value, color }: { value: number; color: string }) {
  return (
    <div aria-hidden className="h-4 rounded-r bg-tint">
      <div className={`h-full rounded-r ${color}`} style={{ width: percent(value) }} />
    </div>
  );
}

function Row({ name, value, color }: { name: string; value: number; color: string }) {
  return (
    <div className="grid grid-cols-[7rem_1fr_3.5rem] items-center gap-4">
      <dt className="text-soft">{name}</dt>
      <Bar value={value} color={color} />
      <dd className="text-right text-xl font-bold">{percent(value)}</dd>
    </div>
  );
}

function Part({ name, children }: { name: string; children: ReactNode }) {
  return (
    <div>
      <dt className="font-semibold">{name}</dt>
      <dd className="text-on-desk-soft">{children}</dd>
    </div>
  );
}
