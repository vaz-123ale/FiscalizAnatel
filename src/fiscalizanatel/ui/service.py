"""Consultas parametrizadas e avaliação única para o MVP."""

from __future__ import annotations

import sqlite3
import uuid
from datetime import UTC, datetime
from pathlib import Path

import duckdb
import pandas as pd

from fiscalizanatel.rules.engine import (
    Assessment,
    CaseContext,
    RuleResult,
    assess_case,
    evaluate_rules,
)

SEARCH_MODES = {"CNPJ", "Nome", "ASN", "Município"}


def database_counts(database: Path) -> dict[str, int]:
    with duckdb.connect(str(database), read_only=True) as connection:
        tables = (
            "source_snapshot",
            "legal_entity",
            "authorization",
            "declared_access",
            "assessment",
            "rule_result",
        )
        return {
            table: connection.execute(f'SELECT count(*) FROM "{table}"').fetchone()[0]
            for table in tables
        }


def source_snapshots(database: Path) -> pd.DataFrame:
    with duckdb.connect(str(database), read_only=True) as connection:
        return connection.execute(
            "SELECT source_id, collected_at, period_start, period_end, license, "
            "schema_version, limitations_json FROM source_snapshot ORDER BY source_id"
        ).df()


def search_cases(database: Path, mode: str, query: str, limit: int = 100) -> pd.DataFrame:
    if mode not in SEARCH_MODES:
        raise ValueError(f"Modo de busca inválido: {mode}")
    clean_query = query.strip()
    if not clean_query:
        return pd.DataFrame()
    base = """
        WITH access_names AS (
            SELECT cnpj, municipality_code, min(provider_name) AS provider_name,
                   min(municipality_name) AS municipality_name
            FROM declared_access GROUP BY cnpj, municipality_code
        )
        SELECT a.case_id, a.cnpj, a.municipality_code,
               coalesce(l.legal_name, n.provider_name) AS entity_name,
               n.municipality_name, a.class, a.priority
        FROM assessment a
        LEFT JOIN legal_entity l ON l.cnpj = a.cnpj
        LEFT JOIN access_names n
          ON n.cnpj = a.cnpj AND n.municipality_code = a.municipality_code
    """
    clauses = {
        "CNPJ": "regexp_replace(a.cnpj, '[^0-9]', '', 'g') LIKE ?",
        "Nome": "coalesce(l.legal_name, n.provider_name) ILIKE ?",
        "Município": "(n.municipality_name ILIKE ? OR a.municipality_code LIKE ?)",
        "ASN": (
            "EXISTS (SELECT 1 FROM internet_resource ir "
            "WHERE ir.cnpj = a.cnpj AND cast(ir.asn AS VARCHAR) ILIKE ?)"
        ),
    }
    if mode == "CNPJ":
        value = "".join(character for character in clean_query if character.isdigit()) + "%"
        params: list[object] = [value, limit]
    elif mode == "Município":
        params = [f"%{clean_query}%", f"%{clean_query}%", limit]
    else:
        params = [f"%{clean_query.removeprefix('AS')}%", limit]
    sql = f"{base} WHERE {clauses[mode]} ORDER BY entity_name, municipality_name LIMIT ?"
    with duckdb.connect(str(database), read_only=True) as connection:
        return connection.execute(sql, params).df()


def case_profile(database: Path, case_id: str) -> dict[str, pd.DataFrame]:
    with duckdb.connect(str(database), read_only=True) as connection:
        key = connection.execute(
            "SELECT cnpj, municipality_code FROM assessment WHERE case_id = ?", [case_id]
        ).fetchone()
        if key is None:
            raise KeyError(f"Caso não encontrado: {case_id}")
        cnpj, municipality_code = key
        entity = connection.execute("SELECT * FROM legal_entity WHERE cnpj = ?", [cnpj]).df()
        authorization = connection.execute(
            'SELECT * FROM "authorization" WHERE cnpj = ?', [cnpj]
        ).df()
        accesses = connection.execute(
            "SELECT reference_date, municipality_code, municipality_name, provider_name, "
            "accesses, technologies_json, evidence_id FROM declared_access "
            "WHERE cnpj = ? AND municipality_code = ? ORDER BY reference_date",
            [cnpj, municipality_code],
        ).df()
        resources = connection.execute(
            "SELECT * FROM internet_resource WHERE cnpj = ?", [cnpj]
        ).df()
    return {
        "entity": entity,
        "authorization": authorization,
        "accesses": accesses,
        "resources": resources,
    }


def assess_case_from_database(
    database: Path, case_id: str
) -> tuple[CaseContext, tuple[RuleResult, ...], Assessment]:
    """Única porta usada pela interface para executar a classificação."""

    profile = case_profile(database, case_id)
    accesses = profile["accesses"]
    with duckdb.connect(str(database), read_only=True) as connection:
        key = connection.execute(
            "SELECT cnpj, municipality_code FROM assessment WHERE case_id = ?", [case_id]
        ).fetchone()
        latest_source = connection.execute(
            "SELECT max(reference_date) FROM declared_access"
        ).fetchone()[0]
        technical_license = connection.execute(
            "SELECT license FROM source_snapshot WHERE source_id = 'nicbr_asn_blocos'"
        ).fetchone()
    if key is None:
        raise KeyError(case_id)
    cnpj, municipality_code = key
    months = sorted(pd.to_datetime(accesses["reference_date"]).dt.to_period("M").unique())
    expected_months = 0
    if months:
        expected_months = (months[-1].year - months[0].year) * 12
        expected_months += months[-1].month - months[0].month + 1
    evidence = set(accesses["evidence_id"].astype(str))
    if not profile["authorization"].empty:
        evidence.update(profile["authorization"]["evidence_id"].astype(str))
    technical_available = bool(technical_license and "bloqueado" not in str(technical_license[0]))
    context = CaseContext(
        case_id=case_id,
        cnpj=str(cnpj),
        municipality_code=str(municipality_code),
        authorization_found=not profile["authorization"].empty,
        usable_identity=bool(cnpj),
        identity_conflict=False,
        latest_access_month=months[-1].to_timestamp().date() if months else None,
        source_latest_month=pd.Timestamp(latest_source).date() if latest_source else None,
        access_month_count=len(months),
        access_gap_count=expected_months - len(months),
        technical_source_available=technical_available,
        asn_found=not profile["resources"].empty if technical_available else None,
        technical_resources_found=not profile["resources"].empty if technical_available else None,
        evidence_ids=tuple(sorted(evidence)),
        unresolved_alternatives=profile["authorization"].empty,
    )
    results = evaluate_rules(context)
    return context, results, assess_case(context, results)


def triage_queue(database: Path) -> pd.DataFrame:
    """Fila completa de casos avaliados, para a visão geral da triagem."""

    with duckdb.connect(str(database), read_only=True) as connection:
        return connection.execute(
            """
            WITH access_names AS (
                SELECT cnpj, municipality_code, min(provider_name) AS provider_name,
                       min(municipality_name) AS municipality_name,
                       min(reference_date) AS first_reference_date,
                       max(reference_date) AS last_reference_date
                FROM declared_access GROUP BY cnpj, municipality_code
            )
            SELECT a.case_id, a.cnpj, a.municipality_code,
                   coalesce(l.legal_name, n.provider_name) AS entity_name,
                   n.municipality_name, a.class, a.priority, a.evidence_ids_json,
                   n.first_reference_date, n.last_reference_date
            FROM assessment a
            LEFT JOIN legal_entity l ON l.cnpj = a.cnpj
            LEFT JOIN access_names n
              ON n.cnpj = a.cnpj AND n.municipality_code = a.municipality_code
            ORDER BY entity_name, n.municipality_name
            """
        ).df()


def metrics(database: Path) -> dict[str, pd.DataFrame]:
    with duckdb.connect(str(database), read_only=True) as connection:
        classes = connection.execute(
            "SELECT class, count(*) AS cases FROM assessment GROUP BY class ORDER BY class"
        ).df()
        states = connection.execute(
            "SELECT rule_id, state, count(*) AS cases FROM rule_result "
            "GROUP BY rule_id, state ORDER BY rule_id, state"
        ).df()
        freshness = connection.execute(
            "SELECT source_id, collected_at, period_end FROM source_snapshot ORDER BY source_id"
        ).df()
        municipalities = connection.execute(
            "SELECT municipality_name, count(DISTINCT cnpj) AS entities, "
            "sum(accesses) AS access_months FROM declared_access GROUP BY municipality_name"
        ).df()
        competences = connection.execute(
            "SELECT count(DISTINCT reference_date) AS count FROM declared_access"
        ).df()
    return {
        "classes": classes,
        "states": states,
        "freshness": freshness,
        "municipalities": municipalities,
        "competences": competences,
    }


def municipality_map_metrics(database: Path) -> pd.DataFrame:
    """Agrega valores municipais aptos a serem unidos pela chave IBGE."""
    with duckdb.connect(str(database), read_only=True) as connection:
        return connection.execute(
            "SELECT municipality_code, municipality_name, "
            "count(DISTINCT cnpj) AS provider_count, "
            "sum(accesses) AS access_months, max(reference_date) AS latest_reference_date "
            "FROM declared_access GROUP BY municipality_code, municipality_name "
            "ORDER BY municipality_name"
        ).df()


def save_human_review(
    reviews_database: Path,
    case_id: str,
    decision: str,
    justification: str,
) -> str:
    allowed = {"accept", "adjust", "reject"}
    if decision not in allowed:
        raise ValueError("Decisão de revisão inválida.")
    if len(justification.strip()) < 20:
        raise ValueError("A justificativa deve conter pelo menos 20 caracteres.")
    reviews_database.parent.mkdir(parents=True, exist_ok=True)
    review_id = f"review:{uuid.uuid4()}"
    with sqlite3.connect(reviews_database) as connection:
        connection.execute(
            "CREATE TABLE IF NOT EXISTS human_review ("
            "review_id TEXT PRIMARY KEY, case_id TEXT NOT NULL, review_version INTEGER NOT NULL, "
            "decision TEXT NOT NULL, justification TEXT NOT NULL, reviewed_at_utc TEXT NOT NULL)"
        )
        version = connection.execute(
            "SELECT coalesce(max(review_version), 0) + 1 FROM human_review WHERE case_id = ?",
            [case_id],
        ).fetchone()[0]
        connection.execute(
            "INSERT INTO human_review VALUES (?, ?, ?, ?, ?, ?)",
            [
                review_id,
                case_id,
                version,
                decision,
                justification.strip(),
                datetime.now(UTC).isoformat(),
            ],
        )
    return review_id


def review_history(reviews_database: Path, case_id: str) -> pd.DataFrame:
    if not reviews_database.exists():
        return pd.DataFrame()
    with sqlite3.connect(reviews_database) as connection:
        return pd.read_sql_query(
            "SELECT review_version, decision, justification, reviewed_at_utc "
            "FROM human_review WHERE case_id = ? ORDER BY review_version DESC",
            connection,
            params=[case_id],
        )
