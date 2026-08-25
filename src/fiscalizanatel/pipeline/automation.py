"""Orquestração incremental, auditável e segura sobre os conectores existentes."""
# ruff: noqa: E501

from __future__ import annotations

import json
import os
import subprocess
import sys
import uuid
from contextlib import contextmanager
from datetime import UTC, datetime, timedelta
from pathlib import Path

import duckdb

ROOT = Path(__file__).resolve().parents[3]
CONFIG = ROOT / "config/source_frequencies.json"
STATE = ROOT / "data/metadata/pipeline_state.json"
LOCK = ROOT / "data/metadata/pipeline.lock"
DATABASE = ROOT / "data/fiscalizanatel.duckdb"


def _now() -> datetime:
    return datetime.now(UTC)


def load_config() -> dict:
    return json.loads(CONFIG.read_text(encoding="utf-8"))


def load_state() -> dict:
    if not STATE.exists():
        return {"version": "1.0.0", "sources": {}}
    return json.loads(STATE.read_text(encoding="utf-8"))


def save_state(state: dict) -> None:
    STATE.parent.mkdir(parents=True, exist_ok=True)
    temporary = STATE.with_suffix(".tmp")
    temporary.write_text(json.dumps(state, ensure_ascii=False, indent=2), encoding="utf-8")
    temporary.replace(STATE)


def circuit_state(source: str, state: dict | None = None) -> dict:
    state = state or load_state()
    item = state.get("sources", {}).get(source, {})
    failures = int(item.get("consecutive_failures", 0))
    config = load_config()["sources"].get(source, {})
    threshold = int(config.get("failure_threshold", 3))
    next_attempt = item.get("next_attempt")
    opened = failures >= threshold
    if opened and next_attempt and _now() >= datetime.fromisoformat(next_attempt):
        status = "half_open"
    else:
        status = "open" if opened else "closed"
    return {
        "status": status,
        "failures": failures,
        "next_attempt": next_attempt,
        "last_error": item.get("last_error"),
        "last_success": item.get("last_success"),
    }


def record_result(source: str, *, success: bool, error_category: str | None = None) -> None:
    state, config = load_state(), load_config()["sources"].get(source, {})
    item = state.setdefault("sources", {}).setdefault(source, {})
    item["last_attempt"] = _now().isoformat()
    if success:
        item.update(
            consecutive_failures=0,
            last_success=_now().isoformat(),
            last_error=None,
            next_attempt=None,
        )
    else:
        item["consecutive_failures"] = int(item.get("consecutive_failures", 0)) + 1
        item["last_error"] = str(error_category or "controlled_failure")[:120]
        if item["consecutive_failures"] >= int(config.get("failure_threshold", 3)):
            item["next_attempt"] = (
                _now() + timedelta(hours=int(config.get("open_hours", 24)))
            ).isoformat()
    save_state(state)


def plan(*, due_only: bool = False) -> list[dict]:
    config, state, now = load_config(), load_state(), _now()
    result = []
    for source, settings in config["sources"].items():
        last = state.get("sources", {}).get(source, {}).get("last_success")
        next_due = (
            datetime.fromisoformat(last) + timedelta(hours=settings["frequency_hours"])
            if last
            else now
        )
        due = now >= next_due and settings["mode"] != "on_demand"
        breaker = circuit_state(source, state) if settings["mode"] == "circuit_breaker" else None
        executable = due and (not breaker or breaker["status"] != "open")
        item = {
            "source": source,
            "due": due,
            "executable": executable,
            "next_due": next_due.isoformat(),
            "mode": settings["mode"],
            "circuit": breaker,
        }
        if not due_only or due:
            result.append(item)
    return result


@contextmanager
def exclusive_run():
    LOCK.parent.mkdir(parents=True, exist_ok=True)
    try:
        descriptor = os.open(LOCK, os.O_CREAT | os.O_EXCL | os.O_WRONLY)
    except FileExistsError as exc:
        raise RuntimeError("PIPELINE_ALREADY_RUNNING") from exc
    try:
        os.write(descriptor, f"{os.getpid()} {_now().isoformat()}".encode())
        os.close(descriptor)
        yield
    finally:
        LOCK.unlink(missing_ok=True)


def verify() -> dict:
    checks: dict[str, object] = {
        "run_id": f"verify-run:{uuid.uuid4()}",
        "checked_at": _now().isoformat(),
    }
    checks["database_exists"] = DATABASE.exists()
    checks["processed_parquets"] = len(list((ROOT / "data/processed").glob("*.parquet")))
    checks["raw_files"] = len([path for path in (ROOT / "data/raw").rglob("*") if path.is_file()])
    errors: list[str] = []
    if DATABASE.exists():
        with duckdb.connect(str(DATABASE), read_only=True) as connection:
            tables = {row[0] for row in connection.execute("SHOW TABLES").fetchall()}
            checks["tables"] = len(tables)
            required = {
                "source_snapshot",
                "candidate_entity",
                "external_observation",
                "evidence_item",
            }
            errors.extend(f"missing_table:{name}" for name in sorted(required - tables))
            if required <= tables:
                orphan = connection.execute(
                    "SELECT count(*) FROM evidence_item e LEFT JOIN candidate_entity c USING(candidate_id) WHERE c.candidate_id IS NULL"
                ).fetchone()[0]
                unknown = connection.execute(
                    "SELECT count(*) FROM external_observation WHERE source_type NOT IN ('pncp_api','compras_gov_open_data','anatel_postes_public','citizen_assisted_fixture','citizen_assisted_observation')"
                ).fetchone()[0]
                mixed = connection.execute(
                    "SELECT count(*) FROM candidate_entity c JOIN candidate_link l USING(candidate_id) JOIN external_observation o USING(observation_id) WHERE (c.real_or_demo='real')=o.is_synthetic"
                ).fetchone()[0]
                checks.update(
                    orphan_evidence=orphan, unknown_sources=unknown, mixed_real_synthetic=mixed
                )
                if orphan:
                    errors.append("orphan_evidence")
                if unknown:
                    errors.append("unknown_sources")
                if mixed:
                    errors.append("mixed_real_synthetic")
    checks["errors"] = errors
    checks["status"] = "ok" if not errors else "failed"
    return checks


def run_due(*, all_sources: bool = False) -> dict:
    with exclusive_run():
        selected = plan(due_only=not all_sources)
        outcomes = []
        for item in selected:
            if not item["executable"] and not all_sources:
                continue
            source = item["source"]
            if source in {"integrity", "retention", "anatel-acessos", "anatel-scm", "ibge"}:
                outcome = verify() if source == "integrity" else {"status": "snapshot_preserved"}
                record_result(source, success=True)
            elif source == "pncp" and circuit_state("pncp")["status"] == "open":
                outcome = {"status": "circuit_open", "last_snapshot_preserved": True}
            elif source in {"compras-gov", "anatel-postes", "pncp"}:
                command = [
                    sys.executable,
                    "-m",
                    "fiscalizanatel.pipeline",
                    "run",
                    "--connector",
                    source,
                ]
                try:
                    completed = subprocess.run(
                        command, cwd=ROOT, capture_output=True, text=True, timeout=180, check=False
                    )
                    success = completed.returncode == 0
                    record_result(source, success=success, error_category="connector_failure")
                    outcome = {
                        "status": "success" if success else "failed_isolated",
                        "returncode": completed.returncode,
                        "last_snapshot_preserved": not success,
                        "log_excerpt": (completed.stdout or completed.stderr)[-500:],
                    }
                except subprocess.TimeoutExpired:
                    record_result(source, success=False, error_category="timeout")
                    outcome = {
                        "status": "failed_isolated",
                        "error_category": "timeout",
                        "last_snapshot_preserved": True,
                    }
            else:
                outcome = {"status": "on_demand_not_scheduled", "network_executed": False}
            outcomes.append({"source": source, **outcome})
        return {"run_id": f"orchestrator-run:{uuid.uuid4()}", "outcomes": outcomes}
