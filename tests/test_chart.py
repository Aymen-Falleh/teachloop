import xml.etree.ElementTree as ET

from evaluation.chart import chart


def version(mean, **extra):
    summary = {"main": {"mean": mean, "low": mean - 0.1, "high": mean + 0.1}}
    return {"summary": summary, "scores": [mean] * 4} | extra


def test_chart_draws_every_trained_version_and_skips_stopped_ones():
    versions = {
        "base": version(0.2),
        "base_with_rules": version(0.8),
        "sft_10": version(0.5, method="sft", corrections=10),
        "sft_dpo_10": version(0.6, method="sft_dpo", corrections=10),
        "sft_20": version(0.7, method="sft", corrections=20),
        "sft_dpo_20": {"method": "sft_dpo", "corrections": 20, "stopped": "KL"},
    }
    root = ET.fromstring(chart({"versions": versions, "correction_source": "simulated"}, "Emails"))
    svg = "{http://www.w3.org/2000/svg}"
    legend_dots = 2
    assert len(root.findall(f"{svg}circle")) == 3 + legend_dots
    words = " ".join(element.text for element in root.findall(f"{svg}text"))
    assert "rules in prompt: 80%" in words and "(simulated)" in words
