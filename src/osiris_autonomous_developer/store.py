"""Durable task state and append-only audit log (SQLite, stdlib only)."""
from __future__ import annotations

import hashlib
import json
import sqlite3
import time
from pathlib import Path
from typing import Any


class StateStore:
    def __init__(self, database: str | Path):
        self.database = str(database)
        Path(self.database).parent.mkdir(parents=True, exist_ok=True)
        self._initialize()

    def _connect(self) -> sqlite3.Connection:
        db = sqlite3.connect(self.database, timeout=10)
        db.row_factory = sqlite3.Row
        db.execute("PRAGMA foreign_keys=ON")
        db.execute("PRAGMA journal_mode=WAL")
        return db

    def _initialize(self) -> None:
        with self._connect() as db:
            db.executescript("""
                CREATE TABLE IF NOT EXISTS tasks (
                    task_id TEXT PRIMARY KEY,
                    title TEXT NOT NULL,
                    status TEXT NOT NULL CHECK(status IN
                      ('queued','in_progress','blocked','completed','cancelled')),
                    created_at REAL NOT NULL,
                    updated_at REAL NOT NULL,
                    details_json TEXT NOT NULL DEFAULT '{}'
                );
                CREATE TABLE IF NOT EXISTS audit_events (
                    sequence INTEGER PRIMARY KEY AUTOINCREMENT,
                    timestamp REAL NOT NULL,
                    event_type TEXT NOT NULL,
                    payload_json TEXT NOT NULL,
                    previous_hash TEXT NOT NULL,
                    event_hash TEXT NOT NULL UNIQUE
                );
                CREATE TABLE IF NOT EXISTS runtime_control (
                    key TEXT PRIMARY KEY,
                    value TEXT NOT NULL
                );
                INSERT OR IGNORE INTO runtime_control(key, value)
                    VALUES ('kill_switch', 'disabled');
            """)

    def add_task(self, task_id: str, title: str, details: dict[str, Any] | None = None) -> None:
        if not task_id.strip() or not title.strip():
            raise ValueError("task_id and title are required")
        now = time.time()
        payload = {"task_id": task_id, "title": title}
        with self._connect() as db:
            db.execute(
                "INSERT INTO tasks(task_id,title,status,created_at,updated_at,details_json) "
                "VALUES(?,?,?,?,?,?)",
                (task_id, title, "queued", now, now,
                 json.dumps(details or {}, sort_keys=True)),
            )
            self._append_event(db, "task_queued", payload)

    def next_queued_task(self) -> dict[str, Any] | None:
        with self._connect() as db:
            row = db.execute(
                "SELECT * FROM tasks WHERE status='queued' ORDER BY created_at, task_id LIMIT 1"
            ).fetchone()
            return dict(row) if row else None

    def set_task_status(self, task_id: str, status: str, note: str = "") -> None:
        allowed = {"queued", "in_progress", "blocked", "completed", "cancelled"}
        if status not in allowed:
            raise ValueError("unsupported task status")
        now = time.time()
        with self._connect() as db:
            cur = db.execute(
                "UPDATE tasks SET status=?, updated_at=? WHERE task_id=?",
                (status, now, task_id),
            )
            if cur.rowcount != 1:
                raise KeyError(task_id)
            self._append_event(db, "task_status_changed",
                               {"task_id": task_id, "status": status, "note": note})

    def is_enabled(self) -> bool:
        with self._connect() as db:
            row = db.execute(
                "SELECT value FROM runtime_control WHERE key='kill_switch'"
            ).fetchone()
            return bool(row and row["value"] == "enabled")

    def set_enabled(self, enabled: bool) -> None:
        value = "enabled" if enabled else "disabled"
        with self._connect() as db:
            db.execute(
                "INSERT INTO runtime_control(key,value) VALUES('kill_switch',?) "
                "ON CONFLICT(key) DO UPDATE SET value=excluded.value",
                (value,),
            )
            self._append_event(db, "runtime_control_changed", {"kill_switch": value})

    def audit_events(self) -> list[dict[str, Any]]:
        with self._connect() as db:
            return [dict(row) for row in db.execute(
                "SELECT * FROM audit_events ORDER BY sequence"
            )]

    def verify_audit_chain(self) -> bool:
        """Recompute every event hash and verify the previous-hash links."""
        previous_hash = "GENESIS"
        for event in self.audit_events():
            if event["previous_hash"] != previous_hash:
                return False
            material = (
                f'{event["timestamp"]}|{event["event_type"]}|'
                f'{event["payload_json"]}|{previous_hash}'
            )
            expected = hashlib.sha256(material.encode("utf-8")).hexdigest()
            if event["event_hash"] != expected:
                return False
            previous_hash = event["event_hash"]
        return True

    @staticmethod
    def _append_event(db: sqlite3.Connection, event_type: str,
                      payload: dict[str, Any]) -> None:
        previous = db.execute(
            "SELECT event_hash FROM audit_events ORDER BY sequence DESC LIMIT 1"
        ).fetchone()
        previous_hash = previous["event_hash"] if previous else "GENESIS"
        timestamp = time.time()
        payload_json = json.dumps(payload, sort_keys=True, separators=(",", ":"))
        material = f"{timestamp}|{event_type}|{payload_json}|{previous_hash}"
        event_hash = hashlib.sha256(material.encode("utf-8")).hexdigest()
        db.execute(
            "INSERT INTO audit_events(timestamp,event_type,payload_json,previous_hash,event_hash) "
            "VALUES(?,?,?,?,?)",
            (timestamp, event_type, payload_json, previous_hash, event_hash),
        )
