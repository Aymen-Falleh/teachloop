# Status

Last updated: 2026-12-18

| Step | State |
|---|---|
| 1. Feasibility | Done: see `docs/results/laptop.md` |
| 2. Training core | Done. DPO loss checked against TRL in CI |
| 3. First result on Kaggle | Done: three runs in `docs/results/`. Training beats rules in the prompt, but only matches or slightly beats rules with five examples |
| 4. Teaching loop | Done, used with the real model and teacher |
| 5. Rounds, switch and rollback | Done with real Kaggle jobs. One round was rejected, a later one went live |
| 6. Web app | All three pages work in a browser with stand-ins for the model and Kaggle. Not tried with the real ones yet |
| 7. Resume package | Started: all five tasks, README and threat model ready. Last two results, demo video and resume bullets left |

The checkpoint before the web app is passed: training on 50 or more simulated
corrections beats rules in the prompt. DPO did not improve on SFT for that task.

## Next

1. Results for job posts and explanations (`.local/jobs/job-posts-seed0` and
   `.local/jobs/explanations-seed0`).
2. Demo video and resume bullets.
3. Optional: gentler DPO settings, or DPO on corrections of an already trained model.

## Needed from the owner

Nothing. On 2026-12-18 the owner decided that the job post and explanation tasks are
evaluated with simulated corrections instead of their own.

## Known problems

- The laptop's connection is slow, so a full `uv sync` times out there. Use
  `uv sync --no-default-groups` to run the app. CI runs the tests in the full
  locked environment. The model download resumes with `curl -C -`.
- The Kaggle CLI package misses a dependency. Install it with
  `uv tool install --with six kaggle`.
