"""Chaves municipais e malha versionada do IBGE."""

from __future__ import annotations

import hashlib
import json
import os
import tempfile
from pathlib import Path

import geopandas as gpd
import pandas as pd

EXPECTED = {"3304557": "Rio de Janeiro", "3303500": "Nova Iguaçu"}


class IbgeDataError(ValueError):
    """Indica quebra das chaves ou da integridade territorial esperada."""


def _sha256(path: Path) -> str:
    digest = hashlib.sha256()
    with path.open("rb") as file:
        while chunk := file.read(1024 * 1024):
            digest.update(chunk)
    return digest.hexdigest()


def _temporary_path(destination: Path) -> Path:
    destination.parent.mkdir(parents=True, exist_ok=True)
    with tempfile.NamedTemporaryFile(dir=destination.parent, delete=False) as file:
        return Path(file.name)


def _replace_parquet(frame: pd.DataFrame, destination: Path) -> None:
    temporary = _temporary_path(destination)
    try:
        frame.to_parquet(temporary, index=False)
        os.replace(temporary, destination)
    finally:
        temporary.unlink(missing_ok=True)


def _replace_geoparquet(frame: gpd.GeoDataFrame, destination: Path) -> None:
    temporary = _temporary_path(destination)
    try:
        frame.to_parquet(temporary, index=False)
        os.replace(temporary, destination)
    finally:
        temporary.unlink(missing_ok=True)


def process_ibge(
    municipalities_json: Path,
    municipal_mesh_zip: Path,
    output_directory: Path,
    *,
    mesh_year: int = 2025,
) -> dict[str, Path]:
    """Produz tabela oficial de chaves e GeoParquet de uma única edição."""

    payload = json.loads(municipalities_json.read_text(encoding="utf-8-sig"))
    municipality = pd.DataFrame(
        {
            "municipality_code": [str(item["id"]) for item in payload],
            "municipality_name": [item["nome"] for item in payload],
            "state_code": [
                str(item["microrregiao"]["mesorregiao"]["UF"]["id"]) for item in payload
            ],
            "state": [item["microrregiao"]["mesorregiao"]["UF"]["sigla"] for item in payload],
        }
    )
    if municipality["municipality_code"].duplicated().any():
        raise IbgeDataError("Código municipal duplicado na API de localidades.")
    for code, name in EXPECTED.items():
        matches = municipality.loc[municipality["municipality_code"].eq(code)]
        if len(matches) != 1 or matches.iloc[0]["municipality_name"] != name:
            raise IbgeDataError(f"Chave municipal esperada ausente ou divergente: {code} {name}")
    municipality["source_sha256"] = _sha256(municipalities_json)

    mesh = gpd.read_file(f"zip://{municipal_mesh_zip.resolve().as_posix()}")
    required = {"CD_MUN", "NM_MUN", "SIGLA_UF", "geometry"}
    missing = sorted(required - set(mesh.columns))
    if missing:
        raise IbgeDataError(f"Colunas ausentes na malha: {missing}")
    if mesh.crs is None or mesh.crs.to_epsg() != 4674:
        raise IbgeDataError(f"CRS inesperado na malha: {mesh.crs}")
    if mesh["CD_MUN"].duplicated().any():
        raise IbgeDataError("Código municipal duplicado na malha.")
    has_bad_geometry = (
        mesh.geometry.isna().any()
        or mesh.geometry.is_empty.any()
        or not mesh.geometry.is_valid.all()
    )
    if has_bad_geometry:
        raise IbgeDataError("A malha contém geometria ausente, vazia ou inválida.")
    mesh = mesh.rename(
        columns={"CD_MUN": "municipality_code", "NM_MUN": "municipality_name", "SIGLA_UF": "state"}
    )
    mesh["mesh_year"] = mesh_year
    mesh["source_sha256"] = _sha256(municipal_mesh_zip)
    if set(EXPECTED) - set(mesh["municipality_code"]):
        raise IbgeDataError("Os municípios do MVP não estão ambos presentes na malha.")

    paths = {
        "municipality": output_directory / "municipality.parquet",
        "mesh": output_directory / f"municipalities_rj_{mesh_year}.parquet",
    }
    _replace_parquet(municipality, paths["municipality"])
    _replace_geoparquet(mesh, paths["mesh"])
    return paths
