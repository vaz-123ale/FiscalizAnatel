"""Log append-only de decisões humanas, separado do resultado automático."""

import sqlite3
import uuid
from datetime import UTC, datetime
from pathlib import Path

import pandas as pd

ALLOWED_ACTIONS = {
    "confirm_triage",
    "change_result",
    "request_information",
    "false_positive",
    "send_regularization",
    "send_verification",
    "archive",
    "reopen",
    "confirm_identity",
    "reject_link",
    "mark_ambiguous",
}
ALLOWED_STATUSES = {
    "pending_review",
    "under_review",
    "awaiting_information",
    "regularization",
    "verification",
    "closed",
    "archived",
}


def _connect(path: Path) -> sqlite3.Connection:
    path.parent.mkdir(parents=True, exist_ok=True)
    connection = sqlite3.connect(path)
    connection.execute(
        "CREATE TABLE IF NOT EXISTS review_event ("
        "event_id TEXT PRIMARY KEY, case_id TEXT NOT NULL, event_version INTEGER NOT NULL, "
        "action TEXT NOT NULL, previous_status TEXT NOT NULL, new_status TEXT NOT NULL, "
        "previous_human_result TEXT, new_human_result TEXT, reviewer TEXT NOT NULL, "
        "justification TEXT NOT NULL, created_at_utc TEXT NOT NULL, "
        "UNIQUE(case_id, event_version))"
    )
    connection.execute(
        "CREATE TRIGGER IF NOT EXISTS review_event_no_update BEFORE UPDATE ON review_event "
        "BEGIN SELECT RAISE(ABORT, 'review_event is append-only'); END"
    )
    connection.execute(
        "CREATE TRIGGER IF NOT EXISTS review_event_no_delete BEFORE DELETE ON review_event "
        "BEGIN SELECT RAISE(ABORT, 'review_event is append-only'); END"
    )
    return connection


def append_review_event(
    path: Path,
    case_id: str,
    *,
    action: str,
    new_status: str,
    new_human_result: str | None,
    reviewer: str,
    justification: str,
) -> str:
    if action not in ALLOWED_ACTIONS or new_status not in ALLOWED_STATUSES:
        raise ValueError("Ação ou status operacional inválido.")
    if len(justification.strip()) < 20:
        raise ValueError("A justificativa deve conter pelo menos 20 caracteres.")
    if not reviewer.strip():
        raise ValueError("Identificação genérica do revisor é obrigatória.")
    event_id = f"review-event:{uuid.uuid4()}"
    with _connect(path) as connection:
        previous = connection.execute(
            "SELECT event_version, new_status, new_human_result FROM review_event "
            "WHERE case_id=? ORDER BY event_version DESC LIMIT 1",
            [case_id],
        ).fetchone()
        version = previous[0] + 1 if previous else 1
        previous_status = previous[1] if previous else "pending_review"
        previous_result = previous[2] if previous else None
        connection.execute(
            "INSERT INTO review_event VALUES (?,?,?,?,?,?,?,?,?,?,?)",
            [
                event_id,
                case_id,
                version,
                action,
                previous_status,
                new_status,
                previous_result,
                new_human_result,
                reviewer.strip(),
                justification.strip(),
                datetime.now(UTC).isoformat(),
            ],
        )
    return event_id


def review_history(path: Path, case_id: str) -> pd.DataFrame:
    if not path.exists():
        return pd.DataFrame()
    with _connect(path) as connection:
        return pd.read_sql_query(
            "SELECT * FROM review_event WHERE case_id=? ORDER BY event_version DESC",
            connection,
            params=[case_id],
        )


def current_review_states(path: Path) -> pd.DataFrame:
    if not path.exists():
        return pd.DataFrame(columns=["case_id", "review_status", "human_result", "last_movement"])
    with _connect(path) as connection:
        return pd.read_sql_query(
            "SELECT case_id, new_status AS review_status, new_human_result AS human_result, "
            "created_at_utc AS last_movement FROM (SELECT *, row_number() OVER "
            "(PARTITION BY case_id ORDER BY event_version DESC) AS rn "
            "FROM review_event) WHERE rn=1",
            connection,
        )
