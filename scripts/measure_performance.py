"""Mede operações locais representativas sem prometer capacidade de produção."""

import json
import time
from datetime import UTC, datetime
from pathlib import Path

import duckdb

ROOT = Path(__file__).resolve().parents[1]
DATABASE = ROOT / "data/fiscalizanatel.duckdb"
OUTPUT = ROOT / "data/metadata/performance_report.json"


def measure(label: str, operation) -> dict[str, object]:
    started = time.perf_counter()
    value = operation()
    elapsed = round((time.perf_counter() - started) * 1000, 3)
    return {"operation": label, "elapsed_ms": elapsed, "result": value}


def main() -> None:
    connection = duckdb.connect(str(DATABASE), read_only=True)
    try:
        measurements = [
            measure("list_tables", lambda: len(connection.execute("SHOW TABLES").fetchall())),
            measure(
                "count_assessments",
                lambda: connection.execute("SELECT count(*) FROM assessment").fetchone()[0],
            ),
            measure(
                "count_evidence",
                lambda: connection.execute("SELECT count(*) FROM evidence_item").fetchone()[0],
            ),
        ]
    finally:
        connection.close()
    payload = json.loads(OUTPUT.read_text(encoding="utf-8")) if OUTPUT.exists() else {}
    payload.update(
        measured_at=datetime.now(UTC).isoformat(),
        environment="máquina local de desenvolvimento; amostra não representa produção nem SLA",
        sql_measurements=measurements,
    )
    OUTPUT.parent.mkdir(parents=True, exist_ok=True)
    OUTPUT.write_text(json.dumps(payload, ensure_ascii=False, indent=2), encoding="utf-8")
    print(json.dumps(payload, ensure_ascii=False, indent=2))


if __name__ == "__main__":
    main()
