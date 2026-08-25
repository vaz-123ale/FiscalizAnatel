"""Classificador textual compartilhado por fontes de contratações públicas."""

import re
import unicodedata
from dataclasses import dataclass

VERSION = "connectivity-terms-2.0.0"
POSITIVE = (
    "acesso a internet",
    "provimento de internet",
    "conexao a internet",
    "link dedicado",
    "circuito de dados",
    "banda larga",
    "servico de comunicacao multimidia",
    "conectividade ip",
    "transporte ip",
    "servico continuado de internet",
    "internet por fibra optica",
    "fornecimento de internet",
    "link de internet",
)
NEGATIVE = (
    "aquisicao isolada de roteador",
    "aquisicao de roteador",
    "compra de roteador",
    "compra de switch",
    "cabeamento estruturado",
    "computadores",
    "manutencao de informatica",
    "licenca de software",
    "hospedagem",
    "desenvolvimento de site",
    "telefonia",
    "consultoria",
    "treinamento",
    "publicidade",
    "material de consumo",
    "plataforma digital",
)
WEAK = ("internet", "conectividade", "fibra optica")


@dataclass(frozen=True, slots=True)
class Classification:
    result: str
    positive_terms: tuple[str, ...]
    negative_terms: tuple[str, ...]
    field: str
    excerpt: str
    version: str = VERSION
    rule: str = "positive_without_exclusion"

    @property
    def justification(self) -> str:
        if self.result == "pertinent":
            return "Termo de conectividade encontrado sem exclusão concorrente."
        if self.result == "not_pertinent":
            return "Objeto enquadrado em exclusão sem termo forte de conectividade."
        return "Sinais insuficientes ou conflitantes; requer revisão humana."


def normalize_text(value: str) -> str:
    value = unicodedata.normalize("NFKD", value).encode("ascii", "ignore").decode().lower()
    return re.sub(r"\s+", " ", re.sub(r"[^a-z0-9 ]", " ", value)).strip()


def classify_object(value: str, field: str = "object") -> Classification:
    normalized = normalize_text(value)
    positives = tuple(term for term in POSITIVE if term in normalized)
    negatives = tuple(term for term in NEGATIVE if term in normalized)
    weak = tuple(term for term in WEAK if term in normalized)
    if positives and not negatives:
        result = "pertinent"
    elif negatives and not positives and not weak or not positives and not negatives and not weak:
        result = "not_pertinent"
    else:
        result = "ambiguous"
    return Classification(result, positives, negatives, field, value[:500])
