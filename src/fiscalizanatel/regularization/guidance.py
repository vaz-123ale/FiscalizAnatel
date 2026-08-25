"""Orientações institucionais versionadas, sem parecer jurídico ou envio automático."""
# ruff: noqa: E501

from __future__ import annotations

from datetime import date

VERSION = "1.0.0"
MATRIX = {
    "identity_unresolved": (
        "Confirmar razão social e CNPJ em documento público autorizado.",
        "Cadastro SCM/Receita quando integrada",
        "Anatel e Receita Federal",
        [
            "Reunir identificador empresarial",
            "Comparar por chave exata",
            "Submeter à revisão humana",
        ],
    ),
    "authorization_not_located": (
        "Rever CNPJ, serviço e data de corte do snapshot.",
        "Cadastro de prestadoras SCM",
        "Anatel",
        ["Confirmar matriz/filial", "Atualizar snapshot", "Solicitar análise humana"],
    ),
    "declaration_missing": (
        "Conferir obrigação e período de referência.",
        "Base de acessos SCM",
        "Anatel",
        ["Validar período", "Comparar meses adjacentes", "Documentar eventual justificativa"],
    ),
    "registry_divergence": (
        "Comparar os campos cadastrais nas fontes oficiais.",
        "Cadastros oficiais aplicáveis",
        "Órgão responsável pela fonte",
        [
            "Identificar campo divergente",
            "Registrar snapshots",
            "Solicitar correção ao responsável",
        ],
    ),
    "station_pending": (
        "Verificar o licenciamento aplicável à estação.",
        "Sistemas oficiais da Anatel",
        "Anatel",
        ["Identificar estação", "Consultar situação oficial", "Preservar comprovante"],
    ),
    "pole_without_context": (
        "Obter território, vigência e situação do vínculo.",
        "Registro público de postes",
        "Anatel/distribuidora competente",
        ["Confirmar processo", "Verificar vigência", "Não inferir ocupação atual"],
    ),
    "third_party_resource": (
        "Distinguir varejista, titular do recurso e trânsito.",
        "RDAP e observação BGP",
        "RIR/operadores responsáveis",
        ["Confirmar titular RDAP", "Examinar origem BGP", "Registrar hipóteses alternativas"],
    ),
    "insufficient_documentation": (
        "Solicitar evidência factual mínima e verificável.",
        "Documento público ou fonte oficial",
        "Responsável pela fonte",
        ["Listar lacunas", "Solicitar documento pertinente", "Reavaliar sem presunção"],
    ),
}


def get_guidance(finding: str) -> dict:
    if finding not in MATRIX:
        finding = "insufficient_documentation"
    verify, document, authority, steps = MATRIX[finding]
    return {
        "finding": finding,
        "what_to_verify": verify,
        "official_document": document,
        "authority": authority,
        "steps": steps,
        "deadline": None,
        "guidance_date": date.today().isoformat(),
        "version": VERSION,
        "limitation": "Orientação geral de apoio; não é parecer jurídico individual e não executa envio.",
    }
