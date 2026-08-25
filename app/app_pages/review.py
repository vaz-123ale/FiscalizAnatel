"""Registro local e versionado da revisão humana."""

import streamlit as st
from ui_shared import REVIEWS_DATABASE, selected_case_id

from fiscalizanatel.ui.service import review_history, save_human_review

DECISIONS = {
    "Aceitar resultado": "accept",
    "Ajustar resultado": "adjust",
    "Recusar resultado": "reject",
}

st.title("Revisão humana")
case_id = selected_case_id()
st.caption(f"Caso: `{case_id}`")

with st.form("human_review", border=True):
    label = st.segmented_control(
        "Decisão",
        list(DECISIONS),
        default="Aceitar resultado",
        key="review_decision",
    )
    justification = st.text_area(
        "Justificativa obrigatória",
        placeholder="Explique as evidências consideradas e as limitações restantes.",
        key="review_justification",
        height=140,
    )
    submitted = st.form_submit_button("Registrar revisão", icon=":material/save:", type="primary")

if submitted and label:
    try:
        review_id = save_human_review(
            REVIEWS_DATABASE,
            case_id,
            DECISIONS[label],
            justification,
        )
    except ValueError as error:
        st.error(str(error))
    else:
        st.success(f"Revisão registrada: `{review_id}`")

history = review_history(REVIEWS_DATABASE, case_id)
if history.empty:
    st.info("Ainda não há revisão registrada para este caso.")
else:
    st.subheader("Histórico versionado")
    st.dataframe(history, hide_index=True)

st.warning(
    "A revisão altera somente o registro humano local. Evidências de origem e resultados "
    "reproduzíveis do motor permanecem imutáveis.",
    icon=":material/security:",
)
