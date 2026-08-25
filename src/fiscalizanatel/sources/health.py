"""Saúde derivada de execuções e snapshots válidos, nunca de texto fixo."""

import json
from dataclasses import asdict, dataclass
from datetime import UTC, datetime
from pathlib import Path

import duckdb


@dataclass(frozen=True, slots=True)
class SourceHealth:
    source_id: str
    display_name: str
    health: str
    last_attempt: str | None
    last_success: str | None
    last_failure: str | None
    last_valid_snapshot: str | None
    record_count: int
    age_hours: float | None
    circuit_state: str
    run_mode: str | None
    limitations: str

    def to_dict(self) -> dict:
        return asdict(self)


DISPLAY = {
    "pncp": "PNCP — API de Consultas",
    "compras-gov": "Compras.gov.br — Dados Abertos",
    "anatel-postes": "Anatel — registros públicos de postes",
}
CONNECTOR = {"compras-gov": "compras-gov", "anatel-postes": "anatel-postes", "pncp": "pncp"}
SNAPSHOT_PREFIX = {"pncp": "pncp", "compras-gov": "compras", "anatel-postes": "anatel_postes"}


def _iso(value) -> str | None:
    return value.isoformat() if value is not None else None


def source_health(database: Path, source_id: str, state_path: Path | None = None) -> SourceHealth:
    connector = CONNECTOR[source_id]
    with duckdb.connect(str(database), read_only=True) as connection:
        runs = connection.execute(
            "SELECT started_at,status,rows_received,rows_accepted,rows_rejected,snapshot_hash,"
            "run_mode,error_summary FROM pipeline_run WHERE connector=? ORDER BY started_at DESC",
            [connector],
        ).fetchall()
        snapshot = connection.execute(
            "SELECT collected_at,sha256 FROM source_snapshot WHERE lower(source_id) LIKE ? "
            "AND coalesce(sha256,'')<>'' ORDER BY collected_at DESC LIMIT 1",
            [SNAPSHOT_PREFIX[source_id] + "%"],
        ).fetchone()
    latest = runs[0] if runs else None
    valid = next(
        (
            row
            for row in runs
            if row[1] == "success"
            and row[2] > 0
            and row[3] > 0
            and row[5]
            and "fixture" not in str(row[6] or "")
        ),
        None,
    )
    state = {}
    if state_path and state_path.exists():
        state = (
            json.loads(state_path.read_text(encoding="utf-8")).get("sources", {}).get(source_id, {})
        )
    failures = int(state.get("consecutive_failures", 0))
    circuit = "open" if failures >= 3 else "closed"
    if circuit == "open":
        health = "circuito aberto"
    elif latest and latest[1] == "success" and not valid:
        health = "inconsistente"
    elif latest and latest[1] == "success" and valid == latest:
        health = "disponível"
    elif valid or snapshot:
        health = "disponível pelo último snapshot válido"
    elif latest:
        health = "temporariamente indisponível"
    else:
        health = "nunca executado"
    last_valid = valid[0] if valid else snapshot[0] if snapshot else None
    age = (datetime.now(UTC) - last_valid).total_seconds() / 3600 if last_valid else None
    failure = next((row for row in runs if row[1] == "failed"), None)
    return SourceHealth(
        source_id,
        DISPLAY[source_id],
        health,
        _iso(latest[0]) if latest else state.get("last_attempt"),
        _iso(valid[0]) if valid else state.get("last_success"),
        _iso(failure[0]) if failure else None,
        _iso(last_valid),
        int(valid[3]) if valid else 0,
        round(age, 1) if age is not None else None,
        circuit,
        str(valid[6]) if valid else None,
        "Disponibilidade reflete a última execução validada; não é monitoramento em tempo real.",
    )


def source_health_table(database: Path, state_path: Path | None = None) -> list[dict]:
    return [source_health(database, item, state_path).to_dict() for item in DISPLAY]
