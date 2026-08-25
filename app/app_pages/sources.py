"""Fontes e auditoria: proveniência, licença e limites de cada snapshot."""

import json

import pandas as pd
import streamlit as st
from ui_shared import (
    DATABASE,
    cached_counts,
    cached_sources,
    database_revision,
    limitation_notice,
    require_database,
)

from fiscalizanatel.sources import source_health_table

st.title("Fontes e auditoria")
st.caption("Proveniência, licença e limitações de cada fonte tratada pelo MVP.")
limitation_notice()
require_database()
revision = database_revision()
counts = cached_counts(str(DATABASE), revision)

with st.container(horizontal=True):
    st.metric("Entidades SCM", f"{counts['legal_entity']:,}".replace(",", "."), border=True)
    st.metric("Casos municipais", f"{counts['assessment']:,}".replace(",", "."), border=True)
    access_count = f"{counts['declared_access']:,}".replace(",", ".")
    st.metric("Registros de acesso", access_count, border=True)
    st.metric("Snapshots", counts["source_snapshot"], border=True)

st.subheader("Fontes e atualização")
st.dataframe(
    pd.DataFrame(source_health_table(DATABASE, DATABASE.parent / "metadata/pipeline_state.json")),
    hide_index=True,
)
sources = cached_sources(str(DATABASE), revision).copy()
sources["limitações"] = sources["limitations_json"].map(lambda value: "; ".join(json.loads(value)))
st.dataframe(
    sources[["source_id", "collected_at", "period_start", "period_end", "license", "limitações"]],
    hide_index=True,
    column_config={
        "source_id": "Fonte",
        "collected_at": st.column_config.DatetimeColumn("Coleta UTC", format="DD/MM/YYYY HH:mm"),
        "period_start": "Início do período",
        "period_end": "Fim do período",
        "license": "Condição de uso",
        "limitações": "Limitações",
    },
)

with st.container(border=True):
    st.markdown("**O que esta versão pode afirmar**")
    st.write(
        "Localização de registros SCM, identidade por CNPJ exato, acessos declarados por mês "
        "e município e o estado das regras R01–R08."
    )
    st.markdown("**O que não pode afirmar**")
    st.write(
        "Vigência jurídica da autorização, cobertura integral, titularidade de ASN, "
        "clandestinidade ou decisão sancionatória."
    )
