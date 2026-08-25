"""Valida o pacote de demonstração e gera auditoria final reproduzível."""
# ruff: noqa: E501

from __future__ import annotations

import json
import re
from datetime import UTC, datetime
from pathlib import Path

import duckdb

from fiscalizanatel.pipeline.automation import verify

ROOT = Path(__file__).resolve().parents[1]
DB = ROOT / "data/fiscalizanatel.duckdb"
report = verify()
findings = []
with duckdb.connect(str(DB), read_only=True) as c:
    findings.append(
        {
            "check": "candidate_origin",
            "violations": c.execute(
                "SELECT count(*) FROM candidate_entity c LEFT JOIN candidate_link l USING(candidate_id) WHERE l.candidate_id IS NULL"
            ).fetchone()[0],
        }
    )
    findings.append(
        {
            "check": "missing_hash",
            "violations": c.execute(
                "SELECT count(*) FROM external_observation WHERE content_hash IS NULL OR content_hash=''"
            ).fetchone()[0],
        }
    )
    findings.append(
        {
            "check": "impossible_date",
            "violations": c.execute(
                "SELECT count(*) FROM external_observation WHERE observed_at > now() + INTERVAL 1 DAY"
            ).fetchone()[0],
        }
    )
    citizen = c.execute(
        "SELECT count(*) FROM external_observation WHERE source_type LIKE 'citizen_assisted%' AND (purchasing_unit IS NOT NULL OR contracting_org IS NOT NULL)"
    ).fetchone()[0]
    findings.append({"check": "citizen_territory_leak", "violations": citizen})
for path in [ROOT / "data/citizen_observations.sqlite3", ROOT / "data/reviews.sqlite3"]:
    if path.exists():
        raw = path.read_bytes().decode("utf-8", errors="ignore")
        findings.append(
            {
                "check": f"forbidden_patterns:{path.name}",
                "violations": int(bool(re.search(r"\b\d{3}\.\d{3}\.\d{3}-\d{2}\b", raw))),
            }
        )
payload = {
    "generated_at": datetime.now(UTC).isoformat(),
    "pipeline": report,
    "findings": findings,
    "status": "ok"
    if report["status"] == "ok" and not any(x["violations"] for x in findings)
    else "attention",
}
target = ROOT / "data/metadata/final_integrity_report.json"
target.write_text(json.dumps(payload, ensure_ascii=False, indent=2), encoding="utf-8")
print(json.dumps(payload, ensure_ascii=False, indent=2))
raise SystemExit(0 if payload["status"] == "ok" else 2)
