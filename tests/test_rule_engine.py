"""Testes dos estados e da tabela de decisão determinística."""

from datetime import date

from fiscalizanatel.rules.engine import (
    AssessmentClass,
    CaseContext,
    RuleState,
    assess_case,
    evaluate_rules,
)


def context(**overrides: object) -> CaseContext:
    values: dict[str, object] = {
        "case_id": "case:fixture",
        "cnpj": "11222333000181",
        "municipality_code": "3304557",
        "authorization_found": True,
        "usable_identity": True,
        "identity_conflict": False,
        "latest_access_month": date(2026, 6, 1),
        "source_latest_month": date(2026, 6, 1),
        "access_month_count": 18,
        "access_gap_count": 0,
        "technical_source_available": False,
        "asn_found": None,
        "technical_resources_found": None,
        "evidence_ids": ("evidence:1",),
    }
    values.update(overrides)
    return CaseContext(**values)  # type: ignore[arg-type]


def test_caso_regulatorio_completo_tem_conformidade_aparente() -> None:
    case = context()
    results = evaluate_rules(case)
    states = {result.rule_id: result.state for result in results}
    assessment = assess_case(case, results)

    assert states["R01"] is RuleState.PASS
    assert states["R03"] is RuleState.PASS
    assert states["R04"] is RuleState.PASS
    assert states["R05"] is RuleState.UNKNOWN
    assert states["R06"] is RuleState.NOT_APPLICABLE
    assert states["R07"] is RuleState.PASS
    assert assessment.classification is AssessmentClass.APPARENT_CONFORMITY
    assert not assessment.human_review_required


def test_ausencia_scm_prefere_inconclusivo_com_alternativas() -> None:
    case = context(authorization_found=False, unresolved_alternatives=True)
    results = evaluate_rules(case)
    assessment = assess_case(case, results)
    r01 = next(result for result in results if result.rule_id == "R01")

    assert r01.state is RuleState.ALERT
    assert len(r01.alternatives) == 3
    assert assessment.classification is AssessmentClass.INCONCLUSIVE
    assert assessment.human_review_required


def test_conflito_de_identidade_bloqueia_conclusao() -> None:
    case = context(identity_conflict=True, usable_identity=False)
    results = evaluate_rules(case)
    assessment = assess_case(case, results)

    assert next(result for result in results if result.rule_id == "R08").state is RuleState.CONFLICT
    assert next(result for result in results if result.rule_id == "R07").state is RuleState.UNKNOWN
    assert assessment.classification is AssessmentClass.INCONCLUSIVE


def test_historico_curto_retorna_unknown_em_vez_de_alerta() -> None:
    results = evaluate_rules(context(access_month_count=4))
    r04 = next(result for result in results if result.rule_id == "R04")
    assert r04.state is RuleState.UNKNOWN
    assert r04.missing_data == ("historico_minimo_12_meses",)


def test_alto_risco_exige_sinais_independentes_e_persistentes_explicitos() -> None:
    alerts_without_independence = context(
        latest_access_month=date(2025, 1, 1),
        access_gap_count=2,
    )
    first_results = evaluate_rules(alerts_without_independence)
    first_assessment = assess_case(alerts_without_independence, first_results)
    assert first_assessment.classification is AssessmentClass.INCONCLUSIVE

    supported = context(
        latest_access_month=date(2025, 1, 1),
        access_gap_count=2,
        independent_persistent_signal_count=2,
    )
    supported_results = evaluate_rules(supported)
    supported_assessment = assess_case(supported, supported_results)
    assert supported_assessment.classification is AssessmentClass.HIGH_RISK_REVIEW
    assert supported_assessment.human_review_required


def test_conjunto_cobre_todos_os_estados_e_registra_versao() -> None:
    scenarios = [
        context(),
        context(authorization_found=False),
        context(access_month_count=3),
        context(identity_conflict=True, usable_identity=False),
        context(technical_source_available=True, asn_found=False),
    ]
    results = [result for scenario in scenarios for result in evaluate_rules(scenario)]

    assert {result.state for result in results} == set(RuleState)
    assert {result.version for result in results} == {"1.0.0"}
    record = results[0].as_record("case:test")
    assert record["case_id"] == "case:test"
    assert record["version"] == "1.0.0"
