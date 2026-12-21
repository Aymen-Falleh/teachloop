# Status

Last updated: 2026-12-21

| Step | State |
|---|---|
| 1. Feasibility | Done: see `docs/results/laptop.md` |
| 2. Training core | Done. DPO loss checked against TRL in CI |
| 3. First result on Kaggle | Done: three runs in `docs/results/`. Later improved, see below |
| 4. Teaching loop | Done, used with the real model and teacher |
| 5. Rounds, switch and rollback | Done with real Kaggle jobs. One round was rejected, a later one went live |
| 6. Web app | Redesigned on 2026-12-19, see `DESIGN.md`. A showcase page is built but not published |
| 7. Final package | Done: five tasks, README, threat model, demo |

The checkpoint before the web app is passed: training on 50 or more simulated
corrections beats rules in the prompt.

The better recipe is chosen and built in: SFT on corrections and teacher examples, with the
same long prompt the chat uses. On the final tests it beats the prompt with five examples by
3.0 points on average, clearly on two tasks of five. A full round for commit messages,
run by the app from start to switch, passed the gate with it.
The final sets (`final.jsonl`) have now been read. Write new ones before the next change.

## Next

1. Done on 2026-12-21: the repo is public under the MIT license. On: secret scanning, push
   protection, private vulnerability reporting, Dependabot alerts and security updates,
   approval before workflows run for outside contributors, and a rule that blocks
   force-pushes to `main` and its deletion. Wiki and projects are off. The first scan
   found no secrets and no vulnerable packages.
2. Publish the showcase page, only if the owner agrees.

## Needed from the owner

Nothing. On 2026-12-18 the owner decided that the job post and explanation tasks are
evaluated with simulated corrections instead of their own.

## Known problems

- The laptop's connection is slow, so a full `uv sync` times out there. Use
  `uv sync --no-default-groups` to run the app. CI runs the tests in the full
  locked environment. The model download resumes with `curl -C -`.
- The Kaggle CLI package misses a dependency. Install it with
  `uv tool install --with six kaggle`.
