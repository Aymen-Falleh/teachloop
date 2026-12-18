# KL divergence in plain words

Code: `mean_token_kl` in `trainer/losses.py` and `check_drift` in `trainer/train.py`.

## The idea

At each step a language model gives a probability to every possible next token.
KL divergence compares two such lists. Here it compares the model being trained
with its reference, averaged over the answer tokens.

- **0:** they behave the same.
- **Larger:** the trained model has drifted further away.

## How we use it

During DPO we measure KL on a few fixed examples every few steps. If it passes
the limit, the round stops and the adapter is thrown away. Version 1 keeps
answering, so the user sees no change.

A preference loss can keep improving while the model gets worse at writing, which
is why the loss alone is not a safe signal.

## Limits

- The right limit depends on the task. Ours is a starting value to be tuned from
  real runs.
- In this project KL stayed below 0.1 for a version that was clearly worse.
- A low KL does not mean the model is good, only that it is close to where it
  began. The held-out test decides whether a version goes live.
