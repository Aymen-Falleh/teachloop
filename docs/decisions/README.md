# Decisions

Short records of what we chose and why.

## 1. DPO instead of PPO or GRPO

Feedback arrives as pairs: the model's answer and the user's correction. DPO
learns from pairs directly. PPO needs a separate reward model and GRPO needs a
reward for each answer.

## 2. Rounds in the background, not continuous training

A few corrections are mostly noise. Rounds collect enough feedback, train away
from the chat, and test the result before anyone uses it.

## 3. The rejected answer is the model's own answer

Corrections fix what the model really said. Invented mistakes would teach it to
avoid errors it does not make. Teacher examples follow the same rule.

## 4. A teacher writes extra examples, and a person checks them

One person cannot write hundreds of corrections. The teacher adds similar
examples, which makes part of the data AI-made, so it is labelled `teacher`. At
least 10 must be reviewed before the rest can be approved. The teacher stays only
if experiments show that it helps.

## 5. A new version must clearly win

Every fifth human correction is kept for testing and never trained on or shown
to the teacher. The new version goes live only if the 95% interval of its gain
is above zero. With few test examples this rejects some real improvements, which
we prefer to accepting a lucky one.

The version to beat is the one the user chats with, including its rules and examples.
Both versions answer with the same compressed model and llama.cpp build. An early test
showed why: the full-precision model on Kaggle gave different answers from the laptop's
copy in 10 of 10 cases.

## 6. llama.cpp on the laptop, one process per version

The laptop has no usable GPU. A separate process per version makes the switch
simple: start the new one, check its health, send it new messages, and stop the
old one when its last answer is finished.

## 7. SQLite, and no Kafka, Redis or Ray

One person uses the app on one computer. The extra systems in the original brief
would add work without solving a problem we have.

## 8. The app has no login

It listens on this computer only and refuses requests from other websites. It
must not be exposed to a network without adding one.

## 9. Every version sees the rules and the latest corrections

Experiments showed that rules with five worked examples get 92% on emails, against 80%
for rules alone. So corrections help from the next message on.

Trained versions once left out what they had learned. Now they are trained and used with the
same long prompt. It won on the practice sets and tied with the short one on the final sets.
It is also simpler: the app no longer tracks what each version has learned. The cost is a
slower first answer after a change, 18.5 against 4.7 seconds on the laptop.

## 10. App rounds use SFT only

DPO was the original plan. On real app data it first made new versions 15 to 20 points worse.
Run only on mistakes that remain after SFT, with gentler settings, it changed the average by
0.1 points. That does not pay for a second training step. The DPO code stays, tested and
off by default (`ROUND` in `kaggle_jobs/teach_round.py`).

The KL limit only runs during DPO, so it plays no part in SFT rounds. The held-out test is
what keeps a bad version out.

## 11. Final test sets that are read once

The first test sets were read while looking for mistakes, so results on them could flatter
any later change. They now serve as practice sets. A new final set per task was written and
committed before the next experiments, and the rule for choosing a recipe was committed
before any final result was read. They have now been read, so the next change needs new ones.

## 12. An editor's desk, without a component library

The redesign follows from what the app does: red strikes words out, blue writes new ones in.
The app has few controls, and CSS covers its one animation, so a component kit or a motion
library would only add weight.
