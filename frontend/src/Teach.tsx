import { useEffect, useRef, useState, type KeyboardEvent } from "react";
import { api, sendMessage, type Message, type Readiness, type Task } from "./api";
import { useAction, useData } from "./hooks";
import { asWritten, readable, readDiff } from "./format";
import { Answer, Button, fieldStyle, Loading, Markup, Problem, Sheet, Source, styleFor } from "./ui";

export function Teach({ task, onTaskChange }: { task: Task; onTaskChange: () => void }) {
  const messages = useData(() => api.messages(task.id), task.id);
  const readiness = useData(() => api.readiness(task.id), task.id);
  const [text, setText] = useState("");
  const [writing, setWriting] = useState<{ input: string; answer: string }>();
  const [fresh, setFresh] = useState<number>();
  const sending = useAction();
  const end = useRef<HTMLDivElement>(null);

  const latest = messages.data?.at(-1)?.id;
  useEffect(() => {
    // The braces matter: newer browsers return a promise here, and React would take it
    // for a cleanup function.
    end.current?.scrollIntoView?.({ block: "end" });
  }, [latest, writing?.answer]);

  const send = () => {
    const input = text.trim();
    if (!input) return;
    void sending.run(async () => {
      setText("");
      setWriting({ input, answer: "" });
      try {
        await sendMessage(task.id, input, (answer) => setWriting({ input, answer }));
        await messages.reload();
      } catch (problem) {
        // Give the text back, so nothing typed is lost.
        setText((newer) => newer || input);
        throw problem;
      } finally {
        setWriting(undefined);
      }
    });
  };

  return (
    <>
      <div className="min-h-0 flex-1 overflow-y-auto px-4 sm:px-8">
        <div className="mx-auto max-w-4xl space-y-5 py-5">
          <Context task={task} readiness={readiness.data} onTaskChange={onTaskChange} />
          {(messages.error || !messages.data) && (
            <Sheet className={messages.error ? "p-4" : ""}>
              <Problem onRetry={messages.reload}>{messages.error}</Problem>
              {!messages.error && <Loading what="the conversation" />}
            </Sheet>
          )}
          {messages.data?.length === 0 && !writing && (
            <Sheet className="px-5 py-8 sm:px-8">
              <h2 className="text-2xl font-semibold">Give the model something to work on</h2>
              <p className="mt-2 max-w-[58ch] text-soft">
                Send one example of the job below. If the answer is not what you want, correct it.
                The model uses your correction from the next message on.
              </p>
            </Sheet>
          )}
          {messages.data?.map((message) => (
            <Exchange
              key={message.id}
              message={message}
              fresh={fresh === message.id}
              onCorrected={async () => {
                await Promise.all([messages.reload(), readiness.reload()]);
                setFresh(message.id);
                onTaskChange();
              }}
            />
          ))}
          {writing && (
            <Sheet className="p-4 sm:p-5">
              <article aria-live="polite" aria-busy="true">
                <Source>{writing.input}</Source>
                <div className="mt-4 px-1">
                  {writing.answer ? (
                    <Answer partial>{writing.answer}</Answer>
                  ) : (
                    <p className="text-soft">Reading your message…</p>
                  )}
                </div>
              </article>
            </Sheet>
          )}
          <div ref={end} />
        </div>
      </div>

      <form
        className="shrink-0 bg-desk-deep px-4 py-3 sm:px-8"
        onSubmit={(event) => {
          event.preventDefault();
          send();
        }}
      >
        <div className="mx-auto max-w-4xl space-y-2">
          <Problem>{sending.error}</Problem>
          <div className="flex items-end gap-3">
            <textarea
              aria-label="Message"
              placeholder="Paste or write a text for the model"
              rows={2}
              maxLength={8000}
              value={text}
              onChange={(event) => setText(event.target.value)}
              onKeyDown={(event) => onSubmitKey(event, send)}
              className={`${fieldStyle} max-h-[40dvh] resize-y [field-sizing:content] ${readDiff(text) ? "font-mono text-sm" : ""}`}
            />
            <Button look="main" type="submit" busy={sending.busy} disabled={!text.trim()}>
              {sending.busy ? "Answering" : "Send"}
            </Button>
          </div>
          <p className="hidden text-sm text-on-desk-soft sm:block">
            Every message is answered on its own. Ctrl and Enter sends.
          </p>
        </div>
      </form>
    </>
  );
}

function onSubmitKey(event: KeyboardEvent, submit: () => void) {
  if (event.key === "Enter" && (event.ctrlKey || event.metaKey)) {
    event.preventDefault();
    submit();
  }
}

/** How many more corrections a round needs. Every fifth one is kept for testing. */
export function correctionsLeft(ready: Readiness): number {
  return Math.max(
    0,
    ready.min_train - ready.train,
    (ready.min_heldout - ready.heldout) * 5,
  );
}

const many = (count: number, one: string, more = `${one}s`) =>
  `${count} ${count === 1 ? one : more}`;

/** What the model has to go on right now, in one line. The details open below it. */
function Context({
  task,
  readiness,
  onTaskChange,
}: {
  task: Task;
  readiness?: Readiness;
  onTaskChange: () => void;
}) {
  const sees = [
    task.rules.length > 0 && many(task.rules.length, "rule"),
    task.examples_shown > 0 &&
      `your ${task.examples_shown === 1 ? "latest correction" : `${task.examples_shown} latest corrections`}`,
  ].filter(Boolean);
  const left = readiness && correctionsLeft(readiness);

  return (
    <div className="text-sm text-on-desk">
      <div className="flex flex-wrap justify-between gap-x-8 gap-y-1">
        <p>
          {sees.length > 0
            ? `The model sees ${sees.join(" and ")}.`
            : "The model has only the instruction so far."}
        </p>
        {left !== undefined && (
          <p className="text-on-desk-soft">
            {left > 0 ? (
              `About ${many(left, "more correction")} until you can train`
            ) : (
              <a
                href={`#/tasks/${task.id}/versions`}
                className="font-semibold text-on-desk underline underline-offset-4"
              >
                Enough feedback to train
              </a>
            )}
          </p>
        )}
      </div>
      {task.rules.length > 0 && (
        <details className="mt-1.5">
          <summary className="inline-block py-1 text-on-desk-soft underline underline-offset-4 hover:text-on-desk">
            Show the rules
          </summary>
          <Sheet className="mt-2 px-4 py-1.5">
            <ul className="divide-y divide-line">
              {task.rules.map((rule) => (
                <RuleItem
                  key={rule}
                  task={task.id}
                  rule={rule}
                  onRemoved={onTaskChange}
                />
              ))}
            </ul>
          </Sheet>
        </details>
      )}
    </div>
  );
}

function RuleItem(props: { task: number; rule: string; onRemoved: () => void }) {
  const removing = useAction();
  return (
    <li className="flex flex-wrap items-center justify-between gap-x-6 py-1.5">
      <p className="min-w-0 flex-1 basis-60">{props.rule}</p>
      <Button
        look="quiet"
        busy={removing.busy}
        aria-label={`Remove rule: ${props.rule}`}
        onClick={() =>
          removing.run(async () => {
            await api.removeRule(props.task, props.rule);
            props.onRemoved();
          })
        }
      >
        Remove
      </Button>
      <Problem>{removing.error}</Problem>
    </li>
  );
}

/** One sheet: the text, the answer, and a margin for the note and the action. */
function Exchange(props: {
  message: Message;
  fresh: boolean;
  onCorrected: () => Promise<void>;
}) {
  const { message } = props;
  const [editing, setEditing] = useState(false);
  if (editing)
    return (
      <Sheet className="p-4 sm:p-5">
        <CorrectionForm
          message={message}
          onCancel={() => setEditing(false)}
          onSaved={async () => {
            await props.onCorrected();
            setEditing(false);
          }}
        />
      </Sheet>
    );
  return (
    <Sheet className="p-4 sm:p-5">
      <article className="grid gap-x-7 gap-y-4 lg:grid-cols-[minmax(0,1fr)_12.5rem]">
        <div className="min-w-0 space-y-4">
          <Source>{message.input}</Source>
          <div className="px-1">
            {message.correction ? (
              <Markup before={message.answer} after={message.correction} fresh={props.fresh} />
            ) : message.answer ? (
              <Answer>{message.answer}</Answer>
            ) : (
              <p className="text-soft">The model gave an empty answer.</p>
            )}
          </div>
        </div>
        <div className="flex flex-wrap items-center gap-x-4 gap-y-2 border-line max-lg:border-t max-lg:pt-3 lg:flex-col lg:items-start lg:border-l lg:pl-5">
          {message.rule && (
            <p className="w-full text-[0.9375rem] leading-snug font-medium text-blue">
              {message.rule}
            </p>
          )}
          <Button onClick={() => setEditing(true)} look={message.correction ? "quiet" : "plain"}>
            {message.correction ? "Change correction" : "Correct this answer"}
          </Button>
          <p className="text-sm text-soft">
            {message.version_id ? `Version ${message.version_id}` : "Original model"}
          </p>
        </div>
      </article>
    </Sheet>
  );
}

function CorrectionForm({
  message,
  onCancel,
  onSaved,
}: {
  message: Message;
  onCancel: () => void;
  onSaved: () => Promise<void>;
}) {
  const [answer, setAnswer] = useState(readable(message.correction ?? message.answer));
  const [rule, setRule] = useState(message.rule ?? "");
  const saving = useAction();
  const form = useRef<HTMLFormElement>(null);
  useEffect(() => {
    form.current?.scrollIntoView?.({ block: "nearest" });
  }, []);
  const wanted = asWritten(answer, message.answer).trim();
  const changed = wanted !== "" && wanted !== asWritten(message.answer, message.answer);
  const save = () => {
    if (changed)
      void saving.run(async () => {
        await api.correct(message.id, wanted, rule.trim() || null);
        await onSaved();
      });
  };
  return (
    <form
      ref={form}
      className="scroll-my-10 space-y-4"
      onSubmit={(event) => {
        event.preventDefault();
        save();
      }}
      onKeyDown={(event) => {
        if (event.key === "Escape") onCancel();
        onSubmitKey(event, save);
      }}
    >
      <Source>{message.input}</Source>
      <div className="grid gap-x-6 gap-y-4 lg:grid-cols-2">
        <label className="block space-y-1.5">
          <span className="text-sm font-semibold">The answer you wanted</span>
          <textarea
            autoFocus
            value={answer}
            maxLength={8000}
            rows={4}
            onChange={(event) => setAnswer(event.target.value)}
            className={`${fieldStyle} max-h-[50dvh] resize-y [field-sizing:content] ${styleFor(message.answer)}`}
          />
        </label>
        <div className="space-y-1.5">
          <p className="text-sm font-semibold">How it will be marked</p>
          <div className="px-1 py-2">
            {changed ? (
              <Markup before={message.answer} after={wanted} />
            ) : (
              <p className="text-soft">Change the answer and your marks appear here.</p>
            )}
          </div>
        </div>
      </div>
      <label className="block space-y-1.5">
        <span className="text-sm font-semibold">Rule for next time (optional)</span>
        <input
          value={rule}
          maxLength={300}
          placeholder="Write dates as YYYY-MM-DD"
          onChange={(event) => setRule(event.target.value)}
          className={fieldStyle}
        />
      </label>
      <Problem>{saving.error}</Problem>
      <div className="flex items-center gap-4">
        <Button look="main" type="submit" busy={saving.busy} disabled={!changed}>
          Save correction
        </Button>
        <Button look="quiet" onClick={onCancel}>
          Cancel
        </Button>
      </div>
    </form>
  );
}
