"""Adaptador dos casos sintéticos para o mesmo contrato operacional da interface."""

import json
from datetime import date
from pathlib import Path

import pandas as pd

from fiscalizanatel.priority.engine import calculate_priority
from fiscalizanatel.rules.engine import CaseContext, assess_case, evaluate_rules


def load_demo_cases(cases_path: Path, priority_config: Path) -> list[dict[str, object]]:
    raw_cases = json.loads(cases_path.read_text(encoding="utf-8"))
    return [_hydrate_case(case, priority_config) for case in raw_cases]


def _date(value: str | None) -> date | None:
    return date.fromisoformat(value) if value else None


def _hydrate_case(raw: dict[str, object], priority_config: Path) -> dict[str, object]:
    context_data = dict(raw["context"])
    context = CaseContext(
        case_id=str(raw["case_id"]),
        cnpj=str(raw["cnpj"]),
        municipality_code=str(raw["municipality_code"]),
        authorization_found=bool(context_data.get("authorization_found")),
        usable_identity=bool(context_data.get("usable_identity")),
        identity_conflict=bool(context_data.get("identity_conflict")),
        latest_access_month=_date(context_data.get("latest_access_month")),
        source_latest_month=_date(context_data.get("source_latest_month")),
        access_month_count=int(context_data.get("access_month_count", 0)),
        access_gap_count=int(context_data.get("access_gap_count", 0)),
        technical_source_available=bool(context_data.get("technical_source_available")),
        asn_found=context_data.get("asn_found"),
        technical_resources_found=context_data.get("technical_resources_found"),
        evidence_ids=tuple(item["evidence_id"] for item in raw["evidences"]),
        objective_correctable_issue=bool(context_data.get("objective_correctable_issue")),
        unresolved_alternatives=bool(context_data.get("unresolved_alternatives")),
        alternatives_resolved=bool(context_data.get("alternatives_resolved")),
        independent_persistent_signal_count=int(
            context_data.get("independent_persistent_signal_count", 0)
        ),
        technical_persistent_signal=bool(context_data.get("technical_persistent_signal")),
    )
    rules = evaluate_rules(context)
    assessment = assess_case(context, rules)
    missing = sorted({value for rule in rules for value in rule.missing_data})
    conflicts = sum(rule.state.value == "CONFLICT" for rule in rules)
    stale = any(item["freshness_status"] == "stale" for item in raw["evidences"])
    priority = calculate_priority(
        assessment.classification.value,
        human_review_required=assessment.human_review_required,
        critical_missing_count=len(missing),
        conflict_count=conflicts,
        stale_evidence=stale,
        config_path=priority_config,
    )
    result = dict(raw)
    result.update(
        {
            "context_object": context,
            "rules": rules,
            "assessment": assessment,
            "classification": assessment.classification.value,
            "confidence": assessment.confidence,
            "missing_data": missing,
            "conflict_count": conflicts,
            "priority_score": priority.score,
            "priority_band": priority.band,
            "priority_version": priority.version,
            "priority_contributions": priority.contributions,
        }
    )
    return result


def demo_queue(cases: list[dict[str, object]]) -> pd.DataFrame:
    return pd.DataFrame(
        [
            {
                "case_id": case["case_id"],
                "entity_name": case["company_name"],
                "cnpj": case["cnpj"],
                "municipality_code": case["municipality_code"],
                "municipality_name": case["municipality_name"],
                "class": case["classification"],
                "priority_score": case["priority_score"],
                "priority_band": case["priority_band"],
                "main_reason": case["main_reason"],
                "evidence_count": len(case["evidences"]),
                "conflict_count": case["conflict_count"],
                "missing_data_count": len(case["missing_data"]),
                "freshness": "stale"
                if any(e["freshness_status"] == "stale" for e in case["evidences"])
                else "current_for_source",
                "next_action": case["next_action"],
                "last_movement": max(e["collected_at"] for e in case["evidences"]),
                "is_synthetic": True,
            }
            for case in cases
        ]
    ).sort_values(["priority_score", "case_id"], ascending=[False, True])
