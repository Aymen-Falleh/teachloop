"""Format checks for commit messages. They do not measure how well the summary is worded."""

import re

TYPES = "feat|fix|docs|test|refactor"
NOT_IMPERATIVE = re.compile(r"^\w+(ed|ing)$|^(adds|fixes|updates|removes|changes|renames|moves)$")
IMPERATIVE_EXCEPTIONS = {"embed", "need", "speed", "feed", "bring", "string"}


def score(answer: str, expected: dict) -> dict[str, float]:
    """`expected` holds the change type and words that a correct summary could mention."""
    text = answer.strip()
    match = re.fullmatch(rf"({TYPES}): (\S.*)", text)
    summary = match.group(2) if match else ""
    verb = summary.split()[0] if summary else ""
    checks = {
        "format": match is not None,
        "type": match is not None and match.group(1) == expected["type"],
        "imperative": verb.isalpha()
        and verb.islower()
        and (verb in IMPERATIVE_EXCEPTIONS or not NOT_IMPERATIVE.match(verb)),
        "length": 0 < len(text) <= 60,
        "no_full_stop": bool(text) and not text.endswith("."),
        "on_topic": any(word in text.lower() for word in expected["topic"]),
    }
    values = {name: float(passed) for name, passed in checks.items()}
    return {
        "main": sum(values.values()) / len(values),
        "correct": float(all(checks.values())),
        **values,
    }
