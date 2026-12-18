"""Exact scoring for the email task."""

from evaluation.score import score_json


def score(answer: str, expected: dict) -> dict[str, float]:
    scores = score_json(answer, expected)
    return {"main": scores["field_accuracy"], "correct": scores["exact_match"], **scores}
