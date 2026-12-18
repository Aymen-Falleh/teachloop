"""Scores for held-out answers, and the rule that decides if a version goes live."""

import json
import random
from dataclasses import dataclass


def score_json(answer: str, expected: dict) -> dict[str, float]:
    """Exact scoring. Anything that is not a plain JSON object scores zero."""
    try:
        parsed = json.loads(answer)
    except json.JSONDecodeError:
        parsed = None
    if not isinstance(parsed, dict):
        return {"valid_json": 0.0, "field_accuracy": 0.0, "exact_match": 0.0}
    correct = [
        # The type check stops 1 from counting as true.
        key in parsed and type(parsed[key]) is type(value) and parsed[key] == value
        for key, value in expected.items()
    ]
    return {
        "valid_json": 1.0,
        "field_accuracy": sum(correct) / len(correct),
        "exact_match": float(all(correct) and parsed.keys() == expected.keys()),
    }


def mean(values: list[float]) -> float:
    return sum(values) / len(values)


def bootstrap_interval(
    values: list[float], samples: int = 5000, seed: int = 0
) -> tuple[float, float]:
    """95% confidence interval for the mean, by resampling the examples."""
    rng = random.Random(seed)
    means = sorted(mean(rng.choices(values, k=len(values))) for _ in range(samples))
    return means[int(0.025 * samples)], means[int(0.975 * samples) - 1]


@dataclass(frozen=True)
class GateResult:
    passed: bool
    gain: float
    low: float
    high: float
    reason: str


def gate(current: list[float], candidate: list[float]) -> GateResult:
    """Accept the candidate only if it is clearly better on the same examples.

    Comparing example by example removes the noise of some being harder.
    """
    if len(current) != len(candidate) or not current:
        raise ValueError("both versions must be scored on the same examples")
    differences = [new - old for old, new in zip(current, candidate, strict=True)]
    gain = mean(differences)
    low, high = bootstrap_interval(differences)
    if low > 0:
        reason = "better than the current version"
    elif high < 0:
        reason = "worse than the current version"
    else:
        reason = "no clear difference from the current version"
    return GateResult(low > 0, gain, low, high, reason)
