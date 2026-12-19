# Design

## World

An editor's desk with a red and blue pencil. The red end strikes words out, the blue end
writes new ones in. White sheets lie on a deep green desk, and notes go in the margin.

Avoid: cream paper, serif headlines, terracotta, chat bubbles, robots, sparkles, gradients.

## Color roles

Defined in `frontend/src/styles.css`, for light and dark.

| Role | Use |
|---|---|
| desk | page background, navigation |
| sheet | anything to read or edit |
| ink, soft | text, secondary text |
| red | removed words, worse results, problems |
| blue | written words, better results, the main action |

Red and blue never decorate. Meaning never depends on color alone: removed words are struck
out, written words are underlined, and results are named in words.

## Type

Schibsted Grotesk for everything, made for a news publisher. Answers are set larger than the
interface around them. Numbers in lists use tabular figures.

Code is the exception: JSON and git diffs use the system's monospaced font. JSON gets one
field per line. A diff gets its file name as a heading and its signs in a column of their own.

## Layout

- One sheet per answer. Its margin holds the note and the action for that answer.
- Edits sit beside their effect: the marked-up result updates while typing.
- On phones the margin moves below the text.

## Motion

Saving a correction draws the red line through the old words, then writes the new ones in
blue. It takes under a second and plays once. Everything else takes 150 ms. With reduced
motion the result appears at once.

## Demo videos

The first seconds must say what problem the project solves. The order is fixed:

1. The problem in one sentence, with a real wrong answer next to the wanted one
2. Why it is hard to solve today
3. The name and the idea, with the struck and written words as its mark
4. The real app: one mistake, one correction, the next answer right
5. The result as two large numbers, with the size and limits of the test in small print

- About 55 seconds, 1200 x 846, no sound. The text has to carry it.
- Desk green cards, large left-aligned sentences. Text comes in by a short fade, never flies.
- Below the app, a dark strip says in plain words what happens. One sentence per step.
- The camera moves in on the sheet that matters and back out when the page changes.
- Everything shown is real. Shortened waits and picked examples are named in the README.
