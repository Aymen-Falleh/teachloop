"""Does teaching by correction work? Compare the baselines with trained versions."""

import json
from collections.abc import Callable, Sequence
from dataclasses import asdict, replace
from pathlib import Path

import torch

from evaluation.generate import generate
from evaluation.prompts import task_messages
from evaluation.score import bootstrap_interval, gate, mean
from trainer.data import Pair
from trainer.train import DriftLimitExceeded, RoundConfig, run_round

# How many corrections the strongest prompt shows as examples.
SHOTS = 5
BASELINES = ("base", "base_with_rules", "base_with_examples")

# Scores one answer. "main" is compared between versions and "correct" is 1 when a
# user would have nothing to correct. Other entries are details for the report.
Scorer = Callable[[str, dict], dict[str, float]]


def collect_corrections(
    model, tokenizer, task: dict, score: Scorer, examples: list[dict], limit: int
) -> tuple[list[Pair], int]:
    """Let the base model answer, and correct it where it is wrong.

    The rejected answer is therefore a mistake the model really made. Right
    answers are skipped, because a user would have nothing to correct.
    Returns the pairs and how many answers had to be read to find them.
    """
    prompts = [task_messages(task, e["input"], with_rules=False) for e in examples]
    answers = generate(model, tokenizer, prompts, max_new_tokens=256)
    pairs, read = [], 0
    for messages, example, answer in zip(prompts, examples, answers, strict=True):
        if len(pairs) == limit:
            break
        read += 1
        if not score(answer, example["expected"])["correct"]:
            pairs.append(Pair(messages, example["answer"], answer, "simulated"))
    return pairs, read


def score_version(score: Scorer, heldout: list[dict], answers: list[str]) -> dict:
    scores = [score(a, e["expected"]) for a, e in zip(answers, heldout, strict=True)]
    summary = {}
    for name in scores[0]:
        values = [entry[name] for entry in scores]
        low, high = bootstrap_interval(values)
        summary[name] = {"mean": mean(values), "low": low, "high": high}
    return {
        "summary": summary,
        "mean_answer_characters": mean([len(a) for a in answers]),
        "answers": answers,
        "scores": [entry["main"] for entry in scores],
    }


def compare_with_baselines(versions: dict, entry: dict) -> dict:
    return {
        f"gate_vs_{name}": asdict(gate(versions[name]["scores"], entry["scores"]))
        for name in BASELINES
        if name in versions
    }


def evaluate(
    model,
    tokenizer,
    task: dict,
    score: Scorer,
    heldout: list[dict],
    with_rules: bool,
    shots: Sequence[Pair] = (),
) -> dict:
    """Score the held-out examples. `shots` are corrected examples shown in the prompt."""
    shown = [
        message
        for pair in shots
        for message in (pair.messages[-1], {"role": "assistant", "content": pair.chosen})
    ]
    prompts = []
    for example in heldout:
        system, user = task_messages(task, example["input"], with_rules)
        prompts.append([system, *shown, user])
    answers = generate(model, tokenizer, prompts, max_new_tokens=256)
    return score_version(score, heldout, answers)


def run_experiment(
    model,
    tokenizer,
    task: dict,
    score: Scorer,
    examples: list[dict],
    heldout: list[dict],
    counts: list[int],
    config: RoundConfig,
    output: Path,
    log: Callable = print,
) -> dict:
    output.mkdir(parents=True, exist_ok=True)
    pairs, read = collect_corrections(model, tokenizer, task, score, examples, max(counts))
    counts = [count for count in counts if count <= len(pairs)]
    if not counts:
        raise ValueError(f"only {len(pairs)} corrections found")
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
            "base": evaluate(model, tokenizer, task, score, heldout, with_rules=False),
            "base_with_rules": evaluate(model, tokenizer, task, score, heldout, with_rules=True),
            "base_with_examples": evaluate(
                model, tokenizer, task, score, heldout, with_rules=True, shots=pairs[:SHOTS]
            ),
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
            entry |= evaluate(trained, tokenizer, task, score, heldout, with_rules=False)
            entry |= compare_with_baselines(results["versions"], entry)
            trained.save_pretrained(output / "adapters" / name)
            model = trained.unload()
            if torch.cuda.is_available():
                entry["peak_gpu_gb"] = round(torch.cuda.max_memory_allocated() / 2**30, 1)
                torch.cuda.reset_peak_memory_stats()
                torch.cuda.empty_cache()
            results["versions"][name] = entry
            save()
            log({"version": name, "gpu_gb": entry.get("peak_gpu_gb"), **entry["summary"]["main"]})
    return results
