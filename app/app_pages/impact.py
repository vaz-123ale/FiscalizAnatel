"""Impacto em grade, com real e sintético estritamente separados."""
# ruff: noqa: E501

import json
from pathlib import Path

import duckdb
import streamlit as st
from ui_shared import DATABASE, cached_operational_queue, database_revision

from fiscalizanatel.changes import ChangeService
from fiscalizanatel.citizen import CitizenObservationService
from fiscalizanatel.reviews.service import current_review_states

ROOT = Path(__file__).resolve().parents[2]
mode = st.session_state.get("data_mode", "real")
st.title("Impacto operacional")
st.caption("Métricas observadas e denominadores explícitos; nenhuma economia de horas é presumida.")


def metric_grid(items: list[tuple[str, object, str]]) -> None:
    for start in range(0, len(items), 4):
        for column, (label, value, help_text) in zip(
            st.columns(4, border=True), items[start : start + 4], strict=False
        ):
            column.metric(label, value, help=help_text)


if mode == "demo":
    st.warning(
        "DEMONSTRAÇÃO SINTÉTICA — métricas restritas aos quatro cenários fictícios.",
        icon=":material/science:",
    )
    queue = cached_operational_queue("demo", database_revision())
    metric_grid(
        [
            ("Cenários", len(queue), "Denominador: fixtures A–D."),
            ("Inconclusivos", int(queue["class"].eq("inconclusive").sum()), "Resultado sintético."),
            (
                "Prioridade alta",
                int(queue["priority_band"].eq("high").sum()),
                "Ordenação demonstrativa.",
            ),
            (
                "Mudanças",
                len(ChangeService(ROOT / "data/changes.sqlite3").list(synthetic=True)),
                "Eventos temporais sintéticos.",
            ),
        ]
    )
    st.stop()

st.info(
    "DADOS PÚBLICOS REAIS — fixtures excluídas de todos os indicadores.", icon=":material/verified:"
)
with duckdb.connect(str(DATABASE), read_only=True) as connection:
    values = {
        "Fontes": connection.execute(
            "SELECT count(DISTINCT source_id) FROM source_snapshot"
        ).fetchone()[0],
        "Snapshots": connection.execute("SELECT count(*) FROM source_snapshot").fetchone()[0],
        "Registros": connection.execute(
            "SELECT coalesce(sum(rows_accepted),0) FROM pipeline_run WHERE run_mode NOT LIKE '%fixture%'"
        ).fetchone()[0],
        "Candidatos": connection.execute(
            "SELECT count(*) FROM candidate_entity WHERE real_or_demo='real'"
        ).fetchone()[0],
        "Confirmadas": connection.execute(
            "SELECT count(*) FROM candidate_entity WHERE real_or_demo='real' AND identity_status='confirmed'"
        ).fetchone()[0],
        "Ambíguas": connection.execute(
            "SELECT count(*) FROM candidate_entity WHERE real_or_demo='real' AND identity_status='ambiguous'"
        ).fetchone()[0],
        "Não resolvidas": connection.execute(
            "SELECT count(*) FROM candidate_entity WHERE real_or_demo='real' AND identity_status IN ('insufficient','not_located')"
        ).fetchone()[0],
        "Multifonte": connection.execute(
            "SELECT count(*) FROM (SELECT cnpj_normalized FROM external_observation WHERE is_synthetic=false GROUP BY 1 HAVING count(DISTINCT source_type)>=2)"
        ).fetchone()[0],
        "Órfãs": connection.execute(
            "SELECT count(*) FROM evidence_item e LEFT JOIN candidate_entity c USING(candidate_id) WHERE c.candidate_id IS NULL"
        ).fetchone()[0],
    }
reviews = current_review_states(ROOT / "data/fiscalizanatel_reviews.sqlite3")
changes = ChangeService(ROOT / "data/changes.sqlite3").list(synthetic=False)
citizen = CitizenObservationService(ROOT / "data/citizen_observations.sqlite3").metrics(
    synthetic=False
)

st.subheader("Operação")
metric_grid(
    [
        ("Fontes integradas", values["Fontes"], "Fonte: source_snapshot."),
        ("Snapshots", values["Snapshots"], "Fotografias preservadas."),
        ("Registros processados", values["Registros"], "Soma aceita em runs não fixture."),
        ("Candidatos externos", values["Candidatos"], "candidate_entity real."),
        ("Casos revisados", len(reviews), "Casos com evento humano."),
        ("Mudanças detectadas", len(changes), "Somente mudanças reais."),
        ("Observações moderadas", citizen["validated"], "Eventos reais validados."),
    ]
)
st.subheader("Qualidade")
metric_grid(
    [
        ("Identidades confirmadas", values["Confirmadas"], "Correspondência confirmada no modelo."),
        ("Ambiguidades preservadas", values["Ambíguas"], "Não convertidas em acusação."),
        ("Não resolvidas", values["Não resolvidas"], "Identidade insuficiente ou não localizada."),
        ("Evidências órfãs", values["Órfãs"], "Integridade referencial; esperado zero."),
        ("Casos multifonte", values["Multifonte"], "CNPJ em duas fontes externas independentes."),
    ]
)
st.info(
    "Falso positivo evitado ainda não é quantitativamente mensurável: falta sequência completa entre decisão automática e decisão humana divergente. JusBrasil permanece exemplo qualitativo ambíguo."
)

performance_path = ROOT / "data/metadata/performance_report.json"
if performance_path.exists():
    st.subheader("Desempenho local")
    performance = json.loads(performance_path.read_text(encoding="utf-8"))
    metric_grid(
        [
            (item["operation"], f"{item['elapsed_ms']} ms", "Medição local; não constitui SLA.")
            for item in performance.get("measurements", [])
        ]
    )
