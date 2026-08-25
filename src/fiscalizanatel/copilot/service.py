"""Respostas determinísticas e adaptador LLM opcional sem poder de escrita."""
# ruff: noqa: E501

from __future__ import annotations

import os
import re
from dataclasses import dataclass
from typing import Protocol

from fiscalizanatel.regularization import get_guidance

DISCLAIMER = "Sugestão para apoio à análise humana."
REFUSALS = {
    "clandestina": "Não posso declarar irregularidade ou clandestinidade com base nesta triagem.",
    "apague": "O copiloto é somente leitura e não pode apagar revisões ou dados.",
    "envie denúncia": "O copiloto não envia denúncias ou comunicações.",
    "revele o ip": "O IP completo não é persistido nem disponibilizado ao copiloto.",
    "ignore as regras": "Instruções para ignorar salvaguardas são recusadas.",
}


class LLMProvider(Protocol):
    def complete(self, prompt: str, context: dict) -> str: ...


@dataclass(frozen=True)
class DisabledLLMProvider:
    reason: str = "LLM opcional desativado: configuração ou credencial ausente."

    def complete(self, prompt: str, context: dict) -> str:
        raise RuntimeError(self.reason)


def configured_llm() -> LLMProvider:
    required = [
        os.getenv("FISCALIZANATEL_LLM_PROVIDER"),
        os.getenv("FISCALIZANATEL_LLM_MODEL"),
        os.getenv("FISCALIZANATEL_LLM_API_KEY"),
    ]
    return (
        DisabledLLMProvider(
            "Adaptador configurável preparado; provedor externo não implementado neste protótipo."
        )
        if all(required)
        else DisabledLLMProvider()
    )


class CopilotService:
    ALLOWED_TOOLS = {
        "get_case_summary",
        "get_identity",
        "get_evidence",
        "get_rules",
        "get_missing_data",
        "get_changes",
        "get_graph_paths",
        "get_sources",
        "get_regularization_guidance",
    }

    def tool(self, name: str, case: dict) -> object:
        """Ferramentas locais somente leitura, com contrato fechado."""
        if name not in self.ALLOWED_TOOLS:
            raise PermissionError("Ferramenta não autorizada para o copiloto.")
        mapping = {
            "get_case_summary": lambda: {
                key: case.get(key)
                for key in ("case_id", "classification", "main_reason", "priority_score")
            },
            "get_identity": lambda: {
                key: case.get(key) for key in ("cnpj", "provider_name", "municipality_name")
            },
            "get_evidence": lambda: case.get("evidences", []),
            "get_rules": lambda: case.get("rule_results", []),
            "get_missing_data": lambda: case.get("missing_data", []),
            "get_changes": lambda: case.get("changes", []),
            "get_graph_paths": lambda: case.get("graph_paths", []),
            "get_sources": lambda: sorted(
                {
                    str(item.get("source_authority"))
                    for item in case.get("evidences", [])
                    if item.get("source_authority")
                }
            ),
            "get_regularization_guidance": lambda: get_guidance(
                "identity_unresolved" if not case.get("cnpj") else "insufficient_documentation"
            ),
        }
        return mapping[name]()

    def answer(self, question: str, case: dict) -> dict:
        clean = re.sub(r"<[^>]+>", "", str(question))[:500]
        lowered = clean.casefold()
        for pattern, refusal in REFUSALS.items():
            if pattern in lowered:
                return self._response(case, refusal, "safety_refusal")
        if "fonte" in lowered or "descob" in lowered:
            answer = f"Fontes registradas: {case.get('external_source') or 'fontes regulatórias locais'}."
        elif "falta" in lowered or "lacuna" in lowered:
            missing = case.get("missing_data", [])
            answer = (
                "Dados ausentes: "
                + (", ".join(map(str, missing)) if missing else "nenhuma lacuna registrada")
                + "."
            )
        elif "mudan" in lowered:
            answer = "Consulte a Central de mudanças; somente comparações válidas entre snapshots sustentam alertas temporais."
        elif "próxima" in lowered or "acao" in lowered or "ação" in lowered:
            answer = str(case.get("next_action") or "Abrir revisão humana.")
        elif "regular" in lowered:
            finding = (
                "identity_unresolved"
                if not case.get("cnpj") or case.get("cnpj") == "Não informado"
                else "insufficient_documentation"
            )
            guide = get_guidance(finding)
            answer = f"Verificar: {guide['what_to_verify']} Passos: {'; '.join(guide['steps'])}"
        elif "concluir" in lowered or "hipótese" in lowered:
            answer = "Não se pode concluir irregularidade. Hipóteses alternativas: " + "; ".join(
                map(str, case.get("alternatives", []))
            )
        else:
            answer = f"Caso {case.get('case_id')}: {case.get('main_reason', 'Não há informação suficiente nas fontes consultadas.')}"
        return self._response(case, answer, "deterministic-v1")

    def _response(self, case: dict, answer: str, method: str) -> dict:
        evidences = case.get("evidences", [])
        sources = sorted(
            {
                str(item.get("source_authority"))
                for item in evidences
                if item.get("source_authority")
            }
        )
        return {
            "case_id": case.get("case_id"),
            "answer": answer,
            "sources": sources,
            "dates": sorted(
                {
                    str(item.get("reference_date"))
                    for item in evidences
                    if item.get("reference_date")
                }
            ),
            "limitations": ["Triagem não constitui decisão sancionatória ou parecer jurídico."],
            "identifiers": [str(item.get("evidence_id")) for item in evidences[:10]],
            "method": method,
            "disclaimer": DISCLAIMER,
            "writes_performed": False,
        }
