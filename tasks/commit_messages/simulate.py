"""Simulated developers for the commit message task. Always labelled "simulated"."""

import random

NOUNS = ["user", "invoice", "cart", "report", "session", "product", "comment", "ticket"]
FIELDS = ["email", "total", "title", "status", "price", "owner", "label", "country"]

# (path, removed line, added line, message). Empty lines are left out of the diff.
CHANGES = [
    (
        "src/{noun}.py",
        "    return {noun}.{field}",
        "    return {noun}.{field} if {noun} else None",
        "fix: handle missing {noun} when reading {field}",
    ),
    (
        "src/{noun}.py",
        "    if len({noun}.{field}) > {n}:",
        "    if len({noun}.{field}) >= {n}:",
        "fix: correct length limit of {noun} {field}",
    ),
    (
        "src/api/{noun}.py",
        "",
        '@app.get("/{noun}s/export")\ndef export_{noun}s(): return to_csv(load_{noun}s({n}))',
        "feat: add csv export for {noun}s",
    ),
    (
        "src/{noun}.py",
        "def search({noun}s):",
        'def search({noun}s, sort_by="{field}"):',
        "feat: allow sorting {noun}s by {field}",
    ),
    (
        "README.md",
        "",
        "## {noun}s\nSet `MAX_{noun}S={n}` to limit how many are loaded.",
        "docs: explain how to limit loaded {noun}s",
    ),
    (
        "docs/{noun}.md",
        "The {field} is optional.",
        "The {field} is required since version {n}.",
        "docs: mark {noun} {field} as required",
    ),
    (
        "tests/test_{noun}.py",
        "",
        "def test_empty_{field}():\n    assert not is_valid({noun}({field}='', id={n}))",
        "test: cover empty {field} in {noun}",
    ),
    (
        "src/{noun}.py",
        "def get{field}({noun}):  # line {n}",
        "def read_{field}({noun}):  # line {n}",
        "refactor: rename {noun} {field} getter",
    ),
]


def make_diff(path: str, removed: str, added: str) -> str:
    lines = [f"-{line}" for line in removed.splitlines()]
    lines += [f"+{line}" for line in added.splitlines()]
    return f"--- a/{path}\n+++ b/{path}\n" + "\n".join(lines)


def simulate(count: int, seed: int = 0) -> list[dict]:
    rng = random.Random(seed)
    examples: dict[str, dict] = {}
    while len(examples) < count:
        values = {"noun": rng.choice(NOUNS), "field": rng.choice(FIELDS), "n": rng.randint(2, 99)}
        path, removed, added, message = (text.format(**values) for text in rng.choice(CHANGES))
        diff = make_diff(path, removed, added)
        examples[diff] = {
            "input": diff,
            "answer": message,
            "expected": {
                "type": message.split(":")[0],
                "topic": [values["noun"], values["field"]],
            },
        }
    return list(examples.values())
