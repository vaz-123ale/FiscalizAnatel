"""Normalização fiel da listagem pública de registros conhecidos pela Anatel."""

from __future__ import annotations

import hashlib
import re
from datetime import UTC, datetime, timedelta
from pathlib import Path

import duckdb
import pandas as pd

from fiscalizanatel.connectors.anatel_postes.client import (
    PUBLIC_LISTING_URL,
    SCHEMA_VERSION,
    hash_file,
)
from fiscalizanatel.connectors.anatel_postes.exceptions import PostesSchemaDriftError
from fiscalizanatel.radar.repository import json_text

SHEET = "Contratos Conhecidos"
REQUIRED = {
    "REGISTRO_ID",
    "PROCESSO_ANATEL",
    "RAZAO_SOCIAL_DETENTORA",
    "DETENTORA_CNPJ",
    "RAZAO_SOCIAL_SOLICITANTE",
    "SOLICITANTE_CNPJ",
}


def normalize_cnpj(value: object) -> str | None:
    if value is None or pd.isna(value):
        return None
    compact = re.sub(r"[^A-Z0-9]", "", str(value).upper())
    return (
        compact.zfill(14)
        if compact.isdigit() and 1 <= len(compact) <= 14
        else (compact if len(compact) == 14 else None)
    )


def repair_text(value: object) -> str:
    text = "" if value is None or pd.isna(value) else str(value).strip()
    try:
        return text.encode("latin1").decode("utf-8")
    except (UnicodeEncodeError, UnicodeDecodeError):
        return text


def stable_id(namespace: str, *parts: object) -> str:
    value = "|".join("" if part is None else str(part) for part in parts)
    return f"{namespace}:{hashlib.sha256(value.encode()).hexdigest()}"


def _year(process: object) -> int | None:
    match = re.search(r"/(20\d{2})-", str(process or ""))
    return int(match.group(1)) if match else None


def _reference_sets(database: Path) -> tuple[set[str], set[str], set[str]]:
    with duckdb.connect(str(database), read_only=True) as connection:
        tables = {row[0] for row in connection.execute("SHOW TABLES").fetchall()}
        scm = (
            {
                str(row[0]).upper()
                for row in connection.execute(
                    "SELECT DISTINCT cnpj FROM legal_entity WHERE cnpj IS NOT NULL"
                ).fetchall()
            }
            if "legal_entity" in tables
            else set()
        )
        compras = (
            {
                str(row[0]).upper()
                for row in connection.execute(
                    "SELECT DISTINCT cnpj_normalized FROM external_observation "
                    "WHERE source_type='compras_gov_open_data' AND cnpj_normalized IS NOT NULL"
                ).fetchall()
            }
            if "external_observation" in tables
            else set()
        )
        roots = {value[:8] for value in scm}
    return scm, roots, compras


def process_workbook(
    path: Path,
    *,
    database: Path,
    run_id: str,
    synthetic: bool = False,
) -> tuple[dict[str, pd.DataFrame], dict[str, object]]:
    if not path.exists():
        raise FileNotFoundError(path)
    try:
        workbook = pd.ExcelFile(path)
        if SHEET not in workbook.sheet_names:
            raise PostesSchemaDriftError(f"Aba obrigatória ausente: {SHEET}")
        raw = pd.read_excel(path, sheet_name=SHEET, dtype=str)
    except (ValueError, OSError) as error:
        raise PostesSchemaDriftError("XLSX inválido ou ilegível.") from error
    missing = REQUIRED.difference(raw.columns)
    if missing:
        raise PostesSchemaDriftError(f"Colunas obrigatórias ausentes: {sorted(missing)}")

    digest = hash_file(path)
    collected = datetime.fromtimestamp(path.stat().st_mtime, UTC)
    scm, scm_roots, compras = _reference_sets(database)
    contracts: list[dict[str, object]] = []
    observations: list[dict[str, object]] = []
    candidates: dict[str, dict[str, object]] = {}
    links: list[dict[str, object]] = []
    evidences: list[dict[str, object]] = []
    rejected = matched = not_located = ambiguous = compras_matches = 0

    for line, item in enumerate(raw.to_dict("records"), start=2):
        record_id = str(item.get("REGISTRO_ID") or "").strip()
        if not record_id:
            rejected += 1
            continue
        holder_cnpj = normalize_cnpj(item.get("DETENTORA_CNPJ"))
        requester_cnpj = normalize_cnpj(item.get("SOLICITANTE_CNPJ"))
        requester_name = repair_text(item.get("RAZAO_SOCIAL_SOLICITANTE"))
        holder_name = repair_text(item.get("RAZAO_SOCIAL_DETENTORA"))
        process = repair_text(item.get("PROCESSO_ANATEL")) or None
        reference_year = _year(process)
        temporal = "historical_reference" if reference_year and reference_year < 2025 else "unknown"
        if requester_cnpj in scm:
            identity, method, confidence = "confirmed", "exact_cnpj", 1.0
            matched += 1
        elif requester_cnpj and requester_cnpj[:8] in scm_roots:
            identity, method, confidence = "ambiguous", "cnpj_root", 0.5
            ambiguous += 1
        elif requester_cnpj:
            identity, method, confidence = "not_located", "cnpj_not_located", 0.0
            not_located += 1
        else:
            identity, method, confidence = "insufficient", "missing_cnpj", 0.0
        compras_match = bool(requester_cnpj and requester_cnpj in compras)
        compras_matches += int(compras_match)
        contract_id = f"anatel-postes:{record_id}:{digest[:12]}"
        limitations = (
            "A listagem pública registra processo, detentora e solicitante; não informa contrato, "
            "vigência, município, UF, ocupação efetiva ou situação atual. O ano do processo não é "
            "data do contrato."
        )
        contracts.append(
            {
                "pole_record_id": contract_id,
                "official_record_id": record_id,
                "anatel_process": process,
                "holder_legal_name": holder_name,
                "holder_cnpj_raw": item.get("DETENTORA_CNPJ"),
                "holder_cnpj_normalized": holder_cnpj,
                "occupant_legal_name": requester_name,
                "occupant_cnpj_raw": item.get("SOLICITANTE_CNPJ"),
                "occupant_cnpj_normalized": requester_cnpj,
                "contract_identifier": None,
                "municipality_code": None,
                "municipality_name": None,
                "uf": None,
                "valid_from": None,
                "valid_to": None,
                "reference_year": reference_year,
                "temporal_validity": temporal,
                "territorial_status": "not_determined",
                "identity_status": identity,
                "scm_match": identity == "confirmed",
                "compras_gov_match": compras_match,
                "independence_group": f"anatel-postes-process:{process or record_id}",
                "source_process": "anatel_known_pole_sharing_records",
                "evidence_origin": "public_granular_listing",
                "source_url": PUBLIC_LISTING_URL,
                "source_filename": path.name,
                "source_row_number": line,
                "content_hash": digest,
                "parser_version": SCHEMA_VERSION,
                "run_id": run_id,
                "is_synthetic": synthetic,
                "limitations": limitations,
            }
        )
        if not requester_cnpj:
            continue
        observation_id = stable_id("postes-observation", digest, record_id, requester_cnpj)
        candidate_id = stable_id("postes-candidate", requester_cnpj)
        claim = f"Vínculo documental em registro Anatel com {holder_name}"
        observations.append(
            {
                "observation_id": observation_id,
                "source_id": "anatel_postes_fixture" if synthetic else "anatel_postes_public",
                "observed_at": datetime(reference_year, 1, 1, tzinfo=UTC)
                if reference_year
                else collected,
                "collected_at": collected,
                "observation_type": "pole_sharing_record",
                "raw_reference": process or record_id,
                "public_url": PUBLIC_LISTING_URL,
                "content_hash": digest,
                "municipality_code": None,
                "territory_relation": "not_determined",
                "brand_name": None,
                "legal_name": requester_name,
                "cnpj_raw": item.get("SOLICITANTE_CNPJ"),
                "cnpj_normalized": requester_cnpj,
                "domain": None,
                "phone_hash": None,
                "ip_prefix_masked": None,
                "asn": None,
                "text_excerpt": claim,
                "relevance": "documented_link",
                "matched_terms_json": json_text(
                    {
                        "holder": holder_name,
                        "holder_cnpj": holder_cnpj,
                        "scm_match": identity,
                        "compras_gov_match": compras_match,
                    }
                ),
                "is_synthetic": synthetic,
                "personal_data_present": False,
                "retention_until": collected + timedelta(days=730),
                "parser_version": SCHEMA_VERSION,
                "source_snapshot_id": f"anatel-postes:{digest}",
                "run_id": run_id,
                "independence_group": f"anatel-postes-process:{process or record_id}",
                "limitations": limitations,
                "source_type": "anatel_postes_public",
                "source_name": "Anatel – registros públicos de postes",
                "source_filename": path.name,
                "source_row_number": line,
                "object_text": claim,
                "contracting_org": holder_name,
                "purchasing_unit": None,
                "supplier_official_id": requester_cnpj,
                "territorial_basis": "not_available",
                "territorial_confidence": "none",
                "territorial_limitations": "Município e UF não existem no arquivo público.",
                "classification_json": json_text(
                    {
                        "group_a": identity == "confirmed",
                        "group_b": identity == "not_located",
                        "group_c": compras_match,
                        "group_d": "not_comparable_without_territory",
                    }
                ),
            }
        )
        candidates.setdefault(
            candidate_id,
            {
                "candidate_id": candidate_id,
                "canonical_name": requester_name,
                "canonical_cnpj": requester_cnpj,
                "candidate_status": "pending_review",
                "identity_confidence": confidence,
                "identity_method": method,
                "identity_status": identity,
                "regulatory_status": (
                    "Correspondência SCM localizada por CNPJ completo."
                    if identity == "confirmed"
                    else "Autorização não localizada no snapshot consultado; requer revisão."
                ),
                "evidence_strength": "strong" if compras_match else "moderate",
                "first_seen": collected,
                "last_seen": collected,
                "real_or_demo": "fixture" if synthetic else "real",
                "created_by": "anatel_postes_pipeline",
                "model_version": SCHEMA_VERSION,
                "next_action": "Revisar identidade, período e ausência territorial",
                "matching_fields_json": json_text(["cnpj"] if identity == "confirmed" else []),
                "contradicting_fields_json": "[]",
                "run_id": run_id,
            },
        )
        links.append(
            {
                "link_id": stable_id("postes-link", candidate_id, observation_id),
                "candidate_id": candidate_id,
                "observation_id": observation_id,
                "link_type": "APPEARS_IN_POLE_RECORD",
                "match_method": "occupant_cnpj",
                "match_score": 1.0,
                "supporting_fields": json_text(["occupant_cnpj"]),
                "contradicting_fields": "[]",
                "decision": "confirmed",
                "decided_by": "pipeline",
                "decided_at": collected,
                "version": "1.0.0",
            }
        )
        evidences.append(
            {
                "evidence_id": stable_id("postes-evidence", observation_id),
                "candidate_id": candidate_id,
                "evidence_class": "physical_infrastructure_record",
                "claim_supported": claim,
                "provenance": f"{path.name}:linha:{line}",
                "observed_at": datetime(reference_year, 1, 1, tzinfo=UTC)
                if reference_year
                else collected,
                "collected_at": collected,
                "independence_group": f"anatel-postes-process:{process or record_id}",
                "reliability_level": "official_documentary",
                "temporal_relevance": temporal,
                "geographic_relevance": "unknown",
                "identity_relevance": identity,
                "limitations": limitations,
                "is_synthetic": synthetic,
                "content_hash": digest,
                "parser_version": SCHEMA_VERSION,
            }
        )

    frames = {
        "pole_contract": pd.DataFrame(contracts),
        "external_observation": pd.DataFrame(observations),
        "candidate_entity": pd.DataFrame(candidates.values()),
        "candidate_link": pd.DataFrame(links),
        "evidence_item": pd.DataFrame(evidences),
    }
    stats = {
        "received": len(raw),
        "accepted": len(contracts),
        "rejected": rejected,
        "records_with_cnpj": len(observations),
        "unique_cnpjs": len(candidates),
        "matched_anatel": matched,
        "not_located": not_located,
        "identity_ambiguous": ambiguous,
        "compras_gov_matches": compras_matches,
        "territory_missing": len(contracts),
        "historical_links": sum(
            c["temporal_validity"] == "historical_reference" for c in contracts
        ),
        "sha256": digest,
    }
    return frames, stats
