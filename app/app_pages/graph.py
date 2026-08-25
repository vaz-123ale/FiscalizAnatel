"""Grafo multifonte focado no candidato selecionado."""

import pandas as pd
import streamlit as st
from ui_shared import DATABASE

from fiscalizanatel.radar.graph import build_radar_candidate_graph, graph_dot, graph_edges
from fiscalizanatel.radar.repository import RadarRepository

st.title("Grafo de vínculos")
st.write("Uma visão pequena das relações persistidas, focada em uma pessoa jurídica.")
mode = "real" if st.session_state.get("data_mode", "demo") == "real" else "fixture"
rows = RadarRepository(DATABASE).radar_rows(mode)
if rows.empty:
    st.info("Ainda não há candidatos reais no Radar.")
    st.stop()
options = rows.drop_duplicates("candidate_id").sort_values("canonical_name").reset_index(drop=True)
labels = [
    f"{row.canonical_name} · {row.canonical_cnpj or 'CNPJ não informado'}"
    for row in options.itertuples()
]
selected_id = st.session_state.get("selected_case_id")
matches = options.index[options["candidate_id"].eq(selected_id)].tolist()
choice = st.selectbox("Candidato", labels, index=matches[0] if matches else 0)
row = options.iloc[labels.index(choice)]
graph = build_radar_candidate_graph(DATABASE, str(row["candidate_id"]))
kpis = st.columns(3, border=True)
kpis[0].metric("Nós", graph.number_of_nodes())
kpis[1].metric("Relações", graph.number_of_edges())
kpis[2].metric("Fontes", len({d.get("source") for *_, d in graph.edges(data=True)}))
st.graphviz_chart(graph_dot(graph))
with st.expander("Auditar arestas", icon=":material/account_tree:"):
    st.dataframe(pd.DataFrame(graph_edges(graph)), hide_index=True)
if st.button("Voltar ao dossiê", icon=":material/arrow_back:"):
    st.switch_page("app_pages/dossier.py")
st.caption("O grafo organiza evidências; não é o banco principal nem determina irregularidade.")
