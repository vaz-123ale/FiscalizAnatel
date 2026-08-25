"""Testes do banco reconstruível e da obrigatoriedade de proveniência."""

from __future__ import annotations

from pathlib import Path

import duckdb
import pandas as pd
import pytest

from fiscalizanatel.storage.database import REQUIRED_TABLES, rebuild_database
from fiscalizanatel.storage.provenance import stable_id


def test_identificadores_sao_estaveis() -> None:
    assert stable_id("evidence", "fonte", "linha") == stable_id("evidence", "fonte", "linha")
    assert stable_id("evidence", "fonte", "linha") != stable_id("evidence", "fonte", "outra")


def test_banco_e_reconstruido_somente_dos_parquets(tmp_path: Path) -> None:
    key_columns = {
        "source_snapshot": ["collected_at"],
        "legal_entity": ["cnpj", "valid_from"],
        "authorization": ["cnpj", "service_code", "valid_from"],
        "declared_access": ["cnpj", "provider_name", "municipality_code", "reference_date"],
        "internet_resource": ["asn", "prefix", "valid_from"],
        "identity_edge": ["from_id", "to_id", "relation", "valid_from"],
        "identity_candidate": ["identity_candidate_id"],
        "rule_result": ["case_id", "rule_id", "rule_version"],
        "assessment": ["case_id", "assessment_version"],
    }
    paths: dict[str, Path] = {}
    for table in REQUIRED_TABLES:
        path = tmp_path / f"{table}.parquet"
        columns = ["source_id", "evidence_id", *key_columns[table]]
        frame = pd.DataFrame({column: pd.Series(dtype="string") for column in columns})
        frame.to_parquet(path, index=False)
        paths[table] = path
    database = tmp_path / "fiscalizanatel.duckdb"

    rebuild_database(paths, database)
    first_size = database.stat().st_size
    rebuild_database(paths, database)

    with duckdb.connect(str(database), read_only=True) as connection:
        tables = {row[0] for row in connection.execute("SHOW TABLES").fetchall()}
    radar_tables = {
        "external_observation",
        "candidate_entity",
        "candidate_link",
        "network_resource",
        "candidate_network_link",
        "evidence_item",
        "pipeline_run",
        "pole_contract",
        "canonical_entity",
        "canonical_candidate_link",
    }
    assert tables == set(REQUIRED_TABLES) | radar_tables
    assert database.stat().st_size == first_size


def test_recusa_conjunto_incompleto_de_parquets(tmp_path: Path) -> None:
    with pytest.raises(ValueError, match="Parquets obrigatórios ausentes"):
        rebuild_database({}, tmp_path / "fiscalizanatel.duckdb")
