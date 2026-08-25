import pandas as pd

from fiscalizanatel.learning.supervised import (
    CANDIDATE_MODELS,
    assess_supervised_readiness,
    required_evaluation_metrics,
    temporal_group_split,
)


def test_supervised_learning_waits_for_human_reviews():
    reviews = pd.DataFrame(
        {
            "review_id": ["r1"],
            "reviewed_at": ["2026-01-01"],
            "classification": ["inconclusive"],
            "economic_group_id": ["g1"],
        }
    )
    report = assess_supervised_readiness(reviews)
    assert not report.ready
    assert "revisoes humanas" in " ".join(report.blockers)


def test_temporal_group_split_prevents_group_leakage():
    reviews = pd.DataFrame(
        {
            "reviewed_at": ["2025-01-01", "2025-02-01", "2026-01-01", "2026-02-01"],
            "economic_group_id": ["train-only", "shared", "shared", "test-only"],
        }
    )
    split = temporal_group_split(reviews, "2026-01-01")
    assert split.train_index == (0,)
    assert split.test_index == (2, 3)


def test_model_comparison_and_metrics_are_explicit():
    assert CANDIDATE_MODELS == ("logistic_regression", "decision_tree", "random_forest", "lightgbm")
    metrics = required_evaluation_metrics()
    expected = {"high_risk_false_positives", "calibration", "performance_by_municipality"}
    assert expected <= set(metrics)
