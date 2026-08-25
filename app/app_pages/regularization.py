"""Orientação condicionada a uma pendência explicitamente mapeada."""

import streamlit as st
from ui_shared import cached_operational_case, database_revision

st.title("Jornada de regularização")
case_id = st.session_state.get("selected_case_id")
if not case_id:
    st.info("Abra primeiro um caso na fila de triagem.")
    st.stop()
mode = st.session_state.get("selected_case_mode", st.session_state.get("data_mode", "real"))
case = cached_operational_case(mode, str(case_id), database_revision())

if case["is_synthetic"]:
    st.error("DEMONSTRAÇÃO — orientação simulada; não protocolar.", icon=":material/science:")
if not case["regularization"]:
    st.info(
        "Não há pendência oficial objetiva mapeada para este caso. A jornada foi ocultada "
        "para evitar orientação baseada em inferência.",
        icon=":material/info:",
    )
    st.stop()

st.warning("Confirme vigência, competência e fonte oficial antes de qualquer encaminhamento.")
for index, module in enumerate(case["regularization"], start=1):
    with st.container(border=True):
        st.subheader(f"{index}. {module.get('title', 'Etapa')}")
        st.write(module.get("description", ""))
        for item in module.get("checklist", []):
            st.checkbox(item, key=f"regularization_{index}_{item}")
        if module.get("official_url"):
            st.link_button("Abrir fonte oficial", module["official_url"])
        st.caption(module.get("limitation", "A orientação não substitui análise oficial."))

st.caption("O FiscalizAnatel não protocola pedidos e não fala em nome da Anatel.")
