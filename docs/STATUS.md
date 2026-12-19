# Status

Last updated: 2026-12-19

| Step | State |
|---|---|
| 1. Feasibility | Done: see `docs/results/laptop.md` |
| 2. Training core | Done. DPO loss checked against TRL in CI |
| 3. First result on Kaggle | Done: three runs in `docs/results/`. Training beats rules in the prompt, but only matches or slightly beats rules with five examples |
| 4. Teaching loop | Done, used with the real model and teacher |
| 5. Rounds, switch and rollback | Done with real Kaggle jobs. One round was rejected, a later one went live |
| 6. Web app | Redesigned on 2026-12-19, see `DESIGN.md`. A showcase page is built but not published |
| 7. Resume package | Done: five tasks, README, threat model, demo, `docs/resume.md` |

The checkpoint before the web app is passed: training on 50 or more simulated
corrections beats rules in the prompt. DPO did not improve on SFT for that task.

## In progress: a better training recipe

The earlier results were weak next to a prompt with five examples. `evaluation/improve.py`
tries more varied teacher examples, a long prompt after training, and DPO on mistakes the
trained model still makes.

- The old test sets (`heldout.jsonl`) are now practice sets for choosing a recipe.
- New final sets (`final.jsonl`, 30 per task) were committed before the first run.
- **Do not read any `final.json` until all ten runs are done.** The rule for choosing is
  fixed in `evaluation/choose.py`.
- Runs are Kaggle jobs `teachloop-improve-<task>-seed<0 or 1>`. Output goes to
  `.local/jobs/improve-*/output`.

## Next

1. Copy the results to `docs/results/improve/<task>-seed<n>/` and run
   `python -m evaluation.choose docs/results/improve --final`.
2. Update the README, `docs/resume.md` and `frontend/src/showcase/data.ts` with what it says.
3. Publish the showcase page, if the owner agrees. The repo has to be public first.

## Needed from the owner

Nothing. On 2026-12-18 the owner decided that the job post and explanation tasks are
evaluated with simulated corrections instead of their own.

## Known problems

- The laptop's connection is slow, so a full `uv sync` times out there. Use
  `uv sync --no-default-groups` to run the app. CI runs the tests in the full
  locked environment. The model download resumes with `curl -C -`.
- The Kaggle CLI package misses a dependency. Install it with
  `uv tool install --with six kaggle`.
