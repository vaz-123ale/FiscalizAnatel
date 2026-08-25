"""Gera manifesto reproduzível do pacote de demonstração."""

import hashlib
import json
import platform
import subprocess
import sys
from datetime import UTC, datetime
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
FILES = [
    "data/fiscalizanatel.duckdb",
    "config/page_registry.json",
    "config/priority_rules.json",
    "config/source_frequencies.json",
    "data/metadata/performance_report.json",
    "data/metadata/site_diagnostic.json",
    "outputs/visual_qa/report.json",
    "data/validation/experiment_manifest.json",
    "data/validation/validation_metrics.json",
    "data/metadata/operational_presence_probe.json",
    "docs/FiscalizAnatel_relatorio_final.docx",
]


def digest(path: Path) -> str:
    value = hashlib.sha256()
    with path.open("rb") as stream:
        for chunk in iter(lambda: stream.read(1024 * 1024), b""):
            value.update(chunk)
    return value.hexdigest()


def main() -> None:
    inventory = []
    for name in FILES:
        path = ROOT / name
        inventory.append(
            {
                "path": name,
                "exists": path.exists(),
                "size": path.stat().st_size if path.exists() else None,
                "sha256": digest(path) if path.exists() else None,
            }
        )
    packages = subprocess.run(
        [sys.executable, "-m", "pip", "freeze"],
        check=True,
        capture_output=True,
        text=True,
    ).stdout.splitlines()
    payload = {
        "manifest_version": "1.0.0",
        "frozen_at_utc": datetime.now(UTC).isoformat(),
        "python": sys.version,
        "platform": platform.platform(),
        "packages": packages,
        "artifacts": inventory,
        "environments": ["real", "demo"],
        "selection_contract": "typed-v1",
        "review_model": "append-only events",
        "limitations": [
            "Snapshots locais; não é monitoramento em tempo real.",
            "NIC.br/ASN não integra o MVP real por acesso/licença não encerrados.",
            "Triagem não constitui decisão sancionatória.",
        ],
    }
    output = ROOT / "data/metadata/demo_manifest.json"
    output.write_text(json.dumps(payload, ensure_ascii=False, indent=2), encoding="utf-8")
    print(json.dumps({"manifest": str(output), "artifacts": len(inventory)}, ensure_ascii=False))


if __name__ == "__main__":
    main()
