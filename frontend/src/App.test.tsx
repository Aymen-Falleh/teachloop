import { cleanup, fireEvent, render, screen, waitFor, within } from "@testing-library/react";
import userEvent from "@testing-library/user-event";
import { App } from "./App";
import { since } from "./Versions";

const TASK = {
  id: 1, title: "Emails", instruction: "Extract the details.", rules: ["Be brief."],
  examples_shown: 2,
};
const READY = {
  corrections: 20, train: 16, min_train: 16, heldout: 4, min_heldout: 4,
  pending: 0, reviewed: 0, min_reviewed: 10,
};
const MESSAGE = { id: 5, input: "Order AB-1", answer: "due Friday", version_id: null, correction: null };
const SCORES = { gain: 0.2, low: 0.1, high: 0.3, current: [0.5, 0.7], candidate: [0.7, 0.9] };

type Reply = unknown | ((body: any) => unknown);
let routes: Record<string, Reply>;
let calls: { route: string; body: any }[];

const ok = (body: unknown) => new Response(JSON.stringify(body), { status: 200 });
const fail = (status: number, detail: unknown) =>
  new Response(JSON.stringify({ detail }), { status });

/** A streamed answer, cut into chunks at awkward places. */
const stream = (text: string, size = 7) => {
  const bytes = new TextEncoder().encode(text);
  return new Response(
    new ReadableStream({
      start(controller) {
        for (let i = 0; i < bytes.length; i += size) controller.enqueue(bytes.slice(i, i + size));
        controller.close();
      },
    }),
  );
};

beforeEach(() => {
  calls = [];
  routes = {
    "GET /tasks": [TASK],
    "GET /tasks/1/messages": [MESSAGE],
    "GET /tasks/1/readiness": READY,
    "GET /tasks/1/pairs": [],
    "GET /tasks/1/expansions": [],
    "GET /tasks/1/versions": [],
  };
  vi.stubGlobal("fetch", async (url: string, init?: RequestInit) => {
    const route = `${init?.method ?? "GET"} ${url.replace("/api", "")}`;
    const body = init?.body ? JSON.parse(init.body as string) : undefined;
    calls.push({ route, body });
    if (!(route in routes)) throw new TypeError(`no route ${route}`);
    const reply = routes[route];
    const value = typeof reply === "function" ? reply(body) : reply;
    return value instanceof Response ? value : ok(value);
  });
});

afterEach(() => {
  cleanup();
  delete (Element.prototype as any).scrollIntoView;
  vi.unstubAllGlobals();
  location.hash = "";
});

const open = (hash: string) => {
  location.hash = hash;
  render(<App />);
  return userEvent.setup();
};
const sent = (route: string) => calls.filter((call) => call.route === route).map((c) => c.body);

test("a message is sent, streamed and shown", async () => {
  routes["POST /tasks/1/messages"] = () => {
    routes["GET /tasks/1/messages"] = [{ ...MESSAGE, id: 6, input: "Hello", answer: "Olá, all good" }];
    return stream(
      'event: token\ndata: {"text": "Olá, "}\n\nevent: token\ndata: {"text": "all good"}\n\n' +
        'event: done\ndata: {"message": {"id": 6}}\n\n',
    );
  };
  const user = open("#/tasks/1/teach");
  await user.type(await screen.findByLabelText("Message"), "Hello{Control>}{Enter}{/Control}");
  expect(await screen.findByText("Olá, all good")).toBeTruthy();
  expect(sent("POST /tasks/1/messages")).toEqual([{ text: "Hello" }]);
});

test.each([
  ["an error", 'event: error\ndata: {"detail": "the model stopped answering"}\n\n', /the model stopped/i],
  ["a lost connection", 'event: token\ndata: {"text": "ha"}\n\n', /cut off/],
])("%s is explained and the typed text is kept", async (_, events, message) => {
  routes["POST /tasks/1/messages"] = () => stream(events);
  const user = open("#/tasks/1/teach");
  const box = await screen.findByLabelText<HTMLTextAreaElement>("Message");
  await user.type(box, "My long email");
  await user.click(screen.getByRole("button", { name: "Send" }));
  expect((await screen.findByRole("alert")).textContent).toMatch(message);
  expect(box.value).toBe("My long email");
});

test("a correction is saved with its rule and shown as markup", async () => {
  routes["POST /messages/5/correction"] = (body: { answer: string }) => {
    routes["GET /tasks/1/messages"] = [{ ...MESSAGE, correction: body.answer }];
    return {};
  };
  const user = open("#/tasks/1/teach");
  await user.click(await screen.findByRole("button", { name: "Correct this answer" }));
  const save = screen.getByRole<HTMLButtonElement>("button", { name: "Save correction" });
  expect(save.disabled).toBe(true);
  const answer = screen.getByLabelText("The answer you wanted");
  await user.clear(answer);
  await user.type(answer, "due Monday");
  await user.type(screen.getByLabelText(/Rule for next time/), "Use weekdays.");
  await user.click(save);
  expect((await screen.findByText("Friday")).tagName).toBe("DEL");
  expect(screen.getByText("Monday").tagName).toBe("INS");
  expect(sent("POST /messages/5/correction")).toEqual([
    { answer: "due Monday", rule: "Use weekdays." },
  ]);
  expect(screen.getByText("Friday").closest("p")!.className).toContain("marking");
});

test("JSON is edited one field per line and saved as the model wrote it", async () => {
  const answer = '{"name": "Ana", "urgent": false}';
  routes["GET /tasks/1/messages"] = [{ ...MESSAGE, answer }];
  routes["POST /messages/5/correction"] = {};
  const user = open("#/tasks/1/teach");
  await user.click(await screen.findByRole("button", { name: "Correct this answer" }));
  const box = screen.getByLabelText<HTMLTextAreaElement>("The answer you wanted");
  expect(box.value).toBe('{\n  "name": "Ana",\n  "urgent": false\n}');
  fireEvent.change(box, { target: { value: box.value.replace("false", "true") } });
  await user.click(screen.getByRole("button", { name: "Save correction" }));
  expect(sent("POST /messages/5/correction")).toEqual([
    { answer: '{"name": "Ana", "urgent": true}', rule: null },
  ]);
});

test("a git diff is shown as code under its file name", async () => {
  const input = "--- a/src/cart.py\n+++ b/src/cart.py\n-    return 0\n+    return 1";
  routes["GET /tasks/1/messages"] = [{ ...MESSAGE, input }];
  open("#/tasks/1/teach");
  expect(await screen.findByText("src/cart.py")).toBeTruthy();
  expect(screen.getByText("return 1").parentElement!.textContent).toBe("+    return 1");
  expect(screen.queryByText(/--- a/)).toBeNull();
});

test("a refused correction keeps the form open with the reason", async () => {
  routes["POST /messages/5/correction"] = () => fail(422, [{ msg: "value is too long" }]);
  const user = open("#/tasks/1/teach");
  await user.click(await screen.findByRole("button", { name: "Correct this answer" }));
  await user.type(screen.getByLabelText("The answer you wanted"), " x");
  await user.click(screen.getByRole("button", { name: "Save correction" }));
  expect((await screen.findByRole("alert")).textContent).toBe("Value is too long.");
  expect(screen.getByLabelText<HTMLTextAreaElement>("The answer you wanted").value).toBe("due Friday x");
});

test("teaching works where scrollIntoView returns a promise", async () => {
  (Element.prototype as any).scrollIntoView = () => Promise.resolve();
  const user = open("#/tasks/1/teach");
  await screen.findByText("due Friday");
  await user.click(screen.getByRole("link", { name: "Versions" }));
  expect(await screen.findByText("Ready for a round")).toBeTruthy();
});

test("a rule can be removed", async () => {
  routes["POST /tasks/1/rules/remove"] = () => {
    routes["GET /tasks"] = [{ ...TASK, rules: [] }];
    return {};
  };
  const user = open("#/tasks/1/teach");
  await user.click(await screen.findByRole("button", { name: "Remove rule: Be brief." }));
  await waitFor(() => expect(screen.queryByText("Be brief.")).toBeNull());
});

test("what the model sees is summed up in one line", async () => {
  open("#/tasks/1/teach");
  expect(
    await screen.findByText("The model sees 1 rule and your 2 latest corrections."),
  ).toBeTruthy();
});

test("the rest can be approved only after the sample was checked", async () => {
  const pair = { id: 9, input: "New email", chosen: "good", rejected: "bad", source: "teacher", status: "pending" };
  routes["GET /tasks/1/pairs"] = [pair, { ...pair, id: 10 }];
  routes["GET /tasks/1/readiness"] = { ...READY, pending: 2, reviewed: 9 };
  routes["PATCH /pairs/9"] = () => {
    routes["GET /tasks/1/pairs"] = [{ ...pair, status: "rejected" }, { ...pair, id: 10 }];
    routes["GET /tasks/1/readiness"] = { ...READY, pending: 1, reviewed: 10 };
    return {};
  };
  routes["POST /tasks/1/pairs/approve-rest"] = { approved: 1 };
  const user = open("#/tasks/1/review");
  expect(await screen.findByText("1 more to check, 2 waiting")).toBeTruthy();
  expect(screen.queryByRole("button", { name: /Approve the remaining/ })).toBeNull();
  await user.click(screen.getByRole("button", { name: "Reject" }));
  await user.click(await screen.findByRole("button", { name: "Approve the remaining 1" }));
  expect(sent("PATCH /pairs/9")).toEqual([{ status: "rejected" }]);
  expect(sent("POST /tasks/1/pairs/approve-rest")).toHaveLength(1);
});

test("an example can be decided with the keyboard, and edited before approving", async () => {
  const pair = { id: 9, input: "New email", chosen: "good", rejected: "bad", source: "teacher", status: "pending" };
  routes["GET /tasks/1/pairs"] = [pair];
  routes["GET /tasks/1/readiness"] = { ...READY, pending: 1, reviewed: 3 };
  routes["PATCH /pairs/9"] = {};
  const user = open("#/tasks/1/review");
  await screen.findByText("Is the new answer right?");
  await user.keyboard("a");
  await waitFor(() => expect(sent("PATCH /pairs/9")).toEqual([{ status: "approved" }]));
  await user.keyboard("e");
  const box = await screen.findByLabelText("Better answer");
  await user.type(box, " ar");
  expect(sent("PATCH /pairs/9")).toHaveLength(1);
  await user.click(screen.getByRole("button", { name: "Save and approve" }));
  expect(sent("PATCH /pairs/9")[1]).toEqual({ status: "approved", chosen: "good ar" });
});

test("a version shows which answers got better or worse", async () => {
  const examples = [
    { input: "first", wanted: "yes", before: "no", after: "yes" },
    { input: "second", wanted: "yes", before: "yes", after: "maybe" },
  ];
  const scores = { ...SCORES, current: [0, 1], candidate: [1, 0.5], examples };
  routes["GET /tasks/1/versions"] = [
    { id: 2, state: "live", reason: "better", scores, created_at: "2026-12-19 08:00:00" },
  ];
  open("#/tasks/1/versions");
  expect(await screen.findByText("Compare the answers: 1 better, 1 worse, 0 the same")).toBeTruthy();
  expect(screen.getByText("After, exactly right")).toBeTruthy();
  const link = screen.getByRole("link", { name: "Download the model file" });
  expect(link.getAttribute("href")).toBe("/api/versions/2/export");
});

test.each([
  [0, "just now"],
  [1, "1 minute ago"],
  [59, "59 minutes ago"],
  [60, "1 hour ago"],
  [60 * 30, "yesterday"],
  [60 * 72, "3 days ago"],
])("%i minutes is shown as %s", (minutes, words) => {
  expect(since("2026-12-19 08:00:00", Date.UTC(2026, 11, 19, 8, minutes))).toBe(words);
});

test("a round cannot start without enough feedback", async () => {
  routes["GET /tasks/1/readiness"] = { ...READY, train: 3, heldout: 0 };
  open("#/tasks/1/versions");
  const start = await screen.findByRole<HTMLButtonElement>("button", { name: "Start a training round" });
  expect(start.disabled).toBe(true);
  expect(screen.getByText("3 of 16")).toBeTruthy();
});

test("a running round replaces the start button", async () => {
  const version = { id: 1, state: "training", reason: null, scores: null, created_at: "" };
  routes["POST /tasks/1/rounds"] = () => {
    routes["GET /tasks/1/versions"] = [version];
    return version;
  };
  const user = open("#/tasks/1/versions");
  await user.click(await screen.findByRole("button", { name: "Start a training round" }));
  expect(await screen.findByText("A round is running")).toBeTruthy();
  expect(screen.queryByRole("button", { name: "Start a training round" })).toBeNull();
});

test("going back to the original model asks first", async () => {
  routes["GET /tasks/1/versions"] = [
    { id: 3, state: "rejected", reason: "no clear difference", scores: SCORES, created_at: "" },
    { id: 2, state: "live", reason: "better", scores: SCORES, created_at: "" },
  ];
  routes["POST /tasks/1/rollback"] = {};
  const user = open("#/tasks/1/versions");
  const rejected = (await screen.findByText("Version 3")).closest("li")!;
  expect(within(rejected).getByText(/^No clear difference\. More corrections/)).toBeTruthy();
  expect(within(rejected).queryByRole("button")).toBeNull();
  await user.click(screen.getByRole("button", { name: "Use the original model" }));
  expect(sent("POST /tasks/1/rollback")).toEqual([]);
  await user.click(screen.getByRole("button", { name: "Switch" }));
  await waitFor(() => expect(sent("POST /tasks/1/rollback")).toEqual([{ version_id: null }]));
});

test("the first task can be created when there are none", async () => {
  routes["GET /tasks"] = [];
  routes["POST /tasks"] = () => {
    routes["GET /tasks"] = [TASK];
    return TASK;
  };
  const user = open("");
  await user.type(await screen.findByLabelText("Name"), "Emails");
  await user.type(screen.getByLabelText("Instruction"), "Extract the details.");
  await user.click(screen.getByRole("button", { name: "Create task" }));
  await waitFor(() => expect(location.hash).toBe("#/tasks/1/teach"));
  expect(await screen.findByText("due Friday")).toBeTruthy();
});

test("a stopped app is explained and can be retried", async () => {
  delete routes["GET /tasks"];
  const user = open("");
  expect((await screen.findByRole("alert")).textContent).toMatch(/app is not answering/);
  routes["GET /tasks"] = [TASK];
  await user.click(screen.getByRole("button", { name: "Try again" }));
  expect(await screen.findByText("due Friday")).toBeTruthy();
});
