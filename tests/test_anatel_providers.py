"""Testes do leitor SCM com ZIPs sintéticos e esquema real da Anatel."""

from __future__ import annotations

import json
import zipfile
from pathlib import Path

import pandas as pd
import pytest

from fiscalizanatel.connectors.anatel_providers import (
    ProviderSchemaError,
    is_valid_cnpj,
    normalize_cnpj,
    process_providers,
)


def provider_row(**overrides: str) -> dict[str, str]:
    row = {
        "Tipo de Identificação": "CNPJ",
        "CNPJ ou CPF": "11.222.333/0001-81",
        "Nome Entidade Prestadora de Serviço": "Prestadora Sintética Ltda.",
        "Nome Fantasia": "Prestadora Sintética",
        "Tipo de Entidade": "Pessoa Jurídica",
        "Tipo de Outorga": "Autorização",
        "Fistel da Outorga": "10000000001",
        "Processo SEI da Outorga": "53500.000001/2026-01",
        "Data Inclusão da Outorga": "01/02/2026",
        "Código e Nome do Serviço da Notificação": "045 - Serviço de Comunicação Multimídia",
        "Fistel da Notificação": "10000000002",
        "Processo SEI da Notificação": "53500.000002/2026-01",
        "Data Inclusão da Notificação": "02/02/2026",
        "Código IBGE do Munícipio do Endereço Sede": "3304557",
        "Nome do Munícipio do Endereço Sede": "Rio de Janeiro",
        "UF do Endereço Sede": "RJ",
    }
    return row | overrides


def write_zip(path: Path, rows: list[dict[str, str]]) -> None:
    csv = pd.DataFrame(rows).to_csv(index=False, sep=";", lineterminator="\n")
    with zipfile.ZipFile(path, "w") as archive:
        archive.writestr("nome_descoberto_dinamicamente.csv", csv.encode("utf-8-sig"))


def test_normalizacao_e_validacao_de_cnpj() -> None:
    assert normalize_cnpj("11.222.333/0001-81") == "11222333000181"
    assert normalize_cnpj("1") == "00000000000001"
    assert normalize_cnpj(None) is None
    assert normalize_cnpj("") == ""
    assert is_valid_cnpj("11222333000181")
    assert not is_valid_cnpj("1122233300018")
    assert not is_valid_cnpj(None)
    assert not is_valid_cnpj("11222333000182")
    assert not is_valid_cnpj("00000000000000")


def test_processa_scm_e_documenta_exclusoes(tmp_path: Path) -> None:
    archive = tmp_path / "prestadoras.zip"
    valid = provider_row()
    rows = [
        valid,
        valid.copy(),
        provider_row(**{"CNPJ ou CPF": "11.222.333/0001-82"}),
        provider_row(
            **{
                "Tipo de Identificação": "CPF",
                "CNPJ ou CPF": "12345678909",
            }
        ),
        provider_row(**{"Código e Nome do Serviço da Notificação": "171 - Outro"}),
    ]
    write_zip(archive, rows)

    artifacts = process_providers(archive, tmp_path / "processed", audit_sample_size=1)
    result = pd.read_parquet(artifacts.parquet)
    report = json.loads(artifacts.quality_report.read_text(encoding="utf-8"))

    assert len(result) == 1
    assert result.loc[0, "cnpj_original"] == "11.222.333/0001-81"
    assert result.loc[0, "cnpj"] == "11222333000181"
    assert result.loc[0, "service_code"] == "045"
    assert bool(result.loc[0, "is_missing_situation"])
    assert bool(result.loc[0, "is_missing_act"])
    assert "Telefone Principal" not in result.columns
    assert report["counts"] == {
        "input_rows": 5,
        "scm_rows": 4,
        "scm_non_cnpj_rows_excluded": 1,
        "scm_invalid_cnpj_rows_excluded": 1,
        "exact_duplicates_removed": 1,
        "output_rows": 1,
        "output_distinct_cnpj": 1,
    }
    assert len(pd.read_csv(artifacts.audit_sample)) == 1


def test_interrompe_quando_coluna_obrigatoria_some(tmp_path: Path) -> None:
    archive = tmp_path / "prestadoras.zip"
    incomplete = provider_row()
    del incomplete["CNPJ ou CPF"]
    write_zip(archive, [incomplete])

    with pytest.raises(ProviderSchemaError, match="CNPJ ou CPF"):
        process_providers(archive, tmp_path / "processed")


def test_interrompe_em_encoding_invalido(tmp_path: Path) -> None:
    archive = tmp_path / "prestadoras.zip"
    with zipfile.ZipFile(archive, "w") as file:
        file.writestr("prestadoras.csv", b"\xff\xfe\x00\x00")

    with pytest.raises(UnicodeDecodeError):
        process_providers(archive, tmp_path / "processed")
