# TeachLoop

A tool for teaching a small model a task by correcting it in chat. Read
`docs/STATUS.md` first: it says what is done and what is next. `plan.md` holds
the agreed scope; `docs/original-brief.md` is history, not a spec.

## Ground rules

- The owner is a junior AI engineer who must be able to explain every part in
  an interview. Prefer simple code over clever code, and keep `docs/learn/` current.
- Keep the scope focused. No Kafka, Redis, Ray or Kubernetes.
- Training runs in the background in rounds, never per click.
- Never invent results. Every number in the docs comes from a saved run.
  Simulated corrections are labelled as simulated.
- Held-out evaluation examples must never enter training data or teacher prompts.

## Machine limits

- Laptop: CPU only, about 6 GB RAM, little free disk. Run one model at a time.
- Real training runs on Kaggle with `--accelerator NvidiaTeslaT4`, as private jobs.
- Don't run anything else while measuring speed or memory.

## Git

- A branch per step, small commits pushed as they are made, a pull request
  merged once tests pass. Update `docs/STATUS.md` in every pull request.
- Never commit secrets, models, adapters, databases or personal data. Runtime
  files live in `.local/`, which is ignored.
- The Kaggle token lives in `~/.kaggle/`. Never print or copy it.

## Layout

Job code lives in `kaggle_jobs/`, not `kaggle/`, because a folder with that name
would hide the `kaggle` Python package.
