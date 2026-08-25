import sqlite3
from pathlib import Path

import pytest

from fiscalizanatel.demo.repository import load_demo_cases
from fiscalizanatel.priority.engine import (
    PriorityComponent,
    calculate_priority,
    priority_components,
)
from fiscalizanatel.reviews.service import append_review_event
from fiscalizanatel.ui.operational import load_operational_case

ROOT = Path(__file__).resolve().parents[1]


def test_demo_has_four_expected_outcomes_and_only_synthetic_evidence() -> None:
    cases = load_demo_cases(ROOT / "data/demo/cases.json", ROOT / "config/priority_rules.json")
    assert {case["classification"] for case in cases} == {
        "apparent_conformity",
        "requires_regularization",
        "high_risk_for_verification",
        "inconclusive",
    }
    assert all(case["case_id"].startswith("demo:") for case in cases)
    assert all(evidence["is_synthetic"] for case in cases for evidence in case["evidences"])


def test_review_log_is_append_only(tmp_path: Path) -> None:
    database = tmp_path / "reviews.sqlite"
    append_review_event(
        database,
        "demo:A",
        action="confirm_triage",
        new_status="closed",
        new_human_result="apparent_conformity",
        reviewer="teste automatizado",
        justification="Justificativa sintética suficientemente detalhada.",
    )
    with sqlite3.connect(database) as connection, pytest.raises(sqlite3.DatabaseError):
        connection.execute("UPDATE review_event SET reviewer='alterado'")


def test_priority_contract_is_ordered_and_sum_matches() -> None:
    result = calculate_priority(
        "inconclusive",
        human_review_required=True,
        critical_missing_count=2,
        conflict_count=1,
        stale_evidence=True,
        config_path=ROOT / "config/priority_rules.json",
    )
    assert all(isinstance(item, PriorityComponent) for item in result.contributions)
    assert [item.code for item in result.contributions] == [
        "triage_result",
        "human_review",
        "critical_gaps",
        "identity_conflicts",
        "freshness",
    ]
    assert result.score == min(100, sum(item.points for item in result.contributions))
    assert priority_components(None) == ()
    with pytest.raises(TypeError):
        priority_components((("formato", 3),))


def test_real_and_demo_cases_use_same_priority_contract() -> None:
    demo = load_demo_cases(ROOT / "data/demo/cases.json", ROOT / "config/priority_rules.json")[0]
    assert priority_components(demo["priority_contributions"])
    import duckdb

    with duckdb.connect(str(ROOT / "data/fiscalizanatel.duckdb"), read_only=True) as connection:
        real_id = connection.execute("SELECT case_id FROM assessment LIMIT 1").fetchone()[0]
    real = load_operational_case(
        "real",
        real_id,
        database=ROOT / "data/fiscalizanatel.duckdb",
        demo_path=ROOT / "data/demo/cases.json",
        priority_config=ROOT / "config/priority_rules.json",
    )
    assert priority_components(real["priority_contributions"])
