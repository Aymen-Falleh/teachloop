# TeachLoop

Teach a small language model a task by correcting it in chat.

You describe a task, talk to the model, and fix its wrong answers. Each fix works
immediately as a rule in the prompt. Once there are enough fixes, a training round
runs in the background and builds them into the model. The new version replaces the
old one only if it does better on examples it has never seen.

![Correcting an answer, then the versions page](docs/demo.gif)

The real app and model on a laptop without a GPU. The model takes "Forget about the chair" for
a change, gets corrected, and reads the next email of that kind as a cancellation. Without the
correction it got that one wrong too. The emails were picked to show this: in a short trial, a
differently worded one stayed wrong. The wait for the second answer is cut from about 16 to 6
seconds. [Video](docs/demo.mp4)

## Results

A 1.5B model trained from 50 simulated corrections per task, against the same model with a
careful prompt: rules and five worked examples. Tested on 30 new examples per task, opened
only after the recipe was chosen.

| Task | Prompt only | Trained | Gain in points |
|---|---|---|---|
| Commit messages | 92.5% | 98.3% | **+5.8, clear** |
| Job posts | 91.0% | 95.7% | **+4.7, clear** |
| Email to JSON | 92.3% | 95.0% | +2.7, unclear |
| Support replies | 93.3% | 94.5% | +1.2, unclear |
| Explanations | 94.7% | 95.3% | +0.7, unclear |
| **All tasks** | 92.8% | 95.8% | **+3.0, clear** |

- "Clear" means that the 95% interval of the gain is above zero.
- Commit messages that are right in every point rose from 55% to 90%.
- A larger model writing similar examples added about 20 points when there were only 24
  corrections.
- DPO made the first version 15 to 20 points worse. Tuned, it did no harm but added nothing,
  so training rounds use plain fine-tuning (SFT).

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
  [the measurements](docs/results/README.md) gave no reason to use it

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
