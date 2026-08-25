"""Primitivas estatísticas sem dependência de aprendizado de máquina."""

from __future__ import annotations

from collections import Counter

import numpy as np
import pandas as pd

CLASSES = ("pertinent", "ambiguous", "not_pertinent")


def stratified_sample(
    frame: pd.DataFrame,
    targets: dict[str, int],
    *,
    seed: int = 20260824,
    class_column: str = "automatic_decision",
) -> pd.DataFrame:
    """Amostra cada classe sem reposição e mantém ordem reproduzível."""
    samples = []
    for label, size in targets.items():
        group = frame[frame[class_column].eq(label)]
        samples.append(group.sample(n=min(size, len(group)), random_state=seed))
    if not samples:
        return frame.iloc[0:0].copy()
    return (
        pd.concat(samples, ignore_index=True)
        .sample(frac=1, random_state=seed)
        .reset_index(drop=True)
    )


def classification_metrics(manual: list[str], automatic: list[str]) -> dict[str, object]:
    """Calcula métricas multiclasses; ambíguo permanece classe própria."""
    if len(manual) != len(automatic) or not manual:
        raise ValueError("Rótulos pareados e não vazios são obrigatórios.")
    matrix = {truth: {prediction: 0 for prediction in CLASSES} for truth in CLASSES}
    for truth, prediction in zip(manual, automatic, strict=True):
        if truth not in CLASSES or prediction not in CLASSES:
            raise ValueError("Classe desconhecida.")
        matrix[truth][prediction] += 1
    per_class = {}
    recalls = []
    for label in CLASSES:
        true_positive = matrix[label][label]
        predicted = sum(matrix[truth][label] for truth in CLASSES)
        actual = sum(matrix[label].values())
        precision = true_positive / predicted if predicted else 0.0
        recall = true_positive / actual if actual else 0.0
        f1 = 2 * precision * recall / (precision + recall) if precision + recall else 0.0
        per_class[label] = {"precision": precision, "recall": recall, "f1": f1}
        recalls.append(recall)
    return {
        "n": len(manual),
        "confusion_matrix": matrix,
        "per_class": per_class,
        "balanced_accuracy": sum(recalls) / len(recalls),
        "ambiguity_rate": automatic.count("ambiguous") / len(automatic),
        "false_positives_pertinent": sum(
            prediction == "pertinent" and truth != "pertinent"
            for truth, prediction in zip(manual, automatic, strict=True)
        ),
        "false_negatives_pertinent": sum(
            truth == "pertinent" and prediction != "pertinent"
            for truth, prediction in zip(manual, automatic, strict=True)
        ),
    }


def cohen_kappa(first: list[str], second: list[str]) -> float:
    if len(first) != len(second) or not first:
        raise ValueError("Duas revisões pareadas são obrigatórias.")
    observed = sum(a == b for a, b in zip(first, second, strict=True)) / len(first)
    first_counts, second_counts = Counter(first), Counter(second)
    labels = set(first_counts) | set(second_counts)
    expected = sum(first_counts[label] * second_counts[label] for label in labels) / len(first) ** 2
    return (observed - expected) / (1 - expected) if expected < 1 else 1.0


def bootstrap_paired_difference(
    manual_seconds: list[float],
    system_seconds: list[float],
    *,
    seed: int = 20260824,
    repetitions: int = 5000,
) -> dict[str, float]:
    if len(manual_seconds) != len(system_seconds) or not manual_seconds:
        raise ValueError("Tempos pareados são obrigatórios.")
    differences = np.asarray(manual_seconds, dtype=float) - np.asarray(system_seconds, dtype=float)
    generator = np.random.default_rng(seed)
    estimates = np.asarray(
        [
            generator.choice(differences, size=len(differences), replace=True).mean()
            for _ in range(repetitions)
        ]
    )
    return {
        "mean_difference_seconds": float(differences.mean()),
        "ci95_low": float(np.quantile(estimates, 0.025)),
        "ci95_high": float(np.quantile(estimates, 0.975)),
    }


def completeness_score(values: dict[str, str]) -> dict[str, float | int]:
    """Presente vale 1; ausência justificada é informativa, mas não vale presença."""
    allowed = {"present", "justified_absence", "unexplained_absence"}
    if not values or set(values.values()) - allowed:
        raise ValueError("Rubrica inválida.")
    present = sum(value == "present" for value in values.values())
    justified = sum(value == "justified_absence" for value in values.values())
    return {
        "items": len(values),
        "present": present,
        "justified_absence": justified,
        "unexplained_absence": len(values) - present - justified,
        "presence_ratio": present / len(values),
        "accounted_ratio": (present + justified) / len(values),
    }
