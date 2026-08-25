"""Testes da camada de consulta usada pelas páginas Streamlit."""

from pathlib import Path

import duckdb
import pytest

from fiscalizanatel.ui.service import (
    assess_case_from_database,
    municipality_map_metrics,
    review_history,
    save_human_review,
    search_cases,
)

PROJECT_ROOT = Path(__file__).resolve().parents[1]
DATABASE = PROJECT_ROOT / "data/fiscalizanatel.duckdb"


@pytest.mark.skipif(not DATABASE.exists(), reason="Banco reconstruível ainda não foi gerado")
def test_busca_parametrizada_e_assessment_unico_conferem_com_banco() -> None:
    results = search_cases(DATABASE, "Município", "Rio de Janeiro", limit=5)
    assert not results.empty
    case_id = results.iloc[0]["case_id"]

    _, _, computed = assess_case_from_database(DATABASE, case_id)
    with duckdb.connect(str(DATABASE), read_only=True) as connection:
        stored = connection.execute(
            "SELECT class FROM assessment WHERE case_id = ?", [case_id]
        ).fetchone()[0]
    assert computed.classification.value == stored


def test_revisao_humana_e_versionada_em_banco_separado(tmp_path: Path) -> None:
    reviews = tmp_path / "reviews.sqlite3"
    first = save_human_review(
        reviews,
        "case:synthetic",
        "accept",
        "Aceito após conferir todas as evidências apresentadas.",
    )
    second = save_human_review(
        reviews,
        "case:synthetic",
        "adjust",
        "Ajustado após nova conferência documental independente.",
    )
    history = review_history(reviews, "case:synthetic")

    assert first != second
    assert history["review_version"].tolist() == [2, 1]
    assert history["decision"].tolist() == ["adjust", "accept"]


def test_revisao_recusa_justificativa_curta(tmp_path: Path) -> None:
    with pytest.raises(ValueError, match="pelo menos 20 caracteres"):
        save_human_review(tmp_path / "reviews.sqlite3", "case:1", "reject", "muito curta")


@pytest.mark.skipif(not DATABASE.exists(), reason="Banco reconstruÃ­vel ainda nÃ£o foi gerado")
def test_metricas_do_mapa_usam_chave_ibge_e_nao_coordenada_inventada() -> None:
    result = municipality_map_metrics(DATABASE)
    assert not result.empty
    assert result["municipality_code"].astype(str).str.fullmatch(r"\d{7}").all()
    assert {"latitude", "longitude", "coverage"}.isdisjoint(result.columns)
    assert (result["provider_count"] > 0).all()
