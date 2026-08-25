"""Formulário interno de observação cidadã assistida."""
# ruff: noqa: E501

from __future__ import annotations

import json
import uuid
from datetime import date
from pathlib import Path

import streamlit as st

from fiscalizanatel.citizen.service import OBSERVATION_TYPES, CitizenObservationService
from fiscalizanatel.citizen.validation import ValidationError

ROOT = Path(__file__).resolve().parents[2]
SERVICE = CitizenObservationService(ROOT / "data/citizen_observations.sqlite3")
st.title("Registrar observação")
st.caption("Ambiente interno de demonstração e pesquisa · não exposto automaticamente à internet")
st.info(
    "Registre somente informações objetivas sobre a oferta ou o serviço. Não inclua nome, CPF, endereço residencial, dados bancários, senhas ou informações de terceiros. O registro será utilizado exclusivamente para triagem e pesquisa regulatória. Ele não constitui denúncia oficial, prova de irregularidade ou decisão da Anatel."
)
st.session_state.setdefault("citizen_submissions", 0)
st.session_state.setdefault("citizen_token", str(uuid.uuid4()))
with st.form("citizen_observation"):
    left, right = st.columns(2)
    municipality = left.selectbox(
        "Município *", ["3303500 · Nova Iguaçu", "3304557 · Rio de Janeiro"]
    )
    brand = right.text_input("Nome comercial apresentado *", max_chars=160)
    observation_type = left.selectbox("Tipo de observação *", sorted(OBSERVATION_TYPES))
    observation_date = right.date_input("Data aproximada *", max_value=date.today())
    description = st.text_area(
        "Descrição factual *", max_chars=500, help="Não inclua dados pessoais ou acusações."
    )
    with st.expander("Dados opcionais para resolver a identidade"):
        c1, c2 = st.columns(2)
        cnpj = c1.text_input("CNPJ exibido")
        legal_name = c2.text_input("Razão social", max_chars=200)
        offer_url = c1.text_input("URL pública da oferta", max_chars=500)
        domain = c2.text_input("Domínio", max_chars=253)
        asn = c1.text_input("ASN", placeholder="AS12345")
        plan = c2.text_input("Nome do plano", max_chars=120)
        technology = c1.text_input("Tecnologia declarada", max_chars=80)
        reference_month = c2.text_input("Mês de referência", placeholder="AAAA-MM", max_chars=7)
        voluntary_ip = c1.text_input("IP público da própria conexão", type="password")
        ip_consent = c2.checkbox(
            "Autorizo a consulta técnica deste IP e sei que o valor completo não será armazenado."
        )
    good_faith = st.checkbox("Forneço estes dados de boa-fé e descrevo um fato objetivo.")
    not_proof = st.checkbox("Estou ciente de que este registro não comprova irregularidade.")
    consent = st.checkbox(
        "Consinto com o processamento dos dados voluntariamente fornecidos neste protótipo."
    )
    real_confirmation = True
    if st.session_state.get("data_mode") == "real":
        real_confirmation = st.checkbox(
            "Estou registrando uma observação interna baseada em fato real e autorizado "
            "para análise."
        )
    submitted = st.form_submit_button("Enviar para moderação", type="primary")
if submitted:
    if st.session_state.citizen_submissions >= 5:
        st.error("Limite local de 5 submissões por sessão atingido.")
    elif not real_confirmation:
        st.error("A confirmação específica do ambiente real é obrigatória.")
    else:
        try:
            result = SERVICE.submit(
                {
                    "municipality_code": municipality.split(" · ")[0],
                    "municipality_basis": "código IBGE selecionado",
                    "brand_name": brand,
                    "observation_type": observation_type,
                    "observation_date": observation_date.isoformat(),
                    "factual_description": description,
                    "cnpj": cnpj,
                    "legal_name": legal_name,
                    "offer_url": offer_url,
                    "domain": domain,
                    "asn": asn,
                    "plan_name": plan,
                    "declared_technology": technology,
                    "reference_month": reference_month,
                    "good_faith": good_faith,
                    "not_proof": not_proof,
                    "processing_consent": consent,
                },
                idempotency_token=st.session_state.citizen_token,
                is_synthetic=st.session_state.get("data_mode") == "demo",
            )
        except ValidationError as exc:
            st.error(str(exc))
        else:
            st.session_state.citizen_submissions += 1
            st.session_state.citizen_token = str(uuid.uuid4())
            if result["idempotent"]:
                st.warning("Submissão repetida reconhecida; nada foi duplicado.")
            else:
                st.success(
                    "Recebido — aguardando validação. A observação ainda não entrou no Radar."
                )
                if voluntary_ip:
                    try:
                        technical = SERVICE.enrich_voluntary_ip(
                            result["observation_id"], voluntary_ip, consent=ip_consent
                        )
                    except (ValidationError, RuntimeError) as exc:
                        st.warning(str(exc))
                    else:
                        st.success(
                            f"Consulta concluída: prefixo {technical['prefix']} · "
                            f"ASN {technical['asn'] or 'não retornado'}. IP completo descartado."
                        )
st.divider()
st.subheader("Enriquecimento técnico voluntário")
st.warning(
    "O IP é opcional. Informe-o somente se pertencer à conexão que você está voluntariamente verificando. O valor completo será usado temporariamente e não será armazenado. Somente prefixo, ASN, fonte, data e limitações poderão ser preservados."
)
st.caption("A consulta técnica fica disponível após moderação, por ação explícita do analista.")
controlled_path = ROOT / "data/metadata/technical_controlled_query_20260824.json"
if controlled_path.exists():
    controlled = json.loads(controlled_path.read_text(encoding="utf-8"))
    with st.expander("Demonstração técnica institucional isolada · AS22548"):
        st.info(
            "Recurso público institucional do NIC.br usado apenas para demonstrar RDAP e "
            "RIPEstat. Não está associado a nenhuma observação ou consumidor."
        )
        st.write(f"Recurso: {controlled['resource']}")
        st.write(
            f"RDAP: {controlled['rdap'].get('organization')} · {controlled['rdap'].get('source')}"
        )
        st.write(f"RIPEstat: {controlled['ripestat'].get('data', {}).get('holder')}")
        announced = controlled["ripestat"].get("data", {}).get("announced")
        st.write(f"Anunciado: {'sim' if announced else 'não'}")
        st.write(f"Consulta: {controlled['rdap'].get('queried_at')}")
        st.caption(
            "Titularidade RDAP e anúncio BGP não comprovam prestador varejista nem "
            "cobertura municipal."
        )
