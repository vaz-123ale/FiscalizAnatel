"""Métricas descritivas de grafo; não são indicadores de culpa."""

import networkx as nx


def graph_metrics(graph: nx.MultiDiGraph) -> dict:
    undirected = graph.to_undirected()
    return {
        "nodes": graph.number_of_nodes(),
        "edges": graph.number_of_edges(),
        "connected_components": nx.number_connected_components(undirected) if graph else 0,
        "isolated_candidates": len(list(nx.isolates(undirected))),
        "ambiguous_relations": sum(
            data.get("confidence") in {"insuficiente", "provável"}
            for *_, data in graph.edges(data=True)
        ),
        "degrees": dict(graph.degree()),
        "limitation": "Grau e concentração descrevem estrutura; não indicam irregularidade.",
    }


def evidence_paths(graph: nx.MultiDiGraph, source: str, target: str) -> list[list[str]]:
    if source not in graph or target not in graph:
        return []
    return list(nx.all_simple_paths(graph.to_undirected(), source, target, cutoff=6))[:20]
