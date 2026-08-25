"""Copiloto investigativo determinístico e somente leitura."""

import streamlit as st
from ui_shared import cached_operational_case, database_revision

from fiscalizanatel.copilot import CopilotService

st.title("Copiloto investigativo")
st.caption("Modo local sem autenticação de produção · somente leitura · nenhuma ação é executada")
case_id = st.session_state.get("selected_case_id")
if not case_id:
    st.info("Selecione primeiro um caso no Radar, na fila ou na busca.")
    st.stop()
mode = st.session_state.get("selected_case_mode", st.session_state.get("data_mode", "real"))
try:
    case = cached_operational_case(mode, str(case_id), database_revision())
except (KeyError, ValueError, TypeError):
    st.error("Não foi possível carregar o caso selecionado.")
    st.stop()
st.info(f"Caso: {case['company_name']} · próxima ação: {case['next_action']}")
questions = [
    "Por que este caso está na fila?",
    "Como foi descoberto?",
    "Quais fontes sustentam o caso?",
    "O que está faltando?",
    "Houve mudança?",
    "Qual é a próxima ação?",
    "Quais hipóteses alternativas existem?",
    "O que não pode ser concluído?",
    "Como regularizar a pendência mapeada?",
]
question = st.selectbox("Pergunta estruturada", questions)
if st.button("Gerar resposta", type="primary", icon=":material/chat:"):
    result = CopilotService().answer(question, case)
    with st.chat_message("assistant", avatar=":material/policy:"):
        st.write(result["answer"])
        st.caption(result["disclaimer"])
        st.write("Fontes: " + (", ".join(result["sources"]) or "nenhuma fonte suficiente"))
        st.write("Limitações: " + "; ".join(result["limitations"]))
        st.code(result["answer"], language=None)
st.caption(
    "LLM opcional permanece desativado sem configuração. O nível determinístico funciona offline."
)
