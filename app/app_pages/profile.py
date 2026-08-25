"""Perfil regulatório condicionado ao tipo de objeto selecionado."""
# ruff: noqa: E501

import json

import duckdb
import streamlit as st
from ui_shared import DATABASE, cached_operational_case, cached_profile, database_revision

from fiscalizanatel.ui.selection import ObjectType, read_context

st.title("Perfil da prestadora")
context = read_context(st.session_state)
if context.is_empty:
    st.info(
        "Nenhuma prestadora compatível selecionada. Use a Fila ou a Busca para abrir um perfil regulatório."
    )
    st.stop()

if context.object_type is ObjectType.SYNTHETIC_CASE:
    case = cached_operational_case("demo", str(context.object_id), database_revision())
    st.warning(
        "DEMONSTRAÇÃO SINTÉTICA — este cenário não consulta o banco regulatório real.",
        icon=":material/science:",
    )
    st.subheader(str(case["company_name"]))
    st.write(f"CNPJ fictício: {case.get('cnpj') or 'não informado'}")
    st.write(f"Resultado demonstrativo: {case.get('classification_label')}")
    st.info("Este cenário demonstrativo não possui perfil regulatório real.")
    st.stop()

case_id = context.regulatory_case_id
if context.object_type is ObjectType.EXTERNAL_CANDIDATE:
    candidate = cached_operational_case("radar", str(context.candidate_id), database_revision())
    cnpj = str(candidate.get("cnpj") or "")
    if not cnpj or cnpj == "Não informado":
        st.warning(
            "Perfil regulatório indisponível — a identidade jurídica deste candidato ainda não foi confirmada."
        )
        st.caption("O candidato externo não foi consultado como caso regulatório.")
        st.stop()
    with duckdb.connect(str(DATABASE), read_only=True) as connection:
        row = connection.execute(
            "SELECT case_id FROM assessment WHERE cnpj=? LIMIT 1", [cnpj]
        ).fetchone()
    if not row:
        st.warning(
            "Perfil regulatório indisponível — CNPJ não localizado no snapshot regulatório consultado."
        )
        st.stop()
    case_id = str(row[0])

if not case_id:
    st.info(
        "O objeto selecionado não possui perfil regulatório compatível. Use a Busca para localizar uma prestadora."
    )
    st.stop()

try:
    profile = cached_profile(str(DATABASE), database_revision(), case_id)
except KeyError:
    st.warning("Perfil regulatório indisponível no snapshot atual.")
    st.stop()

entity, authorization, accesses = (
    profile["entity"],
    profile["authorization"],
    profile["accesses"].copy(),
)
if entity.empty:
    st.warning("CNPJ observado em acessos, mas sem entidade correspondente na fotografia SCM.")
    st.stop()
name, cnpj = entity["legal_name"].iloc[0], entity["cnpj"].iloc[0]
st.subheader(str(name))
columns = st.columns(4, border=True)
columns[0].metric("CNPJ relacionado", cnpj)
columns[1].metric("Registros SCM", len(authorization))
columns[2].metric("Meses observados", accesses["reference_date"].nunique())
columns[3].metric("Último mês", accesses["reference_date"].max().strftime("%m/%Y"))
identity_tab, authorization_tab, access_tab = st.tabs(["Identidade", "SCM", "Acessos"])
with identity_tab:
    st.dataframe(
        entity[["cnpj", "legal_name", "trade_name", "valid_from", "source_id"]], hide_index=True
    )
with authorization_tab:
    if authorization.empty:
        st.warning("Registro SCM não localizado no snapshot consultado.")
    else:
        display = authorization[
            ["service_code", "grant_types_json", "grant_processes_json", "grant_dates_json"]
        ].copy()
        for column in display.columns[1:]:
            display[column] = display[column].map(lambda value: ", ".join(json.loads(value)))
        st.dataframe(display, hide_index=True)
with access_tab:
    timeline = accesses.groupby("reference_date", as_index=False)["accesses"].sum()
    st.line_chart(timeline, x="reference_date", y="accesses")
    st.caption("Acessos mensais declarados; meses distintos não representam assinantes únicos.")
