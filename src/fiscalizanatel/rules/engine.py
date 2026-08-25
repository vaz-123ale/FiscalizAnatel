"""Motor determinístico de regras anterior a qualquer componente de IA."""
# ruff: noqa: E501

from __future__ import annotations

from dataclasses import asdict, dataclass
from datetime import date
from enum import StrEnum


class RuleState(StrEnum):
    PASS = "PASS"
    ALERT = "ALERT"
    UNKNOWN = "UNKNOWN"
    CONFLICT = "CONFLICT"
    NOT_APPLICABLE = "NOT_APPLICABLE"


class Severity(StrEnum):
    BLOCKING = "blocking"
    HIGH = "high"
    MEDIUM = "medium"
    LOW = "low"


class AssessmentClass(StrEnum):
    APPARENT_CONFORMITY = "apparent_conformity"
    REQUIRES_REGULARIZATION = "requires_regularization"
    HIGH_RISK_REVIEW = "high_risk_for_verification"
    INCONCLUSIVE = "inconclusive"


@dataclass(frozen=True, slots=True)
class CaseContext:
    case_id: str
    cnpj: str | None
    municipality_code: str
    authorization_found: bool
    usable_identity: bool
    identity_conflict: bool
    latest_access_month: date | None
    source_latest_month: date | None
    access_month_count: int
    access_gap_count: int
    technical_source_available: bool
    asn_found: bool | None
    technical_resources_found: bool | None
    evidence_ids: tuple[str, ...]
    objective_correctable_issue: bool = False
    unresolved_alternatives: bool = False
    alternatives_resolved: bool = False
    independent_persistent_signal_count: int = 0
    technical_persistent_signal: bool = False
    validated_external_signal: bool = False
    external_cnpj_not_located: bool = False
    independent_external_source_count: int = 0
    territory_reported_only: bool = False
    pole_link_without_context: bool = False
    third_party_technical_resource: bool = False
    material_temporal_change: bool = False
    valid_snapshot_comparison: bool = False
    external_evidence_stale: bool = False


@dataclass(frozen=True, slots=True)
class RuleResult:
    rule_id: str
    version: str
    state: RuleState
    severity: Severity
    evidence_ids: tuple[str, ...]
    explanation: str
    missing_data: tuple[str, ...]
    alternatives: tuple[str, ...]

    def as_record(self, case_id: str) -> dict[str, object]:
        record = asdict(self)
        record["case_id"] = case_id
        record["state"] = self.state.value
        record["severity"] = self.severity.value
        return record


@dataclass(frozen=True, slots=True)
class Assessment:
    case_id: str
    assessment_version: str
    classification: AssessmentClass
    completeness: float
    confidence: float
    priority: str
    explanation: str
    evidence_ids: tuple[str, ...]
    human_review_required: bool


def _result(
    rule_id: str,
    state: RuleState,
    severity: Severity,
    context: CaseContext,
    explanation: str,
    *,
    missing: tuple[str, ...] = (),
    alternatives: tuple[str, ...] = (),
    version: str = "1.0.0",
) -> RuleResult:
    return RuleResult(
        rule_id=rule_id,
        version=version,
        state=state,
        severity=severity,
        evidence_ids=context.evidence_ids,
        explanation=explanation,
        missing_data=missing,
        alternatives=alternatives,
    )


def evaluate_rules(context: CaseContext) -> tuple[RuleResult, ...]:
    """Avalia R01–R08 na ordem necessária às dependências de completude."""

    r01 = _result(
        "R01",
        RuleState.PASS if context.authorization_found else RuleState.ALERT,
        Severity.HIGH,
        context,
        (
            "Registro relacionado ao SCM localizado para o CNPJ."
            if context.authorization_found
            else "Registro SCM não localizado para o CNPJ na fotografia consultada."
        ),
        alternatives=(
            ()
            if context.authorization_found
            else (
                "mudança de CNPJ ou reorganização societária",
                "defasagem ou limitação do snapshot",
                "prestação por terceiro autorizado",
            )
        ),
    )
    if context.identity_conflict:
        r02_state = RuleState.CONFLICT
        r02_explanation = "Identificadores explícitos apresentam conflito."
    elif context.usable_identity:
        r02_state = RuleState.PASS
        r02_explanation = "CNPJ normalizado é utilizável como chave determinística."
    else:
        r02_state = RuleState.UNKNOWN
        r02_explanation = "Não há identificador suficiente para resolver a identidade."
    r02 = _result(
        "R02",
        r02_state,
        Severity.HIGH,
        context,
        r02_explanation,
        missing=() if context.usable_identity else ("cnpj_utilizavel",),
    )

    if context.latest_access_month is None or context.source_latest_month is None:
        r03 = _result(
            "R03",
            RuleState.UNKNOWN,
            Severity.HIGH,
            context,
            "Não há mês suficiente para avaliar recência.",
            missing=("reference_month",),
        )
    else:
        age = (context.source_latest_month.year - context.latest_access_month.year) * 12
        age += context.source_latest_month.month - context.latest_access_month.month
        r03 = _result(
            "R03",
            RuleState.PASS if age <= 2 else RuleState.ALERT,
            Severity.HIGH,
            context,
            f"Última declaração está {age} mês(es) atrás do mês mais recente da fonte.",
            alternatives=() if age <= 2 else ("interrupção operacional", "atraso de declaração"),
        )

    if context.access_month_count < 12:
        r04 = _result(
            "R04",
            RuleState.UNKNOWN,
            Severity.MEDIUM,
            context,
            "Há menos de 12 meses para avaliar consistência temporal.",
            missing=("historico_minimo_12_meses",),
        )
    elif context.access_gap_count:
        r04 = _result(
            "R04",
            RuleState.ALERT,
            Severity.MEDIUM,
            context,
            f"A série possui {context.access_gap_count} lacuna(s) mensal(is).",
            alternatives=("entrada ou saída do mercado", "retificação ou atraso de declaração"),
        )
    else:
        r04 = _result(
            "R04",
            RuleState.PASS,
            Severity.MEDIUM,
            context,
            "A série possui pelo menos 12 meses sem lacunas.",
        )

    if not context.technical_source_available:
        r05 = _result(
            "R05",
            RuleState.UNKNOWN,
            Severity.MEDIUM,
            context,
            "Vínculo CNPJ–ASN não avaliado porque a fonte técnica não está disponível.",
            missing=("fonte_asn_autorizada",),
        )
        r06 = _result(
            "R06",
            RuleState.NOT_APPLICABLE,
            Severity.LOW,
            context,
            "Recursos técnicos não são necessários ao núcleo regulatório deste MVP.",
            missing=("fonte_recursos_tecnicos_autorizada",),
        )
    else:
        r05 = _result(
            "R05",
            RuleState.PASS if context.asn_found else RuleState.NOT_APPLICABLE,
            Severity.MEDIUM,
            context,
            "Vínculo oficial CNPJ–ASN localizado."
            if context.asn_found
            else "Sem ASN próprio localizado; isso não constitui anomalia.",
        )
        if context.technical_persistent_signal:
            r06 = _result(
                "R06",
                RuleState.ALERT,
                Severity.LOW,
                context,
                "Sinal técnico persistente registrado; isoladamente não sustenta conclusão.",
                alternatives=("infraestrutura de terceiro", "trânsito ou terceirização legítima"),
            )
        else:
            r06 = _result(
                "R06",
                RuleState.PASS if context.technical_resources_found else RuleState.NOT_APPLICABLE,
                Severity.LOW,
                context,
                "Recursos técnicos localizados."
                if context.technical_resources_found
                else "Nenhum recurso próprio localizado; resultado isoladamente neutro.",
            )

    core_complete = all(
        result.state not in {RuleState.UNKNOWN, RuleState.CONFLICT} for result in (r01, r02, r03)
    )
    r07 = _result(
        "R07",
        RuleState.PASS if core_complete else RuleState.UNKNOWN,
        Severity.BLOCKING,
        context,
        "Núcleo regulatório possui completude mínima."
        if core_complete
        else "Dados essenciais estão ausentes ou conflitantes; conclusão bloqueada.",
        missing=() if core_complete else ("nucleo_regulatorio_completo",),
    )
    r08 = _result(
        "R08",
        RuleState.CONFLICT if context.identity_conflict else RuleState.PASS,
        Severity.BLOCKING,
        context,
        "Conflito de identidade detectado; conclusão bloqueada."
        if context.identity_conflict
        else "Nenhum conflito explícito de identidade foi detectado.",
    )
    r09 = _result(
        "R09",
        RuleState.ALERT
        if context.validated_external_signal and not context.usable_identity
        else RuleState.NOT_APPLICABLE,
        Severity.MEDIUM,
        context,
        "Sinal externo validado, mas identidade permanece insuficiente; não indica irregularidade."
        if context.validated_external_signal and not context.usable_identity
        else "Regra não aplicável porque não há sinal externo sem identidade.",
        missing=("identidade_juridica",)
        if context.validated_external_signal and not context.usable_identity
        else (),
        alternatives=("marca semelhante", "revenda", "identidade ainda não localizada"),
        version="1.0.0",
    )
    r10 = _result(
        "R10",
        RuleState.ALERT if context.external_cnpj_not_located else RuleState.NOT_APPLICABLE,
        Severity.MEDIUM,
        context,
        "CNPJ externo não localizado no snapshot consultado; conferir data, matriz e filial."
        if context.external_cnpj_not_located
        else "Não há CNPJ externo não localizado.",
        alternatives=("defasagem do snapshot", "matriz ou filial", "alteração cadastral"),
        version="1.0.0",
    )
    r11 = _result(
        "R11",
        RuleState.PASS
        if context.independent_external_source_count >= 2
        else RuleState.NOT_APPLICABLE,
        Severity.LOW,
        context,
        f"{context.independent_external_source_count} fontes externas independentes; robustez documental, não agravante jurídico.",
        version="1.0.0",
    )
    r12 = _result(
        "R12",
        RuleState.UNKNOWN if context.territory_reported_only else RuleState.NOT_APPLICABLE,
        Severity.MEDIUM,
        context,
        "Território apenas relatado; cobertura precisa de fonte independente."
        if context.territory_reported_only
        else "Território relatado não se aplica.",
        missing=("confirmacao_territorial",) if context.territory_reported_only else (),
        version="1.0.0",
    )
    r13 = _result(
        "R13",
        RuleState.UNKNOWN if context.pole_link_without_context else RuleState.NOT_APPLICABLE,
        Severity.MEDIUM,
        context,
        "Vínculo de postes sem território ou vigência; interpretação permanece limitada."
        if context.pole_link_without_context
        else "Não há vínculo de postes sem contexto.",
        version="1.0.0",
    )
    r14 = _result(
        "R14",
        RuleState.UNKNOWN if context.third_party_technical_resource else RuleState.NOT_APPLICABLE,
        Severity.LOW,
        context,
        "Recurso técnico pertence a terceiro; considerar atacadista, CGNAT ou trânsito."
        if context.third_party_technical_resource
        else "Não há recurso técnico de terceiro identificado.",
        alternatives=("atacadista", "CGNAT", "trânsito", "revenda"),
        version="1.0.0",
    )
    r15 = _result(
        "R15",
        RuleState.ALERT
        if context.material_temporal_change and context.valid_snapshot_comparison
        else RuleState.UNKNOWN
        if context.material_temporal_change
        else RuleState.NOT_APPLICABLE,
        Severity.MEDIUM,
        context,
        "Mudança temporal material detectada em comparação válida entre snapshots."
        if context.material_temporal_change and context.valid_snapshot_comparison
        else "Mudança indicada sem comparação de snapshots suficiente."
        if context.material_temporal_change
        else "Nenhuma mudança temporal material informada.",
        missing=("comparacao_valida_de_snapshots",)
        if context.material_temporal_change and not context.valid_snapshot_comparison
        else (),
        version="1.0.0",
    )
    r16 = _result(
        "R16",
        RuleState.UNKNOWN if context.external_evidence_stale else RuleState.NOT_APPLICABLE,
        Severity.LOW,
        context,
        "Evidência externa desatualizada; solicitar atualização sem inferir inconsistência jurídica."
        if context.external_evidence_stale
        else "Evidência externa não marcada como desatualizada.",
        version="1.0.0",
    )
    return (r01, r02, r03, r04, r05, r06, r07, r08, r09, r10, r11, r12, r13, r14, r15, r16)


def assess_case(context: CaseContext, results: tuple[RuleResult, ...]) -> Assessment:
    by_id = {result.rule_id: result for result in results}
    core_rules = ("R01", "R02", "R03", "R04")
    unknown_states = {RuleState.UNKNOWN, RuleState.CONFLICT}
    known_core = sum(by_id[rule].state not in unknown_states for rule in core_rules)
    completeness = known_core / 4
    unresolved = context.unresolved_alternatives or (
        bool(by_id["R01"].alternatives) and not context.alternatives_resolved
    )
    blocking = by_id["R07"].state is not RuleState.PASS or by_id["R08"].state is RuleState.CONFLICT
    strong_alerts = sum(
        result.state is RuleState.ALERT and result.severity in {Severity.HIGH, Severity.MEDIUM}
        for result in results
    )
    all_alerts = sum(result.state is RuleState.ALERT for result in results)

    if blocking or unresolved:
        classification = AssessmentClass.INCONCLUSIVE
        priority = "review"
        explanation = "Conclusão bloqueada por incompletude, conflito ou alternativa não resolvida."
    elif (
        by_id["R01"].state is RuleState.PASS
        and by_id["R02"].state is RuleState.PASS
        and by_id["R03"].state is RuleState.PASS
        and strong_alerts == 0
    ):
        classification = AssessmentClass.APPARENT_CONFORMITY
        priority = "routine"
        explanation = "Núcleo regulatório compatível, sem alerta forte identificado."
    elif context.objective_correctable_issue and by_id["R02"].state is RuleState.PASS:
        classification = AssessmentClass.REQUIRES_REGULARIZATION
        priority = "medium"
        explanation = "Pendência objetiva e corrigível sustentada por fonte oficial."
    elif (
        all_alerts >= 2
        and context.independent_persistent_signal_count >= 2
        and by_id["R07"].state is RuleState.PASS
    ):
        classification = AssessmentClass.HIGH_RISK_REVIEW
        priority = "high"
        explanation = "Dois sinais independentes exigem verificação humana prioritária."
    else:
        classification = AssessmentClass.INCONCLUSIVE
        priority = "review"
        explanation = "Os sinais disponíveis não sustentam conclusão mais forte."

    confidence = min(1.0, completeness * (1.0 if not blocking else 0.5))
    return Assessment(
        case_id=context.case_id,
        assessment_version="1.0.0",
        classification=classification,
        completeness=completeness,
        confidence=confidence,
        priority=priority,
        explanation=explanation,
        evidence_ids=context.evidence_ids,
        human_review_required=classification is not AssessmentClass.APPARENT_CONFORMITY,
    )
