"""SQLite storage for tasks, answers, feedback, versions and the audit log."""

import json
import sqlite3
from collections.abc import Iterator
from contextlib import contextmanager
from pathlib import Path
from typing import Literal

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
        ('training', 'failed', 'rejected', 'ready', 'live', 'retired')),
    job TEXT,
    adapter_path TEXT,
    sha256 TEXT,
    scores TEXT,
    reason TEXT,
    -- The newest rule and pair this version was trained with.
    rules_upto INTEGER NOT NULL DEFAULT 0,
    pairs_upto INTEGER NOT NULL DEFAULT 0,
    created_at TEXT NOT NULL DEFAULT (datetime('now'))
);
CREATE UNIQUE INDEX IF NOT EXISTS one_live_version ON version (task_id) WHERE state = 'live';
CREATE UNIQUE INDEX IF NOT EXISTS one_round_at_a_time ON version (state) WHERE state = 'training';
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
    rule TEXT,
    created_at TEXT NOT NULL DEFAULT (datetime('now'))
);
CREATE TABLE IF NOT EXISTS expansion (
    id INTEGER PRIMARY KEY,
    task_id INTEGER NOT NULL REFERENCES task(id),
    state TEXT NOT NULL CHECK (state IN ('running', 'done', 'failed')),
    job TEXT,
    reason TEXT,
    created_at TEXT NOT NULL DEFAULT (datetime('now'))
);
CREATE UNIQUE INDEX IF NOT EXISTS one_expansion_at_a_time
    ON expansion (state) WHERE state = 'running';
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


MIN_REVIEWED = 10


class NotFound(LookupError):
    pass


class Store:
    def __init__(self, path: Path):
        self._path = path
        path.parent.mkdir(parents=True, exist_ok=True)
        with self._connect() as db:
            db.execute("PRAGMA journal_mode = WAL")
            db.executescript(SCHEMA)
            # Databases made before rules were kept with their correction.
            if "rule" not in {row["name"] for row in db.execute("PRAGMA table_info(pair)")}:
                db.execute("ALTER TABLE pair ADD COLUMN rule TEXT")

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

    def rules(self, task_id: int) -> list[dict]:
        with self._connect() as db:
            rows = db.execute("SELECT id, text FROM rule WHERE task_id = ? ORDER BY id", (task_id,))
            return [dict(row) for row in rows]

    def tasks(self) -> list[dict]:
        with self._connect() as db:
            ids = [row["id"] for row in db.execute("SELECT id FROM task ORDER BY id DESC")]
        return [self.task(id) for id in ids]

    def remove_rule(self, task_id: int, text: str) -> None:
        with self._connect() as db:
            removed = db.execute(
                "DELETE FROM rule WHERE task_id = ? AND text = ?", (task_id, text)
            ).rowcount
            if not removed:
                raise NotFound("this task has no such rule")
            self._audit(db, "rule_removed", task_id=task_id, rule=text)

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
                "SELECT message.*, pair.chosen AS correction, pair.rule AS rule FROM message"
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
                "INSERT INTO pair"
                " (task_id, message_id, input, chosen, rejected, source, status, rule)"
                " VALUES (?, ?, ?, ?, ?, 'human', 'approved', ?)"
                " ON CONFLICT (message_id) DO UPDATE SET chosen = excluded.chosen,"
                " rule = COALESCE(excluded.rule, rule)",
                (
                    message["task_id"],
                    message_id,
                    message["input"],
                    corrected,
                    message["answer"],
                    rule,
                ),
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

    def review_pair(self, id: int, status: str, chosen: str | None = None) -> dict:
        """Approve or reject an example. An approved one can be improved first."""
        with self._connect() as db:
            pair = self._one(db, "pair", id)
            if chosen is not None and chosen == pair["rejected"]:
                raise ValueError("the new answer is the same as the model's wrong one")
            db.execute(
                "UPDATE pair SET status = ?, chosen = COALESCE(?, chosen) WHERE id = ?",
                (status, chosen, id),
            )
            edited = chosen is not None and chosen != pair["chosen"]
            self._audit(db, f"pair_{status}", pair_id=id, edited=edited)
            return self._one(db, "pair", id)

    def approve_rest(self, task_id: int) -> int:
        """Approve the remaining teacher examples, once a person has checked a sample."""
        with self._connect() as db:
            self._one(db, "task", task_id)
            counts = db.execute(
                "SELECT COALESCE(SUM(status = 'pending'), 0) AS pending,"
                " COALESCE(SUM(status != 'pending'), 0) AS reviewed"
                " FROM pair WHERE task_id = ? AND source = 'teacher'",
                (task_id,),
            ).fetchone()
            if counts["reviewed"] < MIN_REVIEWED:
                raise ValueError(
                    f"review {MIN_REVIEWED - counts['reviewed']} more examples before"
                    " approving the rest"
                )
            db.execute(
                "UPDATE pair SET status = 'approved'"
                " WHERE task_id = ? AND source = 'teacher' AND status = 'pending'",
                (task_id,),
            )
            self._audit(db, "approved_rest", task_id=task_id, count=counts["pending"])
            return counts["pending"]

    def start_expansion(self, task_id: int) -> dict:
        with self._connect() as db:
            self._one(db, "task", task_id)
            try:
                id = db.execute(
                    "INSERT INTO expansion (task_id, state) VALUES (?, 'running')", (task_id,)
                ).lastrowid
            except sqlite3.IntegrityError as error:
                raise ValueError("the teacher is already writing examples") from error
            self._audit(db, "expansion_started", task_id=task_id, expansion_id=id)
            return self._one(db, "expansion", id)

    def expansions(self, task_id: int | None = None, state: str | None = None) -> list[dict]:
        with self._connect() as db:
            rows = db.execute(
                "SELECT * FROM expansion WHERE (? IS NULL OR task_id = ?)"
                " AND (? IS NULL OR state = ?) ORDER BY id DESC",
                (task_id, task_id, state, state),
            )
            return [dict(row) for row in rows]

    def expansion(self, id: int) -> dict:
        with self._connect() as db:
            return self._one(db, "expansion", id)

    def finish_expansion(self, id: int, pairs: list[dict]) -> None:
        """Save the teacher's examples. They wait for review before any training."""
        with self._connect() as db:
            task_id = self._one(db, "expansion", id)["task_id"]
            db.executemany(
                "INSERT INTO pair (task_id, input, chosen, rejected, source, status)"
                " VALUES (?, ?, ?, ?, 'teacher', 'pending')",
                [(task_id, p["input"], p["chosen"], p["rejected"]) for p in pairs],
            )
            reason = f"{len(pairs)} examples to review"
            db.execute("UPDATE expansion SET state='done', reason=? WHERE id = ?", (reason, id))
            self._audit(db, "expansion_done", expansion_id=id, count=len(pairs))

    def fail_expansion(self, id: int, reason: str) -> None:
        with self._connect() as db:
            db.execute("UPDATE expansion SET state='failed', reason=? WHERE id = ?", (reason, id))
            self._audit(db, "expansion_failed", expansion_id=id, reason=reason)

    def start_version(self, task_id: int) -> dict:
        """Record a new round. Only one can train at a time."""
        with self._connect() as db:
            self._one(db, "task", task_id)
            try:
                id = db.execute(
                    "INSERT INTO version (task_id, state, rules_upto, pairs_upto)"
                    " VALUES (:task, 'training',"
                    " (SELECT COALESCE(MAX(id), 0) FROM rule WHERE task_id = :task),"
                    " (SELECT COALESCE(MAX(id), 0) FROM pair WHERE task_id = :task))",
                    {"task": task_id},
                ).lastrowid
            except sqlite3.IntegrityError as error:
                raise ValueError("a round is already training") from error
            self._audit(db, "round_started", task_id=task_id, version_id=id)
            return self._version(db, id)

    def _version(self, db: sqlite3.Connection, id: int) -> dict:
        row = self._one(db, "version", id)
        return row | {"scores": json.loads(row["scores"]) if row["scores"] else None}

    def version(self, id: int) -> dict:
        with self._connect() as db:
            return self._version(db, id)

    def versions(self, task_id: int | None = None, state: str | None = None) -> list[dict]:
        with self._connect() as db:
            rows = db.execute(
                "SELECT id FROM version WHERE (? IS NULL OR task_id = ?)"
                " AND (? IS NULL OR state = ?) ORDER BY id DESC",
                (task_id, task_id, state, state),
            ).fetchall()
            return [self._version(db, row["id"]) for row in rows]

    def live_version(self, task_id: int) -> dict | None:
        return next(iter(self.versions(task_id, "live")), None)

    def set_job(self, table: Literal["version", "expansion"], id: int, job: str) -> None:
        with self._connect() as db:
            db.execute(f"UPDATE {table} SET job = ? WHERE id = ?", (job, id))

    def finish_version(
        self,
        id: int,
        state: str,
        reason: str,
        scores: dict | None = None,
        adapter_path: str | None = None,
        sha256: str | None = None,
    ) -> None:
        with self._connect() as db:
            db.execute(
                "UPDATE version SET state = ?, reason = ?, scores = COALESCE(?, scores),"
                " adapter_path = COALESCE(?, adapter_path), sha256 = COALESCE(?, sha256)"
                " WHERE id = ?",
                (state, reason, json.dumps(scores) if scores else None, adapter_path, sha256, id),
            )
            self._audit(db, f"version_{state}", version_id=id, reason=reason)

    def make_live(self, task_id: int, version_id: int | None, reason: str) -> None:
        """Point a task at a version. None means the original model."""
        with self._connect() as db:
            db.execute(
                "UPDATE version SET state = 'retired' WHERE task_id = ? AND state = 'live'",
                (task_id,),
            )
            if version_id is not None:
                db.execute("UPDATE version SET state = 'live' WHERE id = ?", (version_id,))
            self._audit(db, "made_live", task_id=task_id, version_id=version_id, reason=reason)

    def audit_log(self, limit: int = 200) -> list[dict]:
        with self._connect() as db:
            rows = db.execute("SELECT * FROM audit_log ORDER BY id DESC LIMIT ?", (limit,))
            return [dict(row) | {"details": json.loads(row["details"])} for row in rows]
