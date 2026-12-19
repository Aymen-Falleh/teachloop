# Architecture

This is the target design. `STATUS.md` says which parts exist today.

## System

```mermaid
flowchart LR
    subgraph Laptop
        UI[Web app<br/>React] -->|HTTP + SSE| API[Backend<br/>FastAPI]
        API --> DB[(SQLite)]
        API --> Router[Version router]
        Router --> Live[llama.cpp server<br/>current version]
        API --> Jobs[Job runner]
    end
    subgraph Kaggle GPU
        Teacher[Teacher model<br/>writes similar examples]
        Train[Training round<br/>SFT with LoRA]
        Eval[Held-out evaluation]
        Train --> Eval
    end
    Jobs -->|corrections| Teacher
    Teacher -->|examples to approve| Jobs
    Jobs -->|approved pairs| Train
    Eval -->|adapter + scores| Jobs
```

## From a correction to a new version

```mermaid
sequenceDiagram
    actor U as User
    participant B as Backend
    participant V1 as Version 1
    participant K as Kaggle
    U->>B: message
    B->>V1: prompt + rules + latest corrections
    V1-->>U: answer
    U->>B: correction
    B->>B: save rule and preference pair
    Note over B,V1: both apply from the next message
    U->>B: start round
    B->>K: expand corrections
    K-->>B: similar examples
    U->>B: approve a sample
    B->>K: train and evaluate
    Note over U,V1: chat continues on version 1
    K-->>B: adapter, scores, checksum
    B->>B: eval gate
```

## Version lifecycle

```mermaid
stateDiagram-v2
    [*] --> Training
    Training --> Failed: job error
    Training --> Rejected: not clearly better
    Training --> Ready: better on held-out examples
    Ready --> Live: checksum and health check pass
    Ready --> Failed: check fails
    Live --> Retired: newer version goes live
    Retired --> Live: rollback
```

## Switching versions

```mermaid
sequenceDiagram
    participant R as Router
    participant O as Old server
    participant N as New server
    R->>N: start and health check
    N-->>R: healthy
    R->>N: new messages
    O-->>R: finish answers in progress
    R->>O: stop
```

If the new server never becomes healthy, the router keeps using the old one.
Each task has its own live version, so opening another task loads that one.

## Data model

```mermaid
erDiagram
    TASK ||--o{ RULE : has
    TASK ||--o{ MESSAGE : has
    TASK ||--o{ PAIR : has
    TASK ||--o{ ROUND : has
    ROUND ||--o| VERSION : produces
    TASK ||--o{ VERSION : has
    PAIR {
        text prompt
        text chosen
        text rejected
        text source "human, simulated or teacher"
        text status "pending, approved or rejected"
    }
    VERSION {
        text adapter_path
        text sha256
        text state
        json scores
    }
    AUDIT_LOG {
        text action
        text reason
        datetime created_at
    }
```
