import pandas as pd
import pytest

from fiscalizanatel.learning.anomalies import assess_anomaly_readiness, rank_anomalies
from fiscalizanatel.learning.readiness import LearningNotReady


def _panel(months=12):
    return pd.DataFrame(
        {
            "provider_id": [f"p{i}" for i in range(months)],
            "reference_month": pd.date_range("2025-01-01", periods=months, freq="MS"),
            "economic_group_id": [f"g{i}" for i in range(months)],
            "municipality_code": ["3304557"] * months,
            "case_id": [f"c{i}" for i in range(months)],
            "evidence_ids": [("e1",)] * months,
            "access_relative_change": [0.1] * months,
            "months_without_declaration": [0] * months,
            "declared_municipality_count": [1] * months,
            "prefix_change_count": [0] * months,
            "bgp_persistence_months": [0] * months,
            "identity_confidence": [1.0] * months,
            "completeness": [0.8] * months,
        }
    )


def test_anomaly_model_is_blocked_without_consistent_history():
    report = assess_anomaly_readiness(_panel(3))
    assert not report.ready
    with pytest.raises(LearningNotReady, match="historico"):
        report.require_ready()


def test_consistent_panel_is_ready():
    assert assess_anomaly_readiness(_panel()).ready


def test_anomaly_only_orders_queue_and_preserves_evidence():
    result = rank_anomalies(["a", "b"], [0.2, 0.9], [("e1",), ("e2",)], model_version="if-0")
    assert [row.case_id for row in result] == ["b", "a"]
    assert result[0].evidence_ids == ("e2",)
    assert not hasattr(result[0], "classification")
