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

1. Make the repo public when the owner says so. Ready on 2026-12-21: MIT license,
   CONTRIBUTING, SECURITY and code of conduct, issue and PR templates, Dependabot, and a
   README that a fresh copy was set up from. No secrets or private paths in the files or
   the history, and no known vulnerable packages. The owner keeps their email in the commits.
   After publishing: turn on secret scanning, push protection and private vulnerability
   reporting, and add a description and topics.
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
