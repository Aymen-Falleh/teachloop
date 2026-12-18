# Resume and interview notes

Every number here comes from [the results](results/README.md).

## Resume bullets

**TeachLoop: teach a small language model a task by correcting it in chat**
*Python, PyTorch, Hugging Face, LoRA, llama.cpp, FastAPI, React, TypeScript*

- Built a full-stack app that turns chat corrections into training data for a 1.5B model,
  trains it on Kaggle GPUs, and serves it on a laptop without a GPU.
- Raised extraction accuracy from 92% for a prompt with five examples to 97% by
  fine-tuning with LoRA on 24 corrections, expanded to 250 examples by a 7B model.
- Wrote DPO from scratch and checked it against TRL, then found through a controlled
  experiment that it cost 15 to 20 points, and removed it from the training pipeline.
- Designed an evaluation gate with confidence intervals that stopped a worse model from
  going live, and version switching with no failed answers in tests, plus rollback.

Say "simulated corrections" if asked where the data came from. The 97% is the average of
two seeds on 40 test emails.

## One-minute explanation

> Fine-tuning normally needs a dataset. I built an app where you correct the model's answers
> instead. A correction helps immediately, as an example in the prompt. Later, a larger model
> writes similar examples, I check a sample, and a training round builds them into a small
> model. The new version goes live only if it beats the one in use on examples it never saw.
> The most useful part was measuring: my first version with DPO was worse, the gate caught
> it, and an experiment showed why.

## Questions to expect

**Why not just write a better prompt?** That is the baseline to beat. Rules alone score 80%,
and adding five examples gets 92%. Fine-tuning reached 97% on emails. On the other four
tasks it did not clearly beat that prompt, and I say so.

**Is this RLHF?** Not in the strict sense. The feedback comes from corrections, but the final
pipeline uses supervised fine-tuning. I implemented DPO, a method from the RLHF family, and
measured that it did not help here.

**Why did DPO hurt?** Many rejected answers had an invented name where the right one had none.
The model learned to avoid names altogether. KL stayed low, so only the held-out test showed
it. I tried one DPO setting, so this is not a verdict on DPO in general.

**How do you know the results are real?** Test examples never enter training or the teacher's
prompts, and a test checks that. I report intervals, and two seeds where I had them. I also
list the weak points: simulated users, small test sets, and one author for both.

**What would you do next?** Real users, larger test sets, and gentler DPO on corrections of an
already trained model.
