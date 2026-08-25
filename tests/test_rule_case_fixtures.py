"""Testes de ponta a ponta dos quatro casos inteiramente sintéticos."""

from __future__ import annotations

import hashlib
import json
from datetime import date
from pathlib import Path

from fiscalizanatel.rules.engine import CaseContext, assess_case, evaluate_rules

FIXTURES = Path(__file__).parent / "fixtures" / "rule_cases.json"


def parse_date(value: str | None) -> date | None:
    return date.fromisoformat(value) if value else None


def test_casos_sinteticos_produzem_as_quatro_classes_esperadas() -> None:
    cases = json.loads(FIXTURES.read_text(encoding="utf-8"))
    observed: dict[str, str] = {}

    for fixture in cases:
        values = fixture["context"]
        context = CaseContext(
            case_id=f"synthetic:{fixture['fixture_id']}",
            cnpj=fixture["cnpj"],
            municipality_code="9999999",
            authorization_found=values["authorization_found"],
            usable_identity=values["usable_identity"],
            identity_conflict=values["identity_conflict"],
            latest_access_month=parse_date(values["latest_access_month"]),
            source_latest_month=parse_date(values["source_latest_month"]),
            access_month_count=values["access_month_count"],
            access_gap_count=values["access_gap_count"],
            technical_source_available=values["technical_source_available"],
            asn_found=values["asn_found"],
            technical_resources_found=values["technical_resources_found"],
            evidence_ids=(f"synthetic-evidence:{fixture['fixture_id']}",),
            objective_correctable_issue=values.get("objective_correctable_issue", False),
            unresolved_alternatives=values.get("unresolved_alternatives", False),
            alternatives_resolved=values.get("alternatives_resolved", False),
            independent_persistent_signal_count=values.get(
                "independent_persistent_signal_count", 0
            ),
            technical_persistent_signal=values.get("technical_persistent_signal", False),
        )
        assessment = assess_case(context, evaluate_rules(context))
        observed[fixture["fixture_id"]] = assessment.classification.value

    assert observed == {
        "A_coerente": "apparent_conformity",
        "B_corrigivel": "requires_regularization",
        "C_combinado": "high_risk_for_verification",
        "D_ambiguo": "inconclusive",
    }


def test_fixtures_nao_parecem_dados_reais() -> None:
    cases = json.loads(FIXTURES.read_text(encoding="utf-8"))

    assert all(case["synthetic"] is True for case in cases)
    assert all("Fictícia" in case["company_name"] for case in cases)
    assert all(case["cnpj_is_intentionally_invalid"] is True for case in cases)
    assert all(case["cnpj"].replace(".", "").replace("/", "").replace("-", "") for case in cases)
    technical_cases = [case for case in cases if case.get("documentation_asn")]
    assert all(case["asn_is_documentation_reserved"] is True for case in technical_cases)
    assert all(case["prefix_is_documentation_reserved"] is True for case in technical_cases)


def test_snapshot_sintetico_permanece_congelado_e_reprodutivel() -> None:
    expected_sha256 = "84ebcb96e25c4560ad3c3dc16d92a287b50e89b4bf0fdd1f40adc2ba9bf83979"
    assert hashlib.sha256(FIXTURES.read_bytes()).hexdigest() == expected_sha256
