import { useState } from "react";
import { Button, Markup, Sheet, Source, answerStyle } from "../ui";
import replay from "./replay.json";

type Fields = Record<string, unknown>;
type Step = (typeof replay.steps)[number];

const FENCE = "```";

/** Names what is wrong with a recorded answer, by comparing it with the wanted one. */
export function mistakes(answer: string, wanted: Fields): string[] {
  const found = answer.includes(FENCE) ? ["wrapped in a code block"] : [];
  const body = answer.replace(/^```(?:json)?\n?|\n?```$/g, "");
  let fields: Fields = {};
  try {
    fields = JSON.parse(body);
  } catch {
    return [...found, "not valid JSON"];
  }
  for (const key of Object.keys(wanted)) if (fields[key] !== wanted[key]) found.push(key);
  return found;
}

const pretty = (fields: Fields) => JSON.stringify(fields, null, 2);

export function Replay() {
  const [at, setAt] = useState(0);
  const [corrected, setCorrected] = useState(false);
  const step = replay.steps[at]!;
  const last = at === replay.steps.length - 1;

  const next = () => {
    setAt(last ? 0 : at + 1);
    setCorrected(false);
  };

  return (
    <Sheet className="p-4 sm:p-7">
      <div className="flex flex-wrap items-center justify-between gap-x-6 gap-y-3">
        <div>
          <h2 className="text-xl font-semibold">
            Email {at + 1} of {replay.steps.length}
          </h2>
          <p className="text-sm text-soft">
            {at === 0
              ? "The model has seen no corrections yet"
              : `The model has seen ${at === 1 ? "1 correction" : `${at} corrections`}`}
          </p>
        </div>
        {/* One button that keeps its place, so the next step is always in the same spot. */}
        <Button
          look="main"
          className="min-h-11 px-5 text-base"
          onClick={corrected ? next : () => setCorrected(true)}
        >
          {!corrected ? "Correct the answer" : last ? "Start again" : "Send the next email"}
        </Button>
      </div>
      <div className="mt-4" key={at}>
        <Source>{step.email}</Source>
        <div aria-live="polite" className="mt-5 grid gap-x-10 gap-y-6 md:grid-cols-2">
          <Answer step={step} corrected={corrected} />
          {at > 0 && <Without step={step} />}
        </div>
      </div>
      <p className="mt-6 border-t border-line pt-4 text-sm text-soft">
        {corrected && last
          ? "After the first correction, every answer was one detail away from right. Training works on the rest."
          : "Real answers of the untrained model, recorded on a laptop. The corrections are scripted."}
      </p>
    </Sheet>
  );
}

function Answer({ step, corrected }: { step: Step; corrected: boolean }) {
  const wrong = mistakes(step.with, step.wanted);
  return (
    <div className="min-w-0">
      <p className="font-semibold">
        {step.corrections_before === 0 ? "Its answer" : "With your corrections"}
      </p>
      <p className="mb-3 text-sm text-red">
        {wrong.length === 1 ? "1 mistake" : `${wrong.length} mistakes`}: {wrong.join(", ")}
      </p>
      {corrected ? (
        <Markup before={step.with} after={pretty(step.wanted)} fresh />
      ) : (
        <p className={answerStyle}>{step.with}</p>
      )}
    </div>
  );
}

function Without({ step }: { step: Step }) {
  const wrong = mistakes(step.without, step.wanted);
  return (
    <div className="min-w-0 text-soft">
      <p className="font-semibold">Without them</p>
      <p className="mb-3 text-sm">
        {wrong.length === 1 ? "1 mistake" : `${wrong.length} mistakes`}: {wrong.join(", ")}
      </p>
      <p className={answerStyle}>{step.without}</p>
    </div>
  );
}
