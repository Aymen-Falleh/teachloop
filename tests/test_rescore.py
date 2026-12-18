import json
from pathlib import Path

import pytest

from evaluation.rescore import rescore

SAVED = Path(__file__).parent.parent / "docs" / "results" / "email_json_seed0.json"


def test_rescoring_with_an_unchanged_scorer_changes_nothing():
    saved = json.loads(SAVED.read_text())
    fixed = rescore(saved)
    assert fixed["rescored"] and fixed["versions"].keys() == saved["versions"].keys()
    for key, version in saved["versions"].items():
        # Python versions round sums slightly differently.
        assert fixed["versions"][key]["scores"] == pytest.approx(version["scores"])
        for name, values in version["summary"].items():
            assert fixed["versions"][key]["summary"][name] == pytest.approx(values)


def test_rescoring_compares_again_with_every_baseline():
    version = {"answers": [""] * 40, "scores": [1.0] * 40}
    versions = {"base": version, "sft_10": version | {"method": "sft", "corrections": 10}}
    fixed = rescore({"task": "email_json", "versions": versions})
    assert fixed["versions"]["sft_10"]["scores"] == [0.0] * 40
    assert fixed["versions"]["sft_10"]["gate_vs_base"]["gain"] == 0
