# DPO in plain words

Code: `trainer/losses.py` and `run_dpo` in `trainer/train.py`.

## The idea

Each training example has one prompt and two answers: one a person preferred
(chosen) and one they did not (rejected). DPO makes the chosen answer more
likely and the rejected one less likely, **compared with where the model started**.

## The steps

1. **Score an answer.** A language model gives every token a probability. Add
   the log-probabilities of the answer's tokens to get one number. Prompt tokens
   are hidden because we are not training the model to write the prompt.
2. **Measure the policy's preference.**
   `policy_gap = log p(chosen) - log p(rejected)`
3. **Measure the starting preference** the same way, using a frozen copy called
   the reference.
4. **Compare them.** `margin = policy_gap - reference_gap`. A positive margin
   means training has moved the model toward the human's choice.
5. **Compute the loss.** `loss = -log(sigmoid(beta * margin))`

Before any training the margin is 0, so the loss is `log(2)`, about 0.693. That
is a quick check that the code is right, and a test covers it.

## What beta does

Beta sets how strongly the model is held near the reference. A higher beta keeps
it closer. A lower beta lets it move further.

## Why the reference is the model after SFT

SFT first teaches the task by imitation. DPO then refines that model, so its
starting point is the SFT model. The reference never changes, so its scores are
computed once and stored instead of keeping a second model in memory.

## Interview questions

**Is DPO reinforcement learning?** Not in the usual sense. Classic RLHF trains a
reward model, then uses an RL algorithm such as PPO. DPO starts from the same
goal but reaches it with a simple classification-style loss on pairs.

**Why not GRPO?** GRPO needs a reward for each generated answer. We have pairs
of answers, which is what DPO uses.

**What happened in this project?** DPO made versions 15 to 20 points worse, while KL stayed
low. Many rejected answers had an invented name where the right answer had none, and the
model learned to leave names out. A gentler DPO, run only on mistakes that remained after SFT,
did no harm but did not raise the average. See the [results](../results/README.md).

**What else goes wrong with DPO?** It can favour longer answers, because people often
do, and it can lower the probability of both answers while still widening the
gap. So we also track answer length, KL and scores on held-out examples.
