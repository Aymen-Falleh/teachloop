export type Task = {
  id: number;
  title: string;
  instruction: string;
  rules: string[];
  learned_rules: string[];
  examples_shown: number;
};

export type Message = {
  id: number;
  input: string;
  answer: string;
  version_id: number | null;
  correction?: string | null;
  rule?: string | null;
};

export type Pair = {
  id: number;
  input: string;
  chosen: string;
  rejected: string;
  source: "human" | "simulated" | "teacher";
  status: "pending" | "approved" | "rejected";
};

export type Version = {
  id: number;
  state: "training" | "failed" | "rejected" | "ready" | "live" | "retired";
  reason: string | null;
  created_at: string;
  scores: {
    gain: number;
    low: number;
    high: number;
    current: number[];
    candidate: number[];
    examples?: { input: string; wanted: string; before: string; after: string }[];
  } | null;
};

export type Expansion = {
  id: number;
  state: "running" | "done" | "failed";
  reason: string | null;
};

export type Readiness = {
  corrections: number;
  train: number;
  min_train: number;
  heldout: number;
  min_heldout: number;
  pending: number;
  reviewed: number;
  min_reviewed: number;
};

const OFFLINE = "The app is not answering. Check that it is still running, then try again.";

async function call(path: string, body?: unknown, method = body === undefined ? "GET" : "POST") {
  let response: Response;
  try {
    response = await fetch(`/api${path}`, {
      method,
      headers: body === undefined ? undefined : { "Content-Type": "application/json" },
      body: body === undefined ? undefined : JSON.stringify(body),
    });
  } catch {
    throw new Error(OFFLINE);
  }
  if (!response.ok) {
    const detail = (await response.json().catch(() => null))?.detail;
    // Input checks return a list of problems, other errors a sentence.
    const reason = Array.isArray(detail) ? detail[0]?.msg : detail;
    throw new Error(reason ? sentence(reason) : OFFLINE);
  }
  return response;
}

export function sentence(text: string): string {
  const start = text.charAt(0).toUpperCase() + text.slice(1);
  return /[.!?]$/.test(start) ? start : `${start}.`;
}

async function json<T>(path: string, body?: unknown, method?: string): Promise<T> {
  return (await call(path, body, method)).json();
}

export const api = {
  tasks: () => json<Task[]>("/tasks"),
  createTask: (title: string, instruction: string) =>
    json<Task>("/tasks", { title, instruction }),
  removeRule: (task: number, text: string) => json<Task>(`/tasks/${task}/rules/remove`, { text }),
  readiness: (task: number) => json<Readiness>(`/tasks/${task}/readiness`),
  messages: (task: number) => json<Message[]>(`/tasks/${task}/messages`),
  correct: (message: number, answer: string, rule: string | null) =>
    json<Pair>(`/messages/${message}/correction`, { answer, rule }),
  pairs: (task: number) => json<Pair[]>(`/tasks/${task}/pairs`),
  review: (pair: number, status: "approved" | "rejected", chosen?: string) =>
    json<Pair>(`/pairs/${pair}`, { status, chosen }, "PATCH"),
  approveRest: (task: number) =>
    json<{ approved: number }>(`/tasks/${task}/pairs/approve-rest`, {}),
  expansions: (task: number) => json<Expansion[]>(`/tasks/${task}/expansions`),
  expand: (task: number) => json<Expansion>(`/tasks/${task}/expansions`, {}),
  versions: (task: number) => json<Version[]>(`/tasks/${task}/versions`),
  startRound: (task: number) => json<Version>(`/tasks/${task}/rounds`, {}),
  rollback: (task: number, version_id: number | null) =>
    json<unknown>(`/tasks/${task}/rollback`, { version_id }),
};

/** Send a message and report the answer as it is written. Returns the saved message. */
export async function sendMessage(
  task: number,
  text: string,
  onText: (answer: string) => void,
): Promise<Message> {
  const response = await call(`/tasks/${task}/messages`, { text });
  const reader = response.body!.pipeThrough(new TextDecoderStream()).getReader();
  let waiting = "";
  let answer = "";
  while (true) {
    const { done, value } = await reader.read().catch(() => ({ done: true, value: undefined }));
    if (done) break;
    waiting += value;
    // An event ends with an empty line. Keep an unfinished one for the next chunk.
    const events = waiting.split("\n\n");
    waiting = events.pop()!;
    for (const event of events) {
      const name = /^event: (.*)$/m.exec(event)?.[1];
      const data = JSON.parse(/^data: (.*)$/m.exec(event)?.[1] ?? "{}");
      if (name === "token") onText((answer += data.text));
      if (name === "error") throw new Error(sentence(data.detail));
      if (name === "done") return data.message;
    }
  }
  throw new Error("The answer was cut off, so it was not saved. Send the message again.");
}
