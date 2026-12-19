from evaluation.choose import average_scores, choose, compare, with_skipped_dpo


def version(scores):
    value = sum(scores) / len(scores)
    return {"scores": scores, "summary": {"main": {"mean": value}, "correct": {"mean": value}}}


RUNS = {
    "a-seed0": {"prompt": version([0.5] * 8), "x": version([1.0] * 8), "y": version([0.6] * 8)},
    "a-seed1": {"prompt": version([0.5] * 8), "x": version([0.8] * 8), "y": version([0.6] * 8)},
    "b-seed0": {"prompt": version([0.9] * 8), "x": version([0.9] * 8), "extra": version([1.0] * 8)},
}


def test_a_recipe_missing_from_one_run_cannot_win():
    assert average_scores(RUNS).keys() == {"prompt", "x"}
    assert choose(RUNS) == "x"


def test_seeds_are_averaged_before_comparing():
    first, second, together = compare(RUNS, "x")
    assert (first["task"], first["examples"]) == ("a", 8)
    assert abs(first["trained"] - 0.9) < 1e-9 and first["low"] > 0
    assert second["gain"] == 0
    assert (together["task"], together["examples"]) == ("all tasks", 16)
    assert abs(together["gain"] - 0.2) < 1e-9


def test_skipped_dpo_counts_as_the_sft_model():
    sft, dpo = version([0.9]), version([0.5])
    filled = with_skipped_dpo({"prompt": sft, "long_sft": sft, "long_dpo_gentle": dpo})
    assert filled["long_dpo_original"] is sft
    assert filled["long_dpo_gentle"] is dpo
    assert "short_dpo_gentle" not in filled
