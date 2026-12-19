# Results

All runs on 2026-12-18 and 19, on Kaggle T4 GPUs. Student: Qwen2.5-1.5B-Instruct. All
corrections are simulated.

## Final result: the recipe the app uses

50 corrections, about 125 to 300 examples from the teacher, then SFT. The model and the
baseline get the same prompt, with the rules and five corrections. Average of two seeds on
30 new examples per task, which were opened once, after the recipe was chosen.

| Task | Prompt only | Trained | Gain in points (95% interval) | Fully correct | Verdict |
|---|---|---|---|---|---|
| Commit messages | 92.5% | 98.3% | **+5.8** (+2.5 to +8.9) | 55% to 90% | better |
| Job posts | 91.0% | 95.7% | **+4.7** (+2.0 to +7.7) | 65% to 78% | better |
| Email to JSON | 92.3% | 95.0% | +2.7 (-1.0 to +6.3) | 67% to 75% | unclear |
| Support replies | 93.3% | 94.5% | +1.2 (-2.1 to +4.8) | 57% to 62% | unclear |
| Explanations | 94.7% | 95.3% | +0.7 (-1.7 to +3.0) | 75% to 77% | unclear |
| **All 150 examples** | 92.8% | 95.8% | **+3.0** (+1.6 to +4.4) | | better |

**Training is better overall, and clearly better on two tasks of five.** On the other three
the gain is too small to prove with 30 examples.

### How the recipe was chosen

Seven versions were compared on the practice sets. The rule was fixed first: the best
average wins, and only then are the final sets opened. The choice was
[committed](improve/) before the final results.

| Version | Practice | Final |
|---|---|---|
| Prompt only | 93.9% | 92.8% |
| Short prompt, SFT | 95.3% | 95.8% |
| Short prompt, SFT + DPO, original settings | 95.0% | 94.7% |
| Short prompt, SFT + gentle DPO | 95.9% | 95.5% |
| **Long prompt, SFT (chosen)** | **96.4%** | **95.8%** |
| Long prompt, SFT + DPO, original settings | 96.3% | 95.8% |
| Long prompt, SFT + gentle DPO | 96.4% | 95.9% |

- **The long prompt's lead did not hold.** On the final sets a short prompt does equally
  well. The long one stays because the rule said so. It also keeps the app simple: every
  version gets the same prompt, so a new correction works at once for all of them.
- **DPO adds nothing on average.** Here it ran only on mistakes that the trained model still
  made, with gentler settings too. It no longer does harm, but it is not worth its time.
- The winner led by less than 0.1 points on practice, so it is one of several equal recipes.
- The rule was changed once, after 4 of 10 runs and before any final result was read: when
  there are too few mistakes for DPO, the run counts with its SFT score.

Repeat it with `python -m evaluation.choose docs/results/improve --final`.

### The same recipe in the app's own job

The app's training job ran once more on the 24 corrections and 226 teacher examples of the
[earlier round](#a-full-round-in-the-real-app). Unlike the experiment, which kept 40% of the
teacher's examples for DPO, it trains on all of them. Tested on the same 40 emails, with the
compressed model the laptop uses:

| Version | Score | Fully correct |
|---|---|---|
| Prompt only | 93.0% | 27 of 40 |
| First recipe that went live | 96.5% | 34 of 40 |
| Current recipe | 97.0% | 34 of 40 |

The gain over the prompt is 4.0 points (+0.5 to +8.0), and the gate passed it. It cannot be
told apart from the earlier recipe. These 40 emails are a practice set. The job took 18
minutes on Kaggle, plus the time it waited for a free GPU.
[Raw data](app_recipe_round.json)

### A full round for commit messages

The app ran this round itself, from the first correction to the switch. It is the one in the
demo. 155 scripted diffs gave 50 corrections: 40 to learn from and 10 to test with. The teacher
added 344 examples, and a script checked a sample of 10.

| Version | Score on the 10 test examples |
|---|---|
| Before: rules and five corrections in the prompt | 35% |
| Version 1 | 78% |

The gain is 42.5 points (+26.4 to +56.9), so the app switched to it. Version 1 chose the right
change type in all 10, against 2 before.

- **This score cannot be compared with the 98.3% above.** Here a judge model says how well the
  answer matches the wanted one. Above, fixed rules check the format, type and topic.
- The test examples are answers that once needed a correction, so the model starts low on them.
- 3 of the 10 come from the same templates as some training examples.
- 9 of the 344 teacher examples had the fault described under [limits](#limits).

[Raw data](commit_round.json)

# Earlier experiments

Six comparison runs, a cause experiment and one full round led to the recipe above. In these,
each trained model gets only the short prompt, and no teacher examples unless stated. The
tests are the older, smaller sets.

![Email to JSON, seed 1](email_json_seed1.svg)

![Support replies, seed 0](support_replies_seed0.svg)

## Earlier summary

Best score of the prompt with rules and five examples, against SFT on 100 corrections:

| Task | Prompt with 5 examples | SFT, 100 corrections | Verdict |
|---|---|---|---|
| Email to JSON (seed 1) | 92% | 98% | training is better |
| Support replies | 93% | 94% | no clear difference |
| Commit messages | 87% | 88% | no clear difference |
| Job posts | 92% | 86% | no clear difference, prompt ahead |
| Explanations | 99% | 97% | no clear difference |

**A good prompt with five examples is hard to beat.** Here training clearly wins on one task
of five.

## What they show

1. **Training beats rules in the prompt from 50 corrections on**, by 16 to 18 points
   with SFT in both email runs, and by 9 to 14 points for support replies.
   For commit messages it does not: no version is clearly better than the prompt.
2. **Five worked examples in the prompt are a much stronger baseline.** They raise the
   untrained model from 80% to 92% on emails and 93% on support replies. SFT beats that
   by about 5 points on emails with 100 or more corrections, and ties on support replies
   and commit messages.
3. **DPO is not reliably better than SFT.** In 29 comparisons it clearly helped three
   times, twice with only 10 corrections, and clearly hurt twice, once by 17.5 points.
4. **Ten corrections are too few to train on.** The prompt is better at that point.

## What follows for the product

- Corrections should be shown to the model as examples right away, not only as rules.
  That is the largest gain for the least work.
- A new version has to beat that stronger prompt before it goes live.
- What training still offers is a shorter prompt, and a higher score on some tasks.

## What the teacher and DPO each add

The first full round in the real app used 24 corrections and 226 teacher examples. The
gate rejected the result. A check on all 40 test emails agreed: 72% of fields right,
against 93% for the prompt in use. This experiment trained on the same data in every
combination, with two seeds each:

| Trained on | Method | Score | Fully correct |
|---|---|---|---|
| Not trained, rules and 5 examples in prompt | | 92% | 62% |
| 24 corrections | SFT | 77% and 78% | 20% and 28% |
| 24 corrections | SFT + DPO | 60% and 61% | 0% and 2% |
| 24 corrections + 226 teacher examples | SFT | **97% and 98%** | **85% and 90%** |
| 24 corrections + 226 teacher examples | SFT + DPO | 77% and 82% | 25% and 38% |

[Raw data](teacher_and_dpo.json)

- **The teacher's examples add about 20 points.** They stay.
- **DPO costs 15 to 20 points.** App rounds now use SFT only.

With DPO the model leaves the name empty in 23 to 39 of 40 emails. In many pairs the
rejected answer has an invented name, such as "Customer", and the right one has none. DPO
seems to learn "avoid names" instead of "avoid invented names". The KL limit did not catch
this: KL stayed below 0.1. Only the test on held-out examples did.

This was one setting (beta 0.1, learning rate 2e-5, one pass), on mistakes from before SFT.
The later experiment above tried a gentler one on newer mistakes: no harm, and no gain.

## A full round in the real app

Scripted corrections, but the real app, model, teacher and Kaggle jobs, on 2026-12-18:

1. 71 messages gave 30 corrections. Five of the first 7 answers needed one, and 5 of 23
   later on, because corrections work at once as rules and examples.
2. The teacher wrote 226 examples. A script checked a sample of 10.
3. Round 1 used SFT + DPO. The gate rejected it, and all 40 test emails confirmed that it
   was worse (72% against 93%).
4. Round 2 used SFT only, on the same feedback, and went live.

On all 40 test emails, on the laptop:

| Version | Score | Fully correct |
|---|---|---|
| Before: rules and examples in the prompt | 93.0% | 27 of 40 |
| Round 2: short prompt | 96.5% | 34 of 40 |

The gain is 3.5 points, with a 95% interval from -1.0 to +7.5. So it is probably better,
but not proven.

**The app's own gate is too confident with few test examples.** It had 6 and reported a
gain of 20 points. Its test examples are also answers that once needed a correction, which
are harder than average. More feedback makes it more reliable.

## Limits

- Simulated corrections come from templates. One author wrote them and the test examples.
- The final result uses two seeds per task. With 30 test examples, small differences mean
  little. The interval covers the choice of examples, not the luck of a training run.
- Many comparisons were made, so one or two "clear" results can be luck.
- A few teacher examples were broken: their input also held an answer. This was 30 of 990 for
  job posts and none for the other tasks. It was found after the final results and is now
  filtered out. The runs were not repeated.
- Support replies are scored by style rules, not by how helpful or true they are.
- **The support scorer was corrected after seeing the results.** It had ignored replies
  that ask for an order number the customer already gave. All versions were scored again
  from their saved answers. Before that, the five-example prompt scored 100%.
- In email answers, a code fence counts as an error. That is why the original model scores
  0% with the short prompt.

## Job posts, seed 0

![Job posts](job_posts_seed0.svg)

An AI model read all 16 test answers of the five-example prompt and of SFT with 50 corrections:

- **Red flags:** the prompt missed 3 of 5, including a scam that asks for a passport and bank
  details. The trained version missed 1 and raised one false alarm.
- **Level:** the trained version often says "not stated" for posts such as "Senior Android
  engineer". The simulated posts never put the level in the title, so it learned that gap.
  The data was not changed after seeing this, because that would flatter the result.
- **The scorer was corrected after seeing the results.** It had refused skills with extra
  words, such as "PostgreSQL tuning". All versions were scored again.

[Raw data](job_posts_seed0.json)

| Version | Score | Fully correct | Compared with rules in prompt | Compared with rules and 5 examples |
|---|---|---|---|---|
| Original model, short prompt | 0% (0% to 0%) | 0% (0% to 0%) |  |  |
| Original model, rules in prompt | 69% (57% to 78%) | 0% (0% to 0%) |  |  |
| Original model, rules and 5 examples in prompt | 92% (86% to 98%) | 69% (44% to 88%) |  |  |
| SFT, 10 corrections | 78% (74% to 80%) | 0% (0% to 0%) | unclear, +8.8 points (+0.0 to +20.0) | worse, -15.0 points (-20.0 to -10.0) |
| SFT + DPO, 10 corrections | 75% (70% to 79%) | 0% (0% to 0%) | unclear, +6.2 points (-2.5 to +17.5) | worse, -17.5 points (-23.7 to -11.2) |
| SFT, 25 corrections | 79% (71% to 86%) | 25% (6% to 50%) | better, +10.0 points (+1.2 to +21.3) | worse, -13.8 points (-20.0 to -8.7) |
| SFT + DPO, 25 corrections | 81% (75% to 88%) | 25% (6% to 44%) | better, +12.5 points (+2.5 to +25.0) | worse, -11.2 points (-16.3 to -5.0) |
| SFT, 50 corrections | 88% (80% to 94%) | 50% (25% to 75%) | better, +18.8 points (+7.5 to +32.5) | unclear, -5.0 points (-12.5 to +3.8) |
| SFT + DPO, 50 corrections | 79% (71% to 88%) | 31% (12% to 56%) | unclear, +10.0 points (-2.5 to +26.2) | worse, -13.8 points (-18.8 to -8.7) |
| SFT, 100 corrections | 86% (82% to 91%) | 31% (12% to 56%) | better, +17.5 points (+10.0 to +27.5) | unclear, -6.2 points (-12.5 to +0.0) |
| SFT + DPO, 100 corrections | 83% (75% to 89%) | 25% (6% to 50%) | better, +13.8 points (+2.5 to +26.2) | worse, -10.0 points (-16.2 to -2.5) |
| SFT, 200 corrections | 85% (79% to 91%) | 38% (12% to 62%) | better, +16.3 points (+7.5 to +27.5) | unclear, -7.5 points (-16.3 to +2.5) |
| SFT + DPO, 200 corrections | 81% (76% to 86%) | 19% (0% to 38%) | better, +12.5 points (+3.7 to +23.8) | worse, -11.2 points (-16.3 to -5.0) |

| Corrections | What DPO adds to SFT |
|---|---|
| 10 | unclear, -2.5 points (-6.3 to +0.0) |
| 25 | unclear, +2.5 points (-2.5 to +8.8) |
| 50 | worse, -8.8 points (-17.5 to -0.0) |
| 100 | unclear, -3.8 points (-12.5 to +3.7) |
| 200 | unclear, -3.7 points (-11.2 to +2.5) |


## Explanations, seed 0

![Explanations](explanations_seed0.svg)

The 7B teacher wrote the corrections. 186 of 210 passed every rule and were used.

The scores only cover style. So an AI model also compared the 20 test answers of the five-example
prompt and of SFT with 100 corrections, without knowing which was which:

| | Prompt with 5 examples | SFT, 100 corrections |
|---|---|---|
| Preferred (7 ties) | 8 | 5 |
| Misleading statement or comparison | 5 of 20 | 4 of 20 |

That is no real difference. It does show that **an almost perfect style score says little
about whether an explanation is right**. One reader judged this, and it was an AI.

[Raw data](explanations_seed0.json)

| Version | Score | Fully correct | Compared with rules in prompt | Compared with rules and 5 examples |
|---|---|---|---|---|
| Original model, short prompt | 41% (35% to 47%) | 0% (0% to 0%) |  |  |
| Original model, rules in prompt | 67% (59% to 74%) | 5% (0% to 15%) |  |  |
| Original model, rules and 5 examples in prompt | 99% (97% to 100%) | 95% (85% to 100%) |  |  |
| SFT, 10 corrections | 48% (42% to 54%) | 0% (0% to 0%) | worse, -19.0 points (-27.0 to -11.0) | worse, -51.0 points (-57.0 to -45.0) |
| SFT + DPO, 10 corrections | 50% (46% to 54%) | 0% (0% to 0%) | worse, -17.0 points (-24.0 to -10.0) | worse, -49.0 points (-54.0 to -44.0) |
| SFT, 25 corrections | 62% (57% to 67%) | 0% (0% to 0%) | unclear, -5.0 points (-12.0 to +2.0) | worse, -37.0 points (-42.0 to -32.0) |
| SFT + DPO, 25 corrections | 65% (59% to 70%) | 0% (0% to 0%) | unclear, -2.0 points (-9.0 to +5.0) | worse, -34.0 points (-40.0 to -29.0) |
| SFT, 50 corrections | 92% (88% to 96%) | 60% (40% to 80%) | better, +25.0 points (+18.0 to +33.0) | worse, -7.0 points (-11.0 to -3.0) |
| SFT + DPO, 50 corrections | 94% (89% to 98%) | 75% (55% to 90%) | better, +27.0 points (+18.0 to +36.0) | unclear, -5.0 points (-11.0 to +0.0) |
| SFT, 100 corrections | 97% (94% to 100%) | 85% (70% to 100%) | better, +30.0 points (+22.0 to +38.0) | unclear, -2.0 points (-6.0 to +2.0) |
| SFT + DPO, 100 corrections | 95% (90% to 99%) | 80% (60% to 95%) | better, +28.0 points (+18.0 to +37.0) | unclear, -4.0 points (-10.0 to +1.0) |

| Corrections | What DPO adds to SFT |
|---|---|
| 10 | unclear, +2.0 points (-4.0 to +9.0) |
| 25 | unclear, +3.0 points (-3.0 to +9.0) |
| 50 | unclear, +2.0 points (-4.0 to +8.0) |
| 100 | unclear, -2.0 points (-8.0 to +3.0) |


## Commit messages, seed 0

![Commit messages](commit_messages_seed0.svg)

Only 20 test examples, so the intervals are wide. The hard part is the change type: the
model picks the right one in about half of the cases.

[Raw data](commit_messages_seed0.json)

| Version | Score | Fully correct | Compared with rules in prompt | Compared with rules and 5 examples |
|---|---|---|---|---|
| Original model, short prompt | 21% (18% to 24%) | 0% (0% to 0%) |  |  |
| Original model, rules in prompt | 88% (83% to 92%) | 40% (20% to 60%) |  |  |
| Original model, rules and 5 examples in prompt | 87% (82% to 91%) | 30% (10% to 50%) |  |  |
| SFT, 10 corrections | 62% (52% to 71%) | 10% (0% to 25%) | worse, -26.7 points (-36.7 to -16.7) | worse, -25.0 points (-35.0 to -15.0) |
| SFT + DPO, 10 corrections | 63% (55% to 72%) | 10% (0% to 25%) | worse, -25.0 points (-35.0 to -15.0) | worse, -23.3 points (-32.5 to -13.3) |
| SFT, 25 corrections | 88% (84% to 91%) | 30% (10% to 50%) | unclear, -0.8 points (-5.8 to +4.2) | unclear, +0.8 points (-5.0 to +6.7) |
| SFT + DPO, 25 corrections | 88% (83% to 92%) | 35% (15% to 55%) | unclear, -0.8 points (-5.0 to +3.3) | unclear, +0.8 points (-5.0 to +7.5) |
| SFT, 50 corrections | 88% (80% to 94%) | 50% (30% to 70%) | unclear, -0.8 points (-6.7 to +4.2) | unclear, +0.8 points (-9.2 to +10.0) |
| SFT + DPO, 50 corrections | 88% (80% to 94%) | 55% (35% to 75%) | unclear, -0.8 points (-7.5 to +5.8) | unclear, +0.8 points (-9.2 to +9.2) |
| SFT, 100 corrections | 88% (81% to 93%) | 45% (25% to 65%) | unclear, -0.8 points (-5.8 to +4.2) | unclear, +0.8 points (-8.3 to +9.2) |
| SFT + DPO, 100 corrections | 86% (78% to 93%) | 50% (30% to 70%) | unclear, -2.5 points (-9.2 to +3.3) | unclear, -0.8 points (-11.7 to +9.2) |
| SFT, 200 corrections | 92% (88% to 95%) | 50% (30% to 70%) | unclear, +3.3 points (-1.7 to +8.3) | unclear, +5.0 points (-0.8 to +10.8) |
| SFT + DPO, 200 corrections | 90% (84% to 95%) | 55% (35% to 75%) | unclear, +1.7 points (-4.2 to +7.5) | unclear, +3.3 points (-5.0 to +10.8) |

| Corrections | What DPO adds to SFT |
|---|---|
| 10 | unclear, +1.7 points (+0.0 to +5.0) |
| 25 | unclear, -0.0 points (-2.5 to +2.5) |
| 50 | unclear, -0.0 points (-5.8 to +6.7) |
| 100 | unclear, -1.7 points (-7.5 to +3.3) |
| 200 | unclear, -1.7 points (-6.7 to +3.3) |


## Email to JSON, seed 1

[Raw data](email_json_seed1.json)

| Version | Score | Fully correct | Compared with rules in prompt | Compared with rules and 5 examples |
|---|---|---|---|---|
| Original model, short prompt | 0% (0% to 0%) | 0% (0% to 0%) |  |  |
| Original model, rules in prompt | 80% (75% to 85%) | 25% (12% to 40%) |  |  |
| Original model, rules and 5 examples in prompt | 92% (89% to 96%) | 65% (50% to 80%) |  |  |
| SFT, 10 corrections | 61% (55% to 67%) | 2% (0% to 8%) | worse, -19.0 points (-24.5 to -13.0) | worse, -31.5 points (-37.5 to -26.0) |
| SFT + DPO, 10 corrections | 68% (61% to 74%) | 10% (2% to 20%) | worse, -12.5 points (-18.5 to -6.5) | worse, -25.0 points (-31.5 to -19.0) |
| SFT, 25 corrections | 86% (82% to 90%) | 40% (25% to 55%) | unclear, +6.0 points (-0.5 to +12.5) | worse, -6.5 points (-11.5 to -1.5) |
| SFT + DPO, 25 corrections | 84% (78% to 89%) | 42% (28% to 57%) | unclear, +4.0 points (-3.5 to +11.5) | worse, -8.5 points (-15.0 to -2.0) |
| SFT, 50 corrections | 96% (92% to 99%) | 85% (72% to 95%) | better, +16.0 points (+10.0 to +22.0) | unclear, +3.5 points (-1.5 to +8.0) |
| SFT + DPO, 50 corrections | 78% (66% to 89%) | 68% (52% to 82%) | unclear, -1.5 points (-16.0 to +12.0) | worse, -14.0 points (-28.0 to -1.5) |
| SFT, 100 corrections | 98% (96% to 99%) | 90% (80% to 98%) | better, +18.0 points (+13.0 to +23.0) | better, +5.5 points (+1.5 to +9.5) |
| SFT + DPO, 100 corrections | 96% (93% to 98%) | 82% (70% to 92%) | better, +16.0 points (+11.0 to +21.0) | unclear, +3.5 points (-0.5 to +7.5) |
| SFT, 200 corrections | 97% (94% to 99%) | 85% (72% to 95%) | better, +17.0 points (+11.5 to +22.5) | better, +4.5 points (+0.5 to +8.5) |
| SFT + DPO, 200 corrections | 98% (96% to 99%) | 90% (80% to 98%) | better, +18.0 points (+13.0 to +23.0) | better, +5.5 points (+1.5 to +9.5) |

| Corrections | What DPO adds to SFT |
|---|---|
| 10 | better, +6.5 points (+3.0 to +10.5) |
| 25 | unclear, -2.0 points (-5.0 to +0.5) |
| 50 | worse, -17.5 points (-30.0 to -6.5) |
| 100 | unclear, -2.0 points (-4.5 to +0.0) |
| 200 | unclear, +1.0 points (-1.0 to +3.0) |


## Email to JSON, seed 0 (before the stronger baseline existed)

[Raw data](email_json_seed0.json)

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


## Support replies, seed 0

[Raw data](support_replies_seed0.json)

| Version | Score | Fully correct | Compared with rules in prompt | Compared with rules and 5 examples |
|---|---|---|---|---|
| Original model, short prompt | 57% (54% to 60%) | 0% (0% to 0%) |  |  |
| Original model, rules in prompt | 80% (76% to 84%) | 10% (0% to 23%) |  |  |
| Original model, rules and 5 examples in prompt | 93% (90% to 95%) | 50% (33% to 67%) |  |  |
| SFT, 10 corrections | 71% (68% to 75%) | 0% (0% to 0%) | worse, -8.6 points (-13.3 to -3.3) | worse, -21.4 points (-27.1 to -16.2) |
| SFT + DPO, 10 corrections | 73% (70% to 77%) | 0% (0% to 0%) | worse, -6.7 points (-11.4 to -1.9) | worse, -19.5 points (-24.8 to -14.3) |
| SFT, 25 corrections | 80% (76% to 83%) | 0% (0% to 0%) | unclear, -0.5 points (-4.3 to +3.3) | worse, -13.3 points (-18.6 to -8.1) |
| SFT + DPO, 25 corrections | 82% (78% to 86%) | 20% (7% to 33%) | unclear, +1.9 points (-1.9 to +5.7) | worse, -11.0 points (-16.7 to -5.2) |
| SFT, 50 corrections | 94% (91% to 97%) | 60% (43% to 77%) | better, +13.8 points (+9.5 to +18.1) | unclear, +1.0 points (-3.8 to +5.7) |
| SFT + DPO, 50 corrections | 90% (86% to 94%) | 47% (30% to 63%) | better, +10.5 points (+6.2 to +14.3) | unclear, -2.4 points (-7.6 to +2.4) |
| SFT, 100 corrections | 94% (91% to 97%) | 60% (43% to 77%) | better, +13.8 points (+9.0 to +18.6) | unclear, +1.0 points (-3.8 to +5.2) |
| SFT + DPO, 100 corrections | 90% (86% to 94%) | 50% (33% to 67%) | better, +10.5 points (+4.8 to +16.2) | unclear, -2.4 points (-7.6 to +2.4) |
| SFT, 200 corrections | 89% (87% to 91%) | 27% (13% to 43%) | better, +9.0 points (+4.3 to +13.8) | unclear, -3.8 points (-7.6 to +0.0) |
| SFT + DPO, 200 corrections | 93% (90% to 96%) | 60% (43% to 77%) | better, +13.3 points (+8.6 to +18.1) | unclear, +0.5 points (-4.3 to +5.2) |

| Corrections | What DPO adds to SFT |
|---|---|
| 10 | unclear, +1.9 points (+0.0 to +4.3) |
| 25 | unclear, +2.4 points (-0.5 to +5.2) |
| 50 | unclear, -3.3 points (-7.6 to +0.0) |
| 100 | unclear, -3.3 points (-7.6 to +1.0) |
| 200 | better, +4.3 points (+0.0 to +8.1) |


