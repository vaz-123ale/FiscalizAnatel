"""Prepara pacote offline sem modificar snapshots ou misturar fixtures."""
# ruff: noqa: E501

from __future__ import annotations

import json
import subprocess
import sys
from datetime import UTC, datetime
from pathlib import Path

from fiscalizanatel.changes import ChangeService
from fiscalizanatel.pipeline.automation import verify

ROOT = Path(__file__).resolve().parents[1]
changes = ChangeService(ROOT / "data/changes.sqlite3")
if not changes.list(synthetic=True):
    changes.record(
        before_snapshot="demo:T0:identidade_nao_resolvida",
        after_snapshot="demo:T1:cnpj_informado_identidade_localizada",
        change_type="match_gained",
        changed_fields=["cnpj", "identity_status"],
        materiality="material",
        explanation="Cenário fictício passou de identidade insuficiente para correspondência determinística por CNPJ.",
        limitations="Mudança exclusivamente sintética; não representa empresa ou ocorrência real.",
        is_synthetic=True,
    )
commands = [[sys.executable, "smoke_test.py"], [sys.executable, "scripts/validate_demo.py"]]
results = []
for command in commands:
    run = subprocess.run(command, cwd=ROOT, capture_output=True, text=True, check=False)
    results.append({"command": command, "returncode": run.returncode, "output": run.stdout[-1000:]})
payload = {
    "prepared_at": datetime.now(UTC).isoformat(),
    "offline_capable": True,
    "integrity": verify(),
    "commands": results,
}
target = ROOT / "data/metadata/demo_package_report.json"
target.write_text(json.dumps(payload, ensure_ascii=False, indent=2), encoding="utf-8")
print(target)
