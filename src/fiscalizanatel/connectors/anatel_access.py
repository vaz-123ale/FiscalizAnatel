"""Leitor mensal municipal de acessos SCM publicados pela Anatel."""

from __future__ import annotations

import hashlib
import json
import os
import re
import tempfile
import zipfile
from pathlib import Path

import pandas as pd

TARGET_MUNICIPALITIES = {"3303500": "Nova Iguaçu", "3304557": "Rio de Janeiro"}
REQUIRED = {
    "Ano",
    "Mês",
    "Empresa",
    "CNPJ",
    "UF",
    "Município",
    "Código IBGE Município",
    "Tecnologia",
    "Acessos",
}


class AccessSchemaError(ValueError):
    """Indica esquema incompatível ou valores que inviabilizam a série."""


def _sha256(path: Path) -> str:
    digest = hashlib.sha256()
    with path.open("rb") as file:
        while chunk := file.read(1024 * 1024):
            digest.update(chunk)
    return digest.hexdigest()


def _normalize_cnpj(value: object) -> str | None:
    if value is None or pd.isna(value):
        return None
    digits = re.sub(r"\D", "", str(value))
    return digits.zfill(14) if digits else None


def _atomic_parquet(frame: pd.DataFrame, destination: Path) -> None:
    destination.parent.mkdir(parents=True, exist_ok=True)
    temporary: Path | None = None
    try:
        with tempfile.NamedTemporaryFile(dir=destination.parent, delete=False) as file:
            temporary = Path(file.name)
        frame.to_parquet(temporary, index=False)
        os.replace(temporary, destination)
        temporary = None
    finally:
        if temporary is not None:
            temporary.unlink(missing_ok=True)


def _atomic_json(value: dict[str, object], destination: Path) -> None:
    destination.parent.mkdir(parents=True, exist_ok=True)
    payload = (json.dumps(value, ensure_ascii=False, indent=2) + "\n").encode()
    temporary: Path | None = None
    try:
        with tempfile.NamedTemporaryFile(dir=destination.parent, delete=False) as file:
            temporary = Path(file.name)
            file.write(payload)
            file.flush()
            os.fsync(file.fileno())
        os.replace(temporary, destination)
        temporary = None
    finally:
        if temporary is not None:
            temporary.unlink(missing_ok=True)


def process_accesses(
    source_zip: Path,
    output_directory: Path,
    *,
    years: tuple[int, ...] = (2025, 2026),
    chunksize: int = 250_000,
) -> dict[str, Path]:
    """Gera série de 12–24 meses e fotografia do último mês disponível."""

    selected: list[pd.DataFrame] = []
    input_rows = 0
    fallback_used = False
    members_used: list[str] = []
    with zipfile.ZipFile(source_zip) as archive:
        for year in years:
            member = f"Acessos_Banda_Larga_Fixa_{year}.csv"
            if member not in archive.namelist():
                raise AccessSchemaError(f"Membro anual ausente: {member}")
            members_used.append(member)
            with archive.open(member) as file:
                iterator = pd.read_csv(
                    file,
                    sep=";",
                    encoding="utf-8-sig",
                    dtype=str,
                    chunksize=chunksize,
                )
                for chunk in iterator:
                    missing = sorted(REQUIRED - set(chunk.columns))
                    if missing:
                        raise AccessSchemaError(f"Colunas obrigatórias ausentes: {missing}")
                    input_rows += len(chunk)
                    codes = chunk["Código IBGE Município"].str.replace(r"\D", "", regex=True)
                    mask = codes.isin(TARGET_MUNICIPALITIES)
                    if "Código IBGE Município" not in chunk or codes.isna().all():
                        fallback_used = True
                        mask = chunk["UF"].eq("RJ") & chunk["Município"].isin(
                            TARGET_MUNICIPALITIES.values()
                        )
                    part = chunk.loc[mask, list(REQUIRED)].copy()
                    part["municipality_code"] = codes.loc[mask]
                    selected.append(part)

    if not selected:
        raise AccessSchemaError("O recorte municipal não retornou registros.")
    raw = pd.concat(selected, ignore_index=True)
    raw["accesses"] = pd.to_numeric(raw["Acessos"], errors="raise").astype("int64")
    if raw["accesses"].lt(0).any():
        raise AccessSchemaError("Acessos negativos encontrados no bruto.")
    raw["reference_date"] = pd.to_datetime(
        {"year": raw["Ano"].astype(int), "month": raw["Mês"].astype(int), "day": 1}
    )
    raw["cnpj_original"] = raw["CNPJ"]
    raw["cnpj"] = raw["CNPJ"].map(_normalize_cnpj)
    raw_selected_sum = int(raw["accesses"].sum())

    dimensions = [
        "reference_date",
        "municipality_code",
        "Município",
        "UF",
        "cnpj",
        "cnpj_original",
        "Empresa",
        "Tecnologia",
    ]
    series = (
        raw.groupby(dimensions, dropna=False, as_index=False)["accesses"]
        .sum()
        .rename(
            columns={
                "Município": "municipality_name",
                "UF": "state",
                "Empresa": "provider_name",
                "Tecnologia": "technology",
            }
        )
        .sort_values(["reference_date", "municipality_code", "cnpj", "technology"])
    )
    processed_sum = int(series["accesses"].sum())
    if processed_sum != raw_selected_sum:
        raise AccessSchemaError("A soma tratada diverge da seleção bruta.")
    latest_date = series["reference_date"].max()
    latest = series.loc[series["reference_date"].eq(latest_date)].reset_index(drop=True)

    source_hash = _sha256(source_zip)
    series["source_sha256"] = source_hash
    latest["source_sha256"] = source_hash
    paths = {
        "series": output_directory / "acessos_scm_municipio_mes.parquet",
        "latest": output_directory / "acessos_scm_latest.parquet",
        "quality": output_directory / "acessos_scm_quality.json",
    }
    _atomic_parquet(series, paths["series"])
    _atomic_parquet(latest, paths["latest"])
    report: dict[str, object] = {
        "source_zip": source_zip.as_posix(),
        "source_sha256": source_hash,
        "members_used": members_used,
        "input_rows_scanned": input_rows,
        "selected_raw_rows": len(raw),
        "output_rows": len(series),
        "latest_rows": len(latest),
        "first_month": series["reference_date"].min().strftime("%Y-%m"),
        "latest_month": latest_date.strftime("%Y-%m"),
        "raw_selected_accesses": raw_selected_sum,
        "processed_accesses": processed_sum,
        "latest_accesses": int(latest["accesses"].sum()),
        "municipality_filter": "Código IBGE Município",
        "name_uf_fallback_used": fallback_used,
        "negative_accesses": 0,
    }
    _atomic_json(report, paths["quality"])
    return paths
