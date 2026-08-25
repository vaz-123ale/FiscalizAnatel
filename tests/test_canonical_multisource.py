from pathlib import Path

import duckdb
from streamlit.testing.v1 import AppTest

from fiscalizanatel.radar.canonical import sync_canonical_entities
from fiscalizanatel.radar.case_bundle import load_case_bundle
from fiscalizanatel.radar.graph import build_candidate_graph, graph_edges
from fiscalizanatel.radar.repository import RadarRepository, ensure_radar_tables
from fiscalizanatel.reports.dossier import render_dossier_html
from fiscalizanatel.ui.operational import load_operational_case

ROOT = Path(__file__).resolve().parents[1]
DATABASE = ROOT / "data/fiscalizanatel.duckdb"
ALGAR_CNPJ = "71208516000174"
COMPRAS_ID = "comprasgov-candidate:b39a0631d6e30c0515e3ed49ed978a60f875a812bb27587dd6190125d3d985ed"


def test_algar_resolves_two_candidates_without_destroying_origins():
    bundle = load_case_bundle(DATABASE, COMPRAS_ID)
    assert bundle["canonical_entity_id"].startswith("canonical-entity:")
    assert set(bundle["candidate_ids"]) == {
        COMPRAS_ID,
        COMPRAS_ID.replace("comprasgov-candidate:", "postes-candidate:"),
    }
    assert len(bundle["observations"]) == 5
    assert bundle["external_families"] == ["anatel_postes", "compras_gov"]
    assert bundle["external_family_count"] == 2
    assert bundle["pole_raw_count"] == 4
    assert len(bundle["pole_independence_groups"]) == 1


def test_canonical_layer_does_not_merge_root_name_or_invalid_cnpj(tmp_path: Path):
    database = tmp_path / "canonical.duckdb"
    ensure_radar_tables(database)
    with duckdb.connect(str(database)) as connection:
        for candidate_id, cnpj, status in [
            ("valid", "71208516000174", "confirmed"),
            ("same-root", "71208516000255", "ambiguous"),
            ("same-name", None, "insufficient"),
            ("invalid", "11111111111111", "confirmed"),
        ]:
            connection.execute(
                "INSERT INTO candidate_entity(candidate_id,canonical_name,canonical_cnpj,"
                "candidate_status,identity_confidence,identity_method,identity_status,"
                "real_or_demo) VALUES (?,?,?,?,?,?,?,?)",
                [candidate_id, "Mesmo nome", cnpj, "pending_review", 1.0, "test", status, "real"],
            )
        sync_canonical_entities(connection)
        linked = connection.execute("SELECT candidate_id FROM canonical_candidate_link").fetchall()
    assert linked == [("valid",)]


def test_algar_territory_and_regulatory_layer_are_separate():
    case = load_operational_case(
        "radar",
        COMPRAS_ID,
        database=DATABASE,
        demo_path=ROOT / "data/demo/cases.json",
        priority_config=ROOT / "config/priority_rules.json",
    )
    assert case["purchasing_unit_municipality"] == "3106200"
    assert case["execution_location"] is None
    assert case["pole_territory"] is None
    assert len(case["authorization_records"]) == 1
    assert case["independent_source_count"] == 2
    assert len(case["evidences"]) == 5


def test_algar_graph_contains_multisource_facts_and_auditable_edges():
    graph = build_candidate_graph(DATABASE, ALGAR_CNPJ)
    edges = graph_edges(graph)
    relations = {edge["relação"] for edge in edges}
    assert {
        "mencionado em contratação",
        "solicitante em registros",
        "associada à detentora",
        "localizado em autorização",
    }.issubset(relations)
    assert all(
        edge.get("fact")
        and edge.get("source")
        and edge.get("method")
        and edge.get("independence_group")
        and edge.get("limitation")
        for edge in edges
    )


def test_multisource_report_is_translated_legible_and_reconciled():
    case = load_operational_case(
        "radar",
        COMPRAS_ID,
        database=DATABASE,
        demo_path=ROOT / "data/demo/cases.json",
        priority_config=ROOT / "config/priority_rules.json",
    )
    report = render_dossier_html(case, [])
    for text in [
        "Fontes externas independentes",
        "Compras.gov:",
        "Postes:",
        "4 registros brutos",
        "Anatel/SCM",
        "Inconclusivo",
        "Município da unidade compradora",
        "Local de execução:</b> não confirmado",
        "Anexo de auditoria",
        "@media print",
    ]:
        assert text in report
    assert ">inconclusive<" not in report
    assert ">strong<" not in report


def test_radar_indicators_reconcile_each_source():
    metrics = RadarRepository(DATABASE).source_metrics()
    assert metrics == {
        "pole_records": 9546,
        "pole_with_cnpj": 7203,
        "pole_without_cnpj": 2343,
        "pole_unique_cnpjs": 5804,
        "pole_matched": 4675,
        "pole_not_located": 1072,
        "pole_ambiguous": 57,
        "compras_candidates": 3,
        "compras_pertinent": 1,
        "compras_ambiguous": 2,
        "multisource_cnpjs": 1,
    }


def test_algar_multisource_dossier_renders_visible_infrastructure():
    app = AppTest.from_file(ROOT / "app/app_pages/dossier.py", default_timeout=30)
    app.session_state["selected_case_id"] = COMPRAS_ID
    app.session_state["selected_case_mode"] = "radar"
    app.session_state["data_mode"] = "real"
    app.run()
    assert not app.exception
    headings = [item.value for item in app.subheader]
    assert "Infraestrutura e cadeia de fornecimento" in headings
    assert "Fonte externa 2 — Anatel/Postes" in headings
