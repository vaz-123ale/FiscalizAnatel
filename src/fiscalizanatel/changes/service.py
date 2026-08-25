"""Diferenças factuais sem converter desaparecimento em conclusão jurídica."""
# ruff: noqa: E501

from __future__ import annotations

import json
import sqlite3
import uuid
from datetime import UTC, datetime
from pathlib import Path

CHANGE_TYPES = {
    "candidate_new",
    "candidate_missing_from_source",
    "identity_changed",
    "match_gained",
    "match_lost",
    "authorization_found",
    "authorization_not_located_in_new_snapshot",
    "declaration_new",
    "declaration_gap",
    "pole_record_new",
    "procurement_new",
    "independent_source_new",
    "asn_changed",
    "prefix_changed",
    "source_unavailable",
    "schema_changed",
}


def compare_records(before: dict, after: dict, *, key: str) -> list[dict]:
    before_id, after_id = before.get(key), after.get(key)
    if before_id is None and after_id is not None:
        return [{"change_type": "candidate_new", "changed_fields": [key]}]
    if before_id is not None and after_id is None:
        return [{"change_type": "candidate_missing_from_source", "changed_fields": [key]}]
    fields = sorted(
        name for name in set(before) | set(after) if before.get(name) != after.get(name)
    )
    return [{"change_type": "identity_changed", "changed_fields": fields}] if fields else []


class ChangeService:
    def __init__(self, path: Path) -> None:
        self.path = Path(path)
        self.path.parent.mkdir(parents=True, exist_ok=True)
        with self._connect() as connection:
            connection.executescript("""
            CREATE TABLE IF NOT EXISTS change_event(change_id TEXT PRIMARY KEY,before_snapshot TEXT,
            after_snapshot TEXT,change_type TEXT NOT NULL,changed_fields_json TEXT NOT NULL,
            detected_at TEXT NOT NULL,materiality TEXT NOT NULL,explanation TEXT NOT NULL,
            limitations TEXT NOT NULL,is_synthetic INTEGER NOT NULL,acknowledged_by TEXT,
            acknowledged_at TEXT,acknowledgement_action TEXT,acknowledgement_justification TEXT);
            CREATE TABLE IF NOT EXISTS change_action(event_id TEXT PRIMARY KEY,change_id TEXT NOT NULL,
            action TEXT NOT NULL,reviewer TEXT NOT NULL,justification TEXT NOT NULL,created_at TEXT NOT NULL);
            CREATE TRIGGER IF NOT EXISTS change_action_no_update BEFORE UPDATE ON change_action
            BEGIN SELECT RAISE(ABORT,'change_action is append-only'); END;
            CREATE TRIGGER IF NOT EXISTS change_action_no_delete BEFORE DELETE ON change_action
            BEGIN SELECT RAISE(ABORT,'change_action is append-only'); END;
            """)

    def _connect(self):
        connection = sqlite3.connect(self.path)
        connection.row_factory = sqlite3.Row
        return connection

    def record(
        self,
        *,
        before_snapshot: str,
        after_snapshot: str,
        change_type: str,
        changed_fields: list[str],
        materiality: str,
        explanation: str,
        limitations: str,
        is_synthetic: bool,
    ) -> str:
        if change_type not in CHANGE_TYPES:
            raise ValueError("Tipo de mudança inválido")
        change_id = f"change:{uuid.uuid4()}"
        with self._connect() as connection:
            connection.execute(
                "INSERT INTO change_event VALUES(?,?,?,?,?,?,?,?,?,?,NULL,NULL,NULL,NULL)",
                [
                    change_id,
                    before_snapshot,
                    after_snapshot,
                    change_type,
                    json.dumps(changed_fields),
                    datetime.now(UTC).isoformat(),
                    materiality,
                    explanation,
                    limitations,
                    int(is_synthetic),
                ],
            )
        return change_id

    def list(self, *, synthetic: bool) -> list[dict]:
        with self._connect() as connection:
            return [
                dict(row)
                for row in connection.execute(
                    "SELECT * FROM change_event WHERE is_synthetic=? ORDER BY detected_at DESC",
                    [int(synthetic)],
                )
            ]

    def acknowledge(self, change_id: str, *, action: str, reviewer: str, justification: str) -> str:
        if action not in {"acknowledge", "request_review", "expected", "archive"}:
            raise ValueError("Ação inválida")
        if not reviewer.strip() or len(justification.strip()) < 10:
            raise ValueError("Revisor e justificativa são obrigatórios")
        event_id, now = f"change-action:{uuid.uuid4()}", datetime.now(UTC).isoformat()
        with self._connect() as connection:
            connection.execute("BEGIN IMMEDIATE")
            connection.execute(
                "INSERT INTO change_action VALUES(?,?,?,?,?,?)",
                [event_id, change_id, action, reviewer.strip(), justification.strip(), now],
            )
            connection.execute(
                "UPDATE change_event SET acknowledged_by=?,acknowledged_at=?,acknowledgement_action=?,acknowledgement_justification=? WHERE change_id=?",
                [reviewer.strip(), now, action, justification.strip(), change_id],
            )
        return event_id
