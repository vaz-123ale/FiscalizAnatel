"""Radar multifonte compacto, sem seleção implícita."""
# ruff: noqa: E501

import json
import math

import pandas as pd
import streamlit as st
from ui_shared import DATABASE

from fiscalizanatel.citizen import CitizenObservationService
from fiscalizanatel.radar.repository import RadarRepository, ensure_radar_tables
from fiscalizanatel.sources import source_health_table
from fiscalizanatel.ui.selection import ObjectType, SelectionContext, clear_context, write_context

STATE_PATH = DATABASE.parent / "metadata/pipeline_state.json"
IDENTITY_LABELS = {
    "confirmed": "Confirmada",
    "not_located": "Não localizada",
    "ambiguous": "Ambígua",
    "insufficient": "Insuficiente",
}


def source_label(row: pd.Series) -> str:
    value = str(row.get("source_type") or "")
    if value.startswith("citizen_assisted"):
        return "Colaboração assistida"
    if value == "compras_gov_open_data":
        return "Compras.gov.br"
    if value == "anatel_postes_public":
        return "Anatel — Postes"
    if value == "pncp_api":
        return "PNCP"
    return "Fixture sintética"


mode = st.session_state.get("data_mode", "demo")
st.title("Radar externo")
st.caption(
    "Sinais públicos para verificação humana; descoberta não constitui conclusão regulatória."
)
if mode == "demo":
    st.warning(
        "DEMONSTRAÇÃO SINTÉTICA — nenhum cenário representa empresa real.",
        icon=":material/science:",
    )
else:
    st.info("DADOS PÚBLICOS REAIS — origem, data e hash preservados.", icon=":material/verified:")

ensure_radar_tables(DATABASE)
repository = RadarRepository(DATABASE)
rows = repository.radar_rows("fixture" if mode == "demo" else "real").copy()
health = source_health_table(DATABASE, STATE_PATH)

def _distinct_candidates(status: str | list[str]) -> int:
    if rows.empty:
        return 0
    statuses = [status] if isinstance(status, str) else status
    return int(rows.loc[rows["identity_status"].isin(statuses), "candidate_id"].nunique())


summary = st.columns(5, border=True)
summary[0].metric("Candidatos", rows["candidate_id"].nunique() if not rows.empty else 0)
summary[1].metric("Identidades confirmadas", _distinct_candidates("confirmed"))
summary[2].metric("Ambíguas", _distinct_candidates("ambiguous"))
summary[3].metric("Sem identidade", _distinct_candidates(["not_located", "insufficient"]))
summary[4].metric(
    "Fontes operacionais",
    sum(item["health"].startswith("disponível") for item in health)
    if mode == "real"
    else "fixtures",
)

candidates_tab, sources_tab, collaboration_tab, quality_tab = st.tabs(
    ["Candidatos", "Fontes", "Colaboração", "Qualidade"]
)
with candidates_tab:
    if rows.empty:
        clear_context(st.session_state, mode)
        st.info("Nenhum candidato disponível neste ambiente.")
        st.stop()
    rows["source_label"] = rows.apply(source_label, axis=1)
    filters = st.columns([2, 2, 2, 1])
    source = filters[0].selectbox(
        "Fonte", ["Todas", *sorted(rows["source_label"].unique())], key="radar_source"
    )
    identity = filters[1].selectbox(
        "Identidade",
        ["Todas", *sorted(rows["identity_status"].dropna().unique())],
        key="radar_identity",
    )
    query = filters[2].text_input("Fornecedor ou CNPJ", key="radar_query")
    if source != "Todas":
        rows = rows[rows["source_label"].eq(source)]
    if identity != "Todas":
        rows = rows[rows["identity_status"].eq(identity)]
    if query:
        mask = rows["canonical_name"].astype(str).str.contains(query, case=False, na=False) | rows[
            "canonical_cnpj"
        ].astype(str).str.contains(query, na=False)
        rows = rows[mask]
    rows = rows.sort_values("observed_at", ascending=False).drop_duplicates("candidate_id")
    pages = max(1, math.ceil(len(rows) / 10))
    page_number = int(filters[3].number_input("Página", 1, pages, 1, key="radar_page"))
    view = rows.iloc[(page_number - 1) * 10 : page_number * 10].reset_index(drop=True)
    display = pd.DataFrame(
        {
            "Fonte": view["source_label"],
            "Fornecedor": view["canonical_name"],
            "CNPJ": view["canonical_cnpj"].fillna("Não informado"),
            "Identidade": view["identity_status"]
            .map(IDENTITY_LABELS)
            .fillna(view["identity_status"]),
            "Próxima ação": view["next_action"],
        }
    )
    event = st.dataframe(display, hide_index=True, on_select="rerun", selection_mode="single-row")
    if not event.selection.rows:
        clear_context(st.session_state, mode)
        st.info("Selecione explicitamente um candidato para abrir a narrativa e o Dossiê.")
    else:
        selected = view.iloc[event.selection.rows[0]]
        write_context(
            st.session_state,
            SelectionContext(
                environment=mode,
                object_type=ObjectType.EXTERNAL_CANDIDATE,
                object_id=str(selected["candidate_id"]),
                candidate_id=str(selected["candidate_id"]),
                canonical_entity_id=str(selected.get("canonical_entity_id") or "") or None,
                source_type=str(selected.get("source_type") or ""),
            ),
        )
        detail = json.loads(selected.get("classification_json") or "{}")
        with st.container(border=True):
            st.subheader(str(selected["canonical_name"]))
            st.write(
                f"Fonte: {selected['source_label']} · CNPJ: {selected['canonical_cnpj'] or 'não informado'}"
            )
            st.write(str(selected.get("object_text") or selected.get("text_excerpt") or ""))
            st.caption(
                f"Regra documental: {detail.get('rule', 'não informada')} · {selected.get('limitations') or selected.get('territorial_limitations') or 'Limitações registradas.'}"
            )
            if st.button("Abrir Dossiê", type="primary", icon=":material/folder_open:"):
                st.switch_page("app_pages/dossier.py")

with sources_tab:
    if mode == "demo":
        st.info("Fontes simuladas e snapshots congelados, exclusivos da demonstração.")
    else:
        st.dataframe(pd.DataFrame(health), hide_index=True)
        st.caption(
            "Estado derivado da execução validada e do último snapshot; "
            "não é monitoramento em tempo real."
        )

with collaboration_tab:
    metrics = CitizenObservationService(DATABASE.parent / "citizen_observations.sqlite3").metrics(
        synthetic=mode == "demo"
    )
    columns = st.columns(4, border=True)
    for column, label, key in zip(
        columns,
        ["Recebidas", "Aguardando", "Validadas", "Encaminhadas"],
        ["received", "pending", "validated", "forwarded"],
        strict=True,
    ):
        column.metric(label, metrics[key])
    st.caption("Observações permanecem separadas até moderação e encaminhamento explícitos.")

with quality_tab:
    metrics = repository.source_metrics()
    columns = st.columns(4, border=True)
    columns[0].metric("Postes sem CNPJ", metrics["pole_without_cnpj"] if mode == "real" else "—")
    columns[1].metric("Postes ambíguos", metrics["pole_ambiguous"] if mode == "real" else "—")
    columns[2].metric("Compras ambíguas", metrics["compras_ambiguous"] if mode == "real" else "—")
    columns[3].metric("CNPJs multifonte", metrics["multisource_cnpjs"] if mode == "real" else "—")
    st.caption("Ambiguidade é preservada; não é convertida em irregularidade.")
