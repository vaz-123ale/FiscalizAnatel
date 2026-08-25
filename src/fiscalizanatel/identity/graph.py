"""Visão em grafo das tabelas canônicas de identidade."""

from __future__ import annotations

import json
from dataclasses import dataclass
from pathlib import Path

import duckdb
import networkx as nx
import pandas as pd


@dataclass(frozen=True, slots=True)
class GraphArtifacts:
    graphml: Path
    summary: Path


def build_identity_graph(
    legal_entities: pd.DataFrame,
    authorizations: pd.DataFrame,
    internet_resources: pd.DataFrame,
    *,
    asn_source_available: bool,
) -> nx.MultiDiGraph:
    """Cria somente legal_entity, authorization e autonomous_system."""

    graph = nx.MultiDiGraph(name="FiscalizAnatel identity view")
    cnpj_to_entity: dict[str, str] = {}
    cnpjs_with_asn = set(internet_resources["cnpj"].dropna().astype(str))

    for row in legal_entities.to_dict("records"):
        cnpj = str(row["cnpj"])
        node_id = str(row["legal_entity_id"])
        cnpj_to_entity[cnpj] = node_id
        if not asn_source_available:
            asn_status = "not_assessed_source_unavailable"
        elif cnpj in cnpjs_with_asn:
            asn_status = "own_asn_located"
        else:
            asn_status = "no_own_asn_located"
        graph.add_node(
            node_id,
            node_type="legal_entity",
            cnpj=cnpj,
            label=str(row["legal_name"]),
            asn_status=asn_status,
            asn_absence_is_anomaly=False,
            source_id=str(row["source_id"]),
            evidence_id=str(row["evidence_id"]),
        )

    for row in authorizations.to_dict("records"):
        node_id = str(row["authorization_id"])
        cnpj = str(row["cnpj"])
        graph.add_node(
            node_id,
            node_type="authorization",
            cnpj=cnpj,
            service=str(row["service_code"]),
            label=f"SCM {cnpj}",
            source_id=str(row["source_id"]),
            evidence_id=str(row["evidence_id"]),
        )
        if cnpj in cnpj_to_entity:
            graph.add_edge(
                cnpj_to_entity[cnpj],
                node_id,
                relation="HAS_AUTHORIZATION",
                method="exact_normalized_cnpj",
                confidence=1.0,
                evidence_id=str(row["evidence_id"]),
            )

    asn_rows = internet_resources.dropna(subset=["asn"]).copy()
    for asn, rows in asn_rows.groupby("asn", sort=True):
        asn_text = str(asn).removeprefix("AS")
        asn_node_id = f"asn:{asn_text}"
        first = rows.iloc[0]
        graph.add_node(
            asn_node_id,
            node_type="autonomous_system",
            asn=asn_text,
            label=f"AS{asn_text}",
            source_id=str(first["source_id"]),
            evidence_id=str(first["evidence_id"]),
        )
        for cnpj in sorted(set(rows["cnpj"].dropna().astype(str))):
            if cnpj not in cnpj_to_entity:
                continue
            evidence_id = str(rows.loc[rows["cnpj"].astype(str).eq(cnpj), "evidence_id"].iloc[0])
            graph.add_edge(
                cnpj_to_entity[cnpj],
                asn_node_id,
                relation="HOLDS_ASN",
                method="exact_normalized_cnpj",
                confidence=1.0,
                evidence_id=evidence_id,
            )
    return graph


def export_graph_view(database: Path, output_directory: Path) -> GraphArtifacts:
    """Lê o banco em modo somente leitura e exporta uma visão reconstruível."""

    with duckdb.connect(str(database), read_only=True) as connection:
        legal_entities = connection.table("legal_entity").df()
        authorizations = connection.table("authorization").df()
        internet_resources = connection.table("internet_resource").df()
        nic_license = connection.execute(
            "SELECT license FROM source_snapshot WHERE source_id = 'nicbr_asn_blocos'"
        ).fetchone()
    asn_source_available = bool(nic_license and "bloqueado" not in nic_license[0])
    graph = build_identity_graph(
        legal_entities,
        authorizations,
        internet_resources,
        asn_source_available=asn_source_available,
    )
    output_directory.mkdir(parents=True, exist_ok=True)
    graphml = output_directory / "identity_graph.graphml"
    summary = output_directory / "identity_graph_summary.json"
    nx.write_graphml(graph, graphml)
    node_counts: dict[str, int] = {}
    for _, attributes in graph.nodes(data=True):
        node_type = str(attributes["node_type"])
        node_counts[node_type] = node_counts.get(node_type, 0) + 1
    edge_counts: dict[str, int] = {}
    for _, _, attributes in graph.edges(data=True):
        relation = str(attributes["relation"])
        edge_counts[relation] = edge_counts.get(relation, 0) + 1
    statuses: dict[str, int] = {}
    for _, attributes in graph.nodes(data=True):
        if attributes["node_type"] != "legal_entity":
            continue
        status = str(attributes["asn_status"])
        statuses[status] = statuses.get(status, 0) + 1
    summary.write_text(
        json.dumps(
            {
                "node_counts": node_counts,
                "edge_counts": edge_counts,
                "asn_source_available": asn_source_available,
                "legal_entity_asn_status": statuses,
                "asn_absence_is_anomaly": False,
                "prefix_nodes_included": False,
            },
            ensure_ascii=False,
            indent=2,
        )
        + "\n",
        encoding="utf-8",
    )
    return GraphArtifacts(graphml=graphml, summary=summary)
