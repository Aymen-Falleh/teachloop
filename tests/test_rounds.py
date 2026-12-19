import hashlib
import json
import time

import pytest
from fastapi.testclient import TestClient

from backend.app import create_app
from backend.kaggle import KaggleJobs
from backend.rounds import JobError, Rounds, split_pairs
from backend.serving import Router
from backend.store import Store
from tests.test_serving import fake_command


class FakeJobs:
    """Finishes when the test says so, with the result the test chose."""

    def __init__(self, candidate=1.0, **result):
        self.result = {"current": [0.0] * 5, "candidate": [candidate] * 5} | result
        self.state = "running"
        self.adapter = b"weights"
        self.submitted = []

    async def submit(self, kind, name, data, folder):
        self.submitted.append((kind, data))
        return f"someone/{name}"

    async def status(self, job):
        return self.state

    async def download(self, job, folder):
        folder.mkdir(parents=True)
        (folder / "adapter.gguf").write_bytes(self.adapter)
        result = {"sha256": hashlib.sha256(b"weights").hexdigest()} | self.result
        (folder / "result.json").write_text(json.dumps(result))


def open_app(tmp_path, jobs, command=None):
    store = Store(tmp_path / "test.db")
    router = Router(command or fake_command())
    rounds = Rounds(store, router, jobs, tmp_path / "rounds", poll_seconds=0.02)
    return TestClient(create_app(store, router, rounds))


def ask(client, task_id, text="hello"):
    response = client.post(f"/api/tasks/{task_id}/messages", json={"text": text})
    return json.loads(response.text.strip().split("data: ")[-1])["message"]


def teach(client, count=25):
    body = {"title": "Emails", "instruction": "Extract the details."}
    task_id = client.post("/api/tasks", json=body).json()["id"]
    for number in range(count):
        message = ask(client, task_id, f"email {number}")
        url = f"/api/messages/{message['id']}/correction"
        assert client.post(url, json={"answer": f"right {number}"}).status_code == 200
    return task_id


def wait_for(client, task_id, *states):
    deadline = time.monotonic() + 15
    while time.monotonic() < deadline:
        version = client.get(f"/api/tasks/{task_id}/versions").json()[0]
        if version["state"] in states:
            return version
        time.sleep(0.02)
    raise AssertionError(f"still {version}")


def test_better_version_goes_live_while_chat_keeps_working_then_rolls_back(tmp_path):
    jobs = FakeJobs()
    with open_app(tmp_path, jobs) as client:
        task_id = teach(client)
        assert client.post(f"/api/tasks/{task_id}/rounds").status_code == 202
        assert ask(client, task_id)["answer"].startswith("v0 "), "chat must work during training"
        assert client.post(f"/api/tasks/{task_id}/rounds").status_code == 409

        jobs.state = "complete"
        version = wait_for(client, task_id, "live")
        assert version["scores"]["gain"] == 1
        message = ask(client, task_id)
        assert message["answer"].startswith(f"v{version['id']} ")
        assert message["version_id"] == version["id"]

        url = f"/api/tasks/{task_id}/rollback"
        assert client.post(url, json={"version_id": None}).json() == {"live": None}
        assert ask(client, task_id)["answer"].startswith("v0 ")
        assert client.post(url, json={"version_id": version["id"]}).status_code == 200
        assert ask(client, task_id)["answer"].startswith(f"v{version['id']} ")
        actions = [entry["action"] for entry in client.get("/api/audit").json()]
        assert actions[:3] == ["made_live"] * 3


def test_each_task_keeps_its_own_version(tmp_path):
    jobs = FakeJobs()
    jobs.state = "complete"
    with open_app(tmp_path, jobs) as client:
        taught = teach(client)
        client.post(f"/api/tasks/{taught}/rounds")
        version = wait_for(client, taught, "live")
        other = teach(client, count=0)
        assert ask(client, other)["answer"].startswith("v0 ")
        assert ask(client, taught)["answer"].startswith(f"v{version['id']} ")


@pytest.mark.parametrize(
    ("jobs", "state", "reason"),
    [
        (FakeJobs(candidate=0.0), "rejected", "no clear difference"),
        (FakeJobs(stopped="KL 0.9 is above the limit 0.5"), "failed", "above the limit"),
        (FakeJobs(sha256="wrong"), "failed", "checksum"),
        (FakeJobs(current=[1.0]), "failed", "unexpected error"),
    ],
)
def test_bad_round_changes_nothing_for_the_user(tmp_path, jobs, state, reason):
    jobs.state = "complete"
    with open_app(tmp_path, jobs) as client:
        task_id = teach(client)
        client.post(f"/api/tasks/{task_id}/rounds")
        version = wait_for(client, task_id, "live", "rejected", "failed")
        assert version["state"] == state
        assert reason in version["reason"]
        assert ask(client, task_id)["answer"].startswith("v0 ")
        never_live = client.post(
            f"/api/tasks/{task_id}/rollback", json={"version_id": version["id"]}
        )
        assert never_live.status_code == 409


def test_failed_job_allows_another_round(tmp_path):
    jobs = FakeJobs()
    jobs.state = "error"
    with open_app(tmp_path, jobs) as client:
        task_id = teach(client)
        client.post(f"/api/tasks/{task_id}/rounds")
        assert "failed on Kaggle" in wait_for(client, task_id, "failed")["reason"]
        assert client.post(f"/api/tasks/{task_id}/rounds").status_code == 202


def test_round_survives_a_restart(tmp_path):
    jobs = FakeJobs()
    with open_app(tmp_path, jobs) as client:
        task_id = teach(client)
        client.post(f"/api/tasks/{task_id}/rounds")
        while not client.get(f"/api/tasks/{task_id}/versions").json()[0]["job"]:
            time.sleep(0.02)
    jobs.state = "complete"
    with open_app(tmp_path, jobs) as client:
        wait_for(client, task_id, "live")
    assert len(jobs.submitted) == 1


def test_too_little_feedback_is_explained(tmp_path):
    with open_app(tmp_path, FakeJobs()) as client:
        task_id = teach(client, count=3)
        response = client.post(f"/api/tasks/{task_id}/rounds")
        assert response.status_code == 409
        assert "not enough feedback" in response.json()["detail"]


def test_round_must_beat_what_the_user_gets_today(tmp_path):
    jobs = FakeJobs()
    jobs.state = "complete"
    with open_app(tmp_path, jobs) as client:
        task_id = teach(client)
        for expected in ("v0 ", "v1 "):
            client.post(f"/api/tasks/{task_id}/rounds")
            wait_for(client, task_id, "live")
            kind, data = jobs.submitted[-1]
            assert kind == "teach_round"
            assert len(data["heldout"]) == 5
            assert all(e["current"].startswith(expected) for e in data["heldout"])


def test_corrections_are_shown_until_a_version_has_learned_them(tmp_path):
    jobs = FakeJobs()
    jobs.state = "complete"
    with open_app(tmp_path, jobs) as client:
        task_id = teach(client)
        url = f"/api/tasks/{task_id}"

        def correct(text, rule=None):
            body = {"answer": f"right {text}", "rule": rule}
            client.post(f"/api/messages/{ask(client, task_id, text)['id']}/correction", json=body)

        def prompt():
            return json.loads(ask(client, task_id, "question")["prompt"])

        correct("email 25", "Be brief.")  # pair 26, so it is for training
        heldout = {p["input"] for p in split_pairs(client.get(f"{url}/pairs").json())[1]}
        before = prompt()
        shown = [m["content"] for m in before if m["role"] == "user"][:-1]
        assert shown == ["email 20", "email 21", "email 22", "email 23", "email 25"]
        assert not heldout & set(shown)
        assert before[-2] == {"role": "assistant", "content": "right email 25"}
        assert "Be brief." in before[0]["content"]

        client.post(f"{url}/rounds")
        version = wait_for(client, task_id, "live")
        assert [m["content"] for m in prompt()] == ["Extract the details.", "question"]
        assert client.get(url).json()["learned_rules"] == ["Be brief."]

        correct("email 26", "Use JSON.")
        after = prompt()
        assert [m["content"] for m in after[1:]] == ["email 26", "right email 26", "question"]
        assert "Use JSON." in after[0]["content"] and "Be brief." not in after[0]["content"]

        client.post(f"{url}/rollback", json={"version_id": None})
        assert "Be brief." in prompt()[0]["content"], "the original model has learned nothing"
        client.post(f"{url}/rollback", json={"version_id": version["id"]})
        assert "Be brief." not in prompt()[0]["content"]


def test_very_long_corrections_are_not_shown(tmp_path):
    with open_app(tmp_path, FakeJobs()) as client:
        task_id = teach(client, count=0)
        for text in ("x" * 5000, "short"):
            message = ask(client, task_id, text)
            client.post(f"/api/messages/{message['id']}/correction", json={"answer": "fine"})
        assert client.get(f"/api/tasks/{task_id}").json()["examples_shown"] == 1


def test_a_version_shows_what_changed_and_can_be_exported(tmp_path):
    jobs = FakeJobs(answers=[f"new {i}" for i in range(5)])
    jobs.state = "complete"
    with open_app(tmp_path, jobs) as client:
        task_id = teach(client)
        client.post(f"/api/tasks/{task_id}/rounds")
        version = wait_for(client, task_id, "live")
        example = version["scores"]["examples"][0]
        assert example["input"] == "email 4"
        assert example["wanted"] == "right 4"
        assert example["before"].startswith("v0 ") and example["after"] == "new 0"
        export = client.get(f"/api/versions/{version['id']}/export")
        assert export.content == b"weights"
        assert "teachloop-version-1.gguf" in export.headers["content-disposition"]
        assert client.get("/api/versions/99/export").status_code == 404


def test_teacher_examples_need_a_human_check_before_training(tmp_path):
    written = [{"input": f"new {i}", "chosen": "good", "rejected": "bad"} for i in range(15)]
    jobs = FakeJobs(pairs=written)
    jobs.state = "complete"
    with open_app(tmp_path, jobs) as client:
        task_id = teach(client, count=0)
        url = f"/api/tasks/{task_id}"
        assert client.post(f"{url}/expansions").status_code == 409
        task_id = teach(client, count=10)
        url = f"/api/tasks/{task_id}"
        assert client.post(f"{url}/expansions").status_code == 202
        deadline = time.monotonic() + 10
        while client.get(f"{url}/expansions").json()[0]["state"] == "running":
            assert time.monotonic() < deadline
            time.sleep(0.02)

        kind, data = jobs.submitted[0]
        heldout = {p["input"] for p in split_pairs(client.get(f"{url}/pairs").json())[1]}
        assert kind == "expand_examples"
        assert heldout and not heldout & {p["input"] for p in data["corrections"]}

        pending = client.get(f"{url}/pairs", params={"status": "pending"}).json()
        assert len(pending) == 15 and {p["source"] for p in pending} == {"teacher"}
        for number, example in enumerate(pending[:10]):
            refused = client.post(f"{url}/pairs/approve-rest")
            assert refused.status_code == 409 and f"review {10 - number} more" in refused.text
            status = "rejected" if number == 0 else "approved"
            client.patch(f"/api/pairs/{example['id']}", json={"status": status})
        assert client.post(f"{url}/pairs/approve-rest").json() == {"approved": 5}
        assert len(client.get(f"{url}/pairs", params={"status": "rejected"}).json()) == 1


def pair(id, source="human", input=None):
    return {"id": id, "source": source, "input": input or f"input {id}"}


def test_split_is_stable_and_never_overlaps():
    pairs = [pair(i) for i in range(1, 31)] + [pair(35, "teacher"), pair(36, input="input 5")]
    train, heldout = split_pairs(pairs)
    assert [p["id"] for p in heldout] == [5, 10, 15, 20, 25, 30]
    assert 35 in {p["id"] for p in train}
    assert not {p["input"] for p in train} & {p["input"] for p in heldout}
    earlier_train, _ = split_pairs(pairs[:12])
    assert {p["id"] for p in earlier_train} <= {p["id"] for p in train}


def fake_kaggle(tmp_path, body):
    binary = tmp_path / "kaggle"
    binary.write_text(f"#!/bin/sh\n{body}\n")
    binary.chmod(0o755)
    return KaggleJobs("someone", binary=str(binary))


@pytest.mark.parametrize(
    ("status", "expected"),
    [
        ("KernelWorkerStatus.QUEUED", "running"),
        ("KernelWorkerStatus.RUNNING", "running"),
        ("KernelWorkerStatus.COMPLETE", "complete"),
        ("KernelWorkerStatus.ERROR", "error"),
        ("KernelWorkerStatus.CANCEL_ACKNOWLEDGED", "error"),
    ],
)
async def test_kaggle_status_is_understood(tmp_path, status, expected):
    jobs = fake_kaggle(tmp_path, f"echo 'a/b has status \"{status}\"'")
    assert await jobs.status("a/b") == expected


async def test_kaggle_refusal_is_reported(tmp_path):
    jobs = fake_kaggle(tmp_path, "echo 'Kernel push error: GPU quota exceeded'")
    with pytest.raises(JobError, match="quota exceeded"):
        await jobs.submit("teach_round", "round-1", {"a": 1}, tmp_path / "job")


@pytest.mark.parametrize("code", [0, 1])
async def test_a_round_waits_for_a_free_gpu(tmp_path, code):
    busy = "Kernel push error: Maximum batch GPU session count of 2 reached."
    jobs = fake_kaggle(
        tmp_path,
        f"""echo x >> {tmp_path}/tries
if [ $(wc -l < {tmp_path}/tries) -lt 3 ]; then echo '{busy}'; exit {code}; fi
echo 'Kernel version 1 successfully pushed.'""",
    )
    jobs._retry_seconds = 0.01
    job = await jobs.submit("teach_round", "round-1", {"a": 1}, tmp_path / "job")
    assert job == "someone/teachloop-round-1"
    assert len((tmp_path / "tries").read_text().split()) == 3
