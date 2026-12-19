"""Choose one training recipe on the practice sets, then report it on the final sets.

Usage: python -m evaluation.choose <folder of results> [--final]

The folder holds one folder per task and seed, named `<task>-seed<n>`, with practice.json
and final.json. The rule was fixed before any final result was read: the recipe with the
best average practice score over all tasks and seeds is reported, whatever it scores.

One change was made after four of ten runs, with all final results still unread. DPO is
skipped when the trained model makes too few mistakes to learn from. Such a run now counts
with its SFT result, because that is the model a user would get.
"""

import json
import sys
from pathlib import Path

from evaluation.score import gate, mean

PROMPT = "prompt"
DPO_SETTINGS = ("dpo_original", "dpo_gentle")


def load(folder: Path, name: str) -> dict[str, dict[str, dict]]:
    """Results per run, such as {"email_json-seed0": {"prompt": ..., "short_sft": ...}}."""
    files = sorted(folder.glob(f"*/{name}.json"))
    if not files:
        raise ValueError(f"no {name}.json below {folder}")
    runs = {file.parent.name: json.loads(file.read_text(encoding="utf-8")) for file in files}
    return {run: with_skipped_dpo(versions) for run, versions in runs.items()}


def with_skipped_dpo(versions: dict[str, dict]) -> dict[str, dict]:
    filled = dict(versions)
    for mode in ("short", "long"):
        for dpo in DPO_SETTINGS:
            if f"{mode}_sft" in versions:
                filled.setdefault(f"{mode}_{dpo}", versions[f"{mode}_sft"])
    return filled


def average_scores(runs: dict[str, dict[str, dict]]) -> dict[str, float]:
    """Only recipes that every run finished can be compared fairly."""
    shared = set.intersection(*(set(run) for run in runs.values()))
    return {
        name: mean([run[name]["summary"]["main"]["mean"] for run in runs.values()])
        for name in sorted(shared)
    }


def choose(practice: dict[str, dict[str, dict]]) -> str:
    averages = average_scores(practice)
    averages.pop(PROMPT)
    return max(averages, key=lambda name: averages[name])


def per_example(runs: dict[str, dict[str, dict]], task: str, version: str) -> list[float]:
    """One score per test example, averaged over the seeds."""
    seeds = [run for name, run in runs.items() if name.rsplit("-seed", 1)[0] == task]
    return [
        mean(list(scores))
        for scores in zip(*(run[version]["scores"] for run in seeds), strict=True)
    ]


def compare(runs: dict[str, dict[str, dict]], recipe: str) -> list[dict]:
    """The recipe against the prompt for each task, then for all test examples together."""
    tasks = sorted({name.rsplit("-seed", 1)[0] for name in runs})
    scores = {
        task: (per_example(runs, task, PROMPT), per_example(runs, task, recipe)) for task in tasks
    }
    scores["all tasks"] = tuple(sum(column, []) for column in zip(*scores.values(), strict=True))
    rows = []
    for task, (prompt, trained) in scores.items():
        result = gate(prompt, trained)
        rows.append(
            {
                "task": task,
                "examples": len(prompt),
                "prompt": mean(prompt),
                "trained": mean(trained),
                "gain": result.gain,
                "low": result.low,
                "high": result.high,
            }
        )
    return rows


def table(rows: list[dict]) -> str:
    lines = [
        "| Task | Prompt | Trained | Gain in points (95% interval) | Result |",
        "|---|---|---|---|---|",
    ]
    for row in rows:
        verdict = "better" if row["low"] > 0 else "worse" if row["high"] < 0 else "unclear"
        lines.append(
            f"| {row['task']} | {row['prompt']:.1%} | {row['trained']:.1%} |"
            f" {100 * row['gain']:+.1f} ({100 * row['low']:+.1f} to {100 * row['high']:+.1f}) |"
            f" {verdict} |"
        )
    return "\n".join(lines)


if __name__ == "__main__":
    root = Path(sys.argv[1])
    practice_runs = load(root, "practice")
    for name, value in average_scores(practice_runs).items():
        print(f"{name:20} {value:.1%}")
    chosen = choose(practice_runs)
    print(f"\nchosen on practice: {chosen}\n\nPractice\n{table(compare(practice_runs, chosen))}")
    if "--final" in sys.argv:
        final_runs = load(root, "final")
        print(f"\nFinal\n{table(compare(final_runs, chosen))}\n")
        for name, value in average_scores(final_runs).items():
            print(f"{name:20} {value:.1%}")
