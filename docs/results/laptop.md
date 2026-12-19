# On the laptop

Measured on 2026-12-18: Ryzen 7 3700U, 6 GB RAM, CPU only, 4 threads, llama.cpp b13465,
Qwen2.5-1.5B-Instruct Q4_K_M. Email task, median of 8 messages. Music and a browser were
open, so treat these as everyday numbers, not as a benchmark.

| Prompt | First message: whole answer | Later messages: whole answer |
|---|---|---|
| Short | 4.7 s | 5.0 s |
| Rules | 7.1 s | not measured |
| Rules and five examples | 18.5 s | 4.5 s |

llama.cpp reuses the start of a prompt that did not change. So the long prompt is slow
only after something changes, such as a new correction or another task. **Training does
not make normal chatting faster.** Every version now uses the long prompt.

Switching versions during use took 9.1 s. All 6 answers given meanwhile succeeded, and at
least 1.3 GB of memory stayed available with both versions loaded.
