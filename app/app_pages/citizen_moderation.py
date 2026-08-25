"""Fila local e separada de moderação humana."""
# ruff: noqa: E501

from pathlib import Path

import pandas as pd
import streamlit as st

from fiscalizanatel.citizen.service import CitizenObservationService
from fiscalizanatel.citizen.validation import ValidationError

ROOT = Path(__file__).resolve().parents[2]
SERVICE = CitizenObservationService(
    ROOT / "data/citizen_observations.sqlite3",
    radar_database=ROOT / "data/fiscalizanatel.duckdb",
)
st.title("Moderação de observações")
st.warning("Modo local de demonstração · sem autenticação pública · revisão humana obrigatória")
synthetic = st.session_state.get("data_mode", "demo") == "demo"
metrics = SERVICE.metrics(synthetic=synthetic)
cols = st.columns(5)
for col, label, key in zip(
    cols,
    ["Recebidas", "Aguardando", "Validadas (histórico)", "Encaminhadas", "Bloqueios"],
    ["received", "pending", "validated", "forwarded", "blocked"],
    strict=True,
):
    col.metric(label, metrics[key])
st.caption(
    "Recebidas e Validadas são eventos acumulados; Aguardando e Encaminhadas são estados atuais."
)
rows = SERVICE.list_observations(synthetic=synthetic)
if not rows:
    st.info("Nenhuma observação neste ambiente.")
    st.stop()
frame = pd.DataFrame(rows)
st.dataframe(
    frame[
        [
            "observation_id",
            "submitted_at",
            "brand_name",
            "municipality_code",
            "observation_type",
            "moderation_status",
        ]
    ],
    hide_index=True,
    use_container_width=True,
)
labels = {f"{r['brand_name']} · {r['observation_id'][:8]}": r["observation_id"] for r in rows}
selected_id = labels[st.selectbox("Observação", labels)]
selected = next(row for row in rows if row["observation_id"] == selected_id)
with st.container(border=True):
    st.write(f"**Descrição sanitizada:** {selected['factual_description']}")
    st.write(f"**CNPJ:** {selected['cnpj_normalized'] or 'não informado'}")
    st.write(f"**URL:** {selected['offer_url'] or 'não informada'}")
    st.caption(
        "O relato é sinal de terceiro e não comprova identidade, prestação, cobertura ou irregularidade."
    )
with st.form("moderation_action"):
    reviewer = st.text_input("Revisor *", max_chars=100)
    allowed = SERVICE.allowed_actions(selected_id)
    action = st.selectbox("Ação *", allowed)
    justification = st.text_area("Justificativa *", max_chars=500)
    apply = st.form_submit_button("Registrar evento", type="primary")
if apply:
    try:
        event = SERVICE.moderate(selected_id, action, reviewer, justification)
    except ValidationError as exc:
        st.error(str(exc))
    else:
        st.success(f"Evento append-only registrado: {event['new_status']}")
        st.rerun()
