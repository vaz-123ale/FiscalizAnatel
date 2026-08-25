"""Contrato único para filas e dossiês reais ou sintéticos."""

import json
import sqlite3
from pathlib import Path

import duckdb
import pandas as pd

from fiscalizanatel.demo.repository import demo_queue, load_demo_cases
from fiscalizanatel.priority.engine import calculate_priority
from fiscalizanatel.reviews.service import current_review_states
from fiscalizanatel.ui.presentation import CLASS_LABELS
from fiscalizanatel.ui.service import assess_case_from_database, case_profile, triage_queue


def mask_cnpj(value: str) -> str:
    compact = "".join(character for character in str(value) if character.isalnum())
    if len(compact) < 8:
        return "***"
    return f"{compact[:2]}.***.***/{compact[8:12]}-{compact[-2:]}"


def load_operational_queue(
    mode: str,
    *,
    database: Path,
    reviews_database: Path,
    demo_path: Path,
    priority_config: Path,
) -> pd.DataFrame:
    if mode == "demo":
        queue = demo_queue(load_demo_cases(demo_path, priority_config))
    elif mode == "real":
        queue = _real_queue(database, priority_config)
    else:
        raise ValueError("Modo deve ser 'real' ou 'demo'.")
    states = current_review_states(reviews_database)
    queue = queue.merge(states, on="case_id", how="left", suffixes=("", "_review"))
    queue["review_status"] = queue["review_status"].fillna("pending_review")
    queue["human_result"] = queue["human_result"].fillna("")
    review_dates = pd.to_datetime(queue["last_movement_review"], errors="coerce", utc=True)
    source_dates = pd.to_datetime(queue["last_movement"], errors="coerce", utc=True)
    queue["last_movement"] = review_dates.combine_first(source_dates)
    queue = queue.drop(columns=["last_movement_review"], errors="ignore")
    queue["masked_cnpj"] = queue["cnpj"].map(mask_cnpj)
    queue["classification_label"] = queue["class"].map(CLASS_LABELS)
    return queue.sort_values(
        ["priority_score", "review_status", "last_movement", "case_id"],
        ascending=[False, True, False, True],
        kind="stable",
    ).reset_index(drop=True)


def _real_queue(database: Path, priority_config: Path) -> pd.DataFrame:
    queue = triage_queue(database).copy()
    with duckdb.connect(str(database), read_only=True) as connection:
        rule_summary = connection.execute(
            "SELECT case_id, sum(CASE WHEN state='CONFLICT' THEN 1 ELSE 0 END) conflict_count, "
            "sum(CASE WHEN missing_data_json <> '[]' THEN 1 ELSE 0 END) missing_data_count "
            "FROM rule_result GROUP BY case_id"
        ).df()
        explanations = connection.execute(
            "SELECT case_id, explanation AS main_reason, human_review_required FROM assessment"
        ).df()
        max_reference = connection.execute(
            "SELECT max(reference_date) FROM declared_access"
        ).fetchone()[0]
    queue = queue.merge(rule_summary, on="case_id", how="left").merge(
        explanations, on="case_id", how="left"
    )
    queue["evidence_count"] = queue["evidence_ids_json"].map(lambda value: len(json.loads(value)))
    queue["freshness"] = queue["last_reference_date"].map(
        lambda value: (
            "current_for_source"
            if pd.Timestamp(value) == pd.Timestamp(max_reference)
            else "delayed"
        )
    )
    priorities = queue.apply(
        lambda row: calculate_priority(
            row["class"],
            human_review_required=bool(row["human_review_required"]),
            critical_missing_count=int(row["missing_data_count"]),
            conflict_count=int(row["conflict_count"]),
            stale_evidence=row["freshness"] != "current_for_source",
            config_path=priority_config,
        ),
        axis=1,
    )
    queue["priority_score"] = [item.score for item in priorities]
    queue["priority_band"] = [item.band for item in priorities]
    queue["next_action"] = queue["human_review_required"].map(
        {True: "Abrir dossiê e revisar evidências", False: "Acompanhamento de rotina"}
    )
    queue["last_movement"] = pd.to_datetime(queue["last_reference_date"], utc=True)
    queue["is_synthetic"] = False
    return queue


def load_operational_case(
    mode: str,
    case_id: str,
    *,
    database: Path,
    demo_path: Path,
    priority_config: Path,
) -> dict[str, object]:
    if mode == "radar":
        return _radar_case(database, case_id, priority_config)
    if mode == "demo":
        cases = load_demo_cases(demo_path, priority_config)
        try:
            return next(case for case in cases if case["case_id"] == case_id)
        except StopIteration as error:
            raise KeyError(case_id) from error
    return _real_case(database, case_id, priority_config)


def _radar_case(database: Path, case_id: str, priority_config: Path) -> dict[str, object]:
    from fiscalizanatel.radar.case_bundle import load_case_bundle
    from fiscalizanatel.rules.engine import CaseContext, assess_case, evaluate_rules

    bundle = load_case_bundle(database, case_id)
    candidates = bundle["candidates"]
    observations = bundle["observations"]
    infrastructure = bundle["pole_records"]
    row = candidates[candidates["candidate_id"].eq(case_id)].iloc[0]
    primary_observation = observations[observations["candidate_id"].eq(case_id)].iloc[0]
    confirmed = row["identity_status"] == "confirmed"
    context = CaseContext(
        case_id=case_id,
        cnpj=row["canonical_cnpj"],
        municipality_code="",
        authorization_found=confirmed,
        usable_identity=bool(row["canonical_cnpj"]),
        identity_conflict=row["identity_status"] == "ambiguous",
        latest_access_month=None,
        source_latest_month=None,
        access_month_count=0,
        access_gap_count=0,
        technical_source_available=False,
        asn_found=None,
        technical_resources_found=None,
        evidence_ids=tuple(observations["observation_id"].astype(str)),
        unresolved_alternatives=not confirmed,
    )
    rules = evaluate_rules(context)
    assessment = assess_case(context, rules)
    priority = calculate_priority(
        assessment.classification.value,
        human_review_required=True,
        critical_missing_count=2,
        conflict_count=int(context.identity_conflict),
        stale_evidence=False,
        config_path=priority_config,
    )
    if str(primary_observation["source_type"]).startswith("citizen_assisted"):
        citizen_db = database.parent / "citizen_observations.sqlite3"
        citizen = {}
        moderation_events: list[dict[str, object]] = []
        technical_results: list[dict[str, object]] = []
        if citizen_db.exists():
            with sqlite3.connect(citizen_db) as connection:
                connection.row_factory = sqlite3.Row
                found = connection.execute(
                    "SELECT * FROM citizen_observation WHERE observation_id=?",
                    [primary_observation["observation_id"]],
                ).fetchone()
                citizen = dict(found) if found else {}
                moderation_events = [
                    dict(item)
                    for item in connection.execute(
                        "SELECT * FROM moderation_event WHERE observation_id=? ORDER BY created_at",
                        [primary_observation["observation_id"]],
                    )
                ]
                technical_results = [
                    dict(item)
                    for item in connection.execute(
                        "SELECT * FROM technical_resource_result WHERE observation_id=?",
                        [primary_observation["observation_id"]],
                    )
                ]
        cnpj_value = row["canonical_cnpj"] or None
        if not cnpj_value:
            identity_explanation = "Identidade jurídica não resolvida — CNPJ não informado."
        elif row["identity_status"] == "confirmed":
            identity_explanation = "Correspondência por CNPJ completo consultado e localizado."
        else:
            identity_explanation = (
                "CNPJ informado, mas identidade não localizada no snapshot consultado."
            )
        return {
            "case_id": case_id,
            "is_synthetic": bool(primary_observation["is_synthetic"]),
            "external_source": str(primary_observation["source_name"]),
            "company_name": row["canonical_name"],
            "trade_name": citizen.get("brand_name", row["canonical_name"]),
            "cnpj": cnpj_value or "Não informado",
            "municipality_code": primary_observation["municipality_code"],
            "municipality_name": "Nova Iguaçu/RJ"
            if str(primary_observation["municipality_code"]) == "3303500"
            else "Rio de Janeiro/RJ",
            "purchasing_unit_municipality": None,
            "execution_location": None,
            "period_start": str(primary_observation["observed_at"]),
            "period_end": str(primary_observation["observed_at"]),
            "classification": "inconclusive",
            "confidence": "low",
            "priority_score": min(priority.score, 25),
            "priority_band": "low",
            "priority_version": priority.version,
            "priority_contributions": {},
            "main_reason": (
                "Existe uma observação factual fornecida por terceiro e validada para triagem; "
                "ela ainda requer confirmação independente."
            ),
            "next_action": (
                "Resolver a identidade jurídica e buscar evidência pública independente."
            ),
            "missing_data": [
                "CNPJ" if not cnpj_value else "Confirmação independente",
                "Cobertura não confirmada",
            ],
            "conflict_count": 0,
            "evidences": [
                {
                    "evidence_id": (
                        f"citizen-evidence:{str(primary_observation['content_hash'])[:24]}"
                    ),
                    "source_authority": str(primary_observation["source_name"]),
                    "reference_date": str(primary_observation["observed_at"]),
                    "observed_value": primary_observation["text_excerpt"],
                    "confidence": "low",
                    "limitations": primary_observation["limitations"],
                    "source_url": primary_observation["public_url"],
                    "collected_at": str(primary_observation["collected_at"]),
                    "is_synthetic": bool(primary_observation["is_synthetic"]),
                    "snapshot_hash": primary_observation["content_hash"],
                }
            ],
            "rules": rules,
            "alternatives": ["Marca não resolvida", "Revenda", "Rede de atacadista", "CGNAT"],
            "regularization": [],
            "accesses": pd.DataFrame(),
            "origin_run_id": primary_observation["run_id"],
            "identity_status": row["identity_status"],
            "identity_method": row["identity_method"],
            "identity_explanation": identity_explanation,
            "evidence_strength": "insufficient",
            "source_type": primary_observation["source_type"],
            "territorial_basis": "citizen_reported_municipality",
            "territorial_confidence": "reported_unverified",
            "territorial_limitations": primary_observation["territorial_limitations"],
            "independent_source_count": 0,
            "external_families": [],
            "raw_external_records": 1,
            "pole_raw_count": 0,
            "pole_independence_group_count": 0,
            "canonical_entity_id": bundle["canonical_entity_id"],
            "related_candidate_ids": bundle["candidate_ids"],
            "authorization_records": bundle["authorization"] if cnpj_value else pd.DataFrame(),
            "declared_access_records": bundle["declared_access"] if cnpj_value else pd.DataFrame(),
            "citizen_observation": citizen,
            "citizen_moderation_events": moderation_events,
            "technical_results": technical_results,
        }
    families = bundle["external_families"]
    labels = {
        "compras_gov": "Compras.gov.br – Dados Abertos",
        "anatel_postes": "Anatel – registros públicos de postes",
        "pncp": "PNCP",
    }
    external_source = " + ".join(labels[item] for item in families)
    evidences = []
    for item in observations.to_dict("records"):
        family = item.get("external_family")
        if pd.isna(family):
            continue
        evidences.append(
            {
                "evidence_id": item["observation_id"],
                "source_authority": labels[family],
                "reference_date": str(item["observed_at"]),
                "observed_value": item["text_excerpt"],
                "confidence": "strong",
                "freshness_status": "current_for_source",
                "limitations": item["limitations"],
                "source_url": item["public_url"],
                "collected_at": str(item["collected_at"]),
                "is_synthetic": bool(item["is_synthetic"]),
                "snapshot_hash": item["content_hash"],
                "external_family": family,
            }
        )
    if len({item["external_family"] for item in evidences}) != bundle["external_family_count"]:
        raise ValueError("DOSSIER_EXTERNAL_FAMILY_COUNT_MISMATCH")
    compras = observations[observations["source_type"].eq("compras_gov_open_data")]
    purchase = compras.iloc[0] if not compras.empty else primary_observation
    matched_terms = json.loads(purchase["matched_terms_json"] or "{}")
    municipality_code = purchase["municipality_code"] if not compras.empty else None
    return {
        "case_id": case_id,
        "is_synthetic": bool(primary_observation["is_synthetic"]),
        "external_source": external_source,
        "company_name": row["canonical_name"],
        "trade_name": "",
        "cnpj": row["canonical_cnpj"] or "Não informado",
        "municipality_code": municipality_code,
        "municipality_name": "Local de execução não confirmado",
        "purchasing_unit_municipality": municipality_code,
        "execution_location": None,
        "service_territory": None,
        "pole_territory": None,
        "period_start": str(observations["observed_at"].min()),
        "period_end": str(observations["observed_at"].max()),
        "classification": assessment.classification.value,
        "confidence": assessment.confidence,
        "priority_score": priority.score,
        "priority_band": priority.band,
        "priority_version": priority.version,
        "priority_contributions": priority.contributions,
        "main_reason": assessment.explanation,
        "next_action": "Revisar identidade, território, período e vigência",
        "missing_data": [
            "Confirmação do local de execução",
            "Território dos registros de postes",
            "Vigência dos registros de postes",
        ],
        "conflict_count": int(context.identity_conflict),
        "evidences": evidences,
        "rules": rules,
        "alternatives": [
            "O município informado pertence à unidade compradora, não ao local de execução",
            "O processo de postes pode ser histórico, transferido ou encerrado",
            "O registro não comprova prestação de SCM, cobertura ou quantidade de clientes",
        ],
        "regularization": [],
        "accesses": pd.DataFrame(),
        "origin_run_id": primary_observation["run_id"],
        "identity_status": row["identity_status"],
        "evidence_strength": row["evidence_strength"],
        "discovery": {
            "source": external_source,
            "reference": purchase["raw_reference"],
            "object": purchase["text_excerpt"],
            "observed_at": str(purchase["observed_at"]),
            "territory_relation": purchase["territory_relation"],
            "matched_terms": matched_terms,
        },
        "regulatory_comparison": row["regulatory_status"],
        "source_type": "multisource" if len(families) > 1 else primary_observation["source_type"],
        "source_filename": purchase.get("source_filename"),
        "source_row_number": purchase.get("source_row_number"),
        "contracting_org": purchase.get("contracting_org"),
        "purchasing_unit": purchase.get("purchasing_unit"),
        "territorial_basis": purchase.get("territorial_basis"),
        "territorial_confidence": purchase.get("territorial_confidence"),
        "territorial_limitations": purchase.get("territorial_limitations"),
        "infrastructure": infrastructure,
        "independent_source_count": bundle["external_family_count"],
        "external_families": families,
        "raw_external_records": bundle["raw_external_records"],
        "pole_raw_count": bundle["pole_raw_count"],
        "pole_independence_group_count": len(bundle["pole_independence_groups"]),
        "canonical_entity_id": bundle["canonical_entity_id"],
        "related_candidate_ids": bundle["candidate_ids"],
        "authorization_records": bundle["authorization"],
        "declared_access_records": bundle["declared_access"],
    }


def _real_case(database: Path, case_id: str, priority_config: Path) -> dict[str, object]:
    profile = case_profile(database, case_id)
    context, rules, assessment = assess_case_from_database(database, case_id)
    entity = profile["entity"]
    accesses = profile["accesses"]
    name = (
        str(entity.iloc[0]["legal_name"])
        if not entity.empty
        else str(accesses.iloc[0]["provider_name"])
    )
    evidences: list[dict[str, object]] = []
    with duckdb.connect(str(database), read_only=True) as connection:
        snapshots = (
            connection.execute(
                "SELECT source_id, collected_at, url, sha256, period_end, limitations_json "
                "FROM source_snapshot"
            )
            .df()
            .set_index("source_id")
        )
    for row in accesses.to_dict("records"):
        snapshot = snapshots.loc["anatel_acessos_scm"]
        evidences.append(
            {
                "evidence_id": row["evidence_id"],
                "evidence_type": "declared_access",
                "source_id": "anatel_acessos_scm",
                "source_authority": "Anatel",
                "source_category": "official_regulatory",
                "source_url": snapshot["url"],
                "reference_date": str(row["reference_date"]),
                "collected_at": str(snapshot["collected_at"]),
                "observed_value": f"{row['accesses']} acessos declarados",
                "confidence": "high",
                "freshness_status": "current_for_source",
                "limitations": (
                    "Dado declarado; não representa cobertura integral ou clientes únicos."
                ),
                "snapshot_hash": snapshot["sha256"],
                "is_synthetic": False,
            }
        )
    missing = sorted({value for rule in rules for value in rule.missing_data})
    conflicts = sum(rule.state.value == "CONFLICT" for rule in rules)
    latest = pd.to_datetime(accesses["reference_date"]).max()
    stale = context.source_latest_month is not None and latest.date() < context.source_latest_month
    priority = calculate_priority(
        assessment.classification.value,
        human_review_required=assessment.human_review_required,
        critical_missing_count=len(missing),
        conflict_count=conflicts,
        stale_evidence=stale,
        config_path=priority_config,
    )
    return {
        "case_id": case_id,
        "is_synthetic": False,
        "company_name": name,
        "trade_name": (
            ""
            if entity.empty or pd.isna(entity.iloc[0]["trade_name"])
            else str(entity.iloc[0]["trade_name"])
        ),
        "cnpj": str(context.cnpj),
        "municipality_code": context.municipality_code,
        "municipality_name": str(accesses.iloc[0]["municipality_name"]),
        "period_start": str(pd.to_datetime(accesses["reference_date"]).min().date()),
        "period_end": str(latest.date()),
        "classification": assessment.classification.value,
        "confidence": assessment.confidence,
        "priority_score": priority.score,
        "priority_band": priority.band,
        "priority_version": priority.version,
        "priority_contributions": priority.contributions,
        "main_reason": assessment.explanation,
        "next_action": "Abrir revisão humana"
        if assessment.human_review_required
        else "Acompanhamento de rotina",
        "missing_data": missing,
        "conflict_count": conflicts,
        "evidences": evidences,
        "rules": rules,
        "alternatives": list(
            dict.fromkeys(alternative for rule in rules for alternative in rule.alternatives)
        ),
        "regularization": [],
        "accesses": accesses,
    }
