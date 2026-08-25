"""Gera os artefatos municipais mensais de acessos SCM."""

from pathlib import Path

from fiscalizanatel.connectors.anatel_access import process_accesses

PROJECT_ROOT = Path(__file__).resolve().parents[1]


if __name__ == "__main__":
    for name, path in process_accesses(
        PROJECT_ROOT / "data/raw/anatel/acessos_banda_larga_fixa.zip",
        PROJECT_ROOT / "data/processed",
    ).items():
        print(f"{name}: {path}")
