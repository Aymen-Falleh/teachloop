# Results: email to JSON

First full run, 2026-12-18, on a Kaggle T4. Student: Qwen2.5-1.5B-Instruct.
Raw data: [email_json_seed0.json](email_json_seed0.json).

![Score against number of corrections](email_json_seed0.svg)

## What it shows

- **Training on corrections beats rules in the prompt from 50 corrections on**, by
  16 to 18 points. Fully correct emails rise from 25% to between 85% and 90%.
- **10 corrections are too few.** That version is worse than the prompt. At 25 the
  two cannot be told apart.
- **DPO adds nothing measurable to SFT here**, except 2 points at 10 corrections.
  The task has one right answer, and SFT already learns it. The DPO loss falls to
  zero almost at once, so there is little left to learn from the pairs.
- **More than 50 to 100 corrections do not help** with these simulated users.

The trained model gets only the short prompt, without the rules.

## Where it still fails

Most remaining mistakes are in `urgent`. The simulated users express urgency in three
fixed phrases, so the model misses deadlines worded differently, such as "before
noon today". More varied corrections should help more than a larger number of them.

## Limits

- The corrections are simulated from templates. The 40 test emails were written
  separately, but by the same author.
- One random seed. With 40 emails, differences of a few points mean little.
- The scoring is strict: an answer in a code fence counts as zero. That is why the
  original model scores 0% with the short prompt, so do not read much into that row.
- This run does not include a prompt with worked examples, which is a stronger
  baseline than rules alone. A later run adds it.

## All versions

Score is the average share of correct fields. Brackets show the 95% interval.

| Version | Score | Fully correct | Compared with rules in prompt |
|---|---|---|---|
| Original model, short prompt | 0% (0% to 0%) | 0% (0% to 0%) |  |
| Original model, rules in prompt | 80% (75% to 85%) | 25% (12% to 40%) |  |
| SFT, 10 corrections | 67% (62% to 72%) | 5% (0% to 12%) | worse, -13.0 points (-20.0 to -6.5) |
| SFT + DPO, 10 corrections | 69% (64% to 74%) | 5% (0% to 12%) | worse, -11.0 points (-17.5 to -4.5) |
| SFT, 25 corrections | 83% (78% to 88%) | 35% (20% to 50%) | unclear, +3.0 points (-4.0 to +9.5) |
| SFT + DPO, 25 corrections | 80% (73% to 86%) | 32% (18% to 48%) | unclear, +0.0 points (-9.0 to +8.0) |
| SFT, 50 corrections | 96% (92% to 99%) | 85% (72% to 95%) | better, +16.0 points (+10.0 to +22.0) |
| SFT + DPO, 50 corrections | 97% (94% to 99%) | 85% (72% to 95%) | better, +16.5 points (+11.0 to +22.0) |
| SFT, 100 corrections | 98% (96% to 99%) | 90% (80% to 98%) | better, +18.0 points (+13.0 to +23.0) |
| SFT + DPO, 100 corrections | 98% (96% to 99%) | 88% (78% to 98%) | better, +17.5 points (+12.0 to +22.5) |
| SFT, 200 corrections | 97% (94% to 99%) | 85% (72% to 95%) | better, +17.0 points (+11.5 to +22.5) |
| SFT + DPO, 200 corrections | 97% (94% to 99%) | 85% (72% to 95%) | better, +17.0 points (+11.5 to +22.0) |

| Corrections | What DPO adds to SFT |
|---|---|
| 10 | better, +2.0 points (+0.5 to +4.0) |
| 25 | unclear, -3.0 points (-9.5 to +1.0) |
| 50 | unclear, +0.5 points (-1.0 to +2.0) |
| 100 | unclear, -0.5 points (-1.5 to +0.0) |
| 200 | unclear, +0.0 points (-1.5 to +1.5) |

