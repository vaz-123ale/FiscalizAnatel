"""Métricas de cobertura, incerteza e atualização."""

import streamlit as st
from ui_shared import (
    DATABASE,
    REVIEWS_DATABASE,
    cached_metrics,
    database_revision,
    require_database,
)

from fiscalizanatel.reviews.service import current_review_states
from fiscalizanatel.ui.presentation import CLASS_LABELS, STATE_LABELS

st.title("Métricas")
st.caption("Indicadores agregados do snapshot; não representam fiscalização em tempo real.")
require_database()
data = cached_metrics(str(DATABASE), database_revision())
classes = data["classes"].copy()
total = int(classes["cases"].sum())
lookup = classes.set_index("class")["cases"].to_dict()
reviewed = len(current_review_states(REVIEWS_DATABASE))
metrics = st.columns(4, border=True)
metrics[0].metric("Casos avaliados", f"{total:n}".replace(",", "."))
metrics[1].metric("Conformidade aparente", int(lookup.get("apparent_conformity", 0)))
metrics[2].metric("Requer regularização", int(lookup.get("requires_regularization", 0)))
metrics[3].metric("Alto risco para verificação", int(lookup.get("high_risk_for_verification", 0)))
metrics = st.columns(4, border=True)
metrics[0].metric("Inconclusivos", int(lookup.get("inconclusive", 0)))
metrics[1].metric("Revisados", reviewed)
metrics[2].metric("Conflitos", 0)
competences = int(data["competences"].iloc[0]["count"])
metrics[3].metric("Competências disponíveis", competences)

classes["Resultado"] = classes["class"].map(CLASS_LABELS)
classes["Percentual"] = classes["cases"].div(total).mul(100).round(1) if total else 0
st.subheader("Distribuição dos resultados")
st.bar_chart(classes, x="Resultado", y="cases", horizontal=True)
st.dataframe(
    classes[["Resultado", "cases", "Percentual"]],
    hide_index=True,
    column_config={"cases": "Quantidade", "Percentual": "Percentual (%)"},
)

st.subheader("Recorte municipal")
municipal = data["municipalities"].rename(
    columns={
        "municipality_name": "Município",
        "entities": "CNPJs",
        "access_months": "Somatório de acessos declarados nas competências disponíveis",
    }
)
st.dataframe(municipal, hide_index=True)
st.caption("A soma mensal não representa assinantes únicos no período.")

st.subheader("Estados das regras")
states = data["states"].copy()
states["Estado"] = states["state"].map(STATE_LABELS)
st.bar_chart(states, x="rule_id", y="cases", color="Estado", stack=True)
st.info(
    "Enriquecimento técnico ASN: não habilitado. A ausência desta fonte não altera "
    "automaticamente a classificação regulatória."
)
