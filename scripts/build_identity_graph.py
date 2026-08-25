"""Exporta a visão em grafo do banco mínimo."""

from pathlib import Path

from fiscalizanatel.identity.graph import export_graph_view

PROJECT_ROOT = Path(__file__).resolve().parents[1]


if __name__ == "__main__":
    artifacts = export_graph_view(
        PROJECT_ROOT / "data/fiscalizanatel.duckdb",
        PROJECT_ROOT / "outputs/graph",
    )
    print(f"Grafo: {artifacts.graphml}")
    print(f"Resumo: {artifacts.summary}")
