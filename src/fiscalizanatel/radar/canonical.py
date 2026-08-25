"""Identidade canônica multifonte, aditiva e determinística por CNPJ completo válido."""

from __future__ import annotations

import hashlib
import re
from datetime import UTC, datetime

import duckdb
import pandas as pd

VERSION = "canonical-entity-1.0.0"


def valid_cnpj(value: object) -> bool:
    digits = re.sub(r"\D", "", str(value or ""))
    if len(digits) != 14 or len(set(digits)) == 1:
        return False
    numbers = [int(item) for item in digits]
    for position, weights in (
        (12, [5, 4, 3, 2, 9, 8, 7, 6, 5, 4, 3, 2]),
        (13, [6, 5, 4, 3, 2, 9, 8, 7, 6, 5, 4, 3, 2]),
    ):
        remainder = (
            sum(number * weight for number, weight in zip(numbers[:position], weights, strict=True))
            % 11
        )
        expected = 0 if remainder < 2 else 11 - remainder
        if numbers[position] != expected:
            return False
    return True


def canonical_entity_id(cnpj: str) -> str:
    return f"canonical-entity:{hashlib.sha256(cnpj.encode()).hexdigest()}"


def sync_canonical_entities(connection: duckdb.DuckDBPyConnection) -> int:
    rows = connection.execute(
        "SELECT c.candidate_id,c.canonical_name,c.canonical_cnpj,c.identity_status,c.real_or_demo "
        "FROM candidate_entity c LEFT JOIN canonical_candidate_link l USING(candidate_id) "
        "WHERE c.canonical_cnpj IS NOT NULL AND l.candidate_id IS NULL"
    ).fetchall()
    before = connection.execute("SELECT count(*) FROM canonical_entity").fetchone()[0]
    now = datetime.now(UTC)
    entities: dict[str, list[object]] = {}
    links: list[list[object]] = []
    for candidate_id, name, cnpj, identity_status, nature in rows:
        normalized = str(cnpj).upper()
        if nature != "real" or identity_status == "ambiguous" or not valid_cnpj(normalized):
            continue
        entity_id = canonical_entity_id(normalized)
        entities.setdefault(
            entity_id, [entity_id, normalized, name, now, VERSION, "exact_valid_cnpj"]
        )
        links.append([entity_id, candidate_id, "exact_valid_cnpj", 1.0, now, VERSION])
    if entities:
        entity_frame = pd.DataFrame(
            entities.values(),
            columns=[
                "canonical_entity_id",
                "cnpj",
                "canonical_name",
                "created_at",
                "version",
                "identity_method",
            ],
        )
        link_frame = pd.DataFrame(
            links,
            columns=[
                "canonical_entity_id",
                "candidate_id",
                "identity_method",
                "confidence",
                "linked_at",
                "version",
            ],
        )
        connection.register("incoming_canonical_entity", entity_frame)
        connection.register("incoming_canonical_link", link_frame)
        connection.execute(
            "INSERT OR IGNORE INTO canonical_entity SELECT * FROM incoming_canonical_entity"
        )
        connection.execute(
            "INSERT OR IGNORE INTO canonical_candidate_link SELECT * FROM incoming_canonical_link"
        )
        connection.unregister("incoming_canonical_entity")
        connection.unregister("incoming_canonical_link")
    after = connection.execute("SELECT count(*) FROM canonical_entity").fetchone()[0]
    return after - before


def resolve_canonical_entity(
    connection: duckdb.DuckDBPyConnection, candidate_id: str
) -> tuple[str | None, str | None]:
    row = connection.execute(
        "SELECT l.canonical_entity_id,e.cnpj FROM canonical_candidate_link l "
        "JOIN canonical_entity e USING(canonical_entity_id) WHERE l.candidate_id=?",
        [candidate_id],
    ).fetchone()
    return (str(row[0]), str(row[1])) if row else (None, None)
