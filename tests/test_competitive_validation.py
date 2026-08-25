import json
from pathlib import Path

import pandas as pd
import pytest
from streamlit.testing.v1 import AppTest

from fiscalizanatel.validation import (
    bootstrap_paired_difference,
    classification_metrics,
    cohen_kappa,
    completeness_score,
    stratified_sample,
)

ROOT = Path(__file__).resolve().parents[1]


def test_protocol_is_frozen_before_human_review() -> None:
    manifest = json.loads(
        (ROOT / "data/validation/experiment_manifest.json").read_text(encoding="utf-8")
    )
    assert manifest["status"] == "protocol_frozen_before_human_review"
    assert manifest["sampling_seed"] == 20260824
    assert manifest["classifier_version"] == "connectivity-terms-2.0.0"


def test_stratified_sample_is_deterministic_and_without_replacement() -> None:
    frame = pd.DataFrame(
        {"id": range(30), "automatic_decision": ["pertinent"] * 10 + ["ambiguous"] * 20}
    )
    first = stratified_sample(frame, {"pertinent": 5, "ambiguous": 7}, seed=4)
    second = stratified_sample(frame, {"pertinent": 5, "ambiguous": 7}, seed=4)
    pd.testing.assert_frame_equal(first, second)
    assert first["id"].is_unique


def test_blind_review_does_not_expose_automatic_decision() -> None:
    review = pd.read_csv(ROOT / "data/validation/compras_gov_blind_review.csv")
    key = pd.read_csv(ROOT / "data/validation/compras_gov_blind_key.csv")
    assert "automatic_decision" not in review
    assert "automatic_decision" in key
    assert len(review) == len(key) == 110


def test_multiclass_metrics_preserve_ambiguous() -> None:
    result = classification_metrics(
        ["pertinent", "ambiguous", "not_pertinent"],
        ["pertinent", "ambiguous", "pertinent"],
    )
    assert set(result["confusion_matrix"]) == {"pertinent", "ambiguous", "not_pertinent"}
    assert result["false_positives_pertinent"] == 1


def test_kappa_and_paired_bootstrap_are_reproducible() -> None:
    assert cohen_kappa(["a", "a", "b", "b"], ["a", "a", "b", "b"]) == 1
    first = bootstrap_paired_difference([10, 20, 30], [5, 10, 15], seed=3, repetitions=100)
    second = bootstrap_paired_difference([10, 20, 30], [5, 10, 15], seed=3, repetitions=100)
    assert first == second


def test_completeness_does_not_reward_justified_absence_as_present() -> None:
    score = completeness_score(
        {"identity": "present", "territory": "justified_absence", "date": "unexplained_absence"}
    )
    assert score["presence_ratio"] == pytest.approx(1 / 3)
    assert score["accounted_ratio"] == pytest.approx(2 / 3)


def test_postes_sample_has_no_guilt_label_and_is_reproducible() -> None:
    frame = pd.read_csv(ROOT / "data/validation/postes_sample_100.csv", dtype=str)
    assert len(frame) == 100
    text = " ".join(frame.fillna("").astype(str).to_numpy().ravel()).casefold()
    assert "suspeit" not in text
    assert set(frame["review_decision"]) == {"requires_official_additional_query"}


@pytest.mark.parametrize("mode", ["real", "demo"])
def test_validation_panel_loads_and_marks_pending_results(mode: str) -> None:
    app = AppTest.from_file(ROOT / "app/app_pages/validation.py", default_timeout=20)
    app.session_state["data_mode"] = mode
    app.run()
    assert not app.exception
    visible = " ".join(str(item.value) for item in [*app.info, *app.warning])
    assert "PENDÊNCIA" in visible or "pendente" in visible.casefold()
