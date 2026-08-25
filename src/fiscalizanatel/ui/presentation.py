"""Traduções e formatação únicas para todas as páginas."""

CLASS_LABELS = {
    "apparent_conformity": "Conformidade aparente",
    "requires_regularization": "Requer regularização",
    "high_risk_for_verification": "Alto risco para verificação",
    "inconclusive": "Inconclusivo",
}
REVIEW_LABELS = {
    "pending_review": "Pendente de revisão",
    "under_review": "Em revisão",
    "awaiting_information": "Aguardando informação",
    "regularization": "Em regularização",
    "verification": "Em verificação",
    "closed": "Revisado",
    "archived": "Arquivado",
}
PRIORITY_LABELS = {"high": "Alta", "medium": "Média", "routine": "Baixa"}
STATE_LABELS = {
    "PASS": "Atendida",
    "ALERT": "Alerta",
    "UNKNOWN": "Não avaliável",
    "CONFLICT": "Conflito",
    "NOT_APPLICABLE": "Não aplicável",
    "FAIL": "Não atendida",
}
SEVERITY_LABELS = {
    "high": "Alta",
    "medium": "Média",
    "low": "Baixa",
    "blocking": "Obrigatória para conclusão",
    "none": "Informativa",
}
RULE_LABELS = {
    "R01": "Registro SCM localizado",
    "R02": "Identidade cadastral utilizável",
    "R03": "Atualidade da declaração",
    "R04": "Consistência temporal",
    "R05": "Vínculo técnico",
    "R06": "Recursos técnicos aplicáveis",
    "R07": "Completude regulatória mínima",
    "R08": "Conflito de identidade",
}
MISSING_LABELS = {
    "fonte_asn_autorizada": "Fonte técnica de ASN não habilitada",
    "fonte_recursos_tecnicos_autorizada": "Fonte de recursos técnicos não habilitada",
    "historico_minimo_12_meses": "Histórico inferior a 12 competências mensais",
    "reference_month": "Competência de referência",
    "Reference month": "Competência de referência",
}


def translate_missing(value: str) -> str:
    return MISSING_LABELS.get(value, value.replace("_", " ").capitalize())


def confidence_label(value: object) -> str:
    try:
        number = float(value)
    except (TypeError, ValueError):
        return "Não calculada"
    if number >= 0.8:
        return f"Alta — índice {number:.2f}".replace(".", ",")
    if number >= 0.55:
        return f"Moderada — índice {number:.2f}".replace(".", ",")
    return f"Baixa — índice {number:.2f}".replace(".", ",")
