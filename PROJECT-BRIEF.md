# Redesign brief

Agreed on 2026-12-19. The owner chose the direction, scope and amount of motion. The rest
follows from `PRODUCT.md` and the existing app.

- **Feeling:** an editor's desk. "Warm, precise, tactile. Corrections look like marks from a
  good editor's pen, and answers read like pages."
- **Scope:** the app, and a showcase page for people who cannot run it. Nothing is published
  without the owner's go-ahead.
- **Motion:** one signature moment, the correction being written into the answer. Everything
  else is short and quiet.

| Surface | Kind | First screen must | Main action |
|---|---|---|---|
| Teach | tool | show the latest answer, ready to correct | Correct this answer |
| Review | tool | show one example to judge | Approve or reject |
| Versions | tool | say which version is in use and why | Start a training round |
| Showcase | page | explain the idea and let people try a correction | Correct the answer |

**Stack:** unchanged (React, Vite, Tailwind, CSS motion). No component kit or motion library:
the app has few controls, and CSS covers the one animation.

**Devices:** laptop first, because the model runs there. Phones must work for the showcase.
