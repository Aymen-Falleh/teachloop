import json
import sqlite3
import subprocess
import sys

import pytest
from fastapi.testclient import TestClient

from backend.app import create_app
from backend.rounds import Rounds
from backend.serving import Router
from backend.store import Store
from tests.test_serving import fake_command


@pytest.fixture
def store(tmp_path):
    return Store(tmp_path / "test.db")


@pytest.fixture
def client(store, tmp_path):
    router = Router(fake_command())
    rounds = Rounds(store, router, jobs=None, folder=tmp_path)
    with TestClient(create_app(store, router, rounds), base_url="http://127.0.0.1") as client:
        yield client


@pytest.fixture
def task(client):
    body = {"title": "Emails", "instruction": "Extract the details."}
    return client.post("/api/tasks", json=body).json()


def chat(client, task, text) -> list[tuple[str, dict]]:
    response = client.post(f"/api/tasks/{task['id']}/messages", json={"text": text})
    assert response.status_code == 200
    blocks = [block.split("\n") for block in response.text.strip().split("\n\n")]
    return [(b[0].removeprefix("event: "), json.loads(b[1].removeprefix("data: "))) for b in blocks]


def test_chat_streams_and_saves_the_answer(client, task):
    events = chat(client, task, "hello")
    assert "".join(data["text"] for name, data in events if name == "token") == "v0 rules=0 hello"
    assert events[-1][0] == "done"
    saved = client.get(f"/api/tasks/{task['id']}/messages").json()
    assert [m["answer"] for m in saved] == ["v0 rules=0 hello"]


def test_correction_becomes_a_pair_and_its_rule_applies_immediately(client, task):
    message = chat(client, task, "hello")[-1][1]["message"]
    body = {"answer": "better", "rule": "Be brief."}
    pair = client.post(f"/api/messages/{message['id']}/correction", json=body).json()
    assert (pair["chosen"], pair["rejected"]) == ("better", "v0 rules=0 hello")
    assert (pair["source"], pair["status"]) == ("human", "approved")
    assert chat(client, task, "again")[-1][1]["message"]["answer"] == "v0 rules=1 again"


def test_correcting_twice_replaces_the_first_correction(client, task):
    message = chat(client, task, "hello")[-1][1]["message"]
    for answer in ("first", "second"):
        client.post(f"/api/messages/{message['id']}/correction", json={"answer": answer})
    pairs = client.get(f"/api/tasks/{task['id']}/pairs").json()
    assert [pair["chosen"] for pair in pairs] == ["second"]


def test_unchanged_correction_is_refused(client, task):
    message = chat(client, task, "hello")[-1][1]["message"]
    response = client.post(
        f"/api/messages/{message['id']}/correction", json={"answer": message["answer"]}
    )
    assert response.status_code == 422


def test_half_an_answer_is_reported_and_never_saved(client, task):
    events = chat(client, task, "crash")
    assert events[-1][0] == "error"
    assert client.get(f"/api/tasks/{task['id']}/messages").json() == []


def test_pairs_can_be_rejected_in_review(client, task):
    message = chat(client, task, "hello")[-1][1]["message"]
    pair = client.post(
        f"/api/messages/{message['id']}/correction", json={"answer": "better"}
    ).json()
    client.patch(f"/api/pairs/{pair['id']}", json={"status": "rejected"})
    url = f"/api/tasks/{task['id']}/pairs"
    assert client.get(url, params={"status": "approved"}).json() == []
    assert len(client.get(url, params={"status": "rejected"}).json()) == 1


@pytest.mark.parametrize(
    "body", [{"text": ""}, {"text": "  "}, {"text": "a" * 8001}, {}, {"text": "a", "extra": 1}]
)
def test_bad_chat_input_is_refused(client, task, body):
    assert client.post(f"/api/tasks/{task['id']}/messages", json=body).status_code == 422


def test_missing_things_return_404(client):
    assert client.get("/api/tasks/99").status_code == 404
    assert client.post("/api/tasks/99/messages", json={"text": "a"}).status_code == 404
    assert client.post("/api/messages/99/correction", json={"answer": "a"}).status_code == 404
    assert client.patch("/api/pairs/99", json={"status": "approved"}).status_code == 404


def test_other_websites_cannot_send_commands(client):
    headers = {"sec-fetch-site": "cross-site"}
    body = {"title": "a", "instruction": "b"}
    assert client.post("/api/tasks", json=body, headers=headers).status_code == 403
    assert client.get("/api/tasks").json() == []


@pytest.mark.parametrize(
    ("host", "status"),
    [("127.0.0.1:8000", 200), ("localhost:5173", 200), ("evil.example", 400), ("", 400)],
)
def test_a_website_cannot_pose_as_this_computer(client, host, status):
    headers = {"host": host, "sec-fetch-site": "same-origin"}
    assert client.get("/api/tasks", headers=headers).status_code == status


def test_audit_log_records_actions_and_cannot_be_changed(client, store, task):
    assert client.get("/api/audit").json()[0]["action"] == "task_created"
    for statement in ("DELETE FROM audit_log", "UPDATE audit_log SET action = 'x'"):
        with (
            pytest.raises(sqlite3.IntegrityError, match="cannot be changed"),
            store._connect() as db,
        ):
            db.execute(statement)


def test_app_does_not_need_pytorch():
    code = "import sys, backend.main; sys.exit('torch' in sys.modules)"
    assert subprocess.run([sys.executable, "-c", code]).returncode == 0


def test_rule_can_be_removed(client, task):
    message = chat(client, task, "hello")[-1][1]["message"]
    body = {"answer": "better", "rule": "Be brief."}
    client.post(f"/api/messages/{message['id']}/correction", json=body)
    url = f"/api/tasks/{task['id']}/rules/remove"
    assert client.post(url, json={"text": "Be brief."}).json()["rules"] == []
    assert client.post(url, json={"text": "Be brief."}).status_code == 404


def test_readiness_counts_training_and_test_examples(client, task):
    for number in range(6):
        message = chat(client, task, f"email {number}")[-1][1]["message"]
        client.post(f"/api/messages/{message['id']}/correction", json={"answer": "better"})
    result = client.get(f"/api/tasks/{task['id']}/readiness").json()
    assert (result["corrections"], result["train"], result["heldout"]) == (6, 5, 1)
    assert result["pending"] == 0
    assert client.get("/api/tasks/99/readiness").status_code == 404


def test_a_rule_stays_with_its_correction(client, task):
    message = chat(client, task, "hello")[-1][1]["message"]
    url = f"/api/messages/{message['id']}/correction"
    client.post(url, json={"answer": "better", "rule": "Be brief."})
    client.post(url, json={"answer": "even better"})
    saved = client.get(f"/api/tasks/{task['id']}/messages").json()[0]
    assert (saved["correction"], saved["rule"]) == ("even better", "Be brief.")


def test_an_example_can_be_improved_while_approving_it(client, task):
    message = chat(client, task, "hello")[-1][1]["message"]
    pair = client.post(
        f"/api/messages/{message['id']}/correction", json={"answer": "better"}
    ).json()
    url = f"/api/pairs/{pair['id']}"
    changed = client.patch(url, json={"status": "approved", "chosen": "best"}).json()
    assert (changed["status"], changed["chosen"]) == ("approved", "best")
    wrong = {"status": "approved", "chosen": pair["rejected"]}
    assert client.patch(url, json=wrong).status_code == 422


def test_older_databases_still_open(tmp_path):
    path = tmp_path / "old.db"
    Store(path)
    with sqlite3.connect(path) as db:
        db.execute("ALTER TABLE pair DROP COLUMN rule")
    store = Store(path)
    task = store.create_task("a", "b")
    message = store.add_message(task["id"], None, [], "in", "out")
    assert store.correct(message["id"], "better", "Be brief.")["rule"] == "Be brief."
