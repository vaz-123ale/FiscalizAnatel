"""Validação competitiva reproduzível e independente da operação."""

from fiscalizanatel.validation.experiment import (
    bootstrap_paired_difference,
    classification_metrics,
    cohen_kappa,
    completeness_score,
    stratified_sample,
)

__all__ = [
    "bootstrap_paired_difference",
    "cohen_kappa",
    "completeness_score",
    "classification_metrics",
    "stratified_sample",
]
