"""Checks for job post summaries."""

import re

LABELS = ["Role", "Level", "Skills", "Red flags"]


def names_a_skill(text: str, skills: list[str]) -> bool:
    """Extra words are fine: "PostgreSQL tuning" names PostgreSQL."""
    words = text.lower().split()
    return any(set(skill.lower().split()) <= set(words) for skill in skills)


def score(answer: str, expected: dict) -> dict[str, float]:
    """`expected` holds role, level, skills, and whether the post has a red flag."""
    lines = [line.strip() for line in answer.strip().splitlines() if line.strip()]
    fields = {}
    for line in lines:
        label, _, value = line.partition(":")
        fields.setdefault(label, value.strip())
    skills = [s.strip().lower() for s in fields.get("Skills", "").split(",") if s.strip()]
    role = re.sub(r"[^a-z ]", " ", fields.get("Role", "").lower()).split()
    flags = fields.get("Red flags", "").lower().rstrip(".")
    checks = {
        "format": [line.partition(":")[0] for line in lines] == LABELS and all(fields.values()),
        "role": all(word in role for word in expected["role"].lower().split()),
        "level": fields.get("Level") == expected["level"],
        "skills": 0 < len(skills) <= 5
        and all(names_a_skill(skill, expected["skills"]) for skill in skills),
        "red_flags": bool(flags) and (flags != "none") == expected["red_flag"],
    }
    values = {name: float(passed) for name, passed in checks.items()}
    return {
        "main": sum(values.values()) / len(values),
        "correct": float(all(checks.values())),
        **values,
    }
