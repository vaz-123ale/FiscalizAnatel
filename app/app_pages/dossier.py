"""Dossiê explicável e revisável para casos reais ou demonstrativos."""

from dataclasses import asdict

import pandas as pd
import streamlit as st
from ui_shared import (
    REVIEWS_DATABASE,
    cached_operational_case,
    cached_operational_queue,
    database_revision,
)

from fiscalizanatel.priority.engine import priority_components
from fiscalizanatel.reports.dossier import render_dossier_html
from fiscalizanatel.reviews.service import append_review_event, review_history
from fiscalizanatel.ui.presentation import (
    CLASS_LABELS,
    PRIORITY_LABELS,
    REVIEW_LABELS,
    RULE_LABELS,
    SEVERITY_LABELS,
    STATE_LABELS,
    confidence_label,
    translate_missing,
)

ACTIONS = {
    "Confirmar identidade": ("confirm_identity", "under_review"),
    "Rejeitar vínculo": ("reject_link", "under_review"),
    "Marcar identidade ambígua": ("mark_ambiguous", "awaiting_information"),
    "Iniciar análise": ("reopen", "under_review"),
    "Solicitar informação": ("request_information", "awaiting_information"),
    "Confirmar triagem": ("confirm_triage", "closed"),
    "Alterar triagem": ("change_result", "under_review"),
    "Encaminhar para regularização": ("send_regularization", "regularization"),
    "Encaminhar para verificação": ("send_verification", "verification"),
    "Marcar possível falso positivo": ("false_positive", "under_review"),
    "Arquivar caso": ("archive", "archived"),
    "Reabrir caso": ("reopen", "under_review"),
}

st.title("Dossiê do caso")
case_id = st.session_state.get("selected_case_id")
if not case_id:
    st.info("Selecione um caso na fila ou na busca para abrir o dossiê.")
    if st.button("Voltar para a fila", type="primary"):
        st.switch_page("app_pages/queue.py")
    st.stop()

mode = st.session_state.get("selected_case_mode", st.session_state.get("data_mode", "demo"))
try:
    case = cached_operational_case(mode, str(case_id), database_revision())
except (KeyError, ValueError, TypeError):
    st.error("Não foi possível carregar o caso. Código: DOS-CASE-001.")
    st.stop()
history_frames = [
    review_history(REVIEWS_DATABASE, str(candidate_id))
    for candidate_id in case.get("related_candidate_ids", [case_id])
]
history = (
    pd.concat([frame for frame in history_frames if not frame.empty], ignore_index=True)
    if any(not frame.empty for frame in history_frames)
    else pd.DataFrame()
)
if not history.empty:
    history = history.sort_values("created_at_utc", ascending=False).reset_index(drop=True)
current_status = "pending_review" if history.empty else str(history.iloc[0]["new_status"])
is_citizen = str(case.get("source_type", "")).startswith("citizen_assisted")

if case.get("external_source"):
    source_banner = (
        "OBSERVAÇÃO ASSISTIDA ENCAMINHADA POR REVISÃO HUMANA"
        if is_citizen
        else "DESCOBERTO EM DADOS ABERTOS DO COMPRAS.GOV.BR"
        if case.get("source_type") == "compras_gov_open_data"
        else "DESCOBERTO EM REGISTRO PÚBLICO DE INFRAESTRUTURA DA ANATEL"
        if case.get("source_type") == "anatel_postes_public"
        else "DESCOBERTO POR FONTE EXTERNA"
    )
    st.info(
        f"{source_banner} · {case['external_source']} · "
        f"execução {case.get('origin_run_id', 'não informada')}",
        icon=":material/radar:",
    )
    st.warning(
        f"Próxima ação: {case['next_action']}",
        icon=":material/arrow_forward:",
    )

top_left, top_right = st.columns([5, 1])
top_left.subheader(str(case["company_name"]))
back_label = "Voltar ao Radar" if mode == "radar" else "Voltar à fila"
if top_right.button(back_label, icon=":material/arrow_back:"):
    st.switch_page("app_pages/radar.py" if mode == "radar" else "app_pages/queue.py")
nature = "Demonstração — dados sintéticos" if case["is_synthetic"] else "Dados públicos reais"
if case["is_synthetic"]:
    st.error("DEMONSTRAÇÃO · CASO TOTALMENTE SINTÉTICO", icon=":material/science:")
else:
    st.success("DADOS REAIS · SNAPSHOTS LOCAIS", icon=":material/verified:")
st.caption(
    f"CNPJ {case['cnpj']} · Local de execução: não confirmado · {case['period_start']} a "
    f"{case['period_end']} · {nature} · {REVIEW_LABELS.get(current_status, current_status)}"
)

metrics = st.columns(5, border=True)
with metrics[0]:
    st.caption("Resultado")
    st.subheader(CLASS_LABELS.get(str(case["classification"]), "Inconclusivo"))
with metrics[1]:
    st.caption("Prioridade")
    st.subheader(PRIORITY_LABELS.get(case["priority_band"], "Baixa"))
    st.write(f"{case['priority_score']}/100")
with metrics[2]:
    st.caption("Força da evidência")
    st.subheader(
        "Insuficiente"
        if case.get("evidence_strength") == "insufficient"
        else confidence_label(case["confidence"]).split(" — ", 1)[0]
    )
    st.write("Dados incompletos" if case["missing_data"] else "Dados suficientes")
with metrics[3]:
    st.caption("Registros brutos relacionados")
    st.subheader(str(case.get("raw_external_records", len(case["evidences"]))))
with metrics[4]:
    st.caption("Fontes externas independentes")
    st.subheader(str(case.get("independent_source_count", 1)))
st.caption("Confiança mede completude e consistência; não é probabilidade de infração.")

view = st.segmented_control(
    "Seção",
    ["Síntese", "Evidências", "Regras", "Hipóteses", "Revisão", "Relatório"],
    default="Síntese",
)
if view == "Síntese":
    if is_citizen:
        observation = case.get("citizen_observation", {})
        st.subheader("Observação assistida")
        origin, fact = st.columns(2)
        with origin, st.container(border=True):
            st.markdown("**Origem da observação**")
            st.write(case["external_source"])
            st.write(f"Submissão: {observation.get('submitted_at', 'não informada')}")
            st.write(f"Consentimento: {observation.get('consent_version', 'não informado')}")
            st.write(f"Status: {observation.get('moderation_status', 'não informado')}")
            st.write(f"Eventos humanos: {len(case.get('citizen_moderation_events', []))}")
        with fact, st.container(border=True):
            st.markdown("**Fato informado**")
            st.write(f"Marca: {observation.get('brand_name', case['company_name'])}")
            st.write(f"Tipo: {observation.get('observation_type', 'não informado')}")
            st.write(f"Data aproximada: {observation.get('observation_date', 'não informada')}")
            st.write(f"Descrição: {observation.get('factual_description', 'não informada')}")
            st.write(
                "Município informado pelo colaborador: "
                f"{case['municipality_name']} — ainda não verificado por fonte independente."
            )
            st.write(f"CNPJ: {observation.get('cnpj_normalized') or 'não informado'}")
            st.write(f"URL: {observation.get('offer_url') or 'não informada'}")
            st.write(f"Domínio: {observation.get('domain') or 'não informado'}")
            st.write(f"Plano: {observation.get('plan_name') or 'não informado'}")
            st.write(f"Tecnologia: {observation.get('declared_technology') or 'não informada'}")
        with st.container(border=True):
            st.markdown("**Identidade**")
            st.write(case.get("identity_explanation"))
            st.write(f"Método: {case.get('identity_method', 'none')}")
            st.write(
                "Alternativas: marca semelhante, revenda, atacadista ou identidade não localizada."
            )
        with st.container(border=True):
            st.subheader("Enriquecimento técnico voluntário")
            technical = case.get("technical_results", [])
            if not technical:
                st.info("Nenhum recurso técnico foi fornecido ou consultado.")
            else:
                safe_columns = [
                    "resource_type",
                    "prefix",
                    "asn",
                    "organization",
                    "bgp_origin_asn",
                    "source",
                    "queried_at",
                    "cache_until",
                    "limitations",
                ]
                st.dataframe(pd.DataFrame(technical)[safe_columns], hide_index=True)
            st.caption(
                "Marca relatada, pessoa jurídica, titular RDAP e ASN originador são conceitos "
                "distintos. O IP completo nunca é exibido."
            )
        st.warning(
            "O relato foi fornecido por terceiro e não comprova identidade, prestação, "
            "cobertura ou irregularidade."
        )
    if case.get("external_source") and not is_citizen:
        discovery = case.get("discovery", {})
        st.subheader("Como este candidato foi descoberto")
        found, anatel, missing_card = st.columns(3)
        with found, st.container(border=True):
            st.markdown(f"**{case['external_source']} · fato observado**")
            st.write(discovery.get("object", "Objeto não informado"))
            st.caption(
                f"Referência {discovery.get('reference', 'não informada')} · "
                f"{discovery.get('observed_at', 'sem data')}"
            )
            if case.get("source_filename"):
                st.caption(
                    f"Arquivo {case['source_filename']} · linha "
                    f"{case.get('source_row_number', 'não informada')}"
                )
        with anatel, st.container(border=True):
            st.markdown("**Comparação com a Anatel**")
            st.write(case.get("regulatory_comparison", "Comparação indisponível"))
            st.caption(
                f"Identidade: {case.get('identity_status', 'não resolvida')} · "
                "vínculo automático somente por CNPJ exato."
            )
        with missing_card, st.container(border=True):
            st.markdown("**O que ainda falta verificar**")
            missing_values = [translate_missing(value) for value in case["missing_data"]]
            st.write("; ".join(missing_values) if missing_values else "Nenhuma lacuna crítica.")
            st.caption("O município da unidade compradora não comprova o local de execução.")
        if "compras_gov" in case.get("external_families", []):
            with st.container(border=True):
                st.subheader("Fonte externa 1 — Compras.gov")
                st.write(f"Órgão: {case.get('contracting_org') or 'não informado'}")
                st.write(f"Unidade: {case.get('purchasing_unit') or 'não informada'}")
                st.write(
                    "Município da unidade compradora: "
                    f"{case.get('purchasing_unit_municipality') or 'não informado'}"
                )
                st.write("Local de execução: não confirmado")
                st.caption(case.get("territorial_limitations") or "Sem limitação registrada.")
        infrastructure = case.get("infrastructure", pd.DataFrame())
        if not infrastructure.empty:
            st.subheader("Infraestrutura e cadeia de fornecimento")
            with st.container(border=True):
                st.subheader("Fonte externa 2 — Anatel/Postes")
                st.write(f"Solicitante: {case['company_name']} · CNPJ {case['cnpj']}")
                st.write(
                    f"Registros brutos: {case.get('pole_raw_count', len(infrastructure))} · "
                    f"grupos independentes: {case.get('pole_independence_group_count', 1)}"
                )
                display = infrastructure[
                    [
                        "official_record_id",
                        "anatel_process",
                        "holder_legal_name",
                        "holder_cnpj_normalized",
                        "reference_year",
                    ]
                ].rename(
                    columns={
                        "official_record_id": "Registro",
                        "anatel_process": "Processo Anatel",
                        "holder_legal_name": "Detentora",
                        "holder_cnpj_normalized": "CNPJ detentora",
                        "reference_year": "Ano processual",
                    }
                )
                st.dataframe(display, hide_index=True)
                st.write("Território dos registros de postes: não informado")
                st.write("Contrato e vigência: não informados")
                st.warning(
                    "A fonte documenta registros associados à coleta de contratos de uso de "
                    "postes, mas não informa município, vigência contratual ou ocupação física "
                    "atual. O vínculo não comprova cobertura nem prestação irregular.",
                    icon=":material/gavel:",
                )
                if st.button("Abrir grafo deste CNPJ", icon=":material/account_tree:"):
                    st.switch_page("app_pages/graph.py")
        authorization = case.get("authorization_records", pd.DataFrame())
        with st.container(border=True):
            st.subheader("Verificação regulatória — Anatel/SCM")
            st.write("Correspondência de identidade: CNPJ completo")
            st.write(f"Registros de autorização localizados: {len(authorization)}")
            st.write(
                f"Declarações de acesso localizadas: {len(case.get('declared_access_records', []))}"
            )
            st.caption(
                "Camada de verificação regulatória; não é uma terceira fonte externa de descoberta."
            )
    left, right = st.columns([3, 2])
    with left, st.container(border=True):
        st.subheader("Conclusão explicada")
        st.write(case["main_reason"])
        st.markdown("**Próxima ação**")
        st.write(case["next_action"])
        st.markdown("**Lacunas e indisponibilidades**")
        missing = [translate_missing(value) for value in case["missing_data"]]
        st.write("; ".join(missing) if missing else "Nenhuma lacuna crítica registrada.")
    with right, st.container(border=True):
        st.subheader("Composição da prioridade")
        try:
            components = priority_components(case.get("priority_contributions"))
            if components:
                table = pd.DataFrame(asdict(item) for item in components)
                st.dataframe(
                    table[["label", "points", "maximum", "justification"]],
                    hide_index=True,
                    column_config={
                        "label": "Componente",
                        "points": "Pontos",
                        "maximum": "Máximo",
                        "justification": "Justificativa",
                    },
                )
                st.caption(f"Versão {case['priority_version']} · soma limitada a 100 pontos.")
            else:
                st.info("Composição de prioridade ainda não disponível para este caso.")
        except TypeError:
            st.warning(
                "Não foi possível carregar a composição da prioridade. Os demais dados "
                "continuam disponíveis. Código: DOS-PRIORITY-001."
            )
elif view == "Evidências":
    evidence = pd.DataFrame(case["evidences"])
    if evidence.empty:
        st.info("Nenhuma evidência material disponível para este caso.")
    else:
        st.subheader("Resumo das evidências")
        with st.container(horizontal=True):
            st.metric("Registros brutos de postes", case.get("pole_raw_count", 0), border=True)
            st.metric(
                "Grupos independentes de postes",
                case.get("pole_independence_group_count", 0),
                border=True,
            )
            st.metric(
                "Fontes externas independentes",
                case.get("independent_source_count", 1),
                border=True,
            )
        strength_labels = {
            "strong": "Forte",
            "moderate": "Moderada",
            "limited": "Limitada",
            "high": "Alta",
            "medium": "Média",
            "low": "Baixa",
        }
        evidence["confidence"] = evidence["confidence"].map(
            lambda value: strength_labels.get(value, value)
        )
        summary = evidence[
            ["reference_date", "source_authority", "observed_value", "confidence"]
        ].rename(
            columns={
                "reference_date": "Data",
                "source_authority": "Fonte",
                "observed_value": "Fato observado",
                "confidence": "Força",
            }
        )
        st.dataframe(summary, hide_index=True)
        st.caption("Linha temporal compacta, ordenada pela data registrada na fonte.")
        for item in evidence.to_dict("records"):
            heading = (
                f"{item.get('reference_date', 'Sem data')} · "
                f"{item.get('observed_value', 'Evidência')}"
            )
            with st.expander(heading):
                st.write(f"**Fonte:** {item.get('source_authority', 'Não informada')}")
                freshness_labels = {"current_for_source": "Atual para a fonte"}
                st.write(f"**Confiança:** {item.get('confidence', 'Não informada')}")
                freshness = freshness_labels.get(
                    item.get("freshness_status"), item.get("freshness_status", "Não informada")
                )
                st.write(f"**Atualidade:** {freshness}")
                st.write(f"**Limitação:** {item.get('limitations', 'Não informada')}")
                digest = str(item.get("snapshot_hash") or item.get("content_hash") or "")
                short_digest = digest[:8] if digest else "não informado"
                st.caption(
                    f"ID: {item.get('evidence_id')} · coleta: {item.get('collected_at')} · "
                    f"hash: {short_digest}"
                )
                if digest:
                    with st.popover("Copiar hash completo", icon=":material/content_copy:"):
                        st.code(digest, language=None)
                if item.get("source_url"):
                    st.link_button("Abrir fonte", str(item["source_url"]))
elif view == "Regras":
    for rule in case["rules"]:
        title = f"{rule.rule_id} — {RULE_LABELS.get(rule.rule_id, 'Regra metodológica')}"
        with st.expander(f"{title} · {STATE_LABELS.get(rule.state.value, rule.state.value)}"):
            st.write(rule.explanation)
            st.write(
                f"**Impacto:** {SEVERITY_LABELS.get(rule.severity.value, rule.severity.value)}"
            )
            st.write("**Evidências:** " + (", ".join(rule.evidence_ids) or "Nenhuma"))
            translated = [translate_missing(item) for item in rule.missing_data]
            st.write("**Dados ausentes:** " + ("; ".join(translated) or "Nenhum"))
elif view == "Hipóteses":
    alternatives = case["alternatives"]
    if alternatives:
        for item in alternatives:
            with st.container(border=True):
                st.markdown(f"**Hipótese:** {item}")
                st.write(
                    "Verificação: confrontar a hipótese com nova evidência oficial ou documental."
                )
    else:
        st.info("Nenhuma hipótese alternativa específica foi registrada pelo motor.")
    st.warning("Ausência de ASN próprio, isoladamente, não é anomalia.")
elif view == "Revisão":
    st.subheader("Registrar nova decisão humana")
    with st.form("review_event_form"):
        reviewer = st.text_input("Responsável ou equipe")
        action_label = st.selectbox("Ação", ["Selecione uma ação", *ACTIONS])
        result_label = st.selectbox(
            "Resultado humano", ["Selecione o resultado da revisão", *CLASS_LABELS.values()]
        )
        justification = st.text_area("Justificativa obrigatória (mínimo de 20 caracteres)")
        confirm_archive = True
        if action_label == "Arquivar caso":
            confirm_archive = st.checkbox("Confirmo o arquivamento sem exclusão do histórico")
        submitted = st.form_submit_button("Registrar evento", type="primary")
    if submitted:
        if action_label == "Selecione uma ação":
            st.error("Selecione uma ação antes de registrar.")
        elif not confirm_archive:
            st.error("Confirme o arquivamento para continuar.")
        else:
            action, status = ACTIONS[action_label]
            reverse_classes = {label: code for code, label in CLASS_LABELS.items()}
            try:
                append_review_event(
                    REVIEWS_DATABASE,
                    str(case_id),
                    action=action,
                    new_status=status,
                    new_human_result=reverse_classes.get(result_label),
                    reviewer=reviewer,
                    justification=justification,
                )
                cached_operational_queue.clear()
                st.success("Evento registrado; o resultado automático foi preservado.")
                st.rerun()
            except ValueError as error:
                st.error(str(error))
    st.subheader("Histórico imutável")
    if not history.empty:
        display_history = history.rename(
            columns={
                "reviewer": "Responsável",
                "justification": "Justificativa",
                "created_at_utc": "Data UTC",
                "new_status": "Novo estado",
            }
        )
        st.dataframe(display_history, hide_index=True)
    else:
        st.info("Ainda não há revisão humana registrada.")
elif view == "Relatório":
    latest_human = (
        "Sem decisão humana" if history.empty else str(history.iloc[0]["new_human_result"])
    )
    with st.container(border=True):
        st.subheader("Prévia do relatório")
        st.write(f"**Caso:** {case['company_name']} — {case['municipality_name']}")
        st.write(f"**Resultado automático:** {CLASS_LABELS.get(case['classification'])}")
        st.write(f"**Decisão humana mais recente:** {latest_human}")
        st.write(f"**Evidências:** {len(case['evidences'])} · **Regras:** {len(case['rules'])}")
        st.caption("Triagem de apoio à decisão; não constitui decisão sancionatória.")
    report = render_dossier_html(case, history.to_dict("records"))
    st.download_button(
        "Baixar dossiê HTML",
        report,
        file_name=f"dossie_{case_id.replace(':', '_')}.html",
        mime="text/html",
        type="primary",
        icon=":material/download:",
    )

if case["regularization"] and st.button("Abrir jornada de regularização"):
    st.switch_page("app_pages/regularization.py")
