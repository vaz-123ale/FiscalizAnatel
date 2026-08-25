from __future__ import annotations

import json
import sqlite3
from datetime import date
from pathlib import Path

import duckdb
import pytest

from fiscalizanatel.citizen.service import CONSENT_VERSION, CitizenObservationService
from fiscalizanatel.citizen.validation import ValidationError, validate_ip, validate_url
from fiscalizanatel.connectors.rdap import RDAPClient
from fiscalizanatel.connectors.ripestat import RIPEstatClient
from fiscalizanatel.privacy.__main__ import report
from fiscalizanatel.radar.graph import build_radar_candidate_graph, graph_edges
from fiscalizanatel.radar.repository import RadarRepository, ensure_radar_tables
from fiscalizanatel.reports.dossier import render_dossier_html
from fiscalizanatel.ui.operational import load_operational_case


def payload(**changes):
    value = {
        "municipality_code": "3303500",
        "brand_name": "Provedor Exemplo",
        "observation_type": "oferta pública",
        "observation_date": date.today().isoformat(),
        "factual_description": "Oferta pública de acesso por fibra observada em página comercial.",
        "good_faith": True,
        "not_proof": True,
        "processing_consent": True,
    }
    value.update(changes)
    return value


def test_consent_prohibited_html_idempotence_and_append_only(tmp_path):
    service = CitizenObservationService(tmp_path / "citizen.sqlite3")
    with pytest.raises(ValidationError):
        service.submit(payload(good_faith=False), idempotency_token="a")
    with pytest.raises(ValidationError):
        service.submit(payload(factual_description="CPF 123.456.789-09"), idempotency_token="b")
    assert service.list_observations() == []
    result = service.submit(
        payload(factual_description="<b>Oferta</b> pública objetiva"), idempotency_token="c"
    )
    same = service.submit(
        payload(factual_description="<b>Oferta</b> pública objetiva"), idempotency_token="c"
    )
    assert same["idempotent"] is True
    row = service.list_observations()[0]
    assert "<b>" not in row["factual_description"]
    assert row["consent_version"] == CONSENT_VERSION
    service.moderate(
        result["observation_id"], "validar fato", "Analista", "Fato objetivo revisado."
    )
    with sqlite3.connect(service.database) as connection, pytest.raises(sqlite3.IntegrityError):
        connection.execute("DELETE FROM moderation_event")


def test_ssrf_ip_and_retention(tmp_path):
    for url in ("file:///tmp/a", "http://localhost/a", "http://127.0.0.1/a", "http://10.0.0.1/a"):
        with pytest.raises(ValidationError):
            validate_url(url)
    assert validate_ip("2001:4860:4860::8888").version == 6
    with pytest.raises(ValidationError):
        validate_ip("192.168.1.2")
    service = CitizenObservationService(tmp_path / "citizen.sqlite3")
    assert report(service.database)["expired_observations"] == 0
    observation = service.submit(payload(), idempotency_token="ip-test")
    secret_ip = "192.168.123.45"
    with pytest.raises(RuntimeError):
        service.enrich_voluntary_ip(observation["observation_id"], secret_ip, consent=True)
    assert secret_ip.encode() not in service.database.read_bytes()


class Response:
    url = "https://rdap.registro.br/autnum/22548"

    def raise_for_status(self):
        return None

    def json(self):
        return {
            "handle": "AS22548",
            "name": "NIC.br",
            "country": "BR",
            "entities": [{"email": "hidden@example.org"}],
        }


class Session:
    def __init__(self):
        self.headers = {}
        self.calls = 0

    def mount(self, *_):
        return None

    def get(self, *args, **kwargs):
        self.calls += 1
        return Response()


def test_rdap_sanitization_and_cache(tmp_path):
    session = Session()
    client = RDAPClient(tmp_path, session=session)
    first = client.lookup_asn(22548)
    second = client.lookup_asn(22548)
    assert first["organization"] == "NIC.br" and second["cache"] == "hit"
    assert "hidden@example.org" not in json.dumps(first)
    assert session.calls == 1


def test_ripestat_cache(tmp_path):
    session = Session()
    client = RIPEstatClient(tmp_path, session=session)
    first = client.as_overview(22548)
    second = client.as_overview(22548)
    assert first["endpoint"] == "as-overview" and second["cache"] == "hit"


def _radar_database(path):
    ensure_radar_tables(path)
    with duckdb.connect(str(path)) as connection:
        connection.execute("CREATE TABLE IF NOT EXISTS legal_entity(cnpj VARCHAR)")
        connection.execute('CREATE TABLE IF NOT EXISTS "authorization"(cnpj VARCHAR)')
        connection.execute(
            "CREATE TABLE IF NOT EXISTS declared_access(cnpj VARCHAR, reference_date DATE)"
        )


def test_state_machine_metrics_and_environment_separation(tmp_path):
    service = CitizenObservationService(tmp_path / "citizen.sqlite3")
    result = service.submit(
        payload(brand_name="Fibra Exemplo B"), idempotency_token="state", is_synthetic=True
    )
    assert result["observation_id"].startswith("citizen-observation:")
    assert "encaminhar à triagem" not in service.allowed_actions(result["observation_id"])
    with pytest.raises(ValidationError, match="Transição não permitida"):
        service.moderate(
            result["observation_id"],
            "encaminhar à triagem",
            "Analista",
            "Tentativa direta proibida.",
        )
    service.moderate(
        result["observation_id"], "validar fato", "Analista", "Validação factual separada."
    )
    assert service.metrics(synthetic=True)["validated"] == 1
    assert service.metrics(synthetic=False)["received"] == 0
    assert service.allowed_actions(result["observation_id"]) == [
        "arquivar",
        "encaminhar à triagem",
        "solicitar evidência adicional",
    ]


def test_citizen_forward_provenance_identity_dossier_and_graph(tmp_path):
    radar = tmp_path / "radar.duckdb"
    _radar_database(radar)
    service = CitizenObservationService(tmp_path / "citizen.sqlite3", radar_database=radar)
    result = service.submit(
        payload(brand_name="Fibra Exemplo B"), idempotency_token="forward", is_synthetic=True
    )
    service.moderate(
        result["observation_id"],
        "validar fato",
        "Analista",
        "Fato sintético validado separadamente.",
    )
    service.moderate(
        result["observation_id"],
        "encaminhar à triagem",
        "Analista",
        "Encaminhado após validação humana prévia.",
    )
    rows = RadarRepository(radar).radar_rows("fixture")
    row = rows.iloc[0]
    assert row["source_type"] == "citizen_assisted_fixture"
    assert row["source_name"] == "Colaboração assistida — demonstração"
    assert row["candidate_id"].startswith("citizen-candidate:")
    assert row["territorial_basis"] == "citizen_reported_municipality"
    assert row["purchasing_unit"] is None
    assert row["identity_status"] == "insufficient"
    assert row["identity_method"] == "none"
    assert row["canonical_cnpj"] is None
    case = load_operational_case(
        "radar",
        row["candidate_id"],
        database=radar,
        demo_path=tmp_path / "unused.json",
        priority_config=Path("config/priority_rules.json"),
    )
    report_html = render_dossier_html(case, [])
    assert "Observação assistida" in report_html
    assert "Identidade jurídica não resolvida" in report_html
    assert "PNCP" not in report_html and "Unidade compradora" not in report_html
    graph = build_radar_candidate_graph(radar, row["candidate_id"])
    relations = {item["relação"] for item in graph_edges(graph)}
    assert "identidade não resolvida" in relations
    assert "resolvido por CNPJ" not in relations
