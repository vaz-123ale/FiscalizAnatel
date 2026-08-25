"""Leitor auditável da base de prestadoras de telecomunicações da Anatel."""

from __future__ import annotations

import hashlib
import json
import os
import re
import tempfile
import zipfile
from dataclasses import dataclass
from pathlib import Path

import pandas as pd

SERVICE_COLUMN = "Código e Nome do Serviço da Notificação"
MUNICIPALITY_CODE_COLUMN = "Código IBGE do Munícipio do Endereço Sede"
MUNICIPALITY_NAME_COLUMN = "Nome do Munícipio do Endereço Sede"
SCM_CODE = "045"
REQUIRED_COLUMNS = {
    "Tipo de Identificação",
    "CNPJ ou CPF",
    "Nome Entidade Prestadora de Serviço",
    "Nome Fantasia",
    "Tipo de Entidade",
    "Tipo de Outorga",
    "Fistel da Outorga",
    "Processo SEI da Outorga",
    "Data Inclusão da Outorga",
    SERVICE_COLUMN,
    "Fistel da Notificação",
    "Processo SEI da Notificação",
    "Data Inclusão da Notificação",
    MUNICIPALITY_CODE_COLUMN,
    MUNICIPALITY_NAME_COLUMN,
    "UF do Endereço Sede",
}


class ProviderSchemaError(ValueError):
    """Indica que o bruto não atende ao contrato inspecionado."""


@dataclass(frozen=True, slots=True)
class ProviderArtifacts:
    parquet: Path
    quality_report: Path
    audit_sample: Path


def normalize_cnpj(value: object) -> str | None:
    if value is None or pd.isna(value):
        return None
    digits = re.sub(r"\D", "", str(value))
    return digits.zfill(14) if 1 <= len(digits) <= 14 else digits


def is_valid_cnpj(value: str | None) -> bool:
    if value is None or len(value) != 14 or not value.isdigit() or len(set(value)) == 1:
        return False

    def check_digit(base: str, weights: list[int]) -> str:
        products = (int(digit) * weight for digit, weight in zip(base, weights, strict=True))
        remainder = sum(products) % 11
        return str(0 if remainder < 2 else 11 - remainder)

    first = check_digit(value[:12], [5, 4, 3, 2, 9, 8, 7, 6, 5, 4, 3, 2])
    second = check_digit(value[:12] + first, [6, 5, 4, 3, 2, 9, 8, 7, 6, 5, 4, 3, 2])
    return value[-2:] == first + second


def discover_csv_member(archive: zipfile.ZipFile) -> str:
    members = [name for name in archive.namelist() if not name.endswith("/")]
    csv_members = [name for name in members if name.casefold().endswith(".csv")]
    if len(csv_members) != 1:
        raise ProviderSchemaError(
            f"Esperado exatamente um CSV no ZIP; encontrados {len(csv_members)}: {csv_members}"
        )
    return csv_members[0]


def _sha256(path: Path) -> str:
    digest = hashlib.sha256()
    with path.open("rb") as file:
        while chunk := file.read(1024 * 1024):
            digest.update(chunk)
    return digest.hexdigest()


def _atomic_parquet(frame: pd.DataFrame, destination: Path) -> None:
    destination.parent.mkdir(parents=True, exist_ok=True)
    temporary: Path | None = None
    try:
        with tempfile.NamedTemporaryFile(
            dir=destination.parent, prefix=f".{destination.name}.", suffix=".tmp", delete=False
        ) as file:
            temporary = Path(file.name)
        frame.to_parquet(temporary, index=False)
        os.replace(temporary, destination)
        temporary = None
    finally:
        if temporary is not None:
            temporary.unlink(missing_ok=True)


def _atomic_text(content: str, destination: Path) -> None:
    destination.parent.mkdir(parents=True, exist_ok=True)
    temporary: Path | None = None
    try:
        with tempfile.NamedTemporaryFile(
            mode="w",
            encoding="utf-8",
            newline="",
            dir=destination.parent,
            prefix=f".{destination.name}.",
            delete=False,
        ) as file:
            temporary = Path(file.name)
            file.write(content)
            file.flush()
            os.fsync(file.fileno())
        os.replace(temporary, destination)
        temporary = None
    finally:
        if temporary is not None:
            temporary.unlink(missing_ok=True)


def process_providers(
    source_zip: Path,
    output_directory: Path,
    *,
    audit_sample_size: int = 20,
) -> ProviderArtifacts:
    """Extrai SCM com CNPJ válido, sem inferir campos ausentes."""

    source_hash = _sha256(source_zip)
    with zipfile.ZipFile(source_zip) as archive:
        member = discover_csv_member(archive)
        with archive.open(member) as csv_file:
            raw = pd.read_csv(csv_file, sep=";", encoding="utf-8-sig", dtype=str)

    missing_columns = sorted(REQUIRED_COLUMNS - set(raw.columns))
    if missing_columns:
        raise ProviderSchemaError(f"Colunas obrigatórias ausentes: {missing_columns}")

    raw = raw.reset_index(names="source_row_index")
    service_code = raw[SERVICE_COLUMN].str.extract(r"^\s*(\d{3})\b", expand=False)
    scm = raw.loc[service_code.eq(SCM_CODE)].copy()
    scm["cnpj_original"] = scm["CNPJ ou CPF"]
    scm["cnpj"] = scm["cnpj_original"].map(normalize_cnpj)
    scm["cnpj_valid"] = scm["cnpj"].map(is_valid_cnpj)
    scm["identification_is_cnpj"] = scm["Tipo de Identificação"].eq("CNPJ")

    accepted = scm.loc[scm["cnpj_valid"] & scm["identification_is_cnpj"]].copy()
    output = pd.DataFrame(
        {
            "source_row_number": accepted["source_row_index"] + 2,
            "cnpj_original": accepted["cnpj_original"],
            "cnpj": accepted["cnpj"],
            "entity_name": accepted["Nome Entidade Prestadora de Serviço"],
            "trade_name": accepted["Nome Fantasia"],
            "entity_type": accepted["Tipo de Entidade"],
            "grant_type": accepted["Tipo de Outorga"],
            "grant_fistel": accepted["Fistel da Outorga"],
            "grant_process": accepted["Processo SEI da Outorga"],
            "grant_inclusion_date": pd.to_datetime(
                accepted["Data Inclusão da Outorga"], format="%d/%m/%Y", errors="coerce"
            ),
            "service_code": SCM_CODE,
            "service_original": accepted[SERVICE_COLUMN],
            "notification_fistel": accepted["Fistel da Notificação"],
            "notification_process": accepted["Processo SEI da Notificação"],
            "notification_inclusion_date": pd.to_datetime(
                accepted["Data Inclusão da Notificação"], format="%d/%m/%Y", errors="coerce"
            ),
            "headquarters_municipality_code": accepted[MUNICIPALITY_CODE_COLUMN],
            "headquarters_municipality_name": accepted[MUNICIPALITY_NAME_COLUMN],
            "headquarters_state": accepted["UF do Endereço Sede"],
        }
    )
    output["situation_original"] = pd.NA
    output["act_original"] = pd.NA
    output["cnpj_valid"] = True
    output["is_missing_situation"] = True
    output["is_missing_act"] = True
    output["is_missing_grant_date"] = output["grant_inclusion_date"].isna()
    output["is_missing_notification_date"] = output["notification_inclusion_date"].isna()
    for column in (
        "trade_name",
        "entity_type",
        "grant_type",
        "grant_fistel",
        "grant_process",
        "notification_fistel",
        "notification_process",
        "headquarters_municipality_code",
        "headquarters_municipality_name",
        "headquarters_state",
    ):
        output[f"is_missing_{column}"] = output[column].isna() | output[column].eq("")
    output["source_file"] = member
    output["source_sha256"] = source_hash

    identity_columns = [column for column in output.columns if column != "source_row_number"]
    duplicate_mask = output.duplicated(subset=identity_columns, keep="first")
    exact_duplicates_removed = int(duplicate_mask.sum())
    output = output.loc[~duplicate_mask].copy()
    output["record_id"] = (
        output[identity_columns]
        .fillna("")
        .astype(str)
        .agg("|".join, axis=1)
        .map(lambda value: hashlib.sha256(value.encode()).hexdigest())
    )
    output = output.sort_values(["cnpj", "record_id"], kind="stable").reset_index(drop=True)

    artifacts = ProviderArtifacts(
        parquet=output_directory / "prestadoras_scm.parquet",
        quality_report=output_directory / "prestadoras_scm_quality.json",
        audit_sample=output_directory / "prestadoras_scm_audit_sample.csv",
    )
    report = {
        "source_zip": source_zip.as_posix(),
        "source_sha256": source_hash,
        "source_member": member,
        "filter": {"column": SERVICE_COLUMN, "service_code": SCM_CODE},
        "counts": {
            "input_rows": len(raw),
            "scm_rows": len(scm),
            "scm_non_cnpj_rows_excluded": int((~scm["identification_is_cnpj"]).sum()),
            "scm_invalid_cnpj_rows_excluded": int(
                (scm["identification_is_cnpj"] & ~scm["cnpj_valid"]).sum()
            ),
            "exact_duplicates_removed": exact_duplicates_removed,
            "output_rows": len(output),
            "output_distinct_cnpj": int(output["cnpj"].nunique()),
        },
        "missing_source_columns": {"situation": True, "act": True},
        "source_schema_notes": {
            "municipality_columns": "A fonte escreve 'Munícipio'; nomes preservados no contrato."
        },
        "duplicate_rule": (
            "Remove somente linhas idênticas em todos os campos de saída e proveniência."
        ),
        "personal_data_minimization": "Endereço, CEP, telefone e e-mail não são exportados.",
        "output_missing_counts": {
            column: int(output[column].sum())
            for column in output.columns
            if column.startswith("is_missing_")
        },
    }

    _atomic_parquet(output, artifacts.parquet)
    _atomic_text(json.dumps(report, ensure_ascii=False, indent=2) + "\n", artifacts.quality_report)
    sample = output.head(audit_sample_size).to_csv(index=False, lineterminator="\n")
    _atomic_text(sample, artifacts.audit_sample)
    return artifacts
