"""Testes da visão em grafo, sem torná-la banco principal."""

import pandas as pd

from fiscalizanatel.identity.graph import build_identity_graph


def frames() -> tuple[pd.DataFrame, pd.DataFrame]:
    entities = pd.DataFrame(
        [
            {
                "legal_entity_id": "entity:1",
                "cnpj": "11222333000181",
                "legal_name": "Empresa Um",
                "source_id": "anatel_prestadoras",
                "evidence_id": "evidence:entity1",
            },
            {
                "legal_entity_id": "entity:2",
                "cnpj": "11444777000161",
                "legal_name": "Empresa Dois",
                "source_id": "anatel_prestadoras",
                "evidence_id": "evidence:entity2",
            },
        ]
    )
    authorizations = pd.DataFrame(
        [
            {
                "authorization_id": "authorization:1",
                "cnpj": "11222333000181",
                "service_code": "045",
                "source_id": "anatel_prestadoras",
                "evidence_id": "evidence:auth1",
            }
        ]
    )
    return entities, authorizations


def test_grafo_minimo_sem_fonte_asn_nao_inventa_ausencia() -> None:
    entities, authorizations = frames()
    resources = pd.DataFrame(columns=["asn", "cnpj", "source_id", "evidence_id"])

    graph = build_identity_graph(entities, authorizations, resources, asn_source_available=False)

    assert graph.nodes["entity:1"]["asn_status"] == "not_assessed_source_unavailable"
    assert graph.nodes["entity:1"]["asn_absence_is_anomaly"] is False
    assert {data["node_type"] for _, data in graph.nodes(data=True)} == {
        "legal_entity",
        "authorization",
    }
    assert [data["relation"] for _, _, data in graph.edges(data=True)] == ["HAS_AUTHORIZATION"]


def test_asn_exato_cria_holds_asn_e_ausencia_nao_e_anomalia() -> None:
    entities, authorizations = frames()
    resources = pd.DataFrame(
        [
            {
                "asn": "AS64500",
                "cnpj": "11222333000181",
                "source_id": "nicbr_asn_blocos",
                "evidence_id": "evidence:asn1",
            }
        ]
    )

    graph = build_identity_graph(entities, authorizations, resources, asn_source_available=True)

    assert graph.nodes["entity:1"]["asn_status"] == "own_asn_located"
    assert graph.nodes["entity:2"]["asn_status"] == "no_own_asn_located"
    assert graph.nodes["entity:2"]["asn_absence_is_anomaly"] is False
    assert graph.nodes["asn:64500"]["node_type"] == "autonomous_system"
    relations = {data["relation"] for _, _, data in graph.edges(data=True)}
    assert relations == {"HAS_AUTHORIZATION", "HOLDS_ASN"}
    assert all(data["node_type"] != "prefix" for _, data in graph.nodes(data=True))
