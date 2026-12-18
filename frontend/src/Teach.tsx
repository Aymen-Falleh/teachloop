import { useEffect, useRef, useState, type FormEvent, type KeyboardEvent } from "react";
import { api, sendMessage, type Message, type Task } from "./api";
import { useAction, useData } from "./hooks";
import { Button, Count, fieldStyle, Loading, Markup, Problem } from "./ui";

export function Teach({ task, onTaskChange }: { task: Task; onTaskChange: () => void }) {
  const messages = useData(() => api.messages(task.id), task.id);
  const readiness = useData(() => api.readiness(task.id), task.id);
  const [text, setText] = useState("");
  const [writing, setWriting] = useState<{ input: string; answer: string }>();
  const sending = useAction();
  const end = useRef<HTMLDivElement>(null);
  // Only matters on small screens. Wide ones always show the panel.
  const [panel, setPanel] = useState(false);

  const count = messages.data?.length;
  useEffect(() => {
    // The braces matter: newer browsers return a promise here, and React would take it
    // for a cleanup function.
    end.current?.scrollIntoView?.({ block: "end" });
  }, [count, writing?.answer]);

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

  const onCorrected = async () => {
    await Promise.all([messages.reload(), readiness.reload()]);
    onTaskChange();
  };

  return (
    <div className="flex min-h-0 flex-1 flex-col lg:flex-row">
      <div className="flex min-h-0 min-w-0 flex-1 flex-col">
        <div className="flex-1 overflow-y-auto px-5 py-8 sm:px-8">
          <div className="mx-auto max-w-2xl space-y-10">
            <Problem onRetry={messages.reload}>{messages.error}</Problem>
            {!messages.data && !messages.error && <Loading what="the conversation" />}
            {messages.data?.length === 0 && !writing && (
              <div>
                <h2 className="text-xl font-semibold">Give the model something to work on</h2>
                <p className="mt-1 max-w-[65ch] text-soft">
                  Send one example of the task. If the answer is not what you want, correct it.
                  Your correction is what the model learns from.
                </p>
              </div>
            )}
            {messages.data?.map((message) => (
              <Exchange key={message.id} message={message} onCorrected={onCorrected} />
            ))}
            {writing && (
              <article aria-live="polite" aria-busy="true">
                <Input>{writing.input}</Input>
                <p className="mt-4 whitespace-pre-wrap break-words leading-relaxed">
                  {writing.answer || <span className="text-soft">Reading your message…</span>}
                </p>
              </article>
            )}
            <div ref={end} />
          </div>
        </div>
        <form
          className="border-t border-line px-5 py-4 sm:px-8"
          onSubmit={(event: FormEvent) => {
            event.preventDefault();
            send();
          }}
        >
          <div className="mx-auto max-w-2xl space-y-3">
            <Problem>{sending.error}</Problem>
            <div className="flex items-end gap-3">
              <textarea
                aria-label="Message"
                placeholder="Paste or write an input for this task"
                rows={3}
                maxLength={8000}
                value={text}
                onChange={(event) => setText(event.target.value)}
                onKeyDown={(event) => onSubmitKey(event, send)}
                className={`${fieldStyle} resize-y`}
              />
              <Button look="main" type="submit" busy={sending.busy} disabled={!text.trim()}>
                {sending.busy ? "Answering" : "Send"}
              </Button>
            </div>
            <p className="text-sm text-soft">
              Each message is answered on its own. Press Ctrl and Enter to send.
            </p>
          </div>
        </form>
      </div>

      <div className="shrink-0 border-t border-line bg-side px-5 py-1.5 lg:hidden">
        <Button look="quiet" aria-expanded={panel} onClick={() => setPanel(!panel)}>
          {panel ? "Hide rules and progress" : "Show rules and progress"}
        </Button>
      </div>
      <aside
        aria-label="What the model has been taught"
        className={`max-h-[45dvh] shrink-0 space-y-8 overflow-y-auto bg-side px-5 pt-2 pb-6
          lg:block lg:max-h-none lg:w-80 lg:border-l lg:border-line lg:pt-6 ${panel ? "" : "hidden"}`}
      >
        <section>
          <h2 className="font-semibold">Rules in use</h2>
          {task.rules.length === 0 ? (
            <p className="mt-1 text-sm text-soft">
              None yet. Add a rule to a correction and it applies from the next message.
            </p>
          ) : (
            <ul className="mt-2 divide-y divide-line text-sm">
              {task.rules.map((rule) => (
                <RuleItem
                  key={rule}
                  task={task.id}
                  rule={rule}
                  learned={task.learned_rules.includes(rule)}
                  onRemoved={onTaskChange}
                />
              ))}
            </ul>
          )}
          {task.examples_shown > 0 && (
            <p className="mt-3 text-sm text-soft">
              The model also sees your{" "}
              {task.examples_shown === 1
                ? "latest correction"
                : `${task.examples_shown} latest corrections`}{" "}
              as examples.
            </p>
          )}
        </section>
        {readiness.data && (
          <section className="space-y-4">
            <div>
              <h2 className="font-semibold">Towards the next round</h2>
              <p className="mt-1 text-sm text-soft">
                Every fifth correction is kept for testing and never trained on.
              </p>
            </div>
            <Count label="To learn from" have={readiness.data.train} need={readiness.data.min_train} />
            <Count label="To test with" have={readiness.data.heldout} need={readiness.data.min_heldout} />
          </section>
        )}
      </aside>
    </div>
  );
}

function onSubmitKey(event: KeyboardEvent, submit: () => void) {
  if (event.key === "Enter" && (event.ctrlKey || event.metaKey)) {
    event.preventDefault();
    submit();
  }
}

function Input({ children }: { children: string }) {
  return (
    <p className="whitespace-pre-wrap break-words rounded-md bg-side px-4 py-3 text-[0.9375rem]">
      {children}
    </p>
  );
}

function RuleItem({
  task,
  rule,
  learned,
  onRemoved,
}: {
  task: number;
  rule: string;
  learned: boolean;
  onRemoved: () => void;
}) {
  const removing = useAction();
  return (
    <li className="py-2">
      <p>{rule}</p>
      {learned ? (
        // Removing it would change nothing: it is part of the model now.
        <p className="py-1.5 text-soft">Learned by the version in use</p>
      ) : (
        <Button
          look="quiet"
          busy={removing.busy}
          aria-label={`Remove rule: ${rule}`}
          onClick={() => removing.run(async () => {
            await api.removeRule(task, rule);
            onRemoved();
          })}
        >
          Remove
        </Button>
      )}
      <Problem>{removing.error}</Problem>
    </li>
  );
}

function Exchange({ message, onCorrected }: { message: Message; onCorrected: () => Promise<void> }) {
  const [editing, setEditing] = useState(false);
  return (
    <article>
      <Input>{message.input}</Input>
      <div className="mt-4">
        {editing ? (
          <CorrectionForm
            message={message}
            onCancel={() => setEditing(false)}
            onSaved={async () => {
              await onCorrected();
              setEditing(false);
            }}
          />
        ) : (
          <>
            {message.correction ? (
              <Markup before={message.answer} after={message.correction} />
            ) : (
              <p className="whitespace-pre-wrap break-words leading-relaxed">
                {message.answer || <span className="text-soft">The model gave an empty answer.</span>}
              </p>
            )}
            <div className="mt-2 flex items-center gap-4">
              <Button look="quiet" onClick={() => setEditing(true)}>
                {message.correction ? "Change correction" : "Correct this answer"}
              </Button>
              <span className="text-sm text-soft">
                {message.version_id ? `Version ${message.version_id}` : "Original model"}
              </span>
            </div>
          </>
        )}
      </div>
    </article>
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
  const [answer, setAnswer] = useState(message.correction ?? message.answer);
  const [rule, setRule] = useState("");
  const saving = useAction();
  const changed = answer.trim() !== "" && answer.trim() !== message.answer;
  const save = () => {
    if (changed)
      void saving.run(async () => {
        await api.correct(message.id, answer, rule.trim() || null);
        await onSaved();
      });
  };
  return (
    <form
      className="space-y-4"
      onSubmit={(event) => {
        event.preventDefault();
        save();
      }}
      onKeyDown={(event) => {
        if (event.key === "Escape") onCancel();
        onSubmitKey(event, save);
      }}
    >
      <label className="block space-y-1">
        <span className="text-sm font-semibold">The answer you wanted</span>
        <textarea
          autoFocus
          value={answer}
          maxLength={8000}
          rows={Math.min(14, Math.max(4, answer.split("\n").length + 1))}
          onChange={(event) => setAnswer(event.target.value)}
          className={`${fieldStyle} resize-y leading-relaxed`}
        />
      </label>
      <label className="block space-y-1">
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
      <div className="flex gap-4">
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
