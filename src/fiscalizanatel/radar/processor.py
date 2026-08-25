"""Transforma payload PNCP em contratos persistentes do Radar."""

from __future__ import annotations

import hashlib
import json
import re
from datetime import UTC, datetime, timedelta
from pathlib import Path

import duckdb
import pandas as pd

from fiscalizanatel.connectors.pncp.classifier import VERSION, classify_object
from fiscalizanatel.radar.repository import json_text


def normalize_cnpj(value: object) -> str | None:
    if value is None:
        return None
    normalized = re.sub(r"[^A-Z0-9]", "", str(value).upper())
    return normalized if len(normalized) == 14 else None


def _identifier(namespace: str, *parts: object) -> str:
    digest = hashlib.sha256("|".join(map(str, parts)).encode()).hexdigest()
    return f"{namespace}:{digest}"


def _identity(database: Path, cnpj: str | None) -> tuple[str, str, list[str]]:
    if not cnpj:
        return "insufficient", "Dados insuficientes para resolver a identidade.", []
    with duckdb.connect(str(database), read_only=True) as connection:
        exact = connection.execute(
            "SELECT legal_name FROM legal_entity WHERE upper(cnpj)=? LIMIT 2", [cnpj]
        ).fetchall()
    if len(exact) == 1:
        return "confirmed", "Correspondência confirmada por CNPJ no snapshot.", ["cnpj"]
    if len(exact) > 1:
        return "ambiguous", "Mais de uma entidade corresponde à chave.", ["cnpj"]
    return "not_located", "Autorização não localizada no snapshot regulatório consultado.", []


def evidence_strength(relevance: str, identity: str, municipality: str | None) -> str:
    known = sum([relevance == "pertinent", identity == "confirmed", bool(municipality)])
    if relevance == "ambiguous" or identity in {"ambiguous", "insufficient"}:
        return "insufficient" if known < 2 else "limited"
    return "strong" if known == 3 else "moderate" if known == 2 else "limited"


def process_payload(
    payload: dict, *, database: Path, run_id: str, synthetic: bool, payload_hash: str
) -> tuple[dict[str, pd.DataFrame], dict[str, int]]:
    now = datetime.now(UTC)
    source_id = "pncp_fixture" if synthetic else "pncp_contracts"
    observations, candidates, links, evidences = [], [], [], []
    stats = {"received": len(payload["data"]), "accepted": 0, "rejected": 0, "ambiguous": 0}
    seen: set[str] = set()
    for item in payload["data"]:
        reference = str(item.get("numeroControlePNCP") or item.get("numeroContratoEmpenho") or "")
        if not reference or reference in seen:
            stats["rejected"] += 1
            continue
        seen.add(reference)
        classification = classify_object(str(item.get("objetoContrato") or ""))
        if classification.result == "not_pertinent":
            stats["rejected"] += 1
            continue
        stats["accepted"] += 1
        if classification.result == "ambiguous":
            stats["ambiguous"] += 1
        cnpj = normalize_cnpj(item.get("niFornecedor"))
        identity, identity_reason, supporting = _identity(database, cnpj)
        unit = item.get("unidadeOrgao") or {}
        municipality = str(unit.get("codigoIbge") or "") or None
        observed_at = (
            item.get("dataAssinatura") or item.get("dataPublicacaoPncp") or now.isoformat()
        )
        observation_id = _identifier("pncp-observation", reference)
        candidate_id = _identifier("pncp-candidate", cnpj or reference)
        group = f"pncp-contract:{reference}"
        strength = evidence_strength(classification.result, identity, municipality)
        observations.append(
            {
                "observation_id": observation_id,
                "source_id": source_id,
                "observed_at": observed_at,
                "collected_at": now,
                "observation_type": "public_contract",
                "raw_reference": reference,
                "public_url": f"https://pncp.gov.br/app/contratos/{reference}",
                "content_hash": payload_hash,
                "municipality_code": municipality,
                "territory_relation": "buying_unit",
                "brand_name": None,
                "legal_name": item.get("nomeRazaoSocialFornecedor"),
                "cnpj_raw": item.get("niFornecedor"),
                "cnpj_normalized": cnpj,
                "domain": None,
                "phone_hash": None,
                "ip_prefix_masked": None,
                "asn": None,
                "text_excerpt": classification.excerpt,
                "relevance": classification.result,
                "matched_terms_json": json_text(
                    {
                        "positive": classification.positive_terms,
                        "negative": classification.negative_terms,
                    }
                ),
                "is_synthetic": synthetic,
                "personal_data_present": False,
                "retention_until": now + timedelta(days=730),
                "parser_version": VERSION,
                "source_snapshot_id": f"pncp:{payload_hash}",
                "run_id": run_id,
                "independence_group": group,
                "limitations": "PNCP comprova registro contratual, não execução ou cobertura.",
                "source_type": "pncp_api",
                "source_name": "PNCP – API de Consultas",
            }
        )
        candidates.append(
            {
                "candidate_id": candidate_id,
                "canonical_name": item.get("nomeRazaoSocialFornecedor")
                or "Fornecedor não informado",
                "canonical_cnpj": cnpj,
                "candidate_status": "pending_review",
                "identity_confidence": 1.0 if identity == "confirmed" else 0.0,
                "identity_method": "exact_cnpj" if cnpj else "insufficient_identifier",
                "identity_status": identity,
                "regulatory_status": identity_reason,
                "evidence_strength": strength,
                "first_seen": observed_at,
                "last_seen": now,
                "real_or_demo": "fixture" if synthetic else "real",
                "created_by": "pncp_pipeline",
                "model_version": "radar-0.1.0",
                "next_action": "Revisar identidade e objeto contratual",
                "matching_fields_json": json_text(supporting),
                "contradicting_fields_json": "[]",
                "run_id": run_id,
            }
        )
        links.append(
            {
                "link_id": _identifier("candidate-link", candidate_id, observation_id),
                "candidate_id": candidate_id,
                "observation_id": observation_id,
                "link_type": "DISCOVERED_BY",
                "match_method": "supplier_identifier",
                "match_score": 1.0 if cnpj else 0.0,
                "supporting_fields": json_text(supporting),
                "contradicting_fields": "[]",
                "decision": "confirmed" if cnpj else "pending_review",
                "decided_by": "pipeline",
                "decided_at": now,
                "version": "1.0.0",
            }
        )
        evidences.append(
            {
                "evidence_id": _identifier("pncp-evidence", reference),
                "candidate_id": candidate_id,
                "evidence_class": "external_market_signal",
                "claim_supported": "Fornecedor observado em contratação pública",
                "provenance": "PNCP fixture" if synthetic else "PNCP",
                "observed_at": observed_at,
                "collected_at": now,
                "independence_group": group,
                "reliability_level": "official_public_record",
                "temporal_relevance": "current_snapshot",
                "geographic_relevance": "buying_unit_only",
                "identity_relevance": identity,
                "limitations": "Não comprova instalação, cobertura ou irregularidade.",
                "is_synthetic": synthetic,
                "content_hash": payload_hash,
                "parser_version": VERSION,
            }
        )
    frames = {
        "external_observation": pd.DataFrame(observations),
        "candidate_entity": pd.DataFrame(candidates),
        "candidate_link": pd.DataFrame(links),
        "evidence_item": pd.DataFrame(evidences),
    }
    return frames, stats


def load_payload(path: Path) -> tuple[dict, str]:
    raw = path.read_bytes()
    return json.loads(raw), hashlib.sha256(raw).hexdigest()
