"""Testes do recorte municipal mensal de acessos SCM."""

from __future__ import annotations

import json
import zipfile
from pathlib import Path

import pandas as pd

from fiscalizanatel.connectors.anatel_access import process_accesses


def test_serie_e_ultimo_mes_conferem_com_bruto(tmp_path: Path) -> None:
    columns = [
        "Ano",
        "Mês",
        "Empresa",
        "CNPJ",
        "UF",
        "Município",
        "Código IBGE Município",
        "Tecnologia",
        "Acessos",
    ]
    archive_path = tmp_path / "acessos.zip"
    with zipfile.ZipFile(archive_path, "w") as archive:
        for year, rows in {
            2025: [
                [2025, 12, "A", "11222333000181", "RJ", "Rio de Janeiro", "3304557", "Fibra", 10],
                [2025, 12, "X", "11222333000181", "SP", "São Paulo", "3550308", "Fibra", 99],
                [2025, 12, "H", "11222333000181", "SP", "Rio de Janeiro", "3599999", "Fibra", 77],
            ],
            2026: [
                [2026, 1, "A", "11222333000181", "RJ", "Rio de Janeiro", "3304557", "Fibra", 12],
                [2026, 1, "B", "11444777000161", "RJ", "Nova Iguaçu", "3303500", "Rádio", 3],
            ],
        }.items():
            csv = pd.DataFrame(rows, columns=columns).to_csv(index=False, sep=";")
            archive.writestr(f"Acessos_Banda_Larga_Fixa_{year}.csv", csv.encode("utf-8-sig"))

    paths = process_accesses(archive_path, tmp_path / "processed", chunksize=1)
    series = pd.read_parquet(paths["series"])
    latest = pd.read_parquet(paths["latest"])
    report = json.loads(paths["quality"].read_text(encoding="utf-8"))

    assert series["accesses"].sum() == 25
    assert latest["accesses"].sum() == 15
    assert latest["reference_date"].dt.strftime("%Y-%m").unique().tolist() == ["2026-01"]
    assert set(series["municipality_code"]) == {"3303500", "3304557"}
    assert set(series["state"]) == {"RJ"}
    assert report["raw_selected_accesses"] == report["processed_accesses"] == 25
    assert report["name_uf_fallback_used"] is False
    assert report["negative_accesses"] == 0
