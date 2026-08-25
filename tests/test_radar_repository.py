from pathlib import Path

import duckdb
import pandas as pd
import pytest

from fiscalizanatel.radar.repository import RadarRepository, ensure_radar_tables


def test_seven_tables_materialize(tmp_path: Path) -> None:
    database = tmp_path / "radar.duckdb"
    ensure_radar_tables(database)
    with duckdb.connect(str(database), read_only=True) as connection:
        names = {row[0] for row in connection.execute("SHOW TABLES").fetchall()}
    assert {
        "external_observation",
        "candidate_entity",
        "candidate_link",
        "network_resource",
        "candidate_network_link",
        "evidence_item",
        "pipeline_run",
    }.issubset(names)


def test_transaction_rolls_back_invalid_batch(tmp_path: Path) -> None:
    database = tmp_path / "radar.duckdb"
    repository = RadarRepository(database)
    bad = pd.DataFrame([{"unknown_column": "value"}])
    with pytest.raises(duckdb.Error):
        repository.persist({"pipeline_run": bad})
    with duckdb.connect(str(database), read_only=True) as connection:
        assert connection.execute("SELECT count(*) FROM pipeline_run").fetchone()[0] == 0
