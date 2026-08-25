"""Persistência local com eventos append-only e separação da triagem."""
# ruff: noqa: E501

from __future__ import annotations

import hashlib
import json
import sqlite3
import uuid
from datetime import UTC, date, datetime, timedelta
from pathlib import Path

from .validation import (
    ValidationError,
    normalize_cnpj,
    normalize_text,
    prohibited_pattern,
    validate_asn,
    validate_domain,
    validate_url,
)

CONSENT_VERSION = "citizen-observation-v1.0"
PARSER_VERSION = "citizen-parser-v1.0"
OBSERVATION_TYPES = {
    "oferta pública",
    "serviço contratado",
    "fatura ou contrato em posse do colaborador",
    "instalação observada",
    "atendimento comercial",
    "contratação pública",
    "outro fato objetivo",
}
MODERATION_ACTIONS = {
    "validar fato": "validado como observação factual",
    "solicitar evidência adicional": "evidência adicional necessária",
    "confirmar identidade": "validado como observação factual",
    "rejeitar vínculo": "identidade ambígua",
    "marcar duplicado": "duplicado",
    "arquivar": "arquivado",
    "encaminhar à triagem": "encaminhado à triagem",
}
ALLOWED_TRANSITIONS = {
    "aguardando validação": {
        "validar fato",
        "solicitar evidência adicional",
        "rejeitar vínculo",
        "marcar duplicado",
        "arquivar",
    },
    "validado como observação factual": {
        "encaminhar à triagem",
        "solicitar evidência adicional",
        "arquivar",
    },
    "evidência adicional necessária": {"validar fato", "arquivar"},
    "identidade ambígua": {"validar fato", "solicitar evidência adicional", "arquivar"},
}

DDL = """
CREATE TABLE IF NOT EXISTS citizen_observation(
 observation_id TEXT PRIMARY KEY, submitted_at TEXT NOT NULL, observation_date TEXT NOT NULL,
 municipality_code TEXT NOT NULL, municipality_basis TEXT NOT NULL, brand_name TEXT NOT NULL,
 legal_name TEXT, cnpj_raw TEXT, cnpj_normalized TEXT, observation_type TEXT NOT NULL,
 factual_description TEXT NOT NULL, offer_url TEXT, domain TEXT, declared_asn INTEGER,
 plan_name TEXT, declared_technology TEXT, reference_month TEXT,
 consent_version TEXT NOT NULL, consent_at TEXT NOT NULL, submission_mode TEXT NOT NULL,
 moderation_status TEXT NOT NULL, identity_status TEXT NOT NULL DEFAULT 'insuficiente',
 is_synthetic INTEGER NOT NULL, retention_until TEXT NOT NULL, source_hash TEXT NOT NULL,
 parser_version TEXT NOT NULL, idempotency_token TEXT NOT NULL UNIQUE, UNIQUE(source_hash, is_synthetic));
CREATE TABLE IF NOT EXISTS technical_enrichment_request(
 request_id TEXT PRIMARY KEY, observation_id TEXT NOT NULL, resource_type TEXT NOT NULL,
 requested_at TEXT NOT NULL, consent_version TEXT NOT NULL, status TEXT NOT NULL,
 connector TEXT NOT NULL, completed_at TEXT, error_category TEXT,
 full_input_persisted INTEGER NOT NULL CHECK(full_input_persisted=0), retention_rule TEXT NOT NULL);
CREATE TABLE IF NOT EXISTS technical_resource_result(
 result_id TEXT PRIMARY KEY, request_id TEXT NOT NULL, observation_id TEXT NOT NULL,
 resource_type TEXT NOT NULL, prefix TEXT, asn INTEGER, organization TEXT, country TEXT,
 bgp_origin_asn INTEGER, bgp_neighbours_json TEXT, source TEXT NOT NULL, queried_at TEXT NOT NULL,
 sanitized_response_hash TEXT, cache_until TEXT, limitations TEXT NOT NULL);
CREATE TABLE IF NOT EXISTS moderation_event(
 event_id TEXT PRIMARY KEY, observation_id TEXT NOT NULL, action TEXT NOT NULL,
 reviewer TEXT NOT NULL, justification TEXT NOT NULL, created_at TEXT NOT NULL,
 previous_status TEXT NOT NULL, new_status TEXT NOT NULL, append_only INTEGER NOT NULL CHECK(append_only=1));
CREATE TABLE IF NOT EXISTS blocked_submission_event(
 event_id TEXT PRIMARY KEY, created_at TEXT NOT NULL, reason_category TEXT NOT NULL);
CREATE TRIGGER IF NOT EXISTS moderation_no_update BEFORE UPDATE ON moderation_event
 BEGIN SELECT RAISE(ABORT, 'moderation_event is append-only'); END;
CREATE TRIGGER IF NOT EXISTS moderation_no_delete BEFORE DELETE ON moderation_event
 BEGIN SELECT RAISE(ABORT, 'moderation_event is append-only'); END;
"""


class CitizenObservationService:
    def __init__(self, database: Path, *, radar_database: Path | None = None) -> None:
        self.database = Path(database)
        self.radar_database = Path(radar_database) if radar_database else None
        self.database.parent.mkdir(parents=True, exist_ok=True)
        with self._connect() as connection:
            connection.executescript(DDL)
            columns = {
                row[1] for row in connection.execute("PRAGMA table_info(blocked_submission_event)")
            }
            if "is_synthetic" not in columns:
                connection.execute(
                    "ALTER TABLE blocked_submission_event ADD COLUMN is_synthetic INTEGER "
                    "NOT NULL DEFAULT 0"
                )

    def _connect(self) -> sqlite3.Connection:
        connection = sqlite3.connect(self.database)
        connection.row_factory = sqlite3.Row
        return connection

    def submit(self, payload: dict, *, idempotency_token: str, is_synthetic: bool = False) -> dict:
        if not idempotency_token or len(idempotency_token) > 100:
            raise ValidationError("Token de idempotência ausente ou inválido")
        required_consents = ("good_faith", "not_proof", "processing_consent")
        if not all(payload.get(key) is True for key in required_consents):
            raise ValidationError("As três declarações de ciência e consentimento são obrigatórias")
        description = normalize_text(
            payload.get("factual_description"), maximum=500, field="Descrição"
        )
        brand = normalize_text(payload.get("brand_name"), maximum=160, field="Marca")
        municipality = normalize_text(
            payload.get("municipality_code"), maximum=16, field="Município"
        )
        if not description or not brand or not municipality:
            raise ValidationError("Município, marca e descrição são obrigatórios")
        for value in (description, brand, str(payload.get("legal_name") or "")):
            if reason := prohibited_pattern(value):
                self._record_block(reason, is_synthetic)
                raise ValidationError(
                    f"Conteúdo proibido detectado ({reason}); nada foi armazenado"
                )
        observation_type = normalize_text(
            payload.get("observation_type"), maximum=80, field="Tipo"
        ).lower()
        if observation_type not in OBSERVATION_TYPES:
            raise ValidationError("Tipo de observação inválido")
        try:
            observed = date.fromisoformat(str(payload.get("observation_date")))
        except ValueError as exc:
            raise ValidationError("Data aproximada inválida") from exc
        if observed > date.today():
            raise ValidationError("A data da observação não pode estar no futuro")
        cnpj_raw, cnpj = normalize_cnpj(payload.get("cnpj"))
        safe_url = validate_url(payload.get("offer_url"))
        domain = validate_domain(payload.get("domain")) or (safe_url.domain if safe_url else None)
        asn = validate_asn(payload.get("asn"))
        now = datetime.now(UTC)
        normalized = {
            "municipality_code": municipality,
            "brand_name": brand.casefold(),
            "observation_type": observation_type,
            "observation_date": observed.isoformat(),
            "factual_description": description.casefold(),
            "cnpj": cnpj,
        }
        source_hash = hashlib.sha256(json.dumps(normalized, sort_keys=True).encode()).hexdigest()
        observation_id = f"citizen-observation:{source_hash[:24]}"
        values = (
            observation_id,
            now.isoformat(),
            observed.isoformat(),
            municipality,
            normalize_text(
                payload.get("municipality_basis") or "informado pelo colaborador",
                maximum=80,
                field="Base",
            ),
            brand,
            normalize_text(payload.get("legal_name"), maximum=200, field="Razão social") or None,
            cnpj_raw,
            cnpj,
            observation_type,
            description,
            safe_url.value if safe_url else None,
            domain,
            asn,
            normalize_text(payload.get("plan_name"), maximum=120, field="Plano") or None,
            normalize_text(payload.get("declared_technology"), maximum=80, field="Tecnologia")
            or None,
            payload.get("reference_month") or None,
            CONSENT_VERSION,
            now.isoformat(),
            "demonstração local" if is_synthetic else "observação interna local",
            "aguardando validação",
            "pending_lookup" if cnpj else "insufficient",
            int(is_synthetic),
            (now + timedelta(days=365)).isoformat(),
            source_hash,
            PARSER_VERSION,
            idempotency_token,
        )
        with self._connect() as connection:
            existing = connection.execute(
                "SELECT * FROM citizen_observation WHERE idempotency_token=? OR (source_hash=? AND is_synthetic=?)",
                (idempotency_token, source_hash, int(is_synthetic)),
            ).fetchone()
            if existing:
                result = dict(existing)
                result["idempotent"] = True
                return result
            connection.execute(
                "INSERT INTO citizen_observation VALUES(?,?,?,?,?,?,?,?,?,?,?,?,?,?,?,?,?,?,?,?,?,?,?,?,?,?,?)",
                values,
            )
        return {"observation_id": values[0], "moderation_status": values[20], "idempotent": False}

    def _record_block(self, reason: str, is_synthetic: bool = False) -> None:
        with self._connect() as connection:
            connection.execute(
                "INSERT INTO blocked_submission_event"
                "(event_id,created_at,reason_category,is_synthetic) VALUES(?,?,?,?)",
                (str(uuid.uuid4()), datetime.now(UTC).isoformat(), reason, int(is_synthetic)),
            )

    def enrich_voluntary_ip(self, observation_id: str, ip: str, *, consent: bool) -> dict:
        """Consulta em memória e persiste somente o recurso retornado."""
        from fiscalizanatel.connectors.rdap import RDAPClient

        if consent is not True:
            raise ValidationError("Consentimento específico para consulta do IP é obrigatório")
        request_id, now = str(uuid.uuid4()), datetime.now(UTC).isoformat()
        with self._connect() as connection:
            if not connection.execute(
                "SELECT 1 FROM citizen_observation WHERE observation_id=?", (observation_id,)
            ).fetchone():
                raise ValidationError("Observação não localizada")
            connection.execute(
                "INSERT INTO technical_enrichment_request VALUES(?,?,?,?,?,'processing','rdap',NULL,NULL,0,?)",
                (
                    request_id,
                    observation_id,
                    "ip_voluntario",
                    now,
                    CONSENT_VERSION,
                    "ip-zero-persistence-v1",
                ),
            )
        try:
            result = RDAPClient(self.database.parent / "interim/technical_cache/rdap").lookup_ip(ip)
        except Exception:
            with self._connect() as connection:
                connection.execute(
                    "UPDATE technical_enrichment_request SET status='failed',completed_at=?,error_category='external_unavailable' WHERE request_id=?",
                    (datetime.now(UTC).isoformat(), request_id),
                )
            raise RuntimeError("Consulta técnica indisponível; nenhum IP foi armazenado") from None
        with self._connect() as connection:
            connection.execute(
                "INSERT INTO technical_resource_result VALUES(?,?,?,?,?,?,?,?,?,?,?,?,?,?,?)",
                (
                    str(uuid.uuid4()),
                    request_id,
                    observation_id,
                    "prefix",
                    str(result.get("prefix") or ""),
                    result.get("asn"),
                    result.get("organization"),
                    result.get("country"),
                    None,
                    "[]",
                    result["source"],
                    result["queried_at"],
                    result["sanitized_response_hash"],
                    result["cache_until"],
                    result["limitations"],
                ),
            )
            connection.execute(
                "UPDATE technical_enrichment_request SET status='completed',completed_at=? WHERE request_id=?",
                (datetime.now(UTC).isoformat(), request_id),
            )
        return {
            key: result.get(key)
            for key in ("prefix", "asn", "organization", "source", "queried_at", "limitations")
        }

    def moderate(self, observation_id: str, action: str, reviewer: str, justification: str) -> dict:
        reviewer = normalize_text(reviewer, maximum=100, field="Revisor")
        justification = normalize_text(justification, maximum=500, field="Justificativa")
        if not reviewer or len(justification) < 10:
            raise ValidationError(
                "Revisor e justificativa objetiva (mínimo 10 caracteres) são obrigatórios"
            )
        if action not in MODERATION_ACTIONS:
            raise ValidationError("Ação de moderação inválida")
        with self._connect() as connection:
            row = connection.execute(
                "SELECT moderation_status FROM citizen_observation WHERE observation_id=?",
                (observation_id,),
            ).fetchone()
            if not row:
                raise ValidationError("Observação não localizada")
            previous, new = row[0], MODERATION_ACTIONS[action]
            if action not in ALLOWED_TRANSITIONS.get(previous, set()):
                raise ValidationError(
                    f"Transição não permitida: {previous} → {new}. "
                    "Valide o fato em um evento separado antes de encaminhar."
                )
            now, event_id = datetime.now(UTC).isoformat(), str(uuid.uuid4())
            connection.execute("BEGIN IMMEDIATE")
            connection.execute(
                "INSERT INTO moderation_event VALUES(?,?,?,?,?,?,?,?,1)",
                (event_id, observation_id, action, reviewer, justification, now, previous, new),
            )
            connection.execute(
                "UPDATE citizen_observation SET moderation_status=? WHERE observation_id=?",
                (new, observation_id),
            )
        if action == "encaminhar à triagem" and self.radar_database:
            self._forward_to_radar(observation_id)
        return {"event_id": event_id, "previous_status": previous, "new_status": new}

    def allowed_actions(self, observation_id: str) -> list[str]:
        with self._connect() as connection:
            row = connection.execute(
                "SELECT moderation_status FROM citizen_observation WHERE observation_id=?",
                (observation_id,),
            ).fetchone()
        return sorted(ALLOWED_TRANSITIONS.get(row[0], set())) if row else []

    def _forward_to_radar(self, observation_id: str) -> None:
        import duckdb

        from fiscalizanatel.radar.repository import ensure_radar_tables

        with self._connect() as source:
            row = dict(
                source.execute(
                    "SELECT * FROM citizen_observation WHERE observation_id=?", (observation_id,)
                ).fetchone()
            )
        ensure_radar_tables(self.radar_database)
        suffix = row["source_hash"][:24]
        candidate_id = f"citizen-candidate:{suffix}"
        evidence_id = f"citizen-evidence:{suffix}"
        run_id = f"citizen-run:{uuid.uuid4()}"
        source_type = (
            "citizen_assisted_fixture" if row["is_synthetic"] else "citizen_assisted_observation"
        )
        source_name = (
            "Colaboração assistida — demonstração"
            if row["is_synthetic"]
            else "Colaboração assistida — observação interna"
        )
        with duckdb.connect(str(self.radar_database)) as target:
            cnpj_found = False
            if row["cnpj_normalized"]:
                cnpj_found = bool(
                    target.execute(
                        "SELECT count(*) FROM legal_entity WHERE cnpj=?",
                        [row["cnpj_normalized"]],
                    ).fetchone()[0]
                )
            identity_status = (
                "confirmed"
                if cnpj_found
                else "not_located"
                if row["cnpj_normalized"]
                else "insufficient"
            )
            identity_method = "exact_cnpj" if cnpj_found else "none"
            target.execute("BEGIN")
            try:
                target.execute(
                    "INSERT OR IGNORE INTO external_observation "
                    "(observation_id,source_id,observed_at,collected_at,observation_type,"
                    "public_url,content_hash,municipality_code,territory_relation,brand_name,"
                    "legal_name,cnpj_raw,cnpj_normalized,domain,asn,text_excerpt,relevance,"
                    "is_synthetic,personal_data_present,retention_until,parser_version,"
                    "independence_group,limitations,source_type,source_name,run_id,"
                    "territorial_basis,territorial_confidence,territorial_limitations) "
                    "VALUES(?,?,?,?,?,?,?,?,?,?,?,?,?,?,?,?,?,?,?,?,?,?,?,?,?,?,?,?,?)",
                    [
                        observation_id,
                        source_type,
                        row["observation_date"],
                        row["submitted_at"],
                        row["observation_type"],
                        row["offer_url"],
                        row["source_hash"],
                        row["municipality_code"],
                        "informed_by_contributor",
                        row["brand_name"],
                        row["legal_name"],
                        row["cnpj_raw"],
                        row["cnpj_normalized"],
                        row["domain"],
                        row["declared_asn"],
                        row["factual_description"],
                        "pending_review",
                        row["is_synthetic"],
                        False,
                        row["retention_until"],
                        row["parser_version"],
                        f"citizen-report:{observation_id}",
                        "Relato de terceiro; não comprova identidade, cobertura ou irregularidade.",
                        source_type,
                        source_name,
                        run_id,
                        "citizen_reported_municipality",
                        "reported_unverified",
                        "Município informado pelo colaborador; ainda não verificado por fonte independente.",
                    ],
                )
                target.execute(
                    "INSERT OR IGNORE INTO candidate_entity "
                    "(candidate_id,canonical_name,canonical_cnpj,candidate_status,identity_confidence,"
                    "identity_method,identity_status,evidence_strength,first_seen,last_seen,real_or_demo,"
                    "created_by,model_version,next_action) VALUES(?,?,?,?,?,?,?,?,?,?,?,?,?,?)",
                    [
                        candidate_id,
                        row["brand_name"],
                        row["cnpj_normalized"],
                        "pending_review",
                        1.0 if cnpj_found else 0.0,
                        identity_method,
                        identity_status,
                        "insufficient",
                        row["submitted_at"],
                        row["submitted_at"],
                        "demo" if row["is_synthetic"] else "real",
                        "citizen_moderation",
                        "citizen-v1",
                        "Resolver a identidade jurídica e buscar evidência pública independente",
                    ],
                )
                target.execute(
                    "INSERT OR IGNORE INTO candidate_link VALUES(?,?,?,?,?,?,?,?,?,?,?,?)",
                    [
                        str(uuid.uuid4()),
                        candidate_id,
                        observation_id,
                        "citizen_report",
                        identity_method,
                        1.0 if cnpj_found else 0.0,
                        "cnpj consultado e localizado"
                        if cnpj_found
                        else "nenhum vínculo confirmado",
                        "",
                        "accepted_for_triage",
                        "human_moderator",
                        datetime.now(UTC).isoformat(),
                        "citizen-v1",
                    ],
                )
                target.execute(
                    "INSERT OR IGNORE INTO evidence_item "
                    "(evidence_id,candidate_id,evidence_class,claim_supported,provenance,"
                    "observed_at,collected_at,independence_group,reliability_level,"
                    "temporal_relevance,geographic_relevance,identity_relevance,limitations,"
                    "is_synthetic,content_hash,parser_version) VALUES(?,?,?,?,?,?,?,?,?,?,?,?,?,?,?,?)",
                    [
                        evidence_id,
                        candidate_id,
                        "validated_citizen_observation",
                        "Relato factual encaminhado para triagem",
                        source_name,
                        row["observation_date"],
                        row["submitted_at"],
                        f"citizen-report:{observation_id}",
                        "reported_validated",
                        "reported",
                        "reported_unverified",
                        "confirmed_by_cnpj" if cnpj_found else "unresolved",
                        "Relato de terceiro; não comprova identidade, prestação, cobertura ou irregularidade.",
                        row["is_synthetic"],
                        row["source_hash"],
                        row["parser_version"],
                    ],
                )
                target.execute("COMMIT")
            except Exception:
                target.execute("ROLLBACK")
                raise

    def list_observations(self, *, synthetic: bool | None = None) -> list[dict]:
        query, params = "SELECT * FROM citizen_observation", []
        if synthetic is not None:
            query += " WHERE is_synthetic=?"
            params.append(int(synthetic))
        query += " ORDER BY submitted_at DESC"
        with self._connect() as connection:
            return [dict(row) for row in connection.execute(query, params)]

    def metrics(self, *, synthetic: bool | None = None) -> dict[str, int]:
        where = "" if synthetic is None else " WHERE is_synthetic=?"
        params: tuple[int, ...] = () if synthetic is None else (int(synthetic),)
        with self._connect() as connection:
            statuses = dict(
                connection.execute(
                    f"SELECT moderation_status, count(*) FROM citizen_observation{where} GROUP BY 1",
                    params,
                ).fetchall()
            )
            event_where = "" if synthetic is None else " WHERE o.is_synthetic=?"
            event_params = params
            events = dict(
                connection.execute(
                    "SELECT m.action,count(*) FROM moderation_event m JOIN citizen_observation o "
                    f"USING(observation_id){event_where} GROUP BY 1",
                    event_params,
                ).fetchall()
            )
            blocked = connection.execute(
                f"SELECT count(*) FROM blocked_submission_event{where}", params
            ).fetchone()[0]
            enriched = connection.execute(
                "SELECT count(*) FROM technical_resource_result r JOIN citizen_observation o "
                f"USING(observation_id){event_where}",
                event_params,
            ).fetchone()[0]
        return {
            "received": sum(statuses.values()),
            "pending": statuses.get("aguardando validação", 0),
            "needs_evidence": statuses.get("evidência adicional necessária", 0),
            "validated": events.get("validar fato", 0),
            "duplicates": events.get("marcar duplicado", 0),
            "forwarded": statuses.get("encaminhado à triagem", 0),
            "archived": statuses.get("arquivado", 0),
            "blocked": blocked,
            "enriched": enriched,
        }
