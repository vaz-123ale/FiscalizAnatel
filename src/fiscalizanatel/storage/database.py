"""Reconstrução atômica do banco DuckDB a partir dos Parquets canônicos."""

from __future__ import annotations

import os
import tempfile
from pathlib import Path

import duckdb

from fiscalizanatel.radar.repository import DDL as RADAR_DDL

REQUIRED_TABLES = (
    "source_snapshot",
    "legal_entity",
    "authorization",
    "declared_access",
    "internet_resource",
    "identity_edge",
    "identity_candidate",
    "rule_result",
    "assessment",
)


def rebuild_database(parquet_paths: dict[str, Path], destination: Path) -> None:
    """Cria um banco novo e só então substitui a versão anterior."""

    missing = sorted(set(REQUIRED_TABLES) - set(parquet_paths))
    if missing:
        raise ValueError(f"Parquets obrigatórios ausentes: {missing}")
    destination.parent.mkdir(parents=True, exist_ok=True)
    with tempfile.NamedTemporaryFile(
        dir=destination.parent, prefix=f".{destination.name}.", suffix=".tmp", delete=False
    ) as file:
        temporary = Path(file.name)
    temporary.unlink()
    try:
        with duckdb.connect(str(temporary)) as connection:
            for table in REQUIRED_TABLES:
                connection.from_parquet(str(parquet_paths[table])).create(table)
            connection.execute(RADAR_DDL)
            connection.execute(
                "CREATE UNIQUE INDEX source_snapshot_key "
                "ON source_snapshot(source_id, collected_at)"
            )
            connection.execute(
                "CREATE UNIQUE INDEX legal_entity_key ON legal_entity(cnpj, valid_from)"
            )
            connection.execute(
                "CREATE UNIQUE INDEX authorization_key "
                'ON "authorization"(cnpj, service_code, valid_from)'
            )
            connection.execute(
                "CREATE UNIQUE INDEX declared_access_key ON declared_access("
                "cnpj, provider_name, municipality_code, reference_date)"
            )
            connection.execute(
                "CREATE UNIQUE INDEX identity_edge_key ON identity_edge("
                "from_id, to_id, relation, valid_from)"
            )
            connection.execute(
                "CREATE UNIQUE INDEX identity_candidate_key "
                "ON identity_candidate(identity_candidate_id)"
            )
            connection.execute(
                "CREATE UNIQUE INDEX internet_resource_key ON internet_resource("
                "asn, prefix, valid_from)"
            )
            connection.execute(
                "CREATE UNIQUE INDEX rule_result_key ON rule_result(case_id, rule_id, rule_version)"
            )
            connection.execute(
                "CREATE UNIQUE INDEX assessment_key ON assessment(case_id, assessment_version)"
            )
            connection.execute("CHECKPOINT")
        os.replace(temporary, destination)
    finally:
        temporary.unlink(missing_ok=True)
