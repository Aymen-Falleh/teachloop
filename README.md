# TeachLoop

**Teach a small language model your task by correcting its answers in chat.**

**The problem:** small models run on your own laptop, but they often get a specific task wrong.
Fine-tuning can fix that, but it normally takes a dataset of examples and machine learning
skills.

**What TeachLoop does:** you chat with the model and fix its wrong answers, like an editor.

1. It uses each fix from the next message on.
2. A larger model turns your fixes into many similar examples.
3. The small model trains on them in the background, on a free GPU.
4. The new version replaces the old one only if it scores clearly better on examples kept for
   testing.

![The problem, a correction in the app, and the result: 35% before training, 78% after](docs/demo.gif)

The app and the model are real and run on a laptop without a GPU. Waiting times are shortened.
The model in the video is version 1, which had already been trained once. The scores at the end
are from that round, on 10 examples kept for testing. The diffs were picked to show what a
correction does. [Video](docs/demo.mp4)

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

These steps are for Linux on x64. On another system, pick the matching llama.cpp build from
[its releases](https://github.com/ggml-org/llama.cpp/releases/tag/b13465) and change the paths.
It needs no GPU: it was tested on a laptop with 6 GB of memory.

**What you need:** Python 3.11 or 3.12, [uv](https://docs.astral.sh/uv/), Node 22, `curl`,
and a [Kaggle](https://www.kaggle.com) account to run training rounds.

1. Get the code and install the app. This leaves out PyTorch, which the app doesn't need.

   ```bash
   git clone https://github.com/Aymen-Falleh/teachloop.git && cd teachloop
   uv sync --no-default-groups --locked
   (cd frontend && npm ci && npm run build)
   ```

2. Download the llama.cpp server and the model (about 1 GB), into `.local/`, which git ignores.

   ```bash
   mkdir -p .local/llama.cpp .local/models
   curl -fL https://github.com/ggml-org/llama.cpp/releases/download/b13465/llama-b13465-bin-ubuntu-x64.tar.gz \
     | tar -xz -C .local/llama.cpp
   curl -fL -C - -o .local/models/qwen2.5-1.5b-instruct-q4_k_m.gguf \
     https://huggingface.co/Qwen/Qwen2.5-1.5B-Instruct-GGUF/resolve/main/qwen2.5-1.5b-instruct-q4_k_m.gguf
   sha256sum .local/models/qwen2.5-1.5b-instruct-q4_k_m.gguf
   # 6a1a2eb6d15622bf3c96857206351ba97e1af16c30d7a74ee38970e434e9407e
   ```

3. Set up Kaggle, so the app can start training rounds. Install the CLI with
   `uv tool install kaggle`. On your Kaggle account page, create an API token and save it as
   `~/.kaggle/access_token`, then run `chmod 600 ~/.kaggle/access_token`. Your account needs
   a verified phone number to use GPUs. You can chat and correct without this step, but you
   can't train.

4. Copy the settings and put your Kaggle username in `.env`. The other paths already match
   step 2.

   ```bash
   cp .env.example .env
   ```

5. Start the app and open <http://127.0.0.1:8000>.

   ```bash
   uv run --no-sync --env-file .env uvicorn --factory backend.main:app
   ```

**A training round** runs as a private Kaggle job on a T4 GPU. It uploads your corrections
and the examples you approved to your Kaggle account. One email round took 18 minutes of
your free weekly GPU time, plus the wait for a free GPU. The app shows its progress, tests the new version and switches to
it only if it is clearly better. Your data, versions and adapters stay in `.local/data`.

The app has no login. Keep it on your own computer, as explained in [SECURITY.md](SECURITY.md)
and the [threat model](THREAT_MODEL.md). Don't teach it with private data.

### Run the tests

```bash
uv sync                        # everything, including PyTorch for CPU
uv run pytest
(cd frontend && npm test)
```

## Learn how it works

Short notes in plain words: [LoRA](docs/learn/lora.md), [DPO](docs/learn/dpo.md),
[KL divergence](docs/learn/kl.md).

## Project files

- [CONTRIBUTING.md](CONTRIBUTING.md): how to set up, test and send a change
- [SECURITY.md](SECURITY.md): how to run it safely and report a problem
- [CODE_OF_CONDUCT.md](CODE_OF_CONDUCT.md)
- [docs/STATUS.md](docs/STATUS.md): what is done and what is next
- [LICENSE](LICENSE): MIT
