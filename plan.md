# TeachLoop: plan

Teach a small language model a specific task by talking to it.

The first idea for this project is kept in [docs/original-brief.md](docs/original-brief.md).
Progress is tracked in [docs/STATUS.md](docs/STATUS.md).

## Problem

Fine-tuning normally needs a prepared dataset and ML skills. Here, someone who
knows the task corrects the model in chat and ends up with a small, private,
specialized model they can export.

## How it works

1. Describe a task and chat with the current model.
2. Correct a bad answer. The correction becomes a prompt rule, which applies
   immediately, and a preference pair: original = worse, corrected = better.
3. A larger teacher model writes similar examples. The user approves a sample.
4. A training round runs in the background on a Kaggle GPU (SFT with LoRA). DPO was
   planned as a second step and is off, because it made versions worse.
5. The new version is tested on held-out examples and checked against a KL limit.
6. If it is better, new messages switch to it. If not, nothing changes.

Training is never real time. The current version keeps answering throughout.

## Decisions

| Area | Choice |
|---|---|
| Student | Qwen2.5-1.5B-Instruct (0.5B for local tests) |
| Teacher | Open-weight 7B instruct model on Kaggle |
| Training | SFT, then DPO with a hand-written loss, LoRA only |
| Chat serving | llama.cpp on a laptop CPU |
| Switch | Start new server, health check, switch traffic, drain and stop the old one |
| Backend | FastAPI, SQLite |
| Frontend | Vite, React, TypeScript, Tailwind |
| Safety | KL limit, eval gate, adapter checksums, audit log, rollback |

## Demo tasks

1. Email to JSON (exact scoring)
2. Support replies in a company style (rule checks and a judge)
3. Job post to summary (format, level, skills and red flags)
4. Git diff to commit message (format checks and a judge)
5. Simple explanations (corrections written by the teacher model, hardest to score)

Scripted corrections are always labelled as simulated.

## Comparisons

All on held-out examples written separately from the training data:

- base model
- base model with the rules in the prompt (the important baseline)
- fine-tuned without the long prompt
- SFT only vs. SFT + DPO
- corrections only vs. corrections + teacher examples

Main chart: score vs. number of corrections. Results are reported even if
fine-tuning loses to prompting.

## Steps

1. Feasibility: laptop chat speed and memory, adapter loading, Kaggle CLI
2. Training core: SFT, DPO, KL, tests, learning notes
3. First result: email to JSON on Kaggle. Checkpoint: it must improve before
   the UI is built
4. Teaching loop: chat, corrections, rules, example expansion, approval
5. Rounds: job runner, eval gate, version registry, switch, rollback
6. Web app: Teach, Review data, Versions and results
7. Resume package: remaining tasks, README, threat model, CI, demo video
