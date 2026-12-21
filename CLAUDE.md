# TeachLoop

A tool for teaching a small model a task by correcting it in chat. Read
`docs/STATUS.md` first: it says what is done and what is next. `plan.md` holds
the agreed scope; `docs/original-brief.md` is history, not a spec.

## Ground rules

- The owner wants to understand and explain every part. Prefer simple code over clever
  code, and keep `docs/learn/` current.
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
- Personal notes, such as resume texts, stay in `.local/notes/`. Never commit them.
- Never commit secrets, models, adapters, databases or personal data. Runtime
  files live in `.local/`, which is ignored.
- The Kaggle token lives in `~/.kaggle/`. Never print or copy it.

## Commands

- `uv sync`, then `uv run pytest`, `uv run ruff check .`, `uv run ruff format .`
- Run the app: copy `.env.example` to `.env`, then
  `uv run --no-sync --env-file .env uvicorn --factory backend.main:app`. The app must
  not import PyTorch: `uv sync --no-default-groups` is enough to run it
- Web app, in `frontend/`: `npm ci`, `npm test`, `npm run build`, or `npm run dev` with the
  backend running
- Build a Kaggle job by hand: `uv run python -m kaggle_jobs.bundle first_result <user> <folder>`

## Layout

- `trainer/` losses, training round, teacher examples
- `evaluation/` generation, scoring, judge, the first experiment
- `tasks/` demo tasks with held-out examples
- `kaggle_jobs/` scripts that run on Kaggle, and the bundler
- `backend/` API, storage, rounds, version switching. Also serves `frontend/dist`
- `frontend/` the web app: Teach, Review and Versions pages. `PRODUCT.md` has its principles,
  `DESIGN.md` the visual rules. Read both before changing the interface
- `frontend/src/showcase/` a static page for people who cannot run the app. Build it with
  `npm run build:showcase`. Its numbers live in `data.ts` and must match `docs/results/`.
  It is not published: ask the owner first
- `docs/decisions/` why things are the way they are
- `CONTRIBUTING.md`, `SECURITY.md`, `CODE_OF_CONDUCT.md`, `LICENSE` (MIT) and `.github/` templates
  are for outside contributors. Keep them in line with these rules

Job code lives in `kaggle_jobs/`, not `kaggle/`, because a folder with that name
would hide the `kaggle` Python package.
