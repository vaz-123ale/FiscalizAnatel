from __future__ import annotations

from pathlib import Path

import duckdb
import pandas as pd
import pytest

from fiscalizanatel.connectors.anatel_postes.client import AnatelPostesClient, hash_file
from fiscalizanatel.connectors.anatel_postes.exceptions import PostesSchemaDriftError
from fiscalizanatel.connectors.anatel_postes.processor import normalize_cnpj, process_workbook
from fiscalizanatel.radar.graph import build_candidate_graph, graph_edges
from fiscalizanatel.radar.repository import RadarRepository, ensure_radar_tables


class Response:
    status_code = 200
    headers: dict[str, str] = {}

    def __init__(self, payload: bytes) -> None:
        self.payload = payload

    def __enter__(self):
        return self

    def __exit__(self, *_):
        return None

    def raise_for_status(self) -> None:
        return None

    def iter_content(self, _: int):
        yield self.payload


class Session:
    def __init__(self, payload: bytes) -> None:
        self.payload = payload
        self.calls = 0

    def get(self, *_args, **_kwargs):
        self.calls += 1
        return Response(self.payload)


def workbook(path: Path, *, drift: bool = False) -> Path:
    rows = pd.DataFrame(
        [
            {
                "REGISTRO_ID": "1",
                "PROCESSO_ANATEL": "53500.1/2023-10",
                "RAZAO_SOCIAL_DETENTORA": "Distribuidora Alfa",
                "DETENTORA_CNPJ": "11222333000181",
                "RAZAO_SOCIAL_SOLICITANTE": "Ocupante Alfa",
                "SOLICITANTE_CNPJ": "12.345.678/0001-90",
            },
            {
                "REGISTRO_ID": "2",
                "PROCESSO_ANATEL": "53500.2/2025-10",
                "RAZAO_SOCIAL_DETENTORA": "Distribuidora Alfa",
                "DETENTORA_CNPJ": "11222333000181",
                "RAZAO_SOCIAL_SOLICITANTE": "Filial Alfa",
                "SOLICITANTE_CNPJ": "12345678000271",
            },
            {
                "REGISTRO_ID": "3",
                "PROCESSO_ANATEL": "",
                "RAZAO_SOCIAL_DETENTORA": "Distribuidora Beta",
                "DETENTORA_CNPJ": None,
                "RAZAO_SOCIAL_SOLICITANTE": "Sem documento",
                "SOLICITANTE_CNPJ": None,
            },
        ]
    )
    if drift:
        rows = rows.drop(columns=["PROCESSO_ANATEL"])
    rows.to_excel(path, sheet_name="Contratos Conhecidos", index=False)
    return path


def database(path: Path) -> Path:
    with duckdb.connect(str(path)) as connection:
        connection.execute("CREATE TABLE legal_entity(cnpj VARCHAR, legal_name VARCHAR)")
        connection.execute("INSERT INTO legal_entity VALUES ('12345678000190','Ocupante Alfa')")
    ensure_radar_tables(path)
    return path


def test_download_hash_cache_and_atomic_file(tmp_path: Path):
    source = workbook(tmp_path / "source.xlsx").read_bytes()
    session = Session(source)
    client = AnatelPostesClient(tmp_path / "raw", session=session)
    first = client.download()
    second = client.download()
    assert first.sha256 == hash_file(first.path)
    assert not first.from_cache and second.from_cache
    assert session.calls == 1
    assert not first.path.with_suffix(".xlsx.part").exists()


def test_schema_drift_cnpj_identity_temporality_and_territory(tmp_path: Path):
    db = database(tmp_path / "test.duckdb")
    path = workbook(tmp_path / "postes.xlsx")
    frames, stats = process_workbook(path, database=db, run_id="run:test")
    assert stats["received"] == 3
    assert stats["unique_cnpjs"] == 2
    assert stats["territory_missing"] == 3
    assert set(frames["pole_contract"]["temporal_validity"]) == {"historical_reference", "unknown"}
    identities = frames["candidate_entity"].set_index("canonical_cnpj")["identity_status"]
    assert identities["12345678000190"] == "confirmed"
    assert identities["12345678000271"] == "ambiguous"
    with pytest.raises(PostesSchemaDriftError):
        process_workbook(workbook(tmp_path / "drift.xlsx", drift=True), database=db, run_id="x")


def test_cnpj_numeric_alphanumeric_and_missing():
    assert normalize_cnpj("04.368.865/0001-66") == "04368865000166"
    assert normalize_cnpj("12.ABC.345/01DE-35") == "12ABC34501DE35"
    assert normalize_cnpj(None) is None
    assert normalize_cnpj("curto") is None


def test_idempotence_independence_and_focused_graph(tmp_path: Path):
    db = database(tmp_path / "test.duckdb")
    path = workbook(tmp_path / "postes.xlsx")
    frames, _ = process_workbook(path, database=db, run_id="run:test")
    repository = RadarRepository(db)
    first = repository.persist(frames)
    second = repository.persist(frames)
    assert first["pole_contract"] == 3
    assert second["pole_contract"] == 0
    graph = build_candidate_graph(db, "12345678000190")
    edges = graph_edges(graph)
    assert graph.number_of_nodes() <= 15
    assert any(edge["relação"] == "solicitante em registros" for edge in edges)
    assert all(edge["source"] and edge["method"] and edge["limitation"] for edge in edges)
