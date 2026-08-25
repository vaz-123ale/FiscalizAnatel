"""Calcula métricas somente quando as revisões e os tempos estiverem preenchidos."""

from __future__ import annotations

import json
from datetime import UTC, datetime
from pathlib import Path

import pandas as pd

from fiscalizanatel.validation import (
    bootstrap_paired_difference,
    classification_metrics,
    cohen_kappa,
    completeness_score,
)

ROOT = Path(__file__).resolve().parents[1]
DATA = ROOT / "data/validation"


def completed(values: pd.Series) -> bool:
    return bool(values.notna().all() and values.astype(str).str.strip().ne("").all())


def main() -> None:
    review = pd.read_csv(DATA / "compras_gov_blind_review.csv", dtype=str)
    key = pd.read_csv(DATA / "compras_gov_blind_key.csv", dtype=str)
    merged = review.merge(key[["review_id", "automatic_decision"]], on="review_id", validate="1:1")
    metrics: dict[str, object] = {
        "generated_at": datetime.now(UTC).isoformat(),
        "status": "preliminary",
        "classifier_metrics": None,
        "inter_reviewer_agreement": None,
        "time_study_metrics": None,
        "completeness_metrics": None,
    }
    first = merged["reviewer_1_decision"]
    second = merged["reviewer_2_decision"]
    if completed(first):
        metrics["classifier_metrics"] = classification_metrics(
            first.tolist(), merged["automatic_decision"].tolist()
        )
    if completed(first) and completed(second):
        metrics["inter_reviewer_agreement"] = {
            "percent_agreement": float((first == second).mean()),
            "cohen_kappa": cohen_kappa(first.tolist(), second.tolist()),
            "divergences": int((first != second).sum()),
        }
    timing = pd.read_csv(DATA / "time_study_paired.csv", dtype=str)
    manual = pd.to_numeric(timing["manual_seconds"], errors="coerce")
    system = pd.to_numeric(timing["fiscalizanatel_seconds"], errors="coerce")
    valid = manual.notna() & system.notna()
    if valid.any():
        paired = pd.DataFrame({"manual": manual[valid], "system": system[valid]})
        metrics["time_study_metrics"] = {
            "n": len(paired),
            "manual_mean_seconds": float(paired["manual"].mean()),
            "manual_median_seconds": float(paired["manual"].median()),
            "system_mean_seconds": float(paired["system"].mean()),
            "system_median_seconds": float(paired["system"].median()),
            "paired_difference": bootstrap_paired_difference(
                paired["manual"].tolist(), paired["system"].tolist()
            ),
        }
        completeness = {}
        for method in ("manual", "fiscalizanatel"):
            columns = [column for column in timing if column.startswith(f"{method}_completeness_")]
            scores = []
            for _, row in timing.loc[valid, columns].iterrows():
                values = {
                    column.removeprefix(f"{method}_completeness_"): value
                    for column, value in row.items()
                    if pd.notna(value) and str(value).strip()
                }
                if values:
                    scores.append(completeness_score(values))
            completeness[method] = scores
        metrics["completeness_metrics"] = completeness
    if metrics["classifier_metrics"] and metrics["time_study_metrics"]:
        metrics["status"] = "measured"
    metrics["limitations"] = [
        "Resultados refletem apenas as linhas efetivamente revisadas e cronometradas.",
        "Ausência de segundo revisor impede inferência de concordância.",
        "Nenhuma economia é extrapolada para fora da amostra pareada.",
    ]
    (DATA / "validation_metrics.json").write_text(
        json.dumps(metrics, ensure_ascii=False, indent=2), encoding="utf-8"
    )
    print(json.dumps(metrics, ensure_ascii=False, indent=2))


if __name__ == "__main__":
    main()
