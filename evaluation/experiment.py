"""Does teaching by correction work? Compare the baselines with trained versions."""

import json
from collections.abc import Callable
from dataclasses import asdict, replace
from pathlib import Path

from evaluation.generate import generate, task_messages
from evaluation.score import bootstrap_interval, gate, mean, score_json
from trainer.data import Pair
from trainer.train import DriftLimitExceeded, RoundConfig, run_round


def collect_corrections(
    model, tokenizer, task: dict, examples: list[dict], limit: int
) -> tuple[list[Pair], int]:
    """Let the base model answer, and correct it where it is wrong.

    The rejected answer is therefore a mistake the model really made. Right
    answers are skipped, because a user would have nothing to correct.
    Returns the pairs and how many answers had to be read to find them.
    """
    prompts = [task_messages(task, e["input"], with_rules=False) for e in examples]
    answers = generate(model, tokenizer, prompts)
    pairs, read = [], 0
    for messages, example, answer in zip(prompts, examples, answers, strict=True):
        if len(pairs) == limit:
            break
        read += 1
        if not score_json(answer, json.loads(example["answer"]))["exact_match"]:
            pairs.append(Pair(messages, example["answer"], answer, "simulated"))
    return pairs, read


def evaluate(model, tokenizer, task: dict, heldout: list[dict], with_rules: bool) -> dict:
    prompts = [task_messages(task, e["input"], with_rules) for e in heldout]
    answers = generate(model, tokenizer, prompts)
    scores = [score_json(a, e["expected"]) for a, e in zip(answers, heldout, strict=True)]
    summary = {}
    for name in scores[0]:
        values = [score[name] for score in scores]
        low, high = bootstrap_interval(values)
        summary[name] = {"mean": mean(values), "low": low, "high": high}
    return {
        "summary": summary,
        "mean_answer_characters": mean([len(a) for a in answers]),
        "answers": answers,
        "field_accuracy": [score["field_accuracy"] for score in scores],
    }


def run_experiment(
    model,
    tokenizer,
    task: dict,
    examples: list[dict],
    heldout: list[dict],
    counts: list[int],
    config: RoundConfig,
    output: Path,
    log: Callable = print,
) -> dict:
    output.mkdir(parents=True, exist_ok=True)
    pairs, read = collect_corrections(model, tokenizer, task, examples, max(counts))
    if len(pairs) < max(counts):
        raise ValueError(f"only {len(pairs)} corrections found, {max(counts)} needed")
    (output / "pairs.jsonl").write_text(
        "".join(json.dumps(asdict(pair), ensure_ascii=False) + "\n" for pair in pairs),
        encoding="utf-8",
    )

    results = {
        "task": task["name"],
        "correction_source": "simulated",
        "answers_read": read,
        "config": asdict(config),
        "versions": {
            "base": evaluate(model, tokenizer, task, heldout, with_rules=False),
            "base_with_rules": evaluate(model, tokenizer, task, heldout, with_rules=True),
        },
    }

    def save() -> None:
        # Saved after every version, so a timeout does not lose finished work.
        (output / "results.json").write_text(
            json.dumps(results, indent=2, ensure_ascii=False), encoding="utf-8"
        )

    save()
    for count in counts:
        for method, dpo_epochs in (("sft", 0), ("sft_dpo", config.dpo_epochs)):
            name = f"{method}_{count}"
            training_log: list[dict] = []
            entry: dict = {"corrections": count, "method": method, "training_log": training_log}
            try:
                trained = run_round(
                    model,
                    tokenizer,
                    pairs[:count],
                    replace(config, dpo_epochs=dpo_epochs),
                    training_log.append,
                )
            except DriftLimitExceeded as error:
                # The adapter layers are still attached to the model, so stop here.
                entry["stopped"] = str(error)
                results["versions"][name] = entry
                save()
                raise
            entry |= evaluate(trained, tokenizer, task, heldout, with_rules=False)
            for baseline in ("base", "base_with_rules"):
                entry[f"gate_vs_{baseline}"] = asdict(
                    gate(results["versions"][baseline]["field_accuracy"], entry["field_accuracy"])
                )
            trained.save_pretrained(output / "adapters" / name)
            model = trained.unload()
            results["versions"][name] = entry
            save()
            log({"version": name, **entry["summary"]["field_accuracy"]})
    return results
