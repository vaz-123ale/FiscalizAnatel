"""Política explícita de resolução de identidade sem associação por palpite."""

from __future__ import annotations

import re
from dataclasses import dataclass
from enum import StrEnum

from rapidfuzz.fuzz import ratio
from unidecode import unidecode


class IdentityLevel(StrEnum):
    DETERMINISTIC = "A"
    DOCUMENTARY = "B"
    CORROBORATED = "C"
    WEAK = "D"


class IdentityAction(StrEnum):
    ACCEPT = "accept"
    HUMAN_REVIEW = "human_review"
    STORE_CANDIDATE = "store_candidate"


@dataclass(frozen=True, slots=True)
class IdentityEvidence:
    left_cnpj: str | None = None
    right_cnpj: str | None = None
    left_name: str | None = None
    right_name: str | None = None
    documentary_cnpj_match: bool = False
    document_reference: str | None = None
    same_domain: bool = False
    same_address: bool = False
    additional_evidence: bool = False


@dataclass(frozen=True, slots=True)
class IdentityDecision:
    level: IdentityLevel
    action: IdentityAction
    confidence: float
    productive_link: bool
    method: str
    explanation: str
    name_similarity: float | None


def normalize_identifier(value: str | None) -> str | None:
    if not value:
        return None
    digits = re.sub(r"\D", "", value)
    return digits.zfill(14) if digits and len(digits) <= 14 else digits or None


def normalize_name(value: str | None) -> str | None:
    if not value:
        return None
    normalized = re.sub(r"[^A-Z0-9]+", " ", unidecode(value).upper()).strip()
    return re.sub(r"\s+", " ", normalized) or None


def resolve_identity(evidence: IdentityEvidence) -> IdentityDecision:
    """Classifica a força do vínculo; somente A e B viram vínculo produtivo."""

    left_cnpj = normalize_identifier(evidence.left_cnpj)
    right_cnpj = normalize_identifier(evidence.right_cnpj)
    left_name = normalize_name(evidence.left_name)
    right_name = normalize_name(evidence.right_name)
    similarity = ratio(left_name, right_name) / 100 if left_name and right_name else None

    if left_cnpj and right_cnpj and left_cnpj == right_cnpj:
        return IdentityDecision(
            level=IdentityLevel.DETERMINISTIC,
            action=IdentityAction.ACCEPT,
            confidence=1.0,
            productive_link=True,
            method="exact_normalized_cnpj",
            explanation="CNPJ normalizado idêntico nas duas fontes.",
            name_similarity=similarity,
        )

    if left_cnpj and right_cnpj and left_cnpj != right_cnpj:
        return IdentityDecision(
            level=IdentityLevel.WEAK,
            action=IdentityAction.STORE_CANDIDATE,
            confidence=0.0,
            productive_link=False,
            method="conflicting_cnpj",
            explanation="CNPJs explícitos divergentes impedem associação automática.",
            name_similarity=similarity,
        )

    if evidence.documentary_cnpj_match and evidence.document_reference:
        return IdentityDecision(
            level=IdentityLevel.DOCUMENTARY,
            action=IdentityAction.ACCEPT,
            confidence=0.9,
            productive_link=True,
            method="explicit_cnpj_in_document",
            explanation="Documento referenciado declara explicitamente o mesmo CNPJ.",
            name_similarity=similarity,
        )

    corroborators = sum((evidence.same_domain, evidence.same_address, evidence.additional_evidence))
    if similarity is not None and similarity >= 0.9 and corroborators >= 2:
        return IdentityDecision(
            level=IdentityLevel.CORROBORATED,
            action=IdentityAction.HUMAN_REVIEW,
            confidence=0.65,
            productive_link=False,
            method="similar_name_with_two_corroborators",
            explanation="Nome semelhante e duas evidências adicionais; exige revisão humana.",
            name_similarity=similarity,
        )

    return IdentityDecision(
        level=IdentityLevel.WEAK,
        action=IdentityAction.STORE_CANDIDATE,
        confidence=0.25 if similarity is not None else 0.0,
        productive_link=False,
        method="insufficient_identity_evidence",
        explanation="Evidência insuficiente para criar vínculo produtivo.",
        name_similarity=similarity,
    )
