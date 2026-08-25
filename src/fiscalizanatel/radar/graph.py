"""Grafo pequeno e explicável, sempre focado em uma pessoa jurídica."""

from __future__ import annotations

from pathlib import Path

import duckdb
import networkx as nx


def build_radar_candidate_graph(database: Path, candidate_id: str) -> nx.MultiDiGraph:
    """Constrói grafo cidadão sem inferir identidade na ausência de CNPJ."""
    with duckdb.connect(str(database), read_only=True) as connection:
        row = connection.execute(
            "SELECT c.*,o.* FROM candidate_entity c JOIN candidate_link l USING(candidate_id) "
            "JOIN external_observation o USING(observation_id) WHERE c.candidate_id=? LIMIT 1",
            [candidate_id],
        ).fetchone()
        columns = [item[0] for item in connection.description] if row else []
    if not row:
        raise KeyError(candidate_id)
    item = dict(zip(columns, row, strict=True))
    if not str(item.get("source_type", "")).startswith("citizen_assisted"):
        return build_candidate_graph(database, str(item.get("canonical_cnpj") or ""))
    graph = nx.MultiDiGraph()
    observation = f"observation:{item['observation_id']}"
    brand = f"brand:{item['brand_name']}"
    municipality = f"municipality:{item['municipality_code']}"
    graph.add_node(
        observation,
        label="Observação assistida",
        kind="observação",
        synthetic=bool(item["is_synthetic"]),
    )
    graph.add_node(
        brand, label=str(item["brand_name"]), kind="marca", synthetic=bool(item["is_synthetic"])
    )
    graph.add_node(
        municipality,
        label=f"Município informado · {item['municipality_code']}",
        kind="município informado",
        synthetic=bool(item["is_synthetic"]),
    )
    graph.add_node(
        candidate_id,
        label=str(item["canonical_name"]),
        kind="candidato",
        synthetic=bool(item["is_synthetic"]),
    )
    graph.add_edge(
        observation,
        brand,
        relation="informado por colaborador",
        source=item["source_name"],
        confidence="relatada",
    )
    graph.add_edge(
        observation,
        municipality,
        relation="observado em município relatado",
        source=item["source_name"],
        confidence="reported_unverified",
    )
    if item.get("canonical_cnpj") and item.get("identity_status") == "confirmed":
        cnpj_node = f"cnpj:{item['canonical_cnpj']}"
        graph.add_node(
            cnpj_node,
            label=str(item["canonical_cnpj"]),
            kind="CNPJ",
            synthetic=bool(item["is_synthetic"]),
        )
        graph.add_edge(
            candidate_id,
            cnpj_node,
            relation="resolvido por CNPJ",
            source="snapshot local",
            confidence="alta",
        )
    else:
        graph.add_edge(
            brand,
            candidate_id,
            relation="identidade não resolvida",
            source=item["source_name"],
            confidence="insuficiente",
        )
    return graph


def build_candidate_graph(database: Path, cnpj: str) -> nx.MultiDiGraph:
    graph = nx.MultiDiGraph()
    entity = f"pj:{cnpj}"
    with duckdb.connect(str(database), read_only=True) as connection:
        entity_row = connection.execute(
            "SELECT canonical_name FROM candidate_entity WHERE canonical_cnpj=? "
            "ORDER BY CASE WHEN created_by='compras_gov_pipeline' THEN 0 ELSE 1 END LIMIT 1",
            [cnpj],
        ).fetchone()
        poles = connection.execute(
            "SELECT * FROM pole_contract WHERE occupant_cnpj_normalized=? LIMIT 12", [cnpj]
        ).fetchdf()
        purchases = connection.execute(
            "SELECT raw_reference,observed_at,limitations,independence_group "
            "FROM external_observation "
            "WHERE source_type='compras_gov_open_data' AND cnpj_normalized=? LIMIT 5",
            [cnpj],
        ).fetchdf()
        authorized = bool(
            connection.execute(
                "SELECT count(*) FROM legal_entity WHERE upper(cnpj)=?", [cnpj]
            ).fetchone()[0]
        )
    entity_label = f"{entity_row[0]} · {cnpj}" if entity_row else cnpj
    graph.add_node(entity, label=entity_label, kind="pessoa jurídica")
    if authorized:
        node = f"authorization:{cnpj}"
        graph.add_node(node, label="Autorização SCM", kind="autorização")
        graph.add_edge(
            entity,
            node,
            relation="localizado em autorização",
            source="Anatel SCM",
            date="snapshot",
            confidence="alta",
            method="CNPJ exato",
            fact="CNPJ localizado no snapshot regulatório SCM",
            independence_group="regulatory-verification:anatel-scm",
            limitation="Situação limitada ao snapshot consultado",
        )
    if not poles.empty:
        family = f"pole-family:{poles.iloc[0]['content_hash']}"
        graph.add_node(
            family,
            label=f"Postes · {len(poles)} registros",
            kind="registro de poste",
        )
        graph.add_edge(
            entity,
            family,
            relation="solicitante em registros",
            fact=f"CNPJ solicitante em {len(poles)} registros brutos",
            source="Anatel Postes",
            date="snapshot público",
            confidence="alta para presença documental",
            method="CNPJ completo da solicitante",
            independence_group=f"anatel-postes-snapshot:{poles.iloc[0]['content_hash']}",
            limitation=str(poles.iloc[0]["limitations"]),
        )
    for row in poles.to_dict("records"):
        holder = f"holder:{row['holder_cnpj_normalized'] or row['holder_legal_name']}"
        graph.add_node(holder, label=row["holder_legal_name"], kind="distribuidora")
        metadata = dict(
            source="Anatel Postes",
            date=str(row["reference_year"] or "não informada"),
            confidence="alta para presença no registro",
            method="CNPJ da solicitante",
            fact=f"Processo {row['anatel_process']} · registro {row['official_record_id']}",
            independence_group=f"anatel-postes-snapshot:{row['content_hash']}",
            limitation=row["limitations"],
        )
        graph.add_edge(family, holder, relation="associada à detentora", **metadata)
    for row in purchases.to_dict("records"):
        node = f"purchase:{row['raw_reference']}"
        graph.add_node(node, label=f"Compras.gov {row['raw_reference']}", kind="contratação")
        graph.add_edge(
            entity,
            node,
            relation="mencionado em contratação",
            source="Compras.gov.br",
            date=str(row["observed_at"]),
            confidence="alta",
            method="CNPJ do fornecedor",
            fact="Fornecedor identificado em resultado de contratação pública",
            independence_group=row["independence_group"],
            limitation=row["limitations"],
        )
    return graph


def graph_edges(graph: nx.MultiDiGraph) -> list[dict[str, object]]:
    return [
        {
            "origem": graph.nodes[source].get("label", source),
            "relação": data.get("relation"),
            "destino": graph.nodes[target].get("label", target),
            **data,
        }
        for source, target, data in graph.edges(data=True)
    ]


def graph_dot(graph: nx.MultiDiGraph) -> str:
    colors = {
        "pessoa jurídica": "#155EEF",
        "registro de poste": "#F79009",
        "distribuidora": "#7A5AF8",
        "autorização": "#12B76A",
        "contratação": "#06AED4",
        "observação": "#E04F16",
        "marca": "#F79009",
        "candidato": "#155EEF",
        "município informado": "#667085",
        "CNPJ": "#12B76A",
    }
    lines = [
        "digraph G {",
        'rankdir="LR";',
        'graph [bgcolor="transparent"];',
        'node [shape="box", style="rounded,filled", fontname="Arial", fontcolor="white"];',
    ]
    for node, data in graph.nodes(data=True):
        label = str(data.get("label", node)).replace('"', "'")[:55]
        color = colors.get(str(data.get("kind")), "#667085")
        lines.append(f'"{node}" [label="{label}", fillcolor="{color}"];')
    for source, target, data in graph.edges(data=True):
        label = str(data.get("relation", "vínculo")).replace('"', "'")
        lines.append(f'"{source}" -> "{target}" [label="{label}", color="#98A2B3"];')
    lines.append("}")
    return "\n".join(lines)
