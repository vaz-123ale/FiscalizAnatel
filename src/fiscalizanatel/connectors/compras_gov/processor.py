"""Leitura em chunks e transformação auditável do par compra/resultado."""

from __future__ import annotations

import hashlib
import re
from datetime import UTC, datetime, timedelta
from pathlib import Path

import duckdb
import pandas as pd

from fiscalizanatel.connectors.compras_gov.client import SCHEMA_VERSION, _hash_file
from fiscalizanatel.connectors.compras_gov.exceptions import CsvFormatError, CsvSchemaError
from fiscalizanatel.processing.object_classifier import VERSION, classify_object
from fiscalizanatel.radar.repository import json_text

PURCHASE_REQUIRED = {
    "id_compra",
    "objeto_compra",
    "numero_controle_PNCP",
    "orgao_entidade_cnpj",
    "orgao_entidade_razao_social",
    "unidade_orgao_codigo_unidade",
    "unidade_orgao_nome_unidade",
    "unidade_orgao_uf_sigla",
    "unidade_orgao_municipio_nome",
    "unidade_orgao_codigo_ibge",
    "data_publicacao_pncp",
    "processo",
    "link_sistema_origem",
}
RESULT_REQUIRED = {
    "id_compra",
    "ni_fornecedor",
    "nome_razao_social_fornecedor",
    "numero_controle_PNCP_compra",
    "data_resultado_pncp",
}


def normalize_cnpj(value: object) -> str | None:
    compact = re.sub(r"[^A-Z0-9]", "", str(value or "").upper())
    return compact if len(compact) == 14 else None


def repair_text(value: object) -> str:
    text = "" if pd.isna(value) else str(value)
    try:
        return text.encode("latin1").decode("utf-8")
    except (UnicodeEncodeError, UnicodeDecodeError):
        return text


def detect_csv(path: Path) -> tuple[str, str]:
    sample = path.read_bytes()[:65_536]
    if not sample:
        raise CsvFormatError("CSV vazio.")
    delimiter = "," if sample.splitlines()[0].count(b",") > 3 else ";"
    if delimiter != ",":
        raise CsvFormatError("Delimitador inesperado; esperado vírgula.")
    try:
        sample.decode("utf-8")
        encoding = "utf-8"
    except UnicodeDecodeError:
        encoding = "latin1"
    return encoding, delimiter


def _identity(database: Path, cnpj: str | None) -> tuple[str, str, list[str]]:
    if not cnpj:
        return "insufficient", "Dados insuficientes para resolver a identidade.", []
    with duckdb.connect(str(database), read_only=True) as connection:
        exact = connection.execute(
            "SELECT DISTINCT cnpj FROM legal_entity WHERE upper(cnpj)=?", [cnpj]
        ).fetchall()
        same_root = connection.execute(
            "SELECT DISTINCT cnpj FROM legal_entity WHERE left(upper(cnpj),8)=? LIMIT 3",
            [cnpj[:8]],
        ).fetchall()
    if exact:
        return "confirmed", "Correspondência confirmada por CNPJ completo no snapshot.", ["cnpj"]
    if same_root:
        return (
            "ambiguous",
            "Raiz de CNPJ localizada, mas matriz/filial não coincide com o snapshot.",
            ["cnpj_root"],
        )
    return (
        "not_located",
        "Autorização não localizada no snapshot regulatório consultado.",
        [],
    )


def _id(namespace: str, *parts: object) -> str:
    return f"{namespace}:{hashlib.sha256('|'.join(map(str, parts)).encode()).hexdigest()}"


def process_files(
    purchases_path: Path,
    results_path: Path,
    *,
    database: Path,
    run_id: str,
    synthetic: bool,
    chunk_size: int = 10_000,
    max_rows: int | None = None,
) -> tuple[dict[str, pd.DataFrame], dict[str, object]]:
    purchase_encoding, delimiter = detect_csv(purchases_path)
    result_encoding, result_delimiter = detect_csv(results_path)
    if result_delimiter != delimiter:
        raise CsvFormatError("Os arquivos do snapshot usam delimitadores diferentes.")
    purchases: dict[str, dict[str, object]] = {}
    decisions: list[dict[str, object]] = []
    read = pertinent = non_pertinent = ambiguous = rejected = 0
    purchase_row = 1
    try:
        chunks = pd.read_csv(
            purchases_path,
            encoding=purchase_encoding,
            sep=delimiter,
            dtype=str,
            chunksize=chunk_size,
            on_bad_lines="skip",
        )
        for chunk in chunks:
            missing = PURCHASE_REQUIRED.difference(chunk.columns)
            if missing:
                raise CsvSchemaError(f"Colunas ausentes em compras: {sorted(missing)}")
            for item in chunk.to_dict("records"):
                purchase_row += 1
                if max_rows is not None and read >= max_rows:
                    break
                read += 1
                object_text = repair_text(item.get("objeto_compra"))
                classification = classify_object(object_text, "objeto_compra")
                if classification.result == "pertinent":
                    pertinent += 1
                elif classification.result == "ambiguous":
                    ambiguous += 1
                else:
                    non_pertinent += 1
                decisions.append(
                    {
                        "id_compra": item.get("id_compra"),
                        "object": object_text,
                        "automatic_decision": classification.result,
                        "field": classification.field,
                        "terms": [*classification.positive_terms, *classification.negative_terms],
                        "rule": classification.rule,
                        "version": classification.version,
                        "justification": classification.justification,
                        "row_number": purchase_row,
                    }
                )
                if classification.result != "not_pertinent":
                    item["_object"] = object_text
                    item["_classification"] = classification
                    item["_row"] = purchase_row
                    purchases[str(item["id_compra"])] = item
            if max_rows is not None and read >= max_rows:
                break
    except pd.errors.ParserError as error:
        raise CsvFormatError("CSV de compras inválido ou incompleto.") from error

    observations: list[dict[str, object]] = []
    candidates: list[dict[str, object]] = []
    links: list[dict[str, object]] = []
    evidences: list[dict[str, object]] = []
    suppliers: set[str] = set()
    matched_anatel = not_located = identity_ambiguous = 0
    result_row = 1
    result_hash = _hash_file(results_path)
    purchase_hash = _hash_file(purchases_path)
    collected_at = datetime.fromtimestamp(
        max(purchases_path.stat().st_mtime, results_path.stat().st_mtime), UTC
    )
    try:
        result_chunks = pd.read_csv(
            results_path,
            encoding=result_encoding,
            sep=result_delimiter,
            dtype=str,
            chunksize=chunk_size,
            on_bad_lines="skip",
        )
        for chunk in result_chunks:
            missing = RESULT_REQUIRED.difference(chunk.columns)
            if missing:
                raise CsvSchemaError(f"Colunas ausentes em resultados: {sorted(missing)}")
            for result in chunk.to_dict("records"):
                result_row += 1
                purchase = purchases.get(str(result.get("id_compra")))
                if purchase is None:
                    continue
                cnpj = normalize_cnpj(result.get("ni_fornecedor"))
                if not cnpj:
                    rejected += 1
                    continue
                suppliers.add(cnpj)
                identity, regulatory, fields = _identity(database, cnpj)
                matched_anatel += int(identity == "confirmed")
                not_located += int(identity == "not_located")
                identity_ambiguous += int(identity == "ambiguous")
                classification = purchase["_classification"]
                reference = str(
                    result.get("numero_controle_PNCP_compra")
                    or purchase.get("numero_controle_PNCP")
                    or purchase["id_compra"]
                )
                observation_id = _id("comprasgov-observation", reference, cnpj, result_row)
                candidate_id = _id("comprasgov-candidate", cnpj)
                municipality = str(purchase.get("unidade_orgao_codigo_ibge") or "") or None
                observed_at = purchase.get("data_publicacao_pncp") or collected_at.isoformat()
                group = f"comprasgov-process:{reference}"
                strength = (
                    "strong"
                    if classification.result == "pertinent" and identity == "confirmed"
                    else "moderate"
                    if classification.result == "pertinent"
                    else "limited"
                )
                classification_detail = {
                    "result": classification.result,
                    "field": classification.field,
                    "positive_terms": classification.positive_terms,
                    "negative_terms": classification.negative_terms,
                    "rule": classification.rule,
                    "version": classification.version,
                    "justification": classification.justification,
                }
                observations.append(
                    {
                        "observation_id": observation_id,
                        "source_id": "compras_gov_fixture"
                        if synthetic
                        else "compras_gov_open_data",
                        "observed_at": observed_at,
                        "collected_at": collected_at,
                        "observation_type": "government_purchase_result",
                        "raw_reference": reference,
                        "public_url": purchase.get("link_sistema_origem")
                        or "https://www.gov.br/compras/pt-br",
                        "content_hash": purchase_hash,
                        "municipality_code": municipality,
                        "territory_relation": "purchasing_unit",
                        "brand_name": None,
                        "legal_name": repair_text(result.get("nome_razao_social_fornecedor")),
                        "cnpj_raw": result.get("ni_fornecedor"),
                        "cnpj_normalized": cnpj,
                        "domain": None,
                        "phone_hash": None,
                        "ip_prefix_masked": None,
                        "asn": None,
                        "text_excerpt": classification.excerpt,
                        "relevance": classification.result,
                        "matched_terms_json": json_text(classification_detail),
                        "is_synthetic": synthetic,
                        "personal_data_present": False,
                        "retention_until": collected_at + timedelta(days=730),
                        "parser_version": SCHEMA_VERSION,
                        "source_snapshot_id": f"comprasgov:{purchase_hash}:{result_hash}",
                        "run_id": run_id,
                        "independence_group": group,
                        "limitations": (
                            "Dados do Compras.gov.br cobrem sistemas federais integrados, "
                            "não todo o PNCP. "
                            "Município da unidade compradora não comprova local de execução."
                        ),
                        "source_type": "compras_gov_open_data",
                        "source_name": "Compras.gov.br – Dados Abertos",
                        "source_filename": purchases_path.name,
                        "source_row_number": int(purchase["_row"]),
                        "object_text": purchase["_object"],
                        "contracting_org": repair_text(purchase.get("orgao_entidade_razao_social")),
                        "purchasing_unit": repair_text(purchase.get("unidade_orgao_nome_unidade")),
                        "supplier_official_id": result.get("ni_fornecedor"),
                        "territorial_basis": "purchasing_unit_municipality",
                        "territorial_confidence": "low",
                        "territorial_limitations": (
                            "Sede/unidade compradora; não representa município "
                            "efetivamente atendido."
                        ),
                        "classification_json": json_text(classification_detail),
                    }
                )
                candidates.append(
                    {
                        "candidate_id": candidate_id,
                        "canonical_name": repair_text(result.get("nome_razao_social_fornecedor")),
                        "canonical_cnpj": cnpj,
                        "candidate_status": "pending_review",
                        "identity_confidence": 1.0
                        if identity == "confirmed"
                        else 0.5
                        if identity == "ambiguous"
                        else 0.0,
                        "identity_method": "exact_cnpj"
                        if identity == "confirmed"
                        else "cnpj_root"
                        if identity == "ambiguous"
                        else "cnpj_not_located",
                        "identity_status": identity,
                        "regulatory_status": regulatory,
                        "evidence_strength": strength,
                        "first_seen": observed_at,
                        "last_seen": collected_at,
                        "real_or_demo": "fixture" if synthetic else "real",
                        "created_by": "compras_gov_pipeline",
                        "model_version": SCHEMA_VERSION,
                        "next_action": "Revisar objeto, identidade e base territorial",
                        "matching_fields_json": json_text(fields),
                        "contradicting_fields_json": "[]",
                        "run_id": run_id,
                    }
                )
                links.append(
                    {
                        "link_id": _id("candidate-link", candidate_id, observation_id),
                        "candidate_id": candidate_id,
                        "observation_id": observation_id,
                        "link_type": "DISCOVERED_BY",
                        "match_method": "supplier_cnpj",
                        "match_score": 1.0,
                        "supporting_fields": json_text(["supplier_cnpj"]),
                        "contradicting_fields": "[]",
                        "decision": "confirmed",
                        "decided_by": "pipeline",
                        "decided_at": collected_at,
                        "version": "1.0.0",
                    }
                )
                evidences.append(
                    {
                        "evidence_id": _id("comprasgov-evidence", observation_id),
                        "candidate_id": candidate_id,
                        "evidence_class": "external_market_signal",
                        "claim_supported": "Fornecedor em resultado de contratação governamental",
                        "provenance": "Compras.gov.br – Dados Abertos",
                        "observed_at": observed_at,
                        "collected_at": collected_at,
                        "independence_group": group,
                        "reliability_level": "official_public_record",
                        "temporal_relevance": "dated_snapshot",
                        "geographic_relevance": "purchasing_unit_only",
                        "identity_relevance": identity,
                        "limitations": "Não comprova execução, cobertura ou irregularidade.",
                        "is_synthetic": synthetic,
                        "content_hash": purchase_hash,
                        "parser_version": VERSION,
                    }
                )
    except pd.errors.ParserError as error:
        raise CsvFormatError("CSV de resultados inválido ou incompleto.") from error

    frames = {
        "external_observation": pd.DataFrame(observations),
        "candidate_entity": pd.DataFrame(candidates).drop_duplicates("candidate_id")
        if candidates
        else pd.DataFrame(),
        "candidate_link": pd.DataFrame(links),
        "evidence_item": pd.DataFrame(evidences),
    }
    stats: dict[str, object] = {
        "received": read,
        "valid": read - rejected,
        "rejected": rejected,
        "pertinent": pertinent,
        "not_pertinent": non_pertinent,
        "ambiguous": ambiguous,
        "suppliers": len(suppliers),
        "matched_anatel": matched_anatel,
        "not_located": not_located,
        "identity_ambiguous": identity_ambiguous,
        "encoding": purchase_encoding,
        "delimiter": delimiter,
        "purchase_hash": purchase_hash,
        "result_hash": result_hash,
        "decisions": decisions,
    }
    return frames, stats
