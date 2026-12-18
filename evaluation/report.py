"""Turn an experiment's results.json into a Markdown table.

Usage: python -m evaluation.report <results.json>
"""

import json
import sys
from pathlib import Path

from evaluation.score import gate

NAMES = {
    "base": "Original model, short prompt",
    "base_with_rules": "Original model, rules in prompt",
    "base_with_examples": "Original model, rules and 5 examples in prompt",
}


def version_name(key: str, version: dict) -> str:
    if key in NAMES:
        return NAMES[key]
    method = {"sft": "SFT", "sft_dpo": "SFT + DPO"}[version["method"]]
    return f"{method}, {version['corrections']} corrections"


def percent(summary: dict) -> str:
    return f"{summary['mean']:.0%} ({summary['low']:.0%} to {summary['high']:.0%})"


def points(value: float) -> str:
    return f"{100 * value:+.1f}"


def verdict(result: dict) -> str:
    interval = f"{points(result['gain'])} points ({points(result['low'])} to"
    interval += f" {points(result['high'])})"
    if result["low"] > 0:
        return f"better, {interval}"
    return f"{'worse' if result['high'] < 0 else 'unclear'}, {interval}"


def report(results: dict) -> str:
    versions = results["versions"]
    baselines = {
        "base_with_rules": "Compared with rules in prompt",
        "base_with_examples": "Compared with rules and 5 examples",
    }
    # The first run was made before the second baseline existed.
    baselines = {key: title for key, title in baselines.items() if key in versions}
    columns = ["Version", "Score", "Fully correct", *baselines.values()]
    lines = [f"| {' | '.join(columns)} |", "|---" * len(columns) + "|"]
    for key, version in versions.items():
        name = version_name(key, version)
        if "summary" not in version:
            cells = [f"stopped: {version['stopped']}"] + [""] * (len(columns) - 2)
        else:
            gates = [version.get(f"gate_vs_{baseline}") for baseline in baselines]
            cells = [percent(version["summary"][part]) for part in ("main", "correct")]
            cells += [verdict(result) if result else "" for result in gates]
        lines.append(f"| {' | '.join([name, *cells])} |")

    lines += ["", "| Corrections | What DPO adds to SFT |", "|---|---|"]
    for version in versions.values():
        sft = versions.get(f"sft_{version.get('corrections')}", {})
        if version.get("method") == "sft_dpo" and "scores" in version and "scores" in sft:
            result = vars(gate(sft["scores"], version["scores"]))
            lines.append(f"| {version['corrections']} | {verdict(result)} |")
    return "\n".join(lines) + "\n"


if __name__ == "__main__":
    print(report(json.loads(Path(sys.argv[1]).read_text(encoding="utf-8"))))
