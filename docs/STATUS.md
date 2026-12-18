# Status

Last updated: 2026-12-18

| Step | State |
|---|---|
| 1. Feasibility | Started. Kaggle CLI works; laptop speed and memory not measured yet |
| 2. Training core | Done. DPO loss checked against TRL in CI |
| 3. First result on Kaggle | Code ready and tested on a tiny random model. Waiting for a Kaggle token |
| 4. Teaching loop | Backend done: chat, corrections, rules, review. Teacher examples not started |
| 5. Rounds, switch and rollback | Backend done and tested with stand-ins for Kaggle and llama.cpp. The Kaggle job `teach_round` is not written yet |
| 6. Web app | Not started |
| 7. Resume package | Not started |

There are no real training results yet.

## Next

1. Run `first_result` on Kaggle and compare it with the baselines. If
   fine-tuning does not improve on the base model, fix that before the web app.
2. Measure chat speed and memory on the laptop with llama.cpp build b13465 and
   `qwen2.5-1.5b-instruct-q4_k_m.gguf`, both stored in `.local/`.
3. Convert a trained adapter to GGUF and load it in llama.cpp.
4. Write `kaggle_jobs/teach_round.py`: teacher examples, training, held-out
   scoring with a judge model, GGUF conversion. It must write `result.json` and
   `adapter.gguf`, as read by `backend/rounds.py`.

## Needed from the owner

- Kaggle account verified for GPU and internet, API token saved in
  `~/.kaggle/access_token` with `chmod 600`
- About 50 corrections on the job-post task, once the web app works
- Approval of a sample of the teacher's examples for that task

## Known problems

- The laptop's connection was very slow on 2026-12-18, so `uv sync` and the
  model downloads take a long time.
- The Kaggle CLI package misses a dependency. Install it with
  `uv tool install --with six kaggle`.
