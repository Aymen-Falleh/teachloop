"""Score the saved answers of an experiment again, after its scorer was corrected.

Usage: python -m evaluation.rescore <results.json>
"""

import importlib
import json
import sys
from pathlib import Path

from evaluation.experiment import compare_with_baselines, score_version

TASKS = Path(__file__).parent.parent / "tasks"


def rescore(results: dict) -> dict:
    name = results["task"]
    score = importlib.import_module(f"tasks.{name}.scoring").score
    lines = (TASKS / name / "heldout.jsonl").read_text(encoding="utf-8").splitlines()
    heldout = [json.loads(line) for line in lines]
    versions = {
        key: version | score_version(score, heldout, version["answers"])
        if "answers" in version
        else version
        for key, version in results["versions"].items()
    }
    for version in versions.values():
        if "method" in version and "scores" in version:
            version |= compare_with_baselines(versions, version)
    return results | {"versions": versions, "rescored": True}


if __name__ == "__main__":
    path = Path(sys.argv[1])
    fixed = rescore(json.loads(path.read_text(encoding="utf-8")))
    path.write_text(json.dumps(fixed, indent=2, ensure_ascii=False), encoding="utf-8")
