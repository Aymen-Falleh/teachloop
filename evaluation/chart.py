"""Draw the score against the number of corrections, as an SVG image.

Usage: python -m evaluation.chart <results.json> <chart.svg>
"""

import json
import math
import sys
from pathlib import Path

WIDTH, HEIGHT = 760, 440
LEFT, RIGHT, TOP, BOTTOM = 56, 24, 108, 56
SERIES = {"sft": ("SFT only", "#257de0", -5), "sft_dpo": ("SFT + DPO", "#f47230", 5)}
BASELINES = {
    "base_with_rules": "Untrained, rules in prompt",
    "base_with_examples": "Untrained, rules and 5 examples in prompt",
}
INK, MUTED, GRID, SURFACE = "#191919", "#666666", "#e6e6e6", "#ffffff"


def chart(results: dict, title: str) -> str:
    versions = results["versions"]
    trained = [v for v in versions.values() if "method" in v and "summary" in v]
    counts = sorted({v["corrections"] for v in trained})
    first, last = math.log(counts[0]), math.log(counts[-1])

    def x(count: int) -> float:
        # Equal ratios get equal space, because each step roughly doubles the corrections.
        share = (math.log(count) - first) / ((last - first) or 1)
        return LEFT + 30 + share * (WIDTH - LEFT - RIGHT - 60)

    def y(value: float) -> float:
        return HEIGHT - BOTTOM - value * (HEIGHT - TOP - BOTTOM)

    def text(px: float, py: float, words: str, color: str = MUTED, extra: str = "") -> str:
        return f'<text x="{px:.1f}" y="{py:.1f}" fill="{color}" {extra}>{words}</text>'

    parts = [
        f'<svg xmlns="http://www.w3.org/2000/svg" viewBox="0 0 {WIDTH} {HEIGHT}" '
        f'width="{WIDTH}" height="{HEIGHT}" font-family="system-ui, sans-serif" font-size="13" '
        f'role="img" aria-label="{title}">',
        f'<rect width="{WIDTH}" height="{HEIGHT}" fill="{SURFACE}"/>',
        text(LEFT, 30, title, INK, 'font-size="17" font-weight="600"'),
        text(
            LEFT,
            51,
            f"Average score on {len(versions['base']['scores'])} test"
            " examples. Bars show the 95% interval.",
        ),
    ]
    for index, (name, color, _) in enumerate(SERIES.values()):
        left = LEFT + index * 110
        parts.append(
            f'<line x1="{left}" x2="{left + 18}" y1="75" y2="75" stroke="{color}"'
            ' stroke-width="2"/>'
            f'<circle cx="{left + 9}" cy="75" r="4" fill="{color}"/>'
        )
        parts.append(text(left + 25, 79.5, name, INK))

    for tick in (0, 0.25, 0.5, 0.75, 1):
        parts.append(
            f'<line x1="{LEFT}" x2="{WIDTH - RIGHT}" y1="{y(tick):.1f}" y2="{y(tick):.1f}" '
            f'stroke="{GRID}"/>'
        )
        parts.append(text(LEFT - 8, y(tick) + 4, f"{tick:.0%}", extra='text-anchor="end"'))
    for count in counts:
        parts.append(text(x(count), HEIGHT - BOTTOM + 20, str(count), extra='text-anchor="middle"'))
    middle = (LEFT + WIDTH - RIGHT) / 2
    label = f"Corrections used for training ({results['correction_source']})"
    parts.append(text(middle, HEIGHT - 12, label, extra='text-anchor="middle"'))

    # The outline in the background color keeps a label readable on top of a gridline.
    halo = f'stroke="{SURFACE}" stroke-width="5" paint-order="stroke"'
    for key, name in BASELINES.items():
        if key not in versions:
            continue
        target = versions[key]["summary"]["main"]["mean"]
        parts.append(
            f'<line x1="{LEFT}" x2="{WIDTH - RIGHT}" y1="{y(target):.1f}" y2="{y(target):.1f}" '
            f'stroke="{MUTED}" stroke-width="1.5" stroke-dasharray="6 4"/>'
        )
        parts.append(text(LEFT + 2, y(target) - 7, f"{name}: {target:.0%}", extra=halo))

    for method, (_, color, shift) in SERIES.items():
        points = [
            (x(v["corrections"]) + shift, v["summary"]["main"])
            for v in trained
            if v["method"] == method
        ]
        for px, value in points:
            parts.append(
                f'<line x1="{px:.1f}" x2="{px:.1f}" y1="{y(value["low"]):.1f}" '
                f'y2="{y(value["high"]):.1f}" stroke="{color}" stroke-width="1.5" opacity="0.55"/>'
            )
        path = " ".join(f"{px:.1f},{y(value['mean']):.1f}" for px, value in points)
        parts.append(
            f'<polyline points="{path}" fill="none" stroke="{color}" stroke-width="2" '
            'stroke-linejoin="round" stroke-linecap="round"/>'
        )
        for px, value in points:
            parts.append(
                f'<circle cx="{px:.1f}" cy="{y(value["mean"]):.1f}" r="4.5" fill="{color}" '
                f'stroke="{SURFACE}" stroke-width="2"/>'
            )
    return "\n".join([*parts, "</svg>"]) + "\n"


if __name__ == "__main__":
    data = json.loads(Path(sys.argv[1]).read_text(encoding="utf-8"))
    heading = "Teaching by correction: " + data["task"].replace("_", " ")
    Path(sys.argv[2]).write_text(chart(data, heading), encoding="utf-8")
