"""Testes das chaves territoriais e da malha versionada."""

from __future__ import annotations

import json
import zipfile
from pathlib import Path

import geopandas as gpd
import pandas as pd
from shapely.geometry import Polygon

from fiscalizanatel.connectors.ibge import process_ibge


def locality(code: int, name: str) -> dict[str, object]:
    return {
        "id": code,
        "nome": name,
        "microrregiao": {"mesorregiao": {"UF": {"id": 33, "sigla": "RJ"}}},
    }


def test_chaves_unicas_e_geometrias_validas(tmp_path: Path) -> None:
    json_path = tmp_path / "municipios.json"
    json_path.write_text(
        json.dumps(
            [locality(3304557, "Rio de Janeiro"), locality(3303500, "Nova Iguaçu")],
            ensure_ascii=False,
        ),
        encoding="utf-8",
    )
    shape_dir = tmp_path / "shape"
    shape_dir.mkdir()
    mesh = gpd.GeoDataFrame(
        {
            "CD_MUN": ["3304557", "3303500"],
            "NM_MUN": ["Rio de Janeiro", "Nova Iguaçu"],
            "SIGLA_UF": ["RJ", "RJ"],
        },
        geometry=[
            Polygon([(0, 0), (1, 0), (1, 1), (0, 0)]),
            Polygon([(2, 0), (3, 0), (3, 1), (2, 0)]),
        ],
        crs="EPSG:4674",
    )
    shape_path = shape_dir / "RJ_Municipios_2025.shp"
    mesh.to_file(shape_path)
    zip_path = tmp_path / "malha.zip"
    with zipfile.ZipFile(zip_path, "w") as archive:
        for file in shape_dir.iterdir():
            archive.write(file, file.name)

    paths = process_ibge(json_path, zip_path, tmp_path / "processed")
    municipalities = pd.read_parquet(paths["municipality"])
    geometry = gpd.read_parquet(paths["mesh"])

    assert municipalities["municipality_code"].value_counts().to_dict() == {
        "3304557": 1,
        "3303500": 1,
    }
    assert municipalities["state"].unique().tolist() == ["RJ"]
    assert municipalities["state_code"].unique().tolist() == ["33"]
    assert geometry["mesh_year"].unique().tolist() == [2025]
    assert geometry.crs.to_epsg() == 4674
    assert geometry.geometry.is_valid.all()
