# Status

Last updated: 2026-12-18

| Step | State |
|---|---|
| 1. Feasibility | Started. Kaggle CLI works; laptop speed and memory not measured yet |
| 2. Training core | Done. DPO loss checked against TRL in CI |
| 3. First result on Kaggle | Passed on 2026-12-18: see `docs/results/email_json.md`. Two follow-up runs started: email with seed 1, support replies with seed 0 |
| 4. Teaching loop | Backend done: chat, corrections, rules, teacher examples, review |
| 5. Rounds, switch and rollback | Backend done and tested with stand-ins for Kaggle and llama.cpp. Kaggle jobs written but never run on a GPU |
| 6. Web app | All three pages work in a browser with stand-ins for the model and Kaggle. Not tried with the real ones yet |
| 7. Resume package | Started: all five tasks, README and threat model ready. Results, demo video and resume bullets left |

The checkpoint before the web app is passed: training on 50 or more simulated
corrections beats rules in the prompt. DPO did not improve on SFT for that task.

## Next

1. Compare with the stronger baseline, rules and five examples in the prompt
   (`.local/jobs/email-json-seed1` and `.local/jobs/support-replies-seed0`).
2. Measure chat speed and memory on the laptop with llama.cpp build b13465 and
   `qwen2.5-1.5b-instruct-q4_k_m.gguf`, both stored in `.local/`.
3. Convert a trained adapter to GGUF and load it in llama.cpp.
4. Run `expand_examples` and `teach_round` on Kaggle with real models. Model
   loading, the judge and the GGUF conversion are untested until then.

## Needed from the owner

- About 50 corrections on the job-post task, once the web app works
- Corrections on the explanations task. Templates cannot imitate good explanations,
  so it has no simulated users
- Approval of a sample of the teacher's examples for that task

## Known problems

- The laptop's connection is slow, so a full `uv sync` times out there. Use
  `uv sync --no-default-groups` to run the app. CI runs the tests in the full
  locked environment. The model download resumes with `curl -C -`.
- The Kaggle CLI package misses a dependency. Install it with
  `uv tool install --with six kaggle`.
