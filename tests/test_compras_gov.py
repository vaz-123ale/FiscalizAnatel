"""Testes do conector e processamento Compras.gov.br."""

import hashlib
from pathlib import Path
from unittest.mock import Mock

import duckdb
import pytest

from fiscalizanatel.connectors.compras_gov.client import ComprasGovClient
from fiscalizanatel.connectors.compras_gov.exceptions import (
    CsvFormatError,
    CsvSchemaError,
    DownloadSizeError,
    IncompleteDownloadError,
)
from fiscalizanatel.connectors.compras_gov.processor import (
    detect_csv,
    normalize_cnpj,
    process_files,
    repair_text,
)
from fiscalizanatel.processing.object_classifier import classify_object

FIXTURES = Path(__file__).parent / "fixtures/compras_gov"
PURCHASES = FIXTURES / "comprasGOV-diario-VW_FT_PNCP_COMPRA-2026-01-26.csv"
RESULTS = FIXTURES / "comprasGOV-diario-VW_DM_PNCP_ITEM_RESULTADO-2026-01-26.csv"


class FakeResponse:
    def __init__(self, content: bytes, declared: int | None = None) -> None:
        self.content = content
        self.headers = {"Content-Length": str(declared if declared is not None else len(content))}

    def __enter__(self):  # noqa: ANN204
        return self

    def __exit__(self, *_args):  # noqa: ANN204
        return False

    def raise_for_status(self) -> None:
        return None

    def iter_content(self, size: int):  # noqa: ANN201
        for start in range(0, len(self.content), size):
            yield self.content[start : start + size]


def _database(path: Path, cnpj: str = "11111111000111") -> None:
    with duckdb.connect(str(path)) as connection:
        connection.execute("CREATE TABLE legal_entity(cnpj VARCHAR, legal_name VARCHAR)")
        connection.execute("INSERT INTO legal_entity VALUES (?, 'ENTIDADE TESTE')", [cnpj])


def test_streaming_hash_atomic_cache(tmp_path: Path) -> None:
    raw = b"a,b\n1,2\n"
    session = Mock()
    session.get.return_value = FakeResponse(raw)
    client = ComprasGovClient(tmp_path, session=session, block_size=3)
    first = client.download("https://repositorio.dados.gov.br/test.csv")
    second = client.download("https://repositorio.dados.gov.br/test.csv")
    assert first.sha256 == hashlib.sha256(raw).hexdigest()
    assert first.path.read_bytes() == raw
    assert second.from_cache
    assert session.get.call_count == 1
    assert not list(tmp_path.glob("*.part"))


def test_size_limit_removes_partial_file(tmp_path: Path) -> None:
    session = Mock()
    session.get.return_value = FakeResponse(b"12345")
    with pytest.raises(DownloadSizeError):
        ComprasGovClient(tmp_path, session=session, max_bytes=4).download(
            "https://repositorio.dados.gov.br/large.csv"
        )
    assert not list(tmp_path.iterdir())


def test_incomplete_download_is_detected(tmp_path: Path) -> None:
    session = Mock()
    session.get.return_value = FakeResponse(b"123", declared=9)
    with pytest.raises(IncompleteDownloadError):
        ComprasGovClient(tmp_path, session=session).download(
            "https://repositorio.dados.gov.br/incomplete.csv"
        )


def test_csv_detection_encoding_and_delimiter(tmp_path: Path) -> None:
    latin = tmp_path / "latin.csv"
    latin.write_bytes("a,b,c,d,e\n1,ação,3,4,5\n".encode("latin1"))
    assert detect_csv(latin) == ("latin1", ",")
    assert repair_text("ContrataÃ§Ã£o") == "Contratação"
    semicolon = tmp_path / "semicolon.csv"
    semicolon.write_text("a;b;c;d;e\n1;2;3;4;5", encoding="utf-8")
    with pytest.raises(CsvFormatError):
        detect_csv(semicolon)


def test_shared_classifier_categories() -> None:
    assert classify_object("Serviço continuado de internet por link dedicado").result == "pertinent"
    assert classify_object("Compra de switch para laboratório").result == "not_pertinent"
    assert classify_object("Plataforma Soluções para Internet").result == "ambiguous"


def test_cnpj_matrix_and_branch_normalization() -> None:
    assert normalize_cnpj("11.111.111/0001-11") == "11111111000111"
    assert normalize_cnpj("11.111.111/0002-00") == "11111111000200"
    assert normalize_cnpj(None) is None


def test_chunk_processing_schema_identity_and_territory(tmp_path: Path) -> None:
    database = tmp_path / "test.duckdb"
    _database(database)
    frames, stats = process_files(
        PURCHASES,
        RESULTS,
        database=database,
        run_id="test-run",
        synthetic=True,
        chunk_size=1,
    )
    assert stats["received"] == 3
    assert stats["pertinent"] == 1
    assert stats["not_pertinent"] == 1
    assert stats["ambiguous"] == 1
    assert len(frames["candidate_entity"]) == 2
    observations = frames["external_observation"]
    assert observations["is_synthetic"].all()
    assert observations["territorial_basis"].eq("purchasing_unit_municipality").all()
    assert observations["territorial_confidence"].eq("low").all()
    confirmed = frames["candidate_entity"].set_index("canonical_cnpj")
    assert confirmed.loc["11111111000111", "identity_status"] == "confirmed"


def test_schema_drift_missing_column(tmp_path: Path) -> None:
    bad = tmp_path / "bad-FT_PNCP_COMPRA-2026-01-26.csv"
    bad.write_text("id_compra,objeto_compra,a,b,c\n1,internet,1,2,3", encoding="utf-8")
    database = tmp_path / "test.duckdb"
    _database(database)
    with pytest.raises(CsvSchemaError):
        process_files(
            bad,
            RESULTS,
            database=database,
            run_id="test-run",
            synthetic=True,
            chunk_size=1,
        )
