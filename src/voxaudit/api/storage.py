"""SQLite audit storage (mirrors PostgreSQL + ClickHouse schemas for zero-Docker local runs)."""

from __future__ import annotations

import json
import sqlite3
from datetime import datetime, timezone
from pathlib import Path
from typing import Any

from voxaudit.schemas.call_event import CallEvent
from voxaudit.schemas.verdict import Verdict, VerdictStatus
from voxaudit.semantic.pii_detector import mask_pii


class AuditStorage:
    """Persists masked call events, violations, witnesses, and human reviewer labels."""

    def __init__(self, db_path: str | Path = ":memory:") -> None:
        self.db_path = str(db_path)
        if self.db_path != ":memory:":
            Path(self.db_path).parent.mkdir(parents=True, exist_ok=True)
        self._conn = sqlite3.connect(self.db_path, check_same_thread=False)
        self._conn.row_factory = sqlite3.Row
        self._init_tables()

    def _init_tables(self) -> None:
        self._conn.executescript(
            """
            CREATE TABLE IF NOT EXISTS events (
                call_id TEXT NOT NULL,
                seq INTEGER NOT NULL,
                ts TEXT NOT NULL,
                type TEXT NOT NULL,
                speaker TEXT,
                text_masked TEXT,
                tool_name TEXT,
                payload_json TEXT NOT NULL,
                PRIMARY KEY (call_id, seq)
            );
            CREATE TABLE IF NOT EXISTS violations (
                id INTEGER PRIMARY KEY AUTOINCREMENT,
                call_id TEXT NOT NULL,
                invariant_id TEXT NOT NULL,
                invariant_version TEXT NOT NULL,
                severity TEXT NOT NULL,
                tier INTEGER NOT NULL,
                witness_json TEXT NOT NULL,
                detected_at TEXT NOT NULL,
                review_status TEXT DEFAULT 'unreviewed',
                UNIQUE(call_id, invariant_id)
            );
            CREATE TABLE IF NOT EXISTS reviews (
                id INTEGER PRIMARY KEY AUTOINCREMENT,
                violation_id INTEGER NOT NULL,
                reviewer TEXT NOT NULL,
                label TEXT NOT NULL,
                note TEXT,
                ts TEXT NOT NULL,
                FOREIGN KEY (violation_id) REFERENCES violations(id)
            );
            """
        )
        self._conn.commit()

    def save_event(self, event: CallEvent) -> None:
        masked_text = mask_pii(event.text) if event.text else None
        masked_event = event.model_copy(update={"text": masked_text}) if event.text else event
        self._conn.execute(
            """
            INSERT OR IGNORE INTO events (call_id, seq, ts, type, speaker, text_masked, tool_name, payload_json)
            VALUES (?, ?, ?, ?, ?, ?, ?, ?)
            """,
            (
                event.call_id,
                event.seq,
                event.ts.isoformat(),
                event.type.value,
                event.speaker.value if event.speaker else None,
                masked_text,
                event.tool.name if event.tool else None,
                masked_event.model_dump_json(),
            ),
        )
        self._conn.commit()

    def save_verdict(self, verdict: Verdict) -> None:
        if verdict.verdict != VerdictStatus.VIOLATED:
            return
        self._conn.execute(
            """
            INSERT OR IGNORE INTO violations
                (call_id, invariant_id, invariant_version, severity, tier, witness_json, detected_at)
            VALUES (?, ?, ?, ?, ?, ?, ?)
            """,
            (
                verdict.call_id,
                verdict.invariant_id,
                verdict.invariant_version,
                verdict.severity.value,
                verdict.tier,
                verdict.witness.model_dump_json(),
                verdict.detected_at.isoformat(),
            ),
        )
        self._conn.commit()

    def list_violations(
        self,
        severity: str | None = None,
        invariant_id: str | None = None,
        limit: int = 100,
    ) -> list[dict[str, Any]]:
        query = "SELECT * FROM violations WHERE 1=1"
        params: list[Any] = []
        if severity:
            query += " AND severity = ?"
            params.append(severity)
        if invariant_id:
            query += " AND invariant_id = ?"
            params.append(invariant_id)
        query += " ORDER BY id DESC LIMIT ?"
        params.append(limit)
        rows = self._conn.execute(query, params).fetchall()
        result = []
        for r in rows:
            item = dict(r)
            item["witness"] = json.loads(item.pop("witness_json"))
            result.append(item)
        return result

    def get_call_events(self, call_id: str) -> list[dict[str, Any]]:
        rows = self._conn.execute(
            "SELECT payload_json FROM events WHERE call_id = ? ORDER BY seq ASC",
            (call_id,),
        ).fetchall()
        return [json.loads(r["payload_json"]) for r in rows]

    def get_call_violations(self, call_id: str) -> list[dict[str, Any]]:
        rows = self._conn.execute(
            "SELECT * FROM violations WHERE call_id = ? ORDER BY id ASC",
            (call_id,),
        ).fetchall()
        result = []
        for r in rows:
            item = dict(r)
            item["witness"] = json.loads(item.pop("witness_json"))
            result.append(item)
        return result

    def add_review(self, violation_id: int, reviewer: str, label: str, note: str = "") -> dict[str, Any]:
        ts = datetime.now(timezone.utc).isoformat()
        self._conn.execute(
            "INSERT INTO reviews (violation_id, reviewer, label, note, ts) VALUES (?, ?, ?, ?, ?)",
            (violation_id, reviewer, label, note, ts),
        )
        self._conn.execute(
            "UPDATE violations SET review_status = ? WHERE id = ?",
            (label, violation_id),
        )
        self._conn.commit()
        return {"violation_id": violation_id, "reviewer": reviewer, "label": label, "note": note, "ts": ts}
