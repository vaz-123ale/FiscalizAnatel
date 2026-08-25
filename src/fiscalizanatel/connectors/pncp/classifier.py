"""Compatibilidade do classificador PNCP com o classificador compartilhado."""

from fiscalizanatel.processing.object_classifier import (
    NEGATIVE,
    POSITIVE,
    VERSION,
    Classification,
    normalize_text,
)
from fiscalizanatel.processing.object_classifier import (
    classify_object as classify_connectivity_object,
)


def classify_object(value: str, field: str = "objetoContrato") -> Classification:
    """Mantém a semântica histórica PNCP para objetos sem qualquer termo conhecido."""
    result = classify_connectivity_object(value, field)
    if result.result == "not_pertinent" and not result.positive_terms and not result.negative_terms:
        return Classification(
            "ambiguous", (), (), field, value[:500], result.version, "no_known_term"
        )
    return result


__all__ = [
    "NEGATIVE",
    "POSITIVE",
    "VERSION",
    "Classification",
    "classify_object",
    "normalize_text",
]
