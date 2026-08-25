"""Metodologia geral sempre disponível e aplicação contextual segura."""
# ruff: noqa: E501

import pandas as pd
import streamlit as st
from ui_shared import DATABASE, cached_assessment, cached_operational_case, database_revision

from fiscalizanatel.ui.presentation import CLASS_LABELS
from fiscalizanatel.ui.selection import ObjectType, read_context

RULES = {
    "R01": "SCM localizado para o CNPJ",
    "R02": "Identidade utilizável",
    "R03": "Declaração recente no recorte",
    "R04": "Consistência temporal da declaração",
    "R05": "Vínculo oficial CNPJ↔ASN",
    "R06": "Recursos técnicos presentes",
    "R07": "Completude mínima",
    "R08": "Conflito de identidade",
    "R09": "Sinal externo sem identidade resolvida",
    "R10": "CNPJ externo não localizado no snapshot",
    "R11": "Fontes externas independentes",
    "R12": "Território apenas relatado",
    "R13": "Postes sem território ou vigência",
    "R14": "Recurso técnico de terceiro",
    "R15": "Mudança temporal material",
    "R16": "Evidência externa desatualizada",
}

st.title("Metodologia")
st.caption("Regras determinísticas, versionadas e explicáveis; a decisão final permanece humana.")
general_tab, case_tab = st.tabs(["Metodologia geral", "Aplicação ao caso"])
with general_tab:
    rows = [
        {
            "Regra": key,
            "Pergunta": value,
            "Uso": "Triagem e explicação; nunca decisão sancionatória",
        }
        for key, value in RULES.items()
    ]
    st.dataframe(pd.DataFrame(rows), hide_index=True)
    states = st.columns(5, border=True)
    for column, label in zip(
        states, ["PASS", "ALERT", "UNKNOWN", "CONFLICT", "NOT APPLICABLE"], strict=True
    ):
        column.metric("Estado", label)
    st.markdown("**Prioridade operacional**")
    st.write(
        "Ordena o trabalho por força, independência, atualidade, identidade, território, materialidade, contradições, lacunas, mudança e capacidade de ação. Não estima culpa nem probabilidade de infração."
    )
    st.info(
        "Ausência em um snapshot significa apenas ‘não localizado nas fontes e datas consultadas’."
    )

with case_tab:
    context = read_context(st.session_state)
    if context.is_empty:
        st.info("Não há caso compatível selecionado. A metodologia geral continua disponível.")
    elif context.object_type is ObjectType.REGULATORY_CASE and context.regulatory_case_id:
        try:
            _, results, assessment = cached_assessment(
                str(DATABASE), database_revision(), context.regulatory_case_id
            )
        except KeyError:
            st.warning("O caso selecionado não está disponível no snapshot atual.")
        else:
            st.metric("Resultado", assessment.classification.value, border=True)
            st.dataframe(
                pd.DataFrame(
                    [
                        {
                            "Regra": item.rule_id,
                            "Estado": item.state.value,
                            "Impacto": item.severity.value,
                            "Explicação": item.explanation,
                        }
                        for item in results
                    ]
                ),
                hide_index=True,
            )
    elif context.object_type is ObjectType.SYNTHETIC_CASE:
        case = cached_operational_case("demo", str(context.object_id), database_revision())
        st.warning(
            "DEMONSTRAÇÃO SINTÉTICA — nenhuma consulta ao banco real.", icon=":material/science:"
        )
        classification = str(case.get("classification", "inconclusive"))
        st.write(
            f"Cenário: {case['company_name']} · resultado: "
            f"{CLASS_LABELS.get(classification, classification)}"
        )
        st.write(str(case.get("main_reason") or "Aplicação demonstrativa das regras."))
    elif context.object_type is ObjectType.EXTERNAL_CANDIDATE:
        case = cached_operational_case("radar", str(context.candidate_id), database_revision())
        st.write(f"Candidato externo: {case['company_name']}")
        st.info(
            "Aplicam-se as regras de identidade, territorialidade, fontes independentes, temporalidade e completude. O sinal externo não é tratado como caso regulatório."
        )
        st.write(
            f"Limitações: {'; '.join(map(str, case.get('missing_data', []))) or 'registradas nas evidências do caso'}"
        )
    else:
        st.info("Não há caso compatível selecionado. A metodologia geral continua disponível.")
