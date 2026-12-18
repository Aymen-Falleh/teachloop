# Product

<!-- impeccable:product-schema 1 -->

## Platform

web

## Users

One person on their own laptop who knows a task well and wants a small model to do it
their way. They may not know machine learning.

## Product Purpose

Teach a small language model a task by correcting its answers in chat. Success means a
new version does clearly better on examples it has never seen.

## Positioning

A correction works immediately as a rule, and later becomes part of the model. A new
version goes live only if it beats the one in use.

## Operating Context

Answers are slow on a laptop. Training runs in the background on Kaggle, so people leave
and come back. Training examples are uploaded to the user's private Kaggle jobs.

## Capabilities and Constraints

Three pages: Teach, Review, Versions. Words used everywhere: task, correction, rule,
round, version, original model, teacher.

## Evidence on Hand

Real results are in `docs/results/`. Simulated corrections are always labelled.

## Product Principles

- Correcting an answer is the main action, so it takes the fewest steps.
- Show the change itself, not a description of it.
- Say plainly when a version is not better.
- Never leave a background job or an error unexplained.

## Assumptions

Inferred from the approved plan, not confirmed in an interview: the visual direction,
where a correction looks like an editor's markup, and support for light and dark mode.
