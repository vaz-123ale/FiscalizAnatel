"""Constrói os Parquets canônicos do modelo mínimo de proveniência."""

from __future__ import annotations

import hashlib
import json
import os
import tempfile
from pathlib import Path

import pandas as pd

from fiscalizanatel.rules.batch import evaluate_case_tables

SOURCE_POLICY = {
    "anatel_prestadoras": {
        "license": "licença aberta; atribuição à Anatel",
        "period": (None, "2026-08-23"),
        "schema": "prestadoras_v2026-08",
        "limitations": ["sem situação explícita", "sede não representa cobertura"],
    },
    "anatel_acessos_scm": {
        "license": "licença aberta; atribuição à Anatel",
        "period": ("2007-03", "2026-06"),
        "schema": "acessos_longo_v2021+",
        "limitations": ["dados declarados", "meses não representam assinantes únicos"],
    },
    "nicbr_asn_blocos": {
        "license": "não esclarecida; uso derivado bloqueado",
        "period": (None, "2026-08-21"),
        "schema": "asn-org-cnpj-prefixos_pipe",
        "limitations": ["fora do MVP", "acesso público não equivale a licença de reutilização"],
    },
    "ibge_localidades": {
        "license": "dados públicos do IBGE; atribuição da fonte",
        "period": (None, None),
        "schema": "api_localidades_v1",
        "limitations": ["API sem instante de vigência no payload"],
    },
    "ibge_malha_2025": {
        "license": "CC BY 4.0; atribuição ao IBGE",
        "period": ("2025", "2025"),
        "schema": "malha_municipal_2025_epsg4674",
        "limitations": ["limites aproximados", "não representa cobertura"],
    },
}
MAIN_FILES = {
    "prestadoras_servicos_telecomunicacoes.zip",
    "acessos_banda_larga_fixa.zip",
    "nicbr-asn-blk-latest.txt",
    "municipios_rj.json",
    "RJ_Municipios_2025.zip",
}


def stable_id(namespace: str, *values: object) -> str:
    encoded = "|".join("" if value is None else str(value) for value in values)
    return f"{namespace}:{hashlib.sha256(encoded.encode()).hexdigest()}"


def _write_parquet(frame: pd.DataFrame, destination: Path) -> None:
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


def _json_values(series: pd.Series) -> str:
    values = sorted({str(value) for value in series.dropna() if str(value)})
    return json.dumps(values, ensure_ascii=False)


def build_source_snapshot(metadata_directory: Path) -> pd.DataFrame:
    manifest = pd.read_csv(metadata_directory / "coletas.csv", dtype=str)
    catalog = pd.read_csv(metadata_directory / "fontes.csv", dtype=str).set_index("id")
    manifest = manifest.loc[manifest["arquivo"].isin(MAIN_FILES)].copy()
    rows: list[dict[str, object]] = []
    for row in manifest.to_dict("records"):
        policy = SOURCE_POLICY[row["fonte_id"]]
        collected_at = pd.to_datetime(row["data_hora_coleta_utc"], utc=True)
        snapshot_id = stable_id(
            "snapshot", row["fonte_id"], collected_at.isoformat(), row["sha256"]
        )
        rows.append(
            {
                "source_snapshot_id": snapshot_id,
                "evidence_id": snapshot_id,
                "source_id": row["fonte_id"],
                "collected_at": collected_at,
                "url": catalog.loc[row["fonte_id"], "url_oficial"],
                "sha256": row["sha256"].lower(),
                "license": policy["license"],
                "file_path": row["caminho_relativo"],
                "period_start": policy["period"][0],
                "period_end": policy["period"][1],
                "schema_version": policy["schema"],
                "limitations_json": json.dumps(policy["limitations"], ensure_ascii=False),
            }
        )
    result = pd.DataFrame(rows).sort_values(["source_id", "collected_at"])
    if result.duplicated(["source_id", "collected_at"]).any():
        raise ValueError("Chave duplicada em source_snapshot.")
    return result


def build_model_parquets(project_root: Path) -> dict[str, Path]:
    """Materializa todas as tabelas antes da criação do DuckDB."""

    processed = project_root / "data/processed"
    snapshots = build_source_snapshot(project_root / "data/metadata")
    snapshot_by_source = snapshots.set_index("source_id")
    provider_snapshot = snapshot_by_source.loc["anatel_prestadoras"]
    access_snapshot = snapshot_by_source.loc["anatel_acessos_scm"]
    providers = pd.read_parquet(processed / "prestadoras_scm.parquet")
    accesses = pd.read_parquet(processed / "acessos_scm_municipio_mes.parquet")

    entities = providers.sort_values("record_id").drop_duplicates("cnpj").copy()
    entities["valid_from"] = provider_snapshot["collected_at"]
    entities["legal_entity_id"] = entities["cnpj"].map(
        lambda cnpj: stable_id("entity", cnpj, provider_snapshot["collected_at"])
    )
    entities["evidence_id"] = entities["record_id"].map(
        lambda record: stable_id("evidence", provider_snapshot["source_snapshot_id"], record)
    )
    legal_entity = entities[
        ["legal_entity_id", "cnpj", "valid_from", "entity_name", "trade_name", "evidence_id"]
    ].rename(columns={"entity_name": "legal_name"})
    legal_entity["situation"] = pd.NA
    legal_entity["source_id"] = "anatel_prestadoras"
    legal_entity["is_missing_situation"] = True

    grouped_authorizations = providers.groupby(["cnpj", "service_code"], as_index=False).agg(
        grant_types_json=("grant_type", _json_values),
        grant_fistels_json=("grant_fistel", _json_values),
        grant_processes_json=("grant_process", _json_values),
        notification_fistels_json=("notification_fistel", _json_values),
        notification_processes_json=("notification_process", _json_values),
        grant_dates_json=("grant_inclusion_date", _json_values),
        notification_dates_json=("notification_inclusion_date", _json_values),
        source_record_ids_json=("record_id", _json_values),
    )
    grouped_authorizations["valid_from"] = provider_snapshot["collected_at"]
    grouped_authorizations["authorization_id"] = grouped_authorizations.apply(
        lambda row: stable_id("authorization", row["cnpj"], row["service_code"], row["valid_from"]),
        axis=1,
    )
    grouped_authorizations["situation"] = pd.NA
    grouped_authorizations["act"] = pd.NA
    grouped_authorizations["is_missing_situation"] = True
    grouped_authorizations["is_missing_act"] = True
    grouped_authorizations["source_id"] = "anatel_prestadoras"
    grouped_authorizations["evidence_id"] = grouped_authorizations["authorization_id"].map(
        lambda identifier: stable_id(
            "evidence", provider_snapshot["source_snapshot_id"], identifier
        )
    )
    authorization = grouped_authorizations

    declared = accesses.groupby(
        [
            "cnpj",
            "provider_name",
            "municipality_code",
            "municipality_name",
            "state",
            "reference_date",
        ],
        dropna=False,
        as_index=False,
    ).agg(accesses=("accesses", "sum"), technologies_json=("technology", _json_values))
    declared["declared_access_id"] = declared.apply(
        lambda row: stable_id(
            "access",
            row["cnpj"],
            row["provider_name"],
            row["municipality_code"],
            row["reference_date"],
        ),
        axis=1,
    )
    declared["source_id"] = "anatel_acessos_scm"
    declared["evidence_id"] = declared["declared_access_id"].map(
        lambda identifier: stable_id("evidence", access_snapshot["source_snapshot_id"], identifier)
    )
    declared_access = declared

    entity_ids = legal_entity.set_index("cnpj")["legal_entity_id"]
    edges: list[dict[str, object]] = []
    for target_table, target_column, relation in (
        (authorization, "authorization_id", "entity_has_scm_record"),
        (declared_access, "declared_access_id", "entity_declared_access"),
    ):
        edge_columns = ["cnpj", target_column, "evidence_id", "source_id"]
        if relation == "entity_declared_access":
            edge_columns.append("reference_date")
        for row in target_table[edge_columns].to_dict("records"):
            if row["cnpj"] not in entity_ids:
                continue
            valid_from = (
                row["reference_date"]
                if relation == "entity_declared_access"
                else provider_snapshot["collected_at"]
            )
            edge_id = stable_id(
                "edge", entity_ids[row["cnpj"]], row[target_column], relation, valid_from
            )
            edges.append(
                {
                    "identity_edge_id": edge_id,
                    "from_id": entity_ids[row["cnpj"]],
                    "to_id": row[target_column],
                    "relation": relation,
                    "valid_from": valid_from,
                    "method": "exact_normalized_cnpj",
                    "identity_level": "A",
                    "decision": "accepted",
                    "confidence": 1.0,
                    "evidence_id": row["evidence_id"],
                    "alternatives_json": "[]",
                    "review_status": "accepted_automatic",
                    "source_id": row["source_id"],
                }
            )
    identity_edge = pd.DataFrame(edges)
    identity_candidate = pd.DataFrame(
        columns=[
            "identity_candidate_id",
            "from_id",
            "to_id",
            "identity_level",
            "action",
            "method",
            "confidence",
            "name_similarity",
            "evidence_json",
            "review_status",
            "source_id",
            "evidence_id",
        ]
    )

    internet_resource = pd.DataFrame(
        columns=[
            "internet_resource_id",
            "asn",
            "prefix",
            "ip_version",
            "cnpj",
            "valid_from",
            "source_id",
            "evidence_id",
        ]
    )
    technical_source_available = not internet_resource.empty
    rule_result, assessment = evaluate_case_tables(
        legal_entity,
        authorization,
        declared_access,
        identity_candidate,
        internet_resource,
        technical_source_available=technical_source_available,
    )
    tables = {
        "source_snapshot": snapshots,
        "legal_entity": legal_entity,
        "authorization": authorization,
        "declared_access": declared_access,
        "internet_resource": internet_resource,
        "identity_edge": identity_edge,
        "identity_candidate": identity_candidate,
        "rule_result": rule_result,
        "assessment": assessment,
    }
    paths: dict[str, Path] = {}
    for name, table in tables.items():
        path = processed / f"{name}.parquet"
        _write_parquet(table, path)
        paths[name] = path
    return paths
