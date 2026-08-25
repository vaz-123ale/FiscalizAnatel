"""Contrato do ranking de anomalias, sem classificar casos."""

from __future__ import annotations

from dataclasses import dataclass

import pandas as pd

from fiscalizanatel.learning.readiness import ReadinessReport

ANOMALY_FEATURES = (
    "access_relative_change",
    "months_without_declaration",
    "declared_municipality_count",
    "prefix_change_count",
    "bgp_persistence_months",
    "identity_confidence",
    "completeness",
)
PANEL_KEYS = ("provider_id", "reference_month", "economic_group_id", "municipality_code")


@dataclass(frozen=True, slots=True)
class AnomalyRanking:
    case_id: str
    anomaly_score: float
    queue_position: int
    model_version: str
    evidence_ids: tuple[str, ...]


def assess_anomaly_readiness(
    panel: pd.DataFrame, *, minimum_months: int = 12, maximum_missing_rate: float = 0.20
) -> ReadinessReport:
    """Valida painel provedor x periodo antes de permitir Isolation Forest."""
    blockers: list[str] = []
    required = set(PANEL_KEYS) | set(ANOMALY_FEATURES) | {"case_id", "evidence_ids"}
    missing = sorted(required - set(panel.columns))
    if missing:
        return ReadinessReport(False, (f"colunas ausentes: {', '.join(missing)}",))
    if panel.duplicated(["provider_id", "reference_month"]).any():
        blockers.append("duplicatas na chave provider_id + reference_month")
    months = pd.to_datetime(panel["reference_month"], errors="coerce")
    if months.isna().any():
        blockers.append("reference_month invalido")
    elif months.dt.to_period("M").nunique() < minimum_months:
        blockers.append(f"historico menor que {minimum_months} meses")
    feature_frame = panel[list(ANOMALY_FEATURES)].apply(pd.to_numeric, errors="coerce")
    if feature_frame.isna().mean().max() > maximum_missing_rate:
        blockers.append("ausencia de features acima do limite")
    if panel["evidence_ids"].map(lambda value: not bool(value)).any():
        blockers.append("linha sem evidence_ids")
    return ReadinessReport(not blockers, tuple(blockers))


def rank_anomalies(
    case_ids: list[str],
    scores: list[float],
    evidence_ids: list[tuple[str, ...]],
    *,
    model_version: str,
) -> list[AnomalyRanking]:
    """Ordena fila; deliberadamente nao recebe nem devolve classe regulatoria."""
    if not (len(case_ids) == len(scores) == len(evidence_ids)):
        raise ValueError("Entradas do ranking devem ter o mesmo tamanho.")
    order = sorted(range(len(scores)), key=lambda index: scores[index], reverse=True)
    return [
        AnomalyRanking(
            case_ids[index], float(scores[index]), position, model_version, evidence_ids[index]
        )
        for position, index in enumerate(order, start=1)
    ]
