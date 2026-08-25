"""Central executiva: estado do pipeline e encaminhamento da operação."""

import pandas as pd
import streamlit as st
from ui_shared import (
    DATABASE,
    REVIEWS_DATABASE,
    cached_counts,
    cached_operational_queue,
    cached_sources,
    database_revision,
    require_database,
)

from fiscalizanatel.reviews.service import current_review_states
from fiscalizanatel.sources import source_health_table

st.html('<div class="fa-kicker">Central de Inteligência Regulatória</div>')
st.title("Visão operacional da triagem SCM")
st.caption("Da fonte oficial ao dossiê revisável, com proveniência e incerteza explícitas.")
require_database()
mode = st.session_state.get("data_mode", "real")
revision = database_revision()
queue = cached_operational_queue(mode, revision)
counts = cached_counts(str(DATABASE), revision)
sources = cached_sources(str(DATABASE), revision)

if mode == "demo":
    st.warning(
        "DEMONSTRAÇÃO — quatro cenários fictícios, sem alegações sobre empresas reais. "
        "O mesmo contrato de caso, motor de regras e fluxo de revisão são usados.",
        icon=":material/science:",
    )
else:
    st.info(
        "DADOS PÚBLICOS REAIS — origem, data e hash preservados. Ausência de ASN não é anomalia.",
        icon=":material/verified_user:",
    )

review_states = current_review_states(REVIEWS_DATABASE)
forwarded = int(review_states["case_id"].nunique()) if not review_states.empty else 0
waiting = (
    int(
        review_states["review_status"]
        .isin(["pending_review", "under_review", "awaiting_information"])
        .sum()
    )
    if not review_states.empty
    else 0
)
completed = (
    int(review_states["review_status"].isin(["closed", "archived"]).sum())
    if not review_states.empty
    else 0
)
cols = st.columns(5, border=True)
cols[0].metric(
    "Avaliações automáticas",
    len(queue),
    help="Resultados do motor; não são automaticamente uma fila humana.",
)
cols[1].metric(
    "Encaminhadas à revisão",
    forwarded,
    help="Casos com ao menos um evento humano append-only.",
)
cols[2].metric("Aguardando revisão", waiting, help="Casos encaminhados ainda não concluídos.")
cols[3].metric("Revisões concluídas", completed, help="Estados humanos concluído ou arquivado.")
cols[4].metric("Inconclusivos", int(queue["class"].eq("inconclusive").sum()))

left, right = st.columns([3, 2])
with left, st.container(border=True):
    st.subheader("Fluxo auditável")
    if mode == "demo":
        flow = [
            ("Fontes simuladas", 5),
            ("Entidades", 4),
            ("Casos priorizados", 4),
            ("Revisões concluídas", completed),
            ("Orientações", 2),
        ]
    else:
        flow = [
            ("Snapshots", len(sources)),
            ("Entidades", counts.get("legal_entity", 0)),
            ("Resultados de regras", counts.get("rule_result", 0)),
            ("Prioridade alta", int(queue["priority_band"].eq("high").sum())),
            ("Revisões concluídas", completed),
        ]
    for column, (label, value) in zip(st.columns(len(flow)), flow, strict=True):
        column.metric(label, value)
    st.caption("Coleta → normalização → regras → prioridade → revisão → orientação.")
    distribution = queue.groupby("classification_label", as_index=False).size()
    st.bar_chart(distribution, x="classification_label", y="size", horizontal=True)

with right, st.container(border=True):
    st.subheader("Estado da operação")
    if mode == "real":
        latest = pd.to_datetime(sources["collected_at"], errors="coerce", utc=True).max()
        value = latest.strftime("%d/%m/%Y %H:%M UTC") if pd.notna(latest) else "—"
        st.metric("Última coleta registrada", value)
        unclear = (
            sources["license"]
            .astype(str)
            .str.contains("incerta|não esclarecida", case=False, regex=True)
        )
        st.metric("Fontes utilizáveis", f"{int((~unclear).sum())}/{len(sources)}")
        pncp = next(
            item
            for item in source_health_table(
                DATABASE, DATABASE.parent / "metadata/pipeline_state.json"
            )
            if item["source_id"] == "pncp"
        )
        st.write(f"**PNCP:** {pncp['health']} · {pncp['record_count']} registros aceitos")
    else:
        st.metric("Snapshot demonstrativo", "congelado")
        st.caption("Nenhuma data, fonte ou contagem real é exibida neste ambiente.")
    st.write("**Próxima ação:** revisar primeiro os casos de maior prioridade.")
    if st.button("Abrir Radar externo", type="primary", icon=":material/radar:"):
        st.switch_page("app_pages/radar.py")
    if st.button("Abrir fila de triagem", type="primary", icon=":material/arrow_forward:"):
        st.switch_page("app_pages/queue.py")
    if st.button("Conferir fontes e hashes", icon=":material/database:"):
        st.switch_page("app_pages/sources.py")

st.subheader("O que esta versão entrega")
messages = [
    ("Prioriza sem acusar", "Fila ordenada por fatores versionados, separada da classificação."),
    ("Explica cada resultado", "Regras, evidências, ausências, alternativas e proveniência."),
    ("Preserva decisão humana", "Cada revisão vira evento; o resultado automático é preservado."),
]
for column, (title, body) in zip(st.columns(3, border=True), messages, strict=True):
    column.markdown(f"**{title}**")
    column.write(body)
st.caption("Apoio à decisão. Não constitui decisão sancionatória.")
