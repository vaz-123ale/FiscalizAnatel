"""Navegação executada diretamente porque AppTest não expõe st.navigation."""

from pathlib import Path

import duckdb
import pytest
from streamlit.testing.v1 import AppTest

from fiscalizanatel.reports.dossier import render_dossier_html
from fiscalizanatel.reviews.service import append_review_event, current_review_states
from fiscalizanatel.ui.operational import load_operational_case

ROOT = Path(__file__).resolve().parents[1]


def _case_id() -> str:
    with duckdb.connect(str(ROOT / "data/fiscalizanatel.duckdb"), read_only=True) as connection:
        return str(connection.execute("SELECT case_id FROM assessment LIMIT 1").fetchone()[0])


@pytest.mark.parametrize(
    "mode,case_id",
    [
        ("real", None),
        ("demo", "demo:A_coerente"),
        ("demo", "demo:B_corrigivel"),
        ("demo", "demo:C_combinado"),
        ("demo", "demo:D_ambiguo"),
    ],
)
def test_dossier_all_sections_without_traceback(mode: str, case_id: str | None) -> None:
    app = AppTest.from_file(ROOT / "app/app_pages/dossier.py", default_timeout=20)
    app.session_state["selected_case_id"] = case_id or _case_id()
    app.session_state["selected_case_mode"] = mode
    app.session_state["data_mode"] = mode
    app.run()
    assert not app.exception
    for section in ["Evidências", "Regras", "Hipóteses", "Revisão", "Relatório"]:
        app.button_group[0].set_value(section).run()
        assert not app.exception, section


@pytest.mark.parametrize(
    "page",
    [
        "home.py",
        "queue.py",
        "radar.py",
        "search.py",
        "profile.py",
        "classification.py",
        "map.py",
        "regularization.py",
        "metrics.py",
        "sources.py",
    ],
)
def test_each_page_real_mode_without_traceback(page: str) -> None:
    app = AppTest.from_file(ROOT / f"app/app_pages/{page}", default_timeout=30)
    app.session_state["selected_case_id"] = _case_id()
    app.session_state["selected_case_mode"] = "real"
    app.session_state["data_mode"] = "real"
    app.run()
    assert not app.exception, page


def test_radar_fixture_candidate_opens_same_dossier() -> None:
    with duckdb.connect(str(ROOT / "data/fiscalizanatel.duckdb"), read_only=True) as connection:
        row = connection.execute(
            "SELECT candidate_id FROM candidate_entity WHERE real_or_demo='fixture' LIMIT 1"
        ).fetchone()
    assert row
    app = AppTest.from_file(ROOT / "app/app_pages/dossier.py", default_timeout=20)
    app.session_state["selected_case_id"] = row[0]
    app.session_state["selected_case_mode"] = "radar"
    app.session_state["data_mode"] = "demo"
    app.run()
    assert not app.exception
    assert any("DESCOBERTO POR FONTE EXTERNA" in item.value for item in app.info)


def test_radar_opens_without_automatic_selection() -> None:
    app = AppTest.from_file(ROOT / "app/app_pages/radar.py", default_timeout=20)
    app.run()
    assert not app.exception
    assert app.dataframe
    assert app.session_state["selected_case_id"] is None
    assert app.session_state["selected_context"]["object_type"] == "none"


def test_radar_dossier_review_and_report_keep_same_candidate(tmp_path: Path) -> None:
    with duckdb.connect(str(ROOT / "data/fiscalizanatel.duckdb"), read_only=True) as connection:
        candidate_id = str(
            connection.execute(
                "SELECT candidate_id FROM candidate_entity WHERE real_or_demo='fixture' LIMIT 1"
            ).fetchone()[0]
        )
    case = load_operational_case(
        "radar",
        candidate_id,
        database=ROOT / "data/fiscalizanatel.duckdb",
        demo_path=ROOT / "data/demo/cases.json",
        priority_config=ROOT / "config/priority_rules.json",
    )
    assert case["case_id"] == candidate_id
    assert case["external_source"] == "PNCP"
    reviews = tmp_path / "reviews.sqlite"
    append_review_event(
        reviews,
        candidate_id,
        action="confirm_identity",
        new_status="under_review",
        new_human_result=None,
        reviewer="teste integrado",
        justification="Identidade confirmada no cenário integrado de teste.",
    )
    state = current_review_states(reviews).iloc[0]
    assert state["case_id"] == candidate_id
    assert state["review_status"] == "under_review"
    report = render_dossier_html(case, [])
    assert "PNCP" in report
    assert candidate_id in report


def test_external_dossier_abbreviates_hash_in_layout() -> None:
    with duckdb.connect(str(ROOT / "data/fiscalizanatel.duckdb"), read_only=True) as connection:
        candidate_id = str(
            connection.execute(
                "SELECT candidate_id FROM candidate_entity WHERE real_or_demo='fixture' LIMIT 1"
            ).fetchone()[0]
        )
    app = AppTest.from_file(ROOT / "app/app_pages/dossier.py", default_timeout=20)
    app.session_state["selected_case_id"] = candidate_id
    app.session_state["selected_case_mode"] = "radar"
    app.session_state["data_mode"] = "demo"
    app.run()
    app.button_group[0].set_value("Evidências").run()
    assert not app.exception
    captions = " ".join(item.value for item in app.caption)
    assert "hash:" in captions
    assert "hash: não informado" not in captions


def test_compras_gov_real_candidate_dossier_review_and_report(tmp_path: Path) -> None:
    with duckdb.connect(str(ROOT / "data/fiscalizanatel.duckdb"), read_only=True) as connection:
        candidate_id = str(
            connection.execute(
                "SELECT c.candidate_id FROM candidate_entity c JOIN candidate_link l "
                "USING(candidate_id) JOIN external_observation o USING(observation_id) "
                "WHERE o.source_type='compras_gov_open_data' LIMIT 1"
            ).fetchone()[0]
        )
    case = load_operational_case(
        "radar",
        candidate_id,
        database=ROOT / "data/fiscalizanatel.duckdb",
        demo_path=ROOT / "data/demo/cases.json",
        priority_config=ROOT / "config/priority_rules.json",
    )
    assert case["case_id"] == candidate_id
    assert case["external_source"] == "Compras.gov.br – Dados Abertos"
    assert case["source_filename"].endswith(".csv")
    app = AppTest.from_file(ROOT / "app/app_pages/dossier.py", default_timeout=20)
    app.session_state["selected_case_id"] = candidate_id
    app.session_state["selected_case_mode"] = "radar"
    app.session_state["data_mode"] = "real"
    app.run()
    assert not app.exception
    assert any("COMPRAS.GOV.BR" in item.value for item in app.info)
    reviews = tmp_path / "reviews.sqlite"
    append_review_event(
        reviews,
        candidate_id,
        action="confirm_identity",
        new_status="under_review",
        new_human_result=None,
        reviewer="teste integrado",
        justification="Identidade conferida no dado aberto e no snapshot regulatório.",
    )
    assert current_review_states(reviews).iloc[0]["case_id"] == candidate_id
    report = render_dossier_html(case, [])
    assert "Compras.gov.br" in report
    assert candidate_id in report
