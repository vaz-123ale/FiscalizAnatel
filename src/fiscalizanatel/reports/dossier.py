"""Dossiê HTML multifonte, legível e auditável."""
# ruff: noqa: E501

from datetime import UTC, datetime
from html import escape

CLASS = {
    "inconclusive": "Inconclusivo",
    "apparent_conformity": "Conformidade aparente",
    "requires_regularization": "Requer regularização",
    "high_risk_for_verification": "Alto risco para verificação",
}
STRENGTH = {
    "strong": "Forte",
    "moderate": "Moderada",
    "limited": "Limitada",
    "high": "Alta",
    "medium": "Média",
    "low": "Baixa",
}
STATE = {
    "PASS": "Atendida",
    "ALERT": "Alerta",
    "UNKNOWN": "Não avaliável",
    "CONFLICT": "Conflito",
    "NOT_APPLICABLE": "Não aplicável",
    "FAIL": "Não atendida",
}


def _short(value: object, size: int = 16) -> str:
    text = str(value or "")
    return text if len(text) <= size else f"{text[:size]}…"


def _render_citizen_dossier(case: dict[str, object]) -> str:
    observation = dict(case.get("citizen_observation", {}))
    events = list(case.get("citizen_moderation_events", []))
    technical = list(case.get("technical_results", []))
    banner = (
        "DEMONSTRAÇÃO — DADOS SINTÉTICOS" if case["is_synthetic"] else "OBSERVAÇÃO INTERNA REAL"
    )
    event_rows = (
        "".join(
            f"<tr><td>{escape(str(item.get('created_at', '')))}</td>"
            f"<td>{escape(str(item.get('action', '')))}</td>"
            f"<td>{escape(str(item.get('reviewer', '')))}</td>"
            f"<td>{escape(str(item.get('justification', '')))}</td></tr>"
            for item in events
        )
        or "<tr><td colspan='4'>Nenhum evento registrado.</td></tr>"
    )
    technical_rows = (
        "".join(
            f"<tr><td>{escape(str(item.get('resource_type', '')))}</td>"
            f"<td>{escape(str(item.get('prefix', '')))}</td>"
            f"<td>{escape(str(item.get('asn', '')))}</td>"
            f"<td>{escape(str(item.get('organization', '')))}</td>"
            f"<td>{escape(str(item.get('source', '')))}</td>"
            f"<td>{escape(str(item.get('limitations', '')))}</td></tr>"
            for item in technical
        )
        or "<tr><td colspan='6'>Nenhum recurso técnico foi fornecido ou consultado.</td></tr>"
    )
    return f"""<!doctype html><html lang='pt-BR'><head><meta charset='utf-8'><title>Observação assistida</title>
<style>body{{font:14px Arial;color:#172033;max-width:1100px;margin:24px auto}}h1,h2{{color:#062454}}.banner,.notice{{padding:12px;background:#eef3fb;border-radius:6px}}table{{width:100%;border-collapse:collapse}}th,td{{border:1px solid #d9e0ea;padding:7px;text-align:left}}</style></head><body>
<div class='banner'>{banner}</div><h1>FiscalizAnatel — Observação assistida</h1>
<h2>Origem da observação</h2><p>{escape(str(case.get("external_source", "Colaboração assistida")))}<br>Submissão: {escape(str(observation.get("submitted_at", "não informada")))}<br>Consentimento: {escape(str(observation.get("consent_version", "não informado")))}<br>Status: {escape(str(observation.get("moderation_status", "não informado")))}</p>
<h2>Fato informado</h2><p>Marca: {escape(str(observation.get("brand_name", case.get("company_name", ""))))}<br>Tipo: {escape(str(observation.get("observation_type", "")))}<br>Data aproximada: {escape(str(observation.get("observation_date", "")))}<br>Município informado: {escape(str(case.get("municipality_name", "não informado")))} — não verificado por fonte independente.<br>CNPJ: {escape(str(observation.get("cnpj_normalized") or "não informado"))}<br>URL: {escape(str(observation.get("offer_url") or "não informada"))}<br>Descrição sanitizada: {escape(str(observation.get("factual_description", "")))}</p>
<h2>Identidade</h2><p>{escape(str(case.get("identity_explanation", "Identidade não resolvida.")))}<br>Método: {escape(str(case.get("identity_method", "none")))}<br>Fontes oficiais independentes: {int(case.get("independent_source_count", 0))}<br>Próxima ação: {escape(str(case.get("next_action", "Revisão humana.")))}</p>
<h2>Histórico humano</h2><table><tr><th>Data</th><th>Ação</th><th>Revisor</th><th>Justificativa</th></tr>{event_rows}</table>
<h2>Enriquecimento técnico voluntário</h2><table><tr><th>Tipo</th><th>Prefixo</th><th>ASN</th><th>Titular RDAP</th><th>Fonte</th><th>Limitações</th></tr>{technical_rows}</table>
<p class='notice'>O relato foi fornecido por terceiro e não comprova identidade, prestação, cobertura ou irregularidade. Titular RDAP, ASN originador e prestador varejista podem ser diferentes. Nenhum IP completo integra este relatório.</p></body></html>"""


def render_dossier_html(case: dict[str, object], review_events: list[dict[str, object]]) -> str:
    if str(case.get("source_type", "")).startswith("citizen_assisted"):
        return _render_citizen_dossier(case)
    synthetic = bool(case["is_synthetic"])
    evidences = list(case["evidences"])
    families = set(case.get("external_families", []))
    expected = int(case.get("independent_source_count", len(families)))
    if families and len(families) != expected:
        raise ValueError("DOSSIER_EXTERNAL_FAMILY_COUNT_MISMATCH")
    evidence_rows = "".join(
        f"<tr><td>{escape(_short(item.get('evidence_id')))}</td>"
        f"<td>{escape(str(item.get('source_authority', '')))}</td>"
        f"<td>{escape(str(item.get('reference_date', '')))}</td>"
        f"<td>{escape(str(item.get('observed_value', '')))}</td>"
        f"<td>{escape(STRENGTH.get(str(item.get('confidence')), str(item.get('confidence', ''))))}</td>"
        f"<td>{escape(str(item.get('limitations', '')))}</td></tr>"
        for item in evidences
    )
    audit_rows = "".join(
        f"<tr><td>{escape(str(item.get('evidence_id', '')))}</td>"
        f"<td>{escape(str(item.get('snapshot_hash', '')))}</td>"
        f"<td>{escape(str(item.get('collected_at', '')))}</td></tr>"
        for item in evidences
    )
    rule_rows = "".join(
        f"<tr><td>{escape(rule.rule_id)}</td><td>{escape(STATE.get(rule.state.value, rule.state.value))}</td>"
        f"<td>{escape(rule.explanation)}</td></tr>"
        for rule in case["rules"]
    )
    reviews = (
        "".join(
            f"<li>{escape(str(event.get('created_at_utc')))} — {escape(str(event.get('action')))} — "
            f"{escape(str(event.get('justification')))}</li>"
            for event in review_events
        )
        or "<li>Nenhuma revisão humana registrada.</li>"
    )
    infrastructure = case.get("infrastructure")
    pole_rows = ""
    holders: list[str] = []
    if infrastructure is not None and not infrastructure.empty:
        holders = sorted(set(infrastructure["holder_legal_name"].astype(str)))
        pole_rows = "".join(
            f"<tr><td>{escape(str(row.get('official_record_id', '')))}</td>"
            f"<td>{escape(str(row.get('anatel_process', '')))}</td>"
            f"<td>{escape(str(row.get('holder_legal_name', '')))}</td>"
            f"<td>{escape(str(row.get('reference_year', '')))}</td>"
            "<td>Não informado</td><td>Não informada</td></tr>"
            for row in infrastructure.to_dict("records")
        )
    pole_section = ""
    if pole_rows:
        pole_section = f"""<section><h2>Fonte externa 2 — Anatel/Postes</h2>
<p><b>Famílias independentes:</b> {case.get("pole_independence_group_count", 1)} · <b>Registros brutos:</b> {case.get("pole_raw_count", len(infrastructure))}</p>
<table><thead><tr><th>Registro</th><th>Processo</th><th>Detentora</th><th>Ano processual</th><th>Território</th><th>Vigência</th></tr></thead><tbody>{pole_rows}</tbody></table>
<p class='notice'>A fonte documenta registros associados à coleta de contratos de uso de postes, mas não informa município, vigência contratual ou ocupação física atual. O vínculo não comprova cobertura nem prestação irregular.</p></section>"""
    links = ["Pessoa jurídica → fornecedora em contratação Compras.gov"]
    if pole_rows:
        links.append("Pessoa jurídica → solicitante na família de registros de postes")
        links.extend(f"Família de postes → detentora {holder}" for holder in holders)
    links.append("Pessoa jurídica → localizada no snapshot SCM por CNPJ completo")
    watermark = "DEMONSTRAÇÃO COM DADOS SINTÉTICOS" if synthetic else "DADOS PÚBLICOS REAIS"
    return f"""<!doctype html><html lang='pt-BR'><head><meta charset='utf-8'><meta name='viewport' content='width=device-width,initial-scale=1'><title>Dossiê {escape(str(case["case_id"]))}</title>
<style>@page{{size:A4 landscape;margin:14mm}}*{{box-sizing:border-box}}body{{font:14px Arial;color:#172033;max-width:1200px;margin:24px auto;line-height:1.45}}h1,h2{{color:#062454}}section{{break-inside:avoid;margin:22px 0}}.mark,.summary,.notice{{padding:12px;background:#eef3fb;border-radius:6px}}.grid{{display:grid;grid-template-columns:repeat(auto-fit,minmax(210px,1fr));gap:10px}}.card{{border:1px solid #d9e0ea;padding:10px;border-radius:6px}}table{{width:100%;border-collapse:collapse;table-layout:auto}}th,td{{border:1px solid #d9e0ea;padding:7px;text-align:left;vertical-align:top;overflow-wrap:anywhere}}th{{background:#f5f7fa}}small{{color:#667085}}@media(max-width:700px){{body{{margin:10px}}table{{font-size:12px}}}}@media print{{section,table{{break-inside:avoid}}thead{{display:table-header-group}}}}</style></head><body>
<div class='mark'>{watermark}</div><h1>FiscalizAnatel — Dossiê regulatório multifonte</h1><small>Gerado em {datetime.now(UTC).isoformat()} · Caso {_short(case["case_id"], 28)}</small>
<section class='summary'><h2>Resumo executivo</h2><div class='grid'><div class='card'><b>Entidade</b><br>{escape(str(case["company_name"]))}</div><div class='card'><b>CNPJ</b><br>{escape(str(case["cnpj"]))}</div><div class='card'><b>Resultado</b><br>{escape(CLASS.get(str(case["classification"]), str(case["classification"])))}</div><div class='card'><b>Fontes externas independentes</b><br>{expected}</div><div class='card'><b>Registros brutos relacionados</b><br>{case.get("raw_external_records", len(evidences))}</div><div class='card'><b>Camada regulatória</b><br>Anatel/SCM</div></div>
<p><b>Município da unidade compradora:</b> {escape(str(case.get("purchasing_unit_municipality") or "não informado"))}<br><b>Local de execução:</b> não confirmado<br><b>Território dos registros de postes:</b> não informado</p></section>
<section><h2>Resumo das evidências</h2><p><b>Compras.gov:</b> {1 if "compras_gov" in families else 0} família · <b>Postes:</b> {case.get("pole_independence_group_count", 0)} família, {case.get("pole_raw_count", 0)} registros brutos · <b>Anatel/SCM:</b> camada de verificação.</p></section>
<section><h2>Fonte externa 1 — Compras.gov</h2><p><b>Órgão:</b> {escape(str(case.get("contracting_org") or "não informado"))}<br><b>Unidade:</b> {escape(str(case.get("purchasing_unit") or "não informada"))}<br><b>Objeto:</b> {escape(str(case.get("discovery", {}).get("object", "não informado")))}</p></section>
{pole_section}<section><h2>Verificação regulatória — Anatel/SCM</h2><p>Correspondência por CNPJ completo · autorizações localizadas: {len(case.get("authorization_records", []))} · declarações localizadas: {len(case.get("declared_access_records", []))}. Esta camada não é contada como fonte externa de descoberta.</p></section>
<section><h2>Evidências exibidas</h2><table><thead><tr><th>ID abreviado</th><th>Fonte</th><th>Referência</th><th>Fato observado</th><th>Força</th><th>Limitações</th></tr></thead><tbody>{evidence_rows}</tbody></table></section>
<section><h2>Lista de vínculos</h2><ul>{"".join(f"<li>{escape(item)}</li>" for item in links)}</ul></section>
<section><h2>Regras</h2><table><tr><th>Regra</th><th>Estado técnico</th><th>Explicação</th></tr>{rule_rows}</table></section><section><h2>Hipóteses alternativas</h2><ul>{"".join(f"<li>{escape(str(item))}</li>" for item in case["alternatives"])}</ul></section>
<section><h2>Revisão humana</h2><ul>{reviews}</ul></section><section><h2>Anexo de auditoria</h2><table><tr><th>ID completo</th><th>Hash completo</th><th>Coleta</th></tr>{audit_rows}</table></section>
<section><h2>Interpretação e limitações</h2><p>Triagem baseada nas fontes e períodos indicados. Não constitui decisão sancionatória, comprovação de clandestinidade ou conclusão jurídica definitiva. Ausência em snapshot não confirma irregularidade.</p></section></body></html>"""
