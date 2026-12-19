"""Can training beat the five-example prompt? Three ideas, tried on one task.

- train on many varied examples that a teacher wrote from a few corrections
- keep the rules and examples in the prompt after training ("long") or not ("short")
- run DPO on mistakes the trained model still makes, not on those SFT already fixed

Practice examples choose the recipe. Final examples are saved to a separate file and
are only for reporting the recipe that was chosen.
"""

import json
from collections.abc import Callable
from dataclasses import asdict, replace
from pathlib import Path

from peft import get_peft_model_state_dict, set_peft_model_state_dict

from evaluation.experiment import SHOTS, Scorer, evaluate
from evaluation.generate import generate
from evaluation.prompts import task_messages
from trainer.data import Pair
from trainer.train import DriftLimitExceeded, RoundConfig, continue_with_dpo, run_round

DPO_SETTINGS = {
    "dpo_original": {"dpo_lr": 2e-5, "beta": 0.1},
    "dpo_gentle": {"dpo_lr": 5e-6, "beta": 0.3},
}
MIN_MISTAKES = 8


def run_improvement(
    model,
    tokenizer,
    task: dict,
    score: Scorer,
    corrections: list[Pair],
    expanded: list[dict],
    sets: dict[str, list[dict]],
    is_right: Callable[[list[dict], list[str]], list[bool]],
    config: RoundConfig,
    output: Path,
) -> dict[str, dict]:
    """`sets` maps "practice" and "final" to their test examples."""
    shots = corrections[-SHOTS:]
    examples = [{"input": p.messages[-1]["content"], "chosen": p.chosen} for p in shots]
    # 60% teaches the model. The rest is unseen, so its mistakes there are real ones.
    cut = round(0.6 * len(expanded))
    teaching, unseen = expanded[:cut], expanded[cut:]
    results: dict[str, dict] = {name: {} for name in sets}

    def record(name: str, long: bool, log: list[dict]) -> None:
        for set_name, test in sets.items():
            entry = evaluate(
                model, tokenizer, task, score, test, with_rules=long, shots=shots if long else ()
            )
            results[set_name][name] = entry | {"training_log": log}
            (output / f"{set_name}.json").write_text(
                json.dumps(results[set_name], indent=1, ensure_ascii=False), encoding="utf-8"
            )
        main = results["practice"][name]["summary"]["main"]
        print(json.dumps({"version": name, **main}), flush=True)

    record("prompt", True, [])
    for mode in ("short", "long"):
        long = mode == "long"

        def prompt(text: str, long: bool = long) -> list[dict[str, str]]:
            return task_messages(task | {"examples": examples}, text, with_rules=long)

        # In the long prompt the shown corrections would give their own answer away.
        own = corrections[:-SHOTS] if long else corrections
        pairs = [
            Pair(prompt(p.messages[-1]["content"]), p.chosen, p.rejected, p.source) for p in own
        ] + [Pair(prompt(e["input"]), e["chosen"], "", "teacher") for e in teaching]
        log: list[dict] = []
        model = run_round(model, tokenizer, pairs, replace(config, dpo_epochs=0), log.append)
        record(f"{mode}_sft", long, log)

        answers = generate(model, tokenizer, [prompt(e["input"]) for e in unseen], 256)
        mistakes = [
            Pair(prompt(example["input"]), example["chosen"], answer, "teacher")
            for example, answer, right in zip(
                unseen, answers, is_right(unseen, answers), strict=True
            )
            if not right and answer != example["chosen"]
        ]
        print(json.dumps({"mode": mode, "unseen": len(unseen), "mistakes": len(mistakes)}))
        after_sft = {k: v.clone() for k, v in get_peft_model_state_dict(model).items()}
        for name, settings in DPO_SETTINGS.items():
            if len(mistakes) < MIN_MISTAKES:
                continue
            log = [{"mistakes": len(mistakes)}]
            try:
                dpo = replace(config, **settings)
                continue_with_dpo(model, tokenizer, mistakes, dpo, log.append)
                record(f"{mode}_{name}", long, log)
            except DriftLimitExceeded as error:
                print(json.dumps({"version": f"{mode}_{name}", "stopped": str(error)}))
            set_peft_model_state_dict(model, after_sft)
        model = model.unload()
    (output / "setup.json").write_text(
        json.dumps(
            {
                "config": asdict(config),
                "corrections": len(corrections),
                "teaching": len(teaching),
                "unseen": len(unseen),
            }
        )
    )
    return results
