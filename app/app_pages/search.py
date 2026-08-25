"""Busca parametrizada de casos."""

import streamlit as st
from ui_shared import (
    DATABASE,
    cached_search,
    database_revision,
    limitation_notice,
    require_database,
)

from fiscalizanatel.ui.selection import ObjectType, SelectionContext, write_context

st.title("Triagem")
st.caption("Pesquise casos observados nas fontes tratadas. Nenhuma busca recalcula regras.")
require_database()
revision = database_revision()

with st.form("case_search", border=True):
    mode = st.segmented_control(
        "Buscar por",
        ["CNPJ", "Nome", "ASN", "Município"],
        default="CNPJ",
        key="search_mode",
    )
    query = st.text_input(
        "Termo",
        placeholder="Digite CNPJ, nome, ASN ou município",
        key="search_query",
    )
    submitted = st.form_submit_button("Buscar", icon=":material/search:", type="primary")

if submitted and mode:
    results = cached_search(str(DATABASE), revision, mode, query)
    st.session_state["search_results"] = results
else:
    results = st.session_state.get("search_results")

if results is not None:
    if results.empty:
        if mode == "ASN":
            st.warning(
                "A busca por ASN está indisponível nesta versão; a fonte técnica não foi usada."
            )
        else:
            st.warning("Nenhum caso encontrado para o termo informado.")
    else:
        st.dataframe(
            results.drop(columns=["case_id"]),
            hide_index=True,
            column_config={
                "cnpj": "CNPJ",
                "municipality_code": "Código IBGE",
                "entity_name": "Entidade",
                "municipality_name": "Município",
                "class": "Classe",
                "priority": "Prioridade",
            },
        )
        options = results["case_id"].tolist()
        labels = {
            row.case_id: f"{row.entity_name} — {row.municipality_name} — {row.cnpj}"
            for row in results.itertuples()
        }
        selected = st.selectbox(
            "Selecionar caso",
            options,
            format_func=lambda value: labels[value],
            key="search_selected_case",
        )
        if st.button("Abrir perfil 360°", icon=":material/open_in_new:", type="primary"):
            write_context(
                st.session_state,
                SelectionContext(
                    environment="real",
                    object_type=ObjectType.REGULATORY_CASE,
                    object_id=str(selected),
                    regulatory_case_id=str(selected),
                ),
            )
            st.switch_page("app_pages/profile.py")

limitation_notice()
