# Resume and interview notes

Every number here comes from [the results](results/README.md).

## Resume bullets

**TeachLoop: teach a small language model a task by correcting it in chat**
*Python, PyTorch, Hugging Face, LoRA, llama.cpp, FastAPI, React, TypeScript*

- Built a full-stack app that turns chat corrections into training data for a 1.5B model,
  trains it on Kaggle GPUs, and serves it on a laptop without a GPU.
- Raised the average score on five tasks from 92.8% to 95.8% over a careful prompt with five
  examples, using LoRA on 50 corrections per task, expanded by a 7B model. Fully correct
  commit messages rose from 55% to 90%.
- Implemented DPO from scratch and checked it against TRL, then showed in controlled
  experiments that it did not beat plain fine-tuning here, and left it out of the pipeline.
- Chose the training recipe on practice data with a rule fixed in advance, and reported it on
  final test sets that were opened once.
- Designed an evaluation gate with confidence intervals that stopped a worse model from
  going live, and version switching with no failed answers in tests, plus rollback.

Say "simulated corrections" if asked where the data came from. The scores are averages of two
seeds on 30 new examples per task. The gain is clear overall and on two tasks: commit
messages and job posts. For emails, support replies and explanations it is too small to prove.

## One-minute explanation

> Fine-tuning normally needs a dataset. I built an app where you correct the model's answers
> instead. A correction helps immediately, as an example in the prompt. Later, a larger model
> writes similar examples, I check a sample, and a training round builds them into a small
> model. The new version goes live only if it beats the one in use on examples it never saw.
> The most useful part was measuring: my first version with DPO was worse, the gate caught
> it, and an experiment showed why.

## Questions to expect

**Why not just write a better prompt?** That is the baseline to beat. With rules and five
examples it scores 92.8% on average. Training on top of it reaches 95.8%. My first recipe beat
that prompt on one task of five, so I improved the training data and measured again on new
tests. Three of the five gains are still too small to prove, and I say so.

**Is this RLHF?** Not in the strict sense. The feedback comes from corrections, but the final
pipeline uses supervised fine-tuning. I implemented DPO, a method from the RLHF family, and
measured that it did not help here.

**Why did DPO hurt?** Many rejected answers had an invented name where the right one had none.
The model learned to avoid names altogether. KL stayed low, so only the held-out test showed
it. Later I ran a gentler DPO only on mistakes the trained model still made. That did no harm,
but the average stayed the same (95.8% without, 95.9% with), so it was not worth the time.

**How do you know the results are real?** Test examples never enter training or the teacher's
prompts, and a test checks that. I report intervals, and two seeds where I had them. I also
list the weak points: simulated users, small test sets, and one author for both.

**What did not go as hoped?** The long prompt won on practice data, but on the final tests a
short prompt did equally well. That is why I kept separate final tests.

**What would you do next?** Real users and larger test sets.
