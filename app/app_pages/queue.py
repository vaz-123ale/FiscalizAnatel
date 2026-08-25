"""Fila profissional paginada, com termos integralmente traduzidos."""

import math

import streamlit as st
from ui_shared import cached_operational_queue, database_revision, require_database

from fiscalizanatel.ui.presentation import PRIORITY_LABELS, REVIEW_LABELS
from fiscalizanatel.ui.selection import ObjectType, SelectionContext, write_context

st.title("Fila de triagem")
st.caption(
    "Prioridade define ordem de trabalho; não representa culpa ou probabilidade de infração."
)
require_database()
mode = st.session_state.get("data_mode", "demo")
queue = cached_operational_queue(mode, database_revision()).copy()
queue["priority_label"] = queue.apply(
    lambda row: (
        f"{PRIORITY_LABELS.get(row['priority_band'], 'Baixa')} · {row['priority_score']}/100"
    ),
    axis=1,
)
queue["review_label"] = queue["review_status"].map(REVIEW_LABELS).fillna("Situação não informada")

with st.form("queue_filters", border=True):
    columns = st.columns(4)
    municipality = columns[0].selectbox(
        "Município", ["Todos os municípios", *sorted(queue["municipality_name"].dropna().unique())]
    )
    result = columns[1].selectbox(
        "Resultado",
        ["Todos os resultados", *sorted(queue["classification_label"].dropna().unique())],
    )
    priority = columns[2].selectbox(
        "Prioridade", ["Todas as prioridades", "Alta", "Média", "Baixa"]
    )
    review = columns[3].selectbox(
        "Situação", ["Todas as situações de revisão", *sorted(queue["review_label"].unique())]
    )
    st.form_submit_button("Aplicar filtros", type="primary", icon=":material/filter_alt:")

if municipality != "Todos os municípios":
    queue = queue[queue["municipality_name"].eq(municipality)]
if result != "Todos os resultados":
    queue = queue[queue["classification_label"].eq(result)]
if priority != "Todas as prioridades":
    queue = queue[
        queue["priority_band"].eq({"Alta": "high", "Média": "medium", "Baixa": "routine"}[priority])
    ]
if review != "Todas as situações de revisão":
    queue = queue[queue["review_label"].eq(review)]

total = len(queue)
page_size = st.selectbox("Linhas por página", [10, 25, 50], index=0)
pages = max(1, math.ceil(total / page_size))
page = st.number_input("Página", min_value=1, max_value=pages, value=1, step=1)
start = (int(page) - 1) * page_size
view = queue.iloc[start : start + page_size].reset_index(drop=True)
first_visible = start + 1 if total else 0
last_visible = min(start + page_size, total)
st.caption(
    f"{total} casos encontrados · exibindo {first_visible}–{last_visible} · "
    f"página {page} de {pages}"
)

display_columns = [
    "priority_label",
    "entity_name",
    "municipality_name",
    "classification_label",
    "main_reason",
    "review_label",
    "evidence_count",
]
event = st.dataframe(
    view[display_columns],
    hide_index=True,
    on_select="rerun",
    selection_mode="single-row",
    key="operational_queue_table",
    column_config={
        "priority_label": "Prioridade",
        "entity_name": "Prestadora",
        "municipality_name": "Município",
        "classification_label": "Resultado",
        "main_reason": st.column_config.TextColumn("Principal motivo", width="large"),
        "review_label": "Situação",
        "evidence_count": "Evidências",
    },
)
if event.selection.rows:
    selected = view.iloc[event.selection.rows[0]]
    st.caption(f"CNPJ mascarado: {selected['masked_cnpj']}")
    write_context(
        st.session_state,
        SelectionContext(
            environment=mode,
            object_type=(
                ObjectType.SYNTHETIC_CASE if mode == "demo" else ObjectType.REGULATORY_CASE
            ),
            object_id=str(selected["case_id"]),
            regulatory_case_id=str(selected["case_id"]) if mode == "real" else None,
        ),
    )
    if st.button("Abrir dossiê", type="primary", icon=":material/folder_open:"):
        st.switch_page("app_pages/dossier.py")
else:
    st.info("Selecione uma linha para habilitar a abertura do dossiê.")
