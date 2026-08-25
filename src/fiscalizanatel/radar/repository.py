"""Persistência transacional centralizada do Radar no DuckDB."""
# ruff: noqa: E501

from __future__ import annotations

import json
from pathlib import Path

import duckdb
import pandas as pd

DDL = """
CREATE TABLE IF NOT EXISTS source_snapshot(source_snapshot_id VARCHAR PRIMARY KEY,
 evidence_id VARCHAR, source_id VARCHAR, collected_at TIMESTAMPTZ, url VARCHAR, sha256 VARCHAR,
 license VARCHAR, file_path VARCHAR, period_start VARCHAR, period_end VARCHAR,
 schema_version VARCHAR, limitations_json VARCHAR);
CREATE TABLE IF NOT EXISTS pipeline_run(run_id VARCHAR PRIMARY KEY, connector VARCHAR,
 started_at TIMESTAMPTZ, finished_at TIMESTAMPTZ, status VARCHAR, rows_received BIGINT,
 rows_accepted BIGINT, rows_rejected BIGINT, new_candidates BIGINT, changed_candidates BIGINT,
 schema_version VARCHAR, error_summary VARCHAR, source_cutoff VARCHAR, snapshot_hash VARCHAR,
 run_mode VARCHAR, parameters_json VARCHAR);
CREATE TABLE IF NOT EXISTS external_observation(observation_id VARCHAR PRIMARY KEY,
 source_id VARCHAR, observed_at TIMESTAMPTZ, collected_at TIMESTAMPTZ, observation_type VARCHAR,
 raw_reference VARCHAR, public_url VARCHAR, content_hash VARCHAR, municipality_code VARCHAR,
 territory_relation VARCHAR, brand_name VARCHAR, legal_name VARCHAR, cnpj_raw VARCHAR,
 cnpj_normalized VARCHAR, domain VARCHAR, phone_hash VARCHAR, ip_prefix_masked VARCHAR, asn VARCHAR,
 text_excerpt VARCHAR, relevance VARCHAR, matched_terms_json VARCHAR, is_synthetic BOOLEAN,
 personal_data_present BOOLEAN, retention_until TIMESTAMPTZ, parser_version VARCHAR,
 source_snapshot_id VARCHAR, run_id VARCHAR, independence_group VARCHAR, limitations VARCHAR);
CREATE TABLE IF NOT EXISTS candidate_entity(candidate_id VARCHAR PRIMARY KEY, canonical_name VARCHAR,
 canonical_cnpj VARCHAR, candidate_status VARCHAR, identity_confidence DOUBLE,
 identity_method VARCHAR, identity_status VARCHAR, regulatory_status VARCHAR, evidence_strength VARCHAR,
 first_seen TIMESTAMPTZ, last_seen TIMESTAMPTZ, real_or_demo VARCHAR, created_by VARCHAR,
 model_version VARCHAR, next_action VARCHAR, matching_fields_json VARCHAR,
 contradicting_fields_json VARCHAR, run_id VARCHAR);
CREATE TABLE IF NOT EXISTS candidate_link(link_id VARCHAR PRIMARY KEY, candidate_id VARCHAR,
 observation_id VARCHAR, link_type VARCHAR, match_method VARCHAR, match_score DOUBLE,
 supporting_fields VARCHAR, contradicting_fields VARCHAR, decision VARCHAR, decided_by VARCHAR,
 decided_at TIMESTAMPTZ, version VARCHAR);
CREATE TABLE IF NOT EXISTS evidence_item(evidence_id VARCHAR PRIMARY KEY, candidate_id VARCHAR,
 evidence_class VARCHAR, claim_supported VARCHAR, provenance VARCHAR, observed_at TIMESTAMPTZ,
 collected_at TIMESTAMPTZ, independence_group VARCHAR, reliability_level VARCHAR,
 temporal_relevance VARCHAR, geographic_relevance VARCHAR, identity_relevance VARCHAR,
 limitations VARCHAR, is_synthetic BOOLEAN, content_hash VARCHAR, parser_version VARCHAR);
CREATE TABLE IF NOT EXISTS network_resource(resource_id VARCHAR PRIMARY KEY, type VARCHAR,
 value VARCHAR, holder VARCHAR, source VARCHAR, observed_at TIMESTAMPTZ,
 query_timestamp TIMESTAMPTZ, raw_hash VARCHAR, limitations VARCHAR);
CREATE TABLE IF NOT EXISTS candidate_network_link(candidate_id VARCHAR, resource_id VARCHAR,
 relationship_type VARCHAR, confidence DOUBLE, basis VARCHAR, valid_from TIMESTAMPTZ,
 valid_to TIMESTAMPTZ, limitations VARCHAR,
 PRIMARY KEY(candidate_id, resource_id, relationship_type));
CREATE TABLE IF NOT EXISTS pole_contract(pole_record_id VARCHAR PRIMARY KEY,
 official_record_id VARCHAR, anatel_process VARCHAR, holder_legal_name VARCHAR,
 holder_cnpj_raw VARCHAR, holder_cnpj_normalized VARCHAR, occupant_legal_name VARCHAR,
 occupant_cnpj_raw VARCHAR, occupant_cnpj_normalized VARCHAR, contract_identifier VARCHAR,
 municipality_code VARCHAR, municipality_name VARCHAR, uf VARCHAR, valid_from TIMESTAMPTZ,
 valid_to TIMESTAMPTZ, reference_year INTEGER, temporal_validity VARCHAR,
 territorial_status VARCHAR, identity_status VARCHAR, scm_match BOOLEAN,
 compras_gov_match BOOLEAN, independence_group VARCHAR, source_process VARCHAR,
 evidence_origin VARCHAR, source_url VARCHAR, source_filename VARCHAR,
 source_row_number BIGINT, content_hash VARCHAR, parser_version VARCHAR, run_id VARCHAR,
 is_synthetic BOOLEAN, limitations VARCHAR);
CREATE TABLE IF NOT EXISTS canonical_entity(canonical_entity_id VARCHAR PRIMARY KEY,
 cnpj VARCHAR UNIQUE, canonical_name VARCHAR, created_at TIMESTAMPTZ, version VARCHAR,
 identity_method VARCHAR);
CREATE TABLE IF NOT EXISTS canonical_candidate_link(canonical_entity_id VARCHAR,
 candidate_id VARCHAR, identity_method VARCHAR, confidence DOUBLE, linked_at TIMESTAMPTZ,
 version VARCHAR, PRIMARY KEY(canonical_entity_id, candidate_id));
"""


def ensure_radar_tables(database: Path) -> None:
    with duckdb.connect(str(database)) as connection:
        connection.execute("BEGIN")
        try:
            connection.execute(DDL)
            additions = {
                "source_type": "VARCHAR",
                "source_name": "VARCHAR",
                "source_filename": "VARCHAR",
                "source_row_number": "BIGINT",
                "object_text": "VARCHAR",
                "contracting_org": "VARCHAR",
                "purchasing_unit": "VARCHAR",
                "supplier_official_id": "VARCHAR",
                "territorial_basis": "VARCHAR",
                "territorial_confidence": "VARCHAR",
                "territorial_limitations": "VARCHAR",
                "classification_json": "VARCHAR",
            }
            for column, data_type in additions.items():
                connection.execute(
                    f"ALTER TABLE external_observation ADD COLUMN IF NOT EXISTS "
                    f'"{column}" {data_type}'
                )
            connection.execute(
                "UPDATE external_observation SET source_id='pncp_fixture' "
                "WHERE is_synthetic=true AND source_type='pncp_api'"
            )
            connection.execute(
                "UPDATE external_observation SET source_type='pncp_api', "
                "source_name='PNCP – API de Consultas' "
                "WHERE source_id IN ('pncp_fixture','pncp_contracts')"
            )
            connection.execute(
                "UPDATE pipeline_run SET connector='compras-gov' "
                "WHERE parameters_json LIKE '%compras_gov_open_data%'"
            )
            connection.execute(
                "UPDATE external_observation SET "
                "source_id=CASE WHEN is_synthetic THEN 'citizen_assisted_fixture' "
                "ELSE 'citizen_assisted_observation' END, "
                "source_type=CASE WHEN is_synthetic THEN 'citizen_assisted_fixture' "
                "ELSE 'citizen_assisted_observation' END, "
                "source_name=CASE WHEN is_synthetic THEN "
                "'Colaboração assistida — demonstração' ELSE "
                "'Colaboração assistida — observação interna' END, "
                "territorial_basis='citizen_reported_municipality', "
                "territorial_confidence='reported_unverified', "
                "territorial_limitations='Município informado pelo colaborador; ainda não "
                "verificado por fonte independente.' "
                "WHERE observation_id IN (SELECT observation_id FROM candidate_link l "
                "JOIN candidate_entity c USING(candidate_id) "
                "WHERE c.created_by='citizen_moderation')"
            )
            connection.execute(
                "UPDATE source_snapshot SET source_id='pncp_fixture' "
                "WHERE replace(file_path, '\\\\', '/') LIKE '%tests/fixtures/pncp/%'"
            )
            connection.execute(
                "UPDATE candidate_entity SET identity_status='insufficient', "
                "identity_method='none', identity_confidence=0, "
                "evidence_strength='insufficient', regulatory_status=NULL, "
                "next_action='Resolver a identidade jurídica e buscar evidência pública independente' "
                "WHERE created_by='citizen_moderation' AND canonical_cnpj IS NULL"
            )
            from fiscalizanatel.radar.canonical import sync_canonical_entities

            sync_canonical_entities(connection)
            connection.execute("COMMIT")
        except Exception:
            connection.execute("ROLLBACK")
            raise


class RadarRepository:
    def __init__(self, database: Path) -> None:
        self.database = database
        ensure_radar_tables(database)

    def persist(self, tables: dict[str, pd.DataFrame]) -> dict[str, int]:
        counts: dict[str, int] = {}
        with duckdb.connect(str(self.database)) as connection:
            connection.execute("BEGIN")
            try:
                for table, frame in tables.items():
                    if frame.empty:
                        counts[table] = 0
                        continue
                    connection.register("incoming", frame)
                    before = connection.execute(f'SELECT count(*) FROM "{table}"').fetchone()[0]
                    columns = list(frame.columns)
                    names = ",".join(f'"{name}"' for name in columns)
                    connection.execute(
                        f'INSERT OR IGNORE INTO "{table}" ({names}) SELECT {names} FROM incoming'
                    )
                    after = connection.execute(f'SELECT count(*) FROM "{table}"').fetchone()[0]
                    counts[table] = after - before
                    connection.unregister("incoming")
                connection.execute("COMMIT")
            except Exception:
                connection.execute("ROLLBACK")
                raise
        return counts

    def radar_rows(self, mode: str) -> pd.DataFrame:
        synthetic = mode == "fixture"
        with duckdb.connect(str(self.database), read_only=True) as connection:
            frame = connection.execute(
                "SELECT c.*, o.observation_id, o.source_id, o.raw_reference, o.public_url, "
                "o.content_hash, o.municipality_code, o.source_type, o.source_name, "
                "o.source_filename, o.source_row_number, o.object_text, o.contracting_org, "
                "o.purchasing_unit, o.supplier_official_id, o.territorial_basis, "
                "o.territorial_confidence, o.territorial_limitations, o.classification_json, "
                "o.territory_relation, o.text_excerpt, o.relevance, o.observed_at, o.collected_at, "
                "o.matched_terms_json, o.is_synthetic, o.limitations FROM candidate_entity c "
                "JOIN candidate_link l USING(candidate_id) JOIN external_observation o "
                "USING(observation_id) WHERE o.is_synthetic=? ORDER BY o.observed_at DESC",
                [synthetic],
            ).df()
        recognized = {
            "pncp_api",
            "compras_gov_open_data",
            "anatel_postes_public",
            "citizen_assisted_fixture",
            "citizen_assisted_observation",
        }
        unknown = sorted(set(frame["source_type"].dropna()) - recognized) if not frame.empty else []
        if unknown:
            raise ValueError("RADAR_SOURCE_INTEGRITY: fonte não reconhecida")
        return frame

    def runs(self) -> pd.DataFrame:
        with duckdb.connect(str(self.database), read_only=True) as connection:
            return connection.execute("SELECT * FROM pipeline_run ORDER BY started_at DESC").df()

    def source_metrics(self) -> dict[str, int]:
        with duckdb.connect(str(self.database), read_only=True) as connection:
            pole = connection.execute(
                "SELECT count(*), count(occupant_cnpj_normalized), "
                "count(DISTINCT occupant_cnpj_normalized), "
                "count(DISTINCT CASE WHEN scm_match THEN occupant_cnpj_normalized END), "
                "count(DISTINCT CASE WHEN identity_status='not_located' "
                "THEN occupant_cnpj_normalized END), "
                "count(DISTINCT CASE WHEN identity_status='ambiguous' "
                "THEN occupant_cnpj_normalized END) FROM pole_contract "
                "WHERE is_synthetic=false"
            ).fetchone()
            compras = connection.execute(
                "SELECT count(DISTINCT cnpj_normalized), "
                "count(DISTINCT CASE WHEN relevance='pertinent' THEN cnpj_normalized END), "
                "count(DISTINCT CASE WHEN relevance='ambiguous' THEN cnpj_normalized END) "
                "FROM external_observation WHERE source_type='compras_gov_open_data' "
                "AND is_synthetic=false"
            ).fetchone()
            multifonte = connection.execute(
                "SELECT count(*) FROM (SELECT cnpj_normalized FROM external_observation "
                "WHERE source_type IN ('compras_gov_open_data','anatel_postes_public') "
                "AND is_synthetic=false GROUP BY cnpj_normalized "
                "HAVING count(DISTINCT source_type)=2)"
            ).fetchone()[0]
        return {
            "pole_records": pole[0],
            "pole_with_cnpj": pole[1],
            "pole_without_cnpj": pole[0] - pole[1],
            "pole_unique_cnpjs": pole[2],
            "pole_matched": pole[3],
            "pole_not_located": pole[4],
            "pole_ambiguous": pole[5],
            "compras_candidates": compras[0],
            "compras_pertinent": compras[1],
            "compras_ambiguous": compras[2],
            "multisource_cnpjs": multifonte,
        }


def json_text(value: object) -> str:
    return json.dumps(value, ensure_ascii=False, sort_keys=True)
