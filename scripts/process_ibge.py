"""Gera a dimensão municipal e a malha GeoParquet do IBGE."""

from pathlib import Path

from fiscalizanatel.connectors.ibge import process_ibge

PROJECT_ROOT = Path(__file__).resolve().parents[1]


if __name__ == "__main__":
    for name, path in process_ibge(
        PROJECT_ROOT / "data/raw/ibge/municipios_rj.json",
        PROJECT_ROOT / "data/raw/ibge/RJ_Municipios_2025.zip",
        PROJECT_ROOT / "data/processed",
    ).items():
        print(f"{name}: {path}")
