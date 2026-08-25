"""Pontuação transparente usada exclusivamente para ordenar a fila."""

import json
from dataclasses import dataclass
from pathlib import Path


@dataclass(frozen=True, slots=True)
class PriorityComponent:
    code: str
    label: str
    points: int
    maximum: int
    evidence: str
    justification: str
    limitation: str


@dataclass(frozen=True, slots=True)
class PriorityResult:
    score: int
    band: str
    version: str
    contributions: tuple[PriorityComponent, ...]


def _component(code: str, label: str, points: int, maximum: int, reason: str) -> PriorityComponent:
    return PriorityComponent(
        code,
        label,
        max(0, min(int(points), maximum)),
        maximum,
        "Contexto e resultados das regras do caso",
        reason,
        "Ordena o trabalho; não estima culpa nem probabilidade de infração.",
    )


def calculate_priority(
    classification: str,
    *,
    human_review_required: bool,
    critical_missing_count: int,
    conflict_count: int,
    stale_evidence: bool,
    config_path: Path,
) -> PriorityResult:
    config = json.loads(config_path.read_text(encoding="utf-8"))
    factors = config["factors"]
    components = (
        _component(
            "triage_result",
            "Relevância para revisão",
            factors[classification],
            45,
            "Peso do resultado automático na ordenação operacional.",
        ),
        _component(
            "human_review",
            "Revisão humana necessária",
            factors["human_review_required"] if human_review_required else 0,
            15,
            "O motor indicou necessidade de análise humana.",
        ),
        _component(
            "critical_gaps",
            "Lacunas críticas",
            factors["critical_missing_data_each"] * max(0, critical_missing_count),
            20,
            f"{max(0, critical_missing_count)} lacuna(s) relevante(s) registrada(s).",
        ),
        _component(
            "identity_conflicts",
            "Conflitos encontrados",
            factors["conflict_each"] * max(0, conflict_count),
            12,
            f"{max(0, conflict_count)} conflito(s) explícito(s).",
        ),
        _component(
            "freshness",
            "Atualidade das evidências",
            factors["stale_evidence"] if stale_evidence else 0,
            8,
            "Há evidência defasada." if stale_evidence else "Evidências atuais.",
        ),
    )
    score = min(100, sum(item.points for item in components))
    bands = config["bands"]
    if score >= bands["high"]:
        band = "high"
    elif score >= bands["medium"]:
        band = "medium"
    else:
        band = "routine"
    return PriorityResult(score, band, config["version"], components)


def priority_components(value: object) -> tuple[PriorityComponent, ...]:
    """Valida o contrato; a interface pode tratar falhas sem traceback."""
    if value is None:
        return ()
    if not isinstance(value, tuple) or not all(
        isinstance(item, PriorityComponent) for item in value
    ):
        raise TypeError("Composição da prioridade fora do contrato canônico.")
    return value


def calculate_final_priority(
    base: PriorityResult,
    *,
    independent_source_count: int = 0,
    identity_ambiguous: bool = False,
    territory_unconfirmed: bool = False,
    single_source: bool = False,
    third_party_resource: bool = False,
    source_unavailable: bool = False,
    material_temporal_change: bool = False,
    actionable: bool = False,
    synthetic: bool = False,
) -> PriorityResult:
    """Reordena a fila sem alterar a classe e explicita aumentos e redutores."""
    additions = (
        _component(
            "independent_sources",
            "Fontes independentes",
            8 if independent_source_count >= 2 else 0,
            8,
            f"{independent_source_count} fonte(s) independente(s).",
        ),
        _component(
            "temporal_change",
            "Mudança temporal material",
            10 if material_temporal_change else 0,
            10,
            "Comparação válida entre snapshots.",
        ),
        _component(
            "actionability",
            "Providência mapeada",
            5 if actionable else 0,
            5,
            "Há próxima ação verificável.",
        ),
    )
    reductions = sum(
        (
            12 if identity_ambiguous else 0,
            8 if territory_unconfirmed else 0,
            8 if single_source else 0,
            6 if third_party_resource else 0,
            10 if source_unavailable else 0,
        )
    )
    score = max(0, min(100, base.score + sum(item.points for item in additions) - reductions))
    if synthetic:
        score = min(score, 25)
    band = "high" if score >= 60 else "medium" if score >= 30 else "routine"
    reducer = _component(
        "uncertainty_reducers",
        "Redutores de incerteza",
        0,
        reductions,
        f"Redução total aplicada: {reductions} ponto(s).",
    )
    return PriorityResult(
        score, band, f"{base.version}+final-1", (*base.contributions, *additions, reducer)
    )
