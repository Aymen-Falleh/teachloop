"""Style checks for explanations.

They cannot tell whether an explanation is true or easy to follow. Those need a
judge model or a person, so results for this task must say so.
"""

import re


def score(answer: str, expected: dict) -> dict[str, float]:
    """`expected` holds words that an explanation of the topic should contain."""
    text = answer.strip()
    sentences = [s for s in re.split(r"(?<=[.!?])\s+", text) if s]
    checks = {
        "length": 0 < len(text.split()) <= 80,
        "comparison": any(s.startswith("Think of") for s in sentences),
        "plain": bool(text) and not re.search(r"^\s*([-*#]|\d+\.)\s|\*\*|```", text, re.MULTILINE),
        "ending": bool(sentences) and sentences[-1].startswith("In short,"),
        "on_topic": any(word in text.lower() for word in expected["topic"]),
    }
    values = {name: float(passed) for name, passed in checks.items()}
    return {
        "main": sum(values.values()) / len(values),
        "correct": float(all(checks.values())),
        **values,
    }
