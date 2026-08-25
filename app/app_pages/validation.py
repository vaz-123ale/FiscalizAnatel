"""Painel único de validação competitiva e evidência de impacto."""

import json
from pathlib import Path

import pandas as pd
import streamlit as st

ROOT = Path(__file__).resolve().parents[2]
DATA = ROOT / "data/validation"
DOCS = ROOT / "docs/validacao"

st.title("Validação experimental")
st.caption(
    "Resultados medidos, pendências humanas e limitações permanecem explicitamente separados."
)

manifest_path = DATA / "experiment_manifest.json"
metrics_path = DATA / "validation_metrics.json"
if not manifest_path.exists() or not metrics_path.exists():
    st.error("Artefatos experimentais ausentes. Execute `python scripts/prepare_validation.py`.")
    st.stop()

manifest = json.loads(manifest_path.read_text(encoding="utf-8"))
metrics = json.loads(metrics_path.read_text(encoding="utf-8"))
if st.session_state.get("data_mode", "real") == "demo":
    st.warning(
        "DEMONSTRAÇÃO — o protocolo é real, mas nenhuma métrica pendente "
        "é substituída por fixture.",
        icon=":material/science:",
    )
else:
    st.info(
        "PROTOCOLO CONGELADO — métricas só aparecem depois de revisão humana válida.",
        icon=":material/verified:",
    )

with st.container(horizontal=True):
    st.metric("Período coletado", "1 dia", border=True, help="26/01/2026; meta congelada: 60 dias.")
    st.metric("Objetos", manifest["compras_gov"]["universe"], border=True)
    st.metric("Amostra cega", manifest["compras_gov"]["sample"], border=True)
    st.metric("CNPJs de Postes", manifest["postes"]["sample"], border=True)
    st.metric("Casos de tempo", manifest["time_study_cases"], border=True)

protocol_tab, classifier_tab, poles_tab, presence_tab, time_tab, artifacts_tab = st.tabs(
    [
        "Protocolo",
        "Classificador",
        "Postes",
        "Presença operacional",
        "Tempo e completude",
        "Artefatos",
    ]
)
with protocol_tab:
    st.success("Congelado antes da observação dos resultados humanos.")
    st.write(
        f"Classificador `{manifest['classifier_version']}` · "
        f"semente `{manifest['sampling_seed']}` · "
        f"estado do código `{manifest['code_state_sha256'][:16]}…`"
    )
    st.warning(
        "A meta é 60 dias, mas apenas 26/01/2026 foi coletado. "
        "Não há declaração de cobertura ampliada."
    )
    st.markdown((DOCS / "protocolo_experimental.md").read_text(encoding="utf-8"))

with classifier_tab:
    distribution = pd.DataFrame(
        [
            {"Classe automática": label, "Universo": count}
            for label, count in manifest["compras_gov"]["class_universe"].items()
        ]
    )
    st.dataframe(distribution, hide_index=True)
    if metrics.get("classifier_metrics") is None:
        st.warning("PENDÊNCIA — primeira revisão cega ainda não preenchida.")
    else:
        st.json(metrics["classifier_metrics"])
    if metrics.get("inter_reviewer_agreement") is None:
        st.info("Segundo revisor pendente; concordância e kappa não foram inventados.")

with poles_tab:
    st.write(
        f"Amostra determinística de **{manifest['postes']['sample']}** entre "
        f"**{manifest['postes']['universe']}** CNPJs não localizados."
    )
    st.info("Categoria preliminar: consulta oficial adicional necessária. Não é rótulo de culpa.")
    poles = pd.read_csv(DATA / "postes_sample_100.csv", dtype=str).head(20)
    st.dataframe(
        poles[["review_id", "cnpj", "legal_name", "holder", "record_count", "review_decision"]],
        hide_index=True,
    )

with presence_tab:
    probe_path = ROOT / "data/metadata/operational_presence_probe.json"
    if probe_path.exists():
        probe = json.loads(probe_path.read_text(encoding="utf-8"))
        status = str(probe.get("status", "não executado"))
        st.metric("Porta de decisão", status, border=True)
        measured = probe.get("measured", {})
        with st.container(horizontal=True):
            st.metric("Medições", measured.get("measurements_received", 0), border=True)
            st.metric("ASNs", measured.get("unique_asns", 0), border=True)
            st.metric("Identidades exatas", measured.get("exact_identities", 0), border=True)
            st.metric("Divergências", measured.get("observed_divergences", 0), border=True)
        if probe.get("blocking_error"):
            st.error(f"Bloqueio real: {probe['blocking_error']}")
        st.warning(str(probe.get("limitation", "Limitação não registrada.")))
        st.caption(
            "RDAP/RIPEstat/IX.br não substituem observação municipal. "
            "Nenhum IP ou UUID é persistido."
        )
    else:
        st.info("Prova ainda não executada.")

with time_tab:
    if metrics.get("time_study_metrics") is None:
        st.warning(
            "PENDÊNCIA — os 20 pares devem ser cronometrados manualmente. "
            "Nenhuma economia foi estimada."
        )
    else:
        st.json(metrics["time_study_metrics"])
    st.write(
        "A rubrica distingue `present`, `justified_absence` e `unexplained_absence`; "
        "ausência justificada não recebe pontuação de presença."
    )

with artifacts_tab:
    artifacts = [
        DATA / "compras_gov_blind_review.csv",
        DATA / "postes_sample_100.csv",
        DATA / "time_study_paired.csv",
        DATA / "experiment_manifest.json",
        DATA / "validation_metrics.json",
        ROOT / "data/metadata/operational_presence_probe.json",
    ]
    for artifact in artifacts:
        st.download_button(
            f"Baixar {artifact.name}",
            artifact.read_bytes(),
            file_name=artifact.name,
            mime="text/csv" if artifact.suffix == ".csv" else "application/json",
            key=f"validation_download_{artifact.name}",
        )
    st.caption(
        "Após preencher as planilhas: `python scripts/compute_validation_metrics.py`. "
        "A chave automática não é oferecida nesta tela antes da revisão."
    )
