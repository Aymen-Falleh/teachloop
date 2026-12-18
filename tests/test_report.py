from dataclasses import asdict

from evaluation.report import report
from evaluation.score import gate


def version(scores, **extra):
    value = sum(scores) / len(scores)
    summary = {name: {"mean": value, "low": 0.1, "high": 0.9} for name in ("main", "correct")}
    return {"summary": summary, "scores": scores} | extra


def test_report_says_better_only_when_the_interval_is_above_zero():
    base, same, good = [0.5] * 10, [0.4, 0.6] * 5, [1.0] * 10
    text = report(
        {
            "versions": {
                "base_with_rules": version(base),
                "sft_10": version(
                    same,
                    method="sft",
                    corrections=10,
                    gate_vs_base_with_rules=asdict(gate(base, same)),
                ),
                "sft_dpo_10": version(
                    good,
                    method="sft_dpo",
                    corrections=10,
                    gate_vs_base_with_rules=asdict(gate(base, good)),
                ),
                "sft_dpo_25": {"method": "sft_dpo", "corrections": 25, "stopped": "KL too high"},
            }
        }
    )
    rows = text.splitlines()
    assert "unclear" in next(row for row in rows if row.startswith("| SFT, 10"))
    assert "better, +50.0 points" in next(row for row in rows if row.startswith("| SFT + DPO, 10"))
    assert "stopped: KL too high" in text
    assert rows[-1].startswith("| 10 | better")
