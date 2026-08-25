"""Leitura consolidada, não destrutiva, de uma entidade canônica multifonte."""

from __future__ import annotations

from pathlib import Path

import duckdb

from fiscalizanatel.radar.canonical import canonical_entity_id, valid_cnpj

EXTERNAL_FAMILY = {
    "compras_gov_open_data": "compras_gov",
    "anatel_postes_public": "anatel_postes",
    "pncp_api": "pncp",
    "citizen_assisted_fixture": "citizen_observation",
    "citizen_assisted_observation": "citizen_observation",
}


def load_case_bundle(database: Path, candidate_id: str) -> dict[str, object]:
    with duckdb.connect(str(database), read_only=True) as connection:
        selected = connection.execute(
            "SELECT * FROM candidate_entity WHERE candidate_id=?", [candidate_id]
        ).fetchdf()
        if selected.empty:
            raise KeyError(candidate_id)
        cnpj = str(selected.iloc[0]["canonical_cnpj"] or "")
        mergeable = valid_cnpj(cnpj) and selected.iloc[0]["identity_status"] != "ambiguous"
        candidate_ids = [candidate_id]
        canonical_id = None
        if mergeable:
            canonical_id = canonical_entity_id(cnpj)
            linked = connection.execute(
                "SELECT candidate_id FROM canonical_candidate_link "
                "WHERE canonical_entity_id=? ORDER BY candidate_id",
                [canonical_id],
            ).fetchall()
            candidate_ids = [str(row[0]) for row in linked] or [candidate_id]
        placeholders = ",".join("?" for _ in candidate_ids)
        candidates = connection.execute(
            f"SELECT * FROM candidate_entity WHERE candidate_id IN ({placeholders})",
            candidate_ids,
        ).fetchdf()
        observations = connection.execute(
            f"SELECT o.*,l.candidate_id FROM external_observation o JOIN candidate_link l "
            f"USING(observation_id) WHERE l.candidate_id IN ({placeholders}) "
            "ORDER BY o.source_type,o.observed_at,o.source_row_number",
            candidate_ids,
        ).fetchdf()
        evidence = connection.execute(
            f"SELECT * FROM evidence_item WHERE candidate_id IN ({placeholders}) "
            "ORDER BY observed_at,evidence_id",
            candidate_ids,
        ).fetchdf()
        poles = connection.execute(
            "SELECT * FROM pole_contract WHERE occupant_cnpj_normalized=? "
            "ORDER BY reference_year,official_record_id",
            [cnpj],
        ).fetchdf()
        authorization = connection.execute(
            'SELECT * FROM "authorization" WHERE cnpj=?', [cnpj]
        ).fetchdf()
        accesses = connection.execute(
            "SELECT * FROM declared_access WHERE cnpj=? ORDER BY reference_date", [cnpj]
        ).fetchdf()
    observations["external_family"] = observations["source_type"].map(EXTERNAL_FAMILY)
    citizen = observations[observations["external_family"].eq("citizen_observation")]
    external = observations[
        observations["external_family"].notna()
        & observations["external_family"].ne("citizen_observation")
    ]
    families = sorted(external["external_family"].unique().tolist())
    pole_family = (
        f"anatel-postes-snapshot:{poles['content_hash'].iloc[0]}" if not poles.empty else None
    )
    return {
        "canonical_entity_id": canonical_id,
        "cnpj": cnpj,
        "candidate_ids": candidate_ids,
        "candidates": candidates,
        "observations": observations,
        "citizen_observations": citizen,
        "evidence_items": evidence,
        "pole_records": poles,
        "authorization": authorization,
        "declared_access": accesses,
        "external_families": families,
        "external_family_count": len(families),
        "raw_external_records": len(external),
        "pole_raw_count": len(poles),
        "pole_independence_groups": [pole_family] if pole_family else [],
    }
