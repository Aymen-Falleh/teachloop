"""SQLite storage for tasks, answers, feedback, versions and the audit log."""

import json
import sqlite3
from collections.abc import Iterator
from contextlib import contextmanager
from pathlib import Path

SCHEMA = """
CREATE TABLE IF NOT EXISTS task (
    id INTEGER PRIMARY KEY,
    title TEXT NOT NULL,
    instruction TEXT NOT NULL,
    created_at TEXT NOT NULL DEFAULT (datetime('now'))
);
CREATE TABLE IF NOT EXISTS rule (
    id INTEGER PRIMARY KEY,
    task_id INTEGER NOT NULL REFERENCES task(id),
    text TEXT NOT NULL,
    UNIQUE (task_id, text)
);
CREATE TABLE IF NOT EXISTS version (
    id INTEGER PRIMARY KEY,
    task_id INTEGER NOT NULL REFERENCES task(id),
    state TEXT NOT NULL CHECK (state IN
        ('training', 'evaluating', 'failed', 'rejected', 'ready', 'live', 'retired')),
    adapter_path TEXT,
    sha256 TEXT,
    scores TEXT,
    reason TEXT,
    created_at TEXT NOT NULL DEFAULT (datetime('now'))
);
CREATE UNIQUE INDEX IF NOT EXISTS one_live_version ON version (state) WHERE state = 'live';
CREATE TABLE IF NOT EXISTS message (
    id INTEGER PRIMARY KEY,
    task_id INTEGER NOT NULL REFERENCES task(id),
    version_id INTEGER REFERENCES version(id),
    prompt TEXT NOT NULL,
    input TEXT NOT NULL,
    answer TEXT NOT NULL,
    created_at TEXT NOT NULL DEFAULT (datetime('now'))
);
CREATE TABLE IF NOT EXISTS pair (
    id INTEGER PRIMARY KEY,
    task_id INTEGER NOT NULL REFERENCES task(id),
    message_id INTEGER UNIQUE REFERENCES message(id),
    input TEXT NOT NULL,
    chosen TEXT NOT NULL,
    rejected TEXT NOT NULL,
    source TEXT NOT NULL CHECK (source IN ('human', 'simulated', 'teacher')),
    status TEXT NOT NULL CHECK (status IN ('pending', 'approved', 'rejected')),
    created_at TEXT NOT NULL DEFAULT (datetime('now'))
);
CREATE TABLE IF NOT EXISTS audit_log (
    id INTEGER PRIMARY KEY,
    action TEXT NOT NULL,
    details TEXT NOT NULL,
    created_at TEXT NOT NULL DEFAULT (datetime('now'))
);
CREATE TRIGGER IF NOT EXISTS audit_no_update BEFORE UPDATE ON audit_log
BEGIN SELECT RAISE(ABORT, 'the audit log cannot be changed'); END;
CREATE TRIGGER IF NOT EXISTS audit_no_delete BEFORE DELETE ON audit_log
BEGIN SELECT RAISE(ABORT, 'the audit log cannot be changed'); END;
"""


class NotFound(LookupError):
    pass


class Store:
    def __init__(self, path: Path):
        self._path = path
        path.parent.mkdir(parents=True, exist_ok=True)
        with self._connect() as db:
            db.execute("PRAGMA journal_mode = WAL")
            db.executescript(SCHEMA)

    @contextmanager
    def _connect(self) -> Iterator[sqlite3.Connection]:
        """One transaction: saved on success, undone on any error."""
        db = sqlite3.connect(self._path)
        db.row_factory = sqlite3.Row
        db.execute("PRAGMA foreign_keys = ON")
        try:
            with db:
                yield db
        finally:
            db.close()

    @staticmethod
    def _one(db: sqlite3.Connection, table: str, id: int) -> dict:
        row = db.execute(f"SELECT * FROM {table} WHERE id = ?", (id,)).fetchone()
        if row is None:
            raise NotFound(f"{table} {id} does not exist")
        return dict(row)

    @staticmethod
    def _audit(db: sqlite3.Connection, action: str, **details) -> None:
        db.execute(
            "INSERT INTO audit_log (action, details) VALUES (?, ?)", (action, json.dumps(details))
        )

    def create_task(self, title: str, instruction: str) -> dict:
        with self._connect() as db:
            id = db.execute(
                "INSERT INTO task (title, instruction) VALUES (?, ?)", (title, instruction)
            ).lastrowid
            self._audit(db, "task_created", task_id=id)
        return self.task(id)

    def task(self, id: int) -> dict:
        with self._connect() as db:
            task = self._one(db, "task", id)
            rules = db.execute("SELECT text FROM rule WHERE task_id = ? ORDER BY id", (id,))
            return task | {"rules": [row["text"] for row in rules]}

    def tasks(self) -> list[dict]:
        with self._connect() as db:
            ids = [row["id"] for row in db.execute("SELECT id FROM task ORDER BY id DESC")]
        return [self.task(id) for id in ids]

    def add_message(
        self, task_id: int, version_id: int | None, prompt: list[dict], input: str, answer: str
    ) -> dict:
        with self._connect() as db:
            id = db.execute(
                "INSERT INTO message (task_id, version_id, prompt, input, answer)"
                " VALUES (?, ?, ?, ?, ?)",
                (task_id, version_id, json.dumps(prompt), input, answer),
            ).lastrowid
            return self._one(db, "message", id)

    def messages(self, task_id: int, limit: int = 100) -> list[dict]:
        with self._connect() as db:
            rows = db.execute(
                "SELECT message.*, pair.chosen AS correction FROM message"
                " LEFT JOIN pair ON pair.message_id = message.id"
                " WHERE message.task_id = ? ORDER BY message.id DESC LIMIT ?",
                (task_id, limit),
            ).fetchall()
        return [dict(row) for row in reversed(rows)]

    def correct(self, message_id: int, corrected: str, rule: str | None) -> dict:
        """Save a correction as a pair, and its rule so it applies immediately."""
        with self._connect() as db:
            message = self._one(db, "message", message_id)
            if corrected == message["answer"]:
                raise ValueError("the correction is the same as the answer")
            db.execute(
                "INSERT INTO pair (task_id, message_id, input, chosen, rejected, source, status)"
                " VALUES (?, ?, ?, ?, ?, 'human', 'approved')"
                " ON CONFLICT (message_id) DO UPDATE SET chosen = excluded.chosen",
                (message["task_id"], message_id, message["input"], corrected, message["answer"]),
            )
            if rule:
                db.execute(
                    "INSERT OR IGNORE INTO rule (task_id, text) VALUES (?, ?)",
                    (message["task_id"], rule),
                )
            pair = db.execute("SELECT * FROM pair WHERE message_id = ?", (message_id,)).fetchone()
            self._audit(db, "corrected", pair_id=pair["id"], rule=rule)
            return dict(pair)

    def pairs(self, task_id: int, status: str | None = None) -> list[dict]:
        with self._connect() as db:
            rows = db.execute(
                "SELECT * FROM pair WHERE task_id = ? AND (? IS NULL OR status = ?) ORDER BY id",
                (task_id, status, status),
            )
            return [dict(row) for row in rows]

    def review_pair(self, id: int, status: str) -> dict:
        with self._connect() as db:
            self._one(db, "pair", id)
            db.execute("UPDATE pair SET status = ? WHERE id = ?", (status, id))
            self._audit(db, f"pair_{status}", pair_id=id)
            return self._one(db, "pair", id)

    def audit_log(self, limit: int = 200) -> list[dict]:
        with self._connect() as db:
            rows = db.execute("SELECT * FROM audit_log ORDER BY id DESC LIMIT ?", (limit,))
            return [dict(row) | {"details": json.loads(row["details"])} for row in rows]
