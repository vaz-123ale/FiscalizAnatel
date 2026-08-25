"""Desenho de avaliacao supervisionada com bloqueios contra vazamento."""

from dataclasses import dataclass

import pandas as pd

from fiscalizanatel.learning.readiness import ReadinessReport

CANDIDATE_MODELS = ("logistic_regression", "decision_tree", "random_forest", "lightgbm")


@dataclass(frozen=True, slots=True)
class TemporalGroupSplit:
    train_index: tuple[int, ...]
    test_index: tuple[int, ...]
    cutoff_month: str


def assess_supervised_readiness(
    reviews: pd.DataFrame, *, minimum_total: int = 200, minimum_per_class: int = 20
) -> ReadinessReport:
    required = {"review_id", "reviewed_at", "classification", "economic_group_id"}
    missing = sorted(required - set(reviews.columns))
    if missing:
        return ReadinessReport(False, (f"colunas ausentes: {', '.join(missing)}",))
    blockers: list[str] = []
    if len(reviews) < minimum_total:
        blockers.append(f"menos de {minimum_total} revisoes humanas")
    counts = reviews["classification"].value_counts()
    if len(counts) < 2 or (counts < minimum_per_class).any():
        blockers.append(f"menos de {minimum_per_class} revisoes em alguma classe")
    if pd.to_datetime(reviews["reviewed_at"], errors="coerce").isna().any():
        blockers.append("reviewed_at invalido")
    if reviews["economic_group_id"].isna().any():
        blockers.append("grupo economico ausente")
    return ReadinessReport(not blockers, tuple(blockers))


def temporal_group_split(reviews: pd.DataFrame, cutoff_month: str) -> TemporalGroupSplit:
    """Separa futuro e remove do treino grupos presentes no teste."""
    dates = pd.to_datetime(reviews["reviewed_at"], errors="raise", utc=True)
    cutoff = pd.Timestamp(cutoff_month, tz="UTC")
    test_mask = dates >= cutoff
    test_groups = set(reviews.loc[test_mask, "economic_group_id"])
    train_mask = (dates < cutoff) & ~reviews["economic_group_id"].isin(test_groups)
    if not train_mask.any() or not test_mask.any():
        raise ValueError("Divisao temporal/grupo produziu treino ou teste vazio.")
    return TemporalGroupSplit(
        tuple(reviews.index[train_mask].tolist()),
        tuple(reviews.index[test_mask].tolist()),
        cutoff.strftime("%Y-%m"),
    )


def required_evaluation_metrics() -> tuple[str, ...]:
    return (
        "precision_per_class",
        "recall_per_class",
        "macro_f1",
        "high_risk_false_positives",
        "calibration",
        "coverage",
        "performance_by_provider_size",
        "performance_by_municipality",
    )
