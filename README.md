# TeachLoop

Teach a small language model a task by correcting it in chat.

You describe a task, talk to the model, and fix its wrong answers. Each fix works
immediately as a rule in the prompt. Once there are enough fixes, a training round
runs in the background and builds them into the model. The new version replaces the
old one only if it does better on examples it has never seen.

![Correcting an answer, then the versions page](docs/demo.gif)

The real app on a laptop without a GPU, at real speed. The model misses a deadline, gets
corrected, and recognises the next one. It also invents a date in that second answer,
which would be the next thing to correct. [Video](docs/demo.mp4)

## Results so far

![Score against number of corrections](docs/results/email_json_seed1.svg)

Turning customer emails into JSON, tested on 40 emails the model never saw, with
simulated corrections and a 1.5B model:

- Training on 100 corrections gets 98% of fields right, with a short prompt.
- Rules in the prompt get 80%. Rules and five worked examples get 92%, so good
  prompting closes most of the gap.
- That was the only clear win in five tasks. On the other four, training and the
  stronger prompt cannot be told apart.
- A larger model writing similar examples adds about 20 points when there are only 24
  corrections.
- DPO made models worse on real app data, so training rounds use plain fine-tuning (SFT).

[All runs, with their limits](docs/results/README.md)

## How it works

```mermaid
flowchart LR
    A[Chat] --> B[Correct an answer]
    B --> C[Rule in the prompt<br/>works immediately]
    B --> D[Preference pair<br/>corrected beats original]
    D --> E[Teacher model writes<br/>similar examples]
    E --> F[You check a sample]
    F --> G[Training round on a GPU<br/>SFT with LoRA]
    D --> G
    G --> H{Clearly better on<br/>held-out examples?}
    H -->|yes| I[Switch, without<br/>dropping answers]
    H -->|no| J[Keep the current version]
```

More diagrams are in [docs/architecture.md](docs/architecture.md), and the reasons
behind the main choices are in [docs/decisions](docs/decisions/README.md).

## What is inside

- **DPO written by hand**, and tested to give the same loss as the TRL library
- **Negative examples from real mistakes:** the rejected answer is what the model
  actually said
- **A gate for new versions:** the 95% interval of the gain must be above zero
- **Safe switching:** answers in progress finish on the old version, and a version
  that crashes or was modified never goes live
- **Rollback** to any version that was live before
- **Findings that changed the design:** DPO is built and tested, but off, because
  [the measurements](docs/results/README.md) went against it

## Demo tasks

| Task | Corrections | Scoring |
|---|---|---|
| Email to JSON | simulated | exact |
| Support replies | simulated | style rules |
| Git diff to commit message | simulated | format and change type |
| Job post to summary | simulated | format, level, skills, red flags |
| Simple explanations | simulated, written by a 7B model | style rules only |

Simulated corrections are always labelled. They come from templates, except for
explanations, where a larger model writes them. Style rules do
not measure whether an answer is helpful or true.

## Run it

You need Python 3.11 or 3.12, [uv](https://docs.astral.sh/uv/), a
[llama.cpp](https://github.com/ggml-org/llama.cpp) server, the Qwen2.5-1.5B-Instruct
GGUF model, Node 22 to build the web app, and a Kaggle account for training.

```bash
uv sync --no-default-groups   # the app only, without PyTorch
(cd frontend && npm ci && npm run build)
cp .env.example .env           # then set the paths and your Kaggle username
uv run --no-sync --env-file .env uvicorn --factory backend.main:app   # http://127.0.0.1:8000

uv sync                        # everything, to run the tests
uv run pytest
```

The app has no login. Keep it on your own computer, as explained in the
[threat model](THREAT_MODEL.md).

## Learn how it works

Short notes in plain words: [LoRA](docs/learn/lora.md), [DPO](docs/learn/dpo.md),
[KL divergence](docs/learn/kl.md).
