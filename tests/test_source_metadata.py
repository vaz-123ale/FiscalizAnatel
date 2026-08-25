"""Testes do catálogo produzido pela pesquisa de fontes."""

import csv
import json
from pathlib import Path

PROJECT_ROOT = Path(__file__).resolve().parents[1]


def read_csv(name: str) -> list[dict[str, str]]:
    with (PROJECT_ROOT / "data" / "metadata" / name).open(encoding="utf-8", newline="") as file:
        return list(csv.DictReader(file))


def test_catalogo_registra_as_oito_fontes_na_ordem_definida() -> None:
    fontes = read_csv("fontes.csv")

    assert [int(fonte["ordem"]) for fonte in fontes] == list(range(1, 9))
    assert fontes[0]["id"] == "anatel_prestadoras"
    assert fontes[2]["id"] == "nicbr_asn_blocos"
    assert fontes[5]["papel_mvp"] == "adiado"


def test_manifesto_registra_hashes_das_coletas_locais() -> None:
    coletas = read_csv("coletas.csv")

    assert len(coletas) == 8
    assert all(len(coleta["sha256"]) == 64 for coleta in coletas)
    assert all(coleta["data_hora_coleta_utc"] for coleta in coletas)
    assert any(coleta["arquivo"].endswith(".pdf") for coleta in coletas)


def test_metadados_yaml_e_bloqueio_de_licenca() -> None:
    sources = PROJECT_ROOT / "data" / "metadata" / "sources"
    expected = {
        "anatel_prestadoras.yaml",
        "anatel_acessos_scm.yaml",
        "anatel_postes.yaml",
        "anatel_estacoes_licenciadas.yaml",
        "nicbr_asn_blocos.yaml",
        "ibge_localidades.yaml",
        "ibge_malha_2025.yaml",
    }

    assert {path.name for path in sources.glob("*.yaml")} == expected
    nicbr = (sources / "nicbr_asn_blocos.yaml").read_text(encoding="utf-8")
    assert "status: nao_esclarecida" in nicbr
    assert "status: bloqueada_para_uso_derivado" in nicbr


def test_inspecao_de_acessos_registra_o_recorte_do_mvp() -> None:
    path = PROJECT_ROOT / "data" / "metadata" / "anatel_acessos_2026_inspection.json"
    inspection = json.loads(path.read_text(encoding="utf-8"))

    assert inspection["months"] == [1, 2, 3, 4, 5, 6]
    assert inspection["mvp_municipalities"]["3303500"]["name"] == "Nova Iguaçu"
    assert inspection["mvp_municipalities"]["3304557"]["name"] == "Rio de Janeiro"
