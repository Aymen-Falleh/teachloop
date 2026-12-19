import importlib
import json
import re
from pathlib import Path

import pytest

from evaluation import simulated_user
from tasks.commit_messages import scoring as commits
from tasks.commit_messages.simulate import simulate
from tasks.explanations import scoring as explanations
from tasks.explanations.simulate import simulate as simulate_questions
from tasks.job_posts import scoring as jobs
from tasks.job_posts.simulate import ROLES
from tasks.job_posts.simulate import simulate as simulate_posts

TASKS = Path(__file__).parent.parent / "tasks"


def heldout(task, name="heldout"):
    lines = (TASKS / task / f"{name}.jsonl").read_text().splitlines()
    return [json.loads(line) for line in lines]


def failed(result):
    return [name for name, value in result.items() if value == 0 and name != "correct"]


@pytest.mark.parametrize("folder", sorted(p.parent for p in TASKS.glob("*/task.json")))
def test_every_task_is_complete(folder):
    task = json.loads((folder / "task.json").read_text())
    assert task["name"] == folder.name
    assert task["title"] and task["instruction"] and task["rules"]
    examples = heldout(folder.name)
    assert len(examples) >= 16
    assert len({e["input"] for e in examples}) == len(examples)
    scorer = importlib.import_module(f"tasks.{folder.name}.scoring").score
    for example in examples:
        assert scorer("", example["expected"])["main"] == 0


def test_simulated_commit_messages_follow_the_rules():
    examples = simulate(400)
    assert not {e["input"] for e in examples} & {e["input"] for e in heldout("commit_messages")}
    for example in examples:
        result = commits.score(example["answer"], example["expected"])
        assert result["correct"] == 1, (example, result)


@pytest.mark.parametrize(
    ("answer", "problems"),
    [
        ("fix: stop timer on exit", []),
        ("feat: stop timer on exit", ["type"]),
        ("fix: stopped timer on exit", ["imperative"]),
        ("fix: fixes timer", ["imperative"]),
        ("fix: stop timer.", ["no_full_stop"]),
        ("fix: stop the timer " + "x" * 60, ["length"]),
        ("fix: stop it", ["on_topic"]),
        ("Stop timer", ["format", "type", "imperative"]),
        ("fix: stop timer\n\nMore text", ["format", "type", "imperative"]),
    ],
)
def test_commit_checks(answer, problems):
    assert failed(commits.score(answer, {"type": "fix", "topic": ["timer"]})) == problems


POST = {"role": "data analyst", "level": "junior", "skills": ["SQL", "Python"], "red_flag": False}
SUMMARY = "Role: Data Analyst\nLevel: junior\nSkills: SQL, Python\nRed flags: none"


@pytest.mark.parametrize(
    ("old", "new", "problems"),
    [
        ("", "", []),
        ("Data Analyst", "Developer", ["role"]),
        ("junior", "Junior level", ["level"]),
        ("Python", "Python, Excel", ["skills"]),
        ("SQL, Python", "SQL tuning, some Python", []),
        ("none", "unpaid trial", ["red_flags"]),
        ("Role:", "Here it is:\nRole:", ["format"]),
    ],
)
def test_job_post_checks(old, new, problems):
    assert failed(jobs.score(SUMMARY.replace(old, new, 1), POST)) == problems


EXPLANATION = (
    "A cache keeps a copy of things you use often. Think of a fruit bowl on the table, which "
    "saves a trip to the shop. In short, a cache keeps useful things close."
)


@pytest.mark.parametrize(
    ("old", "new", "problems"),
    [
        ("", "", []),
        ("Think of", "Picture", ["comparison"]),
        ("In short,", "So", ["ending"]),
        ("A cache keeps", "**A cache** keeps", ["plain"]),
        ("A cache", "- A cache", ["plain"]),
        ("often.", "often. " + "word " * 80 + ".", ["length"]),
    ],
)
def test_explanation_checks(old, new, problems):
    answer = EXPLANATION.replace(old, new, 1)
    assert failed(explanations.score(answer, {"topic": ["copy"]})) == problems


def test_simulated_job_summaries_follow_the_rules():
    examples = simulate_posts(400)
    for example in examples:
        result = jobs.score(example["answer"], example["expected"])
        assert result["correct"] == 1, (example, result)
        assert all(skill in example["input"] for skill in example["expected"]["skills"])
    separate = heldout("job_posts")
    assert not {e["input"] for e in examples} & {e["input"] for e in separate}
    assert not {r.lower() for r in ROLES} & {e["expected"]["role"] for e in separate}


def test_practice_questions_are_separate_from_the_test_questions():
    questions = {e["input"] for e in simulate_questions(1000)}
    assert len(questions) == 210
    assert not questions & {e["input"] for e in heldout("explanations")}


def test_teacher_answers_that_break_a_rule_are_dropped(monkeypatch):
    replies = [EXPLANATION, EXPLANATION.replace("In short,", "So")]
    monkeypatch.setattr(simulated_user, "generate", lambda *args, **settings: replies)
    examples = [{"input": q, "expected": {"topic": ["copy"]}} for q in ("a", "b")]
    task = {"instruction": "Explain.", "rules": []}
    kept = simulated_user.write_answers(None, None, task, explanations.score, examples)
    assert [(e["input"], e["answer"]) for e in kept] == [("a", EXPLANATION)]


@pytest.mark.parametrize("task", sorted(p.parent.name for p in TASKS.glob("*/task.json")))
def test_final_examples_are_new_and_consistent(task):
    final = heldout(task, "final")
    inputs = {example["input"] for example in final}
    assert len(inputs) == len(final) == 30
    practice = {example["input"] for example in heldout(task)}
    simulated = importlib.import_module(f"tasks.{task}.simulate").simulate(1000)
    assert not inputs & (practice | {example["input"] for example in simulated})
    for example in final:
        text, expected = example["input"], example["expected"]
        for key in ("name", "order_id"):
            assert expected.get(key) is None or expected[key].lower() in text.lower()
        if task == "job_posts":
            named = sum(skill.lower() in text.lower() for skill in expected["skills"])
            assert named >= len(expected["skills"]) - 1, text
        if task == "support_replies" and re.search(r"\b\d{5}\b", text):
            assert not expected["ask_order"]
