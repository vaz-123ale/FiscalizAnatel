"""Reconstrói o banco mínimo exclusivamente a partir de Parquets tratados."""

from pathlib import Path

from fiscalizanatel.storage.database import rebuild_database
from fiscalizanatel.storage.provenance import build_model_parquets

PROJECT_ROOT = Path(__file__).resolve().parents[1]


if __name__ == "__main__":
    paths = build_model_parquets(PROJECT_ROOT)
    database = PROJECT_ROOT / "data/fiscalizanatel.duckdb"
    rebuild_database(paths, database)
    print(f"Banco reconstruído: {database}")
