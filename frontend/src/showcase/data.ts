/** Every number on the page. Sources: docs/results/README.md and the files next to it. */

export const round = {
  messages: 71,
  corrections: 30,
  teacherExamples: 226,
  checked: 10,
  // One full round in the real app, scored on 40 emails the model had never seen.
  scores: [
    { name: "Before training", note: "rules and examples in the prompt", score: 0.93, right: 27 },
    { name: "Version 1", note: "rejected by the app", score: 0.72, right: 4 },
    { name: "Version 2", note: "now in use", score: 0.965, right: 34 },
  ],
};

export const dpo = [
  { data: "24 corrections", sft: 0.7775, withDpo: 0.6075 },
  { data: "24 corrections and 226 teacher examples", sft: 0.9725, withDpo: 0.7975 },
];

export const teacherEmails = [
  "Hi, can you help me with a refund for my keyboard? I bought it on 2023/01/01. Thanks, Emily Davis",
  "I would like to exchange my monitor. My order ID is #XY-5678. The order was made on 10 August 2024. Thanks, David Thompson",
];

export const tasks = [
  { name: "Commit messages", prompt: 0.925, trained: 0.983, clear: true },
  { name: "Job post summaries", prompt: 0.91, trained: 0.957, clear: true },
  { name: "Emails to JSON", prompt: 0.923, trained: 0.95, clear: false },
  { name: "Support replies", prompt: 0.933, trained: 0.945, clear: false },
  { name: "Simple explanations", prompt: 0.947, trained: 0.953, clear: false },
];

export const REPO = "https://github.com/Aymen-Falleh/teachloop";
