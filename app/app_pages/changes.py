"""Central operacional de mudanças e alertas."""

from pathlib import Path

import pandas as pd
import streamlit as st

from fiscalizanatel.changes import ChangeService

ROOT = Path(__file__).resolve().parents[2]
service = ChangeService(ROOT / "data/changes.sqlite3")
synthetic = st.session_state.get("data_mode", "demo") == "demo"
rows = service.list(synthetic=synthetic)
st.title("Mudanças e alertas")
st.caption(
    "Comparações entre snapshots; desaparecimento não significa encerramento ou irregularidade."
)
frame = pd.DataFrame(rows)
if synthetic:
    st.warning(
        "DEMONSTRAÇÃO SINTÉTICA — diferenças T0/T1 de cenário fictício.", icon=":material/science:"
    )
else:
    st.info(
        "DADOS PÚBLICOS REAIS — somente snapshots comparáveis entram nesta visão.",
        icon=":material/verified:",
    )
with st.container(horizontal=True):
    st.metric("Mudanças", len(rows), border=True)
    st.metric(
        "Materiais",
        int(frame["materiality"].eq("material").sum()) if not frame.empty else 0,
        border=True,
    )
    st.metric(
        "Pendentes",
        int(frame["acknowledged_at"].isna().sum()) if not frame.empty else 0,
        border=True,
    )
    st.metric(
        "Reconhecidas",
        int(frame["acknowledged_at"].notna().sum()) if not frame.empty else 0,
        border=True,
    )
if frame.empty:
    st.info(
        "Nenhuma mudança real detectada entre snapshots comparáveis. São necessários ao menos "
        "dois estados válidos da mesma fonte para produzir uma diferença material."
        if not synthetic
        else "Execute `python scripts/prepare_demo.py` para preparar o cenário temporal sintético."
    )
else:
    st.dataframe(
        frame[
            [
                "change_id",
                "change_type",
                "detected_at",
                "materiality",
                "explanation",
                "acknowledged_at",
            ]
        ],
        hide_index=True,
    )
    labels = {f"{row['change_type']} · {row['change_id'][-8:]}": row["change_id"] for row in rows}
    selected = labels[st.selectbox("Mudança", labels)]
    selected_row = next(row for row in rows if row["change_id"] == selected)
    with st.container(border=True):
        st.write(f"**Antes:** {selected_row['before_snapshot']}")
        st.write(f"**Depois:** {selected_row['after_snapshot']}")
        st.write(f"**Campos:** {selected_row['changed_fields_json']}")
        st.write(f"**Explicação:** {selected_row['explanation']}")
        st.caption(selected_row["limitations"])
    with st.form("change_action"):
        action = st.selectbox("Ação", ["acknowledge", "request_review", "expected", "archive"])
        reviewer = st.text_input("Revisor")
        justification = st.text_area("Justificativa", max_chars=500)
        submitted = st.form_submit_button("Registrar ação", type="primary")
    if submitted:
        try:
            service.acknowledge(
                selected, action=action, reviewer=reviewer, justification=justification
            )
        except ValueError as exc:
            st.error(str(exc))
        else:
            st.success("Ação append-only registrada.")
            st.rerun()
