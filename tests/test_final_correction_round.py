from pathlib import Path

import duckdb
import pytest
from streamlit.testing.v1 import AppTest

from fiscalizanatel.sources import source_health_table
from fiscalizanatel.ui.selection import (
    ObjectType,
    SelectionContext,
    clear_context,
    read_context,
    write_context,
)

ROOT = Path(__file__).resolve().parents[1]


def candidate_id(source_type: str | None = None) -> str:
    with duckdb.connect(str(ROOT / "data/fiscalizanatel.duckdb"), read_only=True) as db:
        sql = "SELECT candidate_id FROM candidate_entity"
        params = []
        if source_type:
            sql += (
                " JOIN candidate_link USING(candidate_id) "
                "JOIN external_observation USING(observation_id) WHERE source_type=?"
            )
            params = [source_type]
        row = db.execute(sql + " LIMIT 1", params).fetchone()
    assert row
    return str(row[0])


def external_context(identifier: str) -> dict:
    return SelectionContext(
        environment="demo",
        object_type=ObjectType.EXTERNAL_CANDIDATE,
        object_id=identifier,
        candidate_id=identifier,
        source_type="pncp_api",
    ).to_dict()


@pytest.mark.parametrize("page", ["profile.py", "classification.py"])
def test_external_candidate_never_crashes_regulatory_pages(page: str) -> None:
    identifier = candidate_id()
    app = AppTest.from_file(ROOT / f"app/app_pages/{page}", default_timeout=20)
    app.session_state["data_mode"] = "demo"
    app.session_state["selected_context"] = external_context(identifier)
    app.run()
    assert not app.exception


@pytest.mark.parametrize(
    "case_id", ["demo:A_coerente", "demo:B_corrigivel", "demo:C_combinado", "demo:D_ambiguo"]
)
@pytest.mark.parametrize("page", ["profile.py", "classification.py"])
def test_all_demo_cases_are_isolated_from_real_profile(page: str, case_id: str) -> None:
    app = AppTest.from_file(ROOT / f"app/app_pages/{page}", default_timeout=20)
    app.session_state["data_mode"] = "demo"
    app.session_state["selected_context"] = SelectionContext(
        environment="demo",
        object_type=ObjectType.SYNTHETIC_CASE,
        object_id=case_id,
    ).to_dict()
    app.run()
    assert not app.exception


def test_typed_context_clears_on_environment_change() -> None:
    state = {"data_mode": "real"}
    write_context(
        state,
        SelectionContext(
            environment="real",
            object_type=ObjectType.EXTERNAL_CANDIDATE,
            object_id="candidate:1",
            candidate_id="candidate:1",
        ),
    )
    assert read_context(state).object_type is ObjectType.EXTERNAL_CANDIDATE
    clear_context(state, "demo")
    state["data_mode"] = "demo"
    assert read_context(state).is_empty
    assert state["selected_case_id"] is None


def test_pncp_health_requires_real_valid_run_and_is_consistent() -> None:
    table = source_health_table(
        ROOT / "data/fiscalizanatel.duckdb",
        ROOT / "data/metadata/pipeline_state.json",
    )
    pncp = next(item for item in table if item["source_id"] == "pncp")
    assert pncp["health"] == "disponível"
    assert pncp["run_mode"] == "live_query"
    assert pncp["record_count"] == 978
    assert pncp["last_valid_snapshot"]
