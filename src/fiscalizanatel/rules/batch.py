"""Materialização das regras para os casos municipais observados."""

from __future__ import annotations

import hashlib
import json

import pandas as pd

from fiscalizanatel.rules.engine import CaseContext, assess_case, evaluate_rules


def _id(namespace: str, *values: object) -> str:
    content = "|".join(str(value) for value in values)
    return f"{namespace}:{hashlib.sha256(content.encode()).hexdigest()}"


def _month_gap_count(months: list[pd.Timestamp]) -> int:
    if not months:
        return 0
    expected = (months[-1].year - months[0].year) * 12
    expected += months[-1].month - months[0].month + 1
    return expected - len(months)


def evaluate_case_tables(
    legal_entity: pd.DataFrame,
    authorization: pd.DataFrame,
    declared_access: pd.DataFrame,
    identity_candidate: pd.DataFrame,
    internet_resource: pd.DataFrame,
    *,
    technical_source_available: bool,
) -> tuple[pd.DataFrame, pd.DataFrame]:
    """Cria rule_result e assessment sem alterar tabelas de evidência."""

    known_entities = set(legal_entity["cnpj"].astype(str))
    authorized = set(authorization["cnpj"].astype(str))
    conflicts = set()
    if not identity_candidate.empty:
        conflict_rows = identity_candidate.loc[identity_candidate["method"].eq("conflicting_cnpj")]
        conflicts = set(conflict_rows["from_id"].dropna().astype(str))
    asn_cnpjs = set(internet_resource["cnpj"].dropna().astype(str))
    latest_source_month = pd.to_datetime(declared_access["reference_date"]).max()
    rule_rows: list[dict[str, object]] = []
    assessment_rows: list[dict[str, object]] = []

    groups = declared_access.groupby(["cnpj", "municipality_code"], sort=True)
    for (cnpj_value, municipality_code), group in groups:
        cnpj = str(cnpj_value)
        months = sorted(pd.to_datetime(group["reference_date"]).dt.to_period("M").unique())
        month_timestamps = [period.to_timestamp() for period in months]
        evidence_ids = tuple(sorted(set(group["evidence_id"].astype(str))))
        case_id = _id("case", cnpj, municipality_code)
        context = CaseContext(
            case_id=case_id,
            cnpj=cnpj,
            municipality_code=str(municipality_code),
            authorization_found=cnpj in authorized,
            usable_identity=cnpj in known_entities or bool(cnpj),
            identity_conflict=cnpj in conflicts,
            latest_access_month=month_timestamps[-1].date(),
            source_latest_month=latest_source_month.date(),
            access_month_count=len(month_timestamps),
            access_gap_count=_month_gap_count(month_timestamps),
            technical_source_available=technical_source_available,
            asn_found=cnpj in asn_cnpjs if technical_source_available else None,
            technical_resources_found=cnpj in asn_cnpjs if technical_source_available else None,
            evidence_ids=evidence_ids,
            unresolved_alternatives=cnpj not in authorized,
        )
        results = evaluate_rules(context)
        for result in results:
            evidence_id = _id("rule-evidence", case_id, result.rule_id, result.version)
            rule_rows.append(
                {
                    "case_id": case_id,
                    "cnpj": cnpj,
                    "municipality_code": str(municipality_code),
                    "rule_id": result.rule_id,
                    "rule_version": result.version,
                    "state": result.state.value,
                    "severity": result.severity.value,
                    "evidence_ids_json": json.dumps(result.evidence_ids),
                    "explanation": result.explanation,
                    "missing_data_json": json.dumps(result.missing_data, ensure_ascii=False),
                    "alternatives_json": json.dumps(result.alternatives, ensure_ascii=False),
                    "source_id": "rule_engine_v1",
                    "evidence_id": evidence_id,
                }
            )
        assessment = assess_case(context, results)
        assessment_rows.append(
            {
                "case_id": case_id,
                "cnpj": cnpj,
                "municipality_code": str(municipality_code),
                "assessment_version": assessment.assessment_version,
                "class": assessment.classification.value,
                "completeness": assessment.completeness,
                "confidence": assessment.confidence,
                "priority": assessment.priority,
                "explanation": assessment.explanation,
                "evidence_ids_json": json.dumps(assessment.evidence_ids),
                "human_review_required": assessment.human_review_required,
                "source_id": "assessment_engine_v1",
                "evidence_id": _id("assessment-evidence", case_id, assessment.assessment_version),
            }
        )
    return pd.DataFrame(rule_rows), pd.DataFrame(assessment_rows)
