# Contributing

Thanks for your interest. Issues and pull requests are welcome. For a large change,
open an issue first so we can agree on it before you spend time on it.

## Set up

You need Python 3.11 or 3.12, [uv](https://docs.astral.sh/uv/) and Node 22.

```bash
uv sync                       # everything, including PyTorch on CPU, for the tests
(cd frontend && npm ci)
```

To run the app itself, follow [Run it](README.md#run-it) in the README.

## Before you open a pull request

```bash
uv run pytest
uv run ruff check .
uv run ruff format .
(cd frontend && npm test && npm run build)
```

CI runs the same checks on every pull request.

## How we work

- One branch per change, small commits, a pull request that says what changed and why.
- Update `docs/STATUS.md` when a step is done or a plan changes.
- Prefer simple code over clever code. Every part should be easy to explain.
- Keep the scope small: no Kafka, Redis, Ray or Kubernetes.
- Training runs in rounds in the background, never after every correction.
- Read `PRODUCT.md` and `DESIGN.md` before changing the interface.
- Write down why a big choice was made in `docs/decisions/`.

## Results

- Never make up a number. Every number in the docs comes from a saved run in `docs/results/`.
- Label simulated corrections as simulated.
- Examples kept for testing (`heldout.jsonl`, `final.jsonl`) must never go into training data
  or teacher prompts. Tests check this. Don't weaken them.

## What not to commit

Secrets, Kaggle tokens, `.env` files, models, adapters, databases or personal data.
Runtime files go in `.local/`, which git ignores.

## License

By contributing, you agree that your work is published under the [MIT license](LICENSE).
