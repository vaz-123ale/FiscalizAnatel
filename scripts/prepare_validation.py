"""Congela o protocolo e produz amostras cegas sem observar decisões humanas."""

from __future__ import annotations

import hashlib
import json
import subprocess
from datetime import UTC, datetime
from pathlib import Path

import duckdb
import pandas as pd

from fiscalizanatel.processing.object_classifier import (
    NEGATIVE,
    POSITIVE,
    VERSION,
    classify_object,
)
from fiscalizanatel.validation import stratified_sample

ROOT = Path(__file__).resolve().parents[1]
DATABASE = ROOT / "data/fiscalizanatel.duckdb"
OUTPUT = ROOT / "data/validation"
SEED = 20260824
RUBRIC = [
    "identity",
    "cnpj",
    "source",
    "date",
    "authorization",
    "territory",
    "temporality",
    "evidence",
    "limitations",
    "hypotheses",
    "next_action",
    "provenance",
    "review",
    "report",
]


def sha256(path: Path) -> str:
    digest = hashlib.sha256()
    with path.open("rb") as source:
        for chunk in iter(lambda: source.read(1024 * 1024), b""):
            digest.update(chunk)
    return digest.hexdigest()


def code_state() -> str:
    digest = hashlib.sha256()
    paths = sorted((ROOT / "src").rglob("*.py")) + sorted((ROOT / "app").rglob("*.py"))
    for path in paths:
        digest.update(str(path.relative_to(ROOT)).encode())
        digest.update(path.read_bytes())
    return digest.hexdigest()


def compras_sample() -> dict[str, object]:
    purchase = next((ROOT / "data/raw/compras_gov").glob("*FT_PNCP_COMPRA-*.csv"))
    raw = pd.read_csv(purchase, dtype=str, encoding="utf-8")
    decisions = []
    for index, row in raw.iterrows():
        text = str(row.get("objeto_compra") or "")
        result = classify_object(text, "objeto_compra")
        decisions.append(
            {
                "source_row": index + 2,
                "object": text,
                "excerpt": result.excerpt,
                "automatic_decision": result.result,
            }
        )
    frame = pd.DataFrame(decisions)
    sample = stratified_sample(
        frame,
        {"pertinent": 50, "ambiguous": 50, "not_pertinent": 100},
        seed=SEED,
    )
    sample.insert(0, "review_id", [f"CG-{index:04d}" for index in range(1, len(sample) + 1)])
    key = sample[["review_id", "source_row", "automatic_decision"]]
    blind = sample[["review_id", "object", "excerpt"]].copy()
    for reviewer in (1, 2):
        blind[f"reviewer_{reviewer}_decision"] = ""
        blind[f"reviewer_{reviewer}_justification"] = ""
        blind[f"reviewer_{reviewer}_confidence"] = ""
        blind[f"reviewer_{reviewer}_doubt"] = ""
    blind["adjudicated_decision"] = ""
    blind["adjudication_reason"] = ""
    blind.to_csv(OUTPUT / "compras_gov_blind_review.csv", index=False, encoding="utf-8-sig")
    key.to_csv(OUTPUT / "compras_gov_blind_key.csv", index=False, encoding="utf-8-sig")
    return {
        "universe": len(frame),
        "sample": len(sample),
        "class_universe": frame["automatic_decision"].value_counts().to_dict(),
        "class_sample": sample["automatic_decision"].value_counts().to_dict(),
        "source_file": str(purchase.relative_to(ROOT)),
        "source_sha256": sha256(purchase),
    }


def postes_sample() -> dict[str, object]:
    with duckdb.connect(str(DATABASE), read_only=True) as connection:
        frame = connection.execute(
            "SELECT occupant_cnpj_normalized cnpj, any_value(occupant_legal_name) legal_name, "
            "any_value(holder_legal_name) holder, min(reference_year) first_year, "
            "max(reference_year) last_year, count(*) record_count, "
            "bool_or(compras_gov_match) other_source, "
            "bool_or(temporal_validity='historical_reference') historical_reference "
            "FROM pole_contract WHERE is_synthetic=false AND identity_status='not_located' "
            "AND occupant_cnpj_normalized IS NOT NULL GROUP BY occupant_cnpj_normalized"
        ).df()
    frame["cnpj_root"] = frame["cnpj"].str[:8]
    frame["registration_quality"] = (
        frame["cnpj"].str.fullmatch(r"\d{14}").map({True: "format_valid", False: "inconsistent"})
    )
    # Ordenação por estratos seguida de amostragem fixa evita escolha por gravidade aparente.
    frame = frame.sort_values(
        ["other_source", "historical_reference", "record_count", "holder", "cnpj"],
        ascending=[False, False, False, True, True],
    )
    sample = (
        frame.groupby("holder", group_keys=False).sample(n=1, random_state=SEED)
        if len(frame)
        else frame
    )
    remaining = frame.drop(sample.index, errors="ignore")
    needed = max(0, min(100, len(frame)) - len(sample))
    if needed:
        sample = pd.concat(
            [sample, remaining.sample(n=needed, random_state=SEED)], ignore_index=True
        )
    sample = sample.head(100).reset_index(drop=True)
    sample.insert(0, "review_id", [f"PT-{index:03d}" for index in range(1, len(sample) + 1)])
    for column in (
        "facts",
        "sources_consulted",
        "source_dates",
        "review_decision",
        "justification",
        "limitations_review",
        "next_action_review",
    ):
        sample[column] = ""
    sample["review_decision"] = "requires_official_additional_query"
    sample["limitations_review"] = (
        "Autorização não localizada no snapshot SCM consultado; não implica irregularidade."
    )
    sample.to_csv(OUTPUT / "postes_sample_100.csv", index=False, encoding="utf-8-sig")
    return {"universe": len(frame), "sample": len(sample), "holders": sample["holder"].nunique()}


def time_study() -> int:
    with duckdb.connect(str(DATABASE), read_only=True) as connection:
        frame = connection.execute(
            "SELECT candidate_id, canonical_name, canonical_cnpj, identity_status, "
            "evidence_strength, next_action FROM candidate_entity "
            "WHERE real_or_demo='real' ORDER BY candidate_id"
        ).df()
    sample = frame.groupby("identity_status", group_keys=False).sample(n=1, random_state=SEED)
    remaining = frame.drop(sample.index, errors="ignore")
    sample = pd.concat(
        [sample, remaining.sample(n=min(20 - len(sample), len(remaining)), random_state=SEED)],
        ignore_index=True,
    ).head(20)
    sample.insert(0, "study_id", [f"TIME-{index:03d}" for index in range(1, len(sample) + 1)])
    for method in ("manual", "fiscalizanatel"):
        for field in (
            "seconds",
            "actions",
            "sources_consulted",
            "fields_completed",
            "evidence_found",
            "gaps_identified",
            "errors",
            "rework",
        ):
            sample[f"{method}_{field}"] = ""
        for item in RUBRIC:
            sample[f"{method}_completeness_{item}"] = ""
    sample["reviewer"] = ""
    sample["measured_at"] = ""
    sample.to_csv(OUTPUT / "time_study_paired.csv", index=False, encoding="utf-8-sig")
    return len(sample)


def main() -> None:
    OUTPUT.mkdir(parents=True, exist_ok=True)
    compras = compras_sample()
    postes = postes_sample()
    time_cases = time_study()
    manifest = {
        "experiment_id": "validation-competitive-2026-08-24",
        "frozen_at_utc": datetime.now(UTC).isoformat(),
        "status": "protocol_frozen_before_human_review",
        "code_state_sha256": code_state(),
        "git_head": subprocess.run(
            ["git", "rev-parse", "HEAD"], capture_output=True, text=True
        ).stdout.strip()
        or None,
        "database_sha256": sha256(DATABASE),
        "classifier_version": VERSION,
        "positive_terms": list(POSITIVE),
        "negative_terms": list(NEGATIVE),
        "sampling_seed": SEED,
        "target_window_days": 60,
        "collected_window_days": 1,
        "collected_period": {"start": "2026-01-26", "end": "2026-01-26"},
        "compras_gov": compras,
        "postes": postes,
        "time_study_cases": time_cases,
        "human_review_status": "pending",
        "second_reviewer_status": "pending",
    }
    (OUTPUT / "experiment_manifest.json").write_text(
        json.dumps(manifest, ensure_ascii=False, indent=2), encoding="utf-8"
    )
    metrics = {
        "generated_at": datetime.now(UTC).isoformat(),
        "status": "awaiting_blind_human_review_and_paired_timing",
        "measured": {"compras_universe": compras, "postes_universe": postes},
        "classifier_metrics": None,
        "inter_reviewer_agreement": None,
        "time_study_metrics": None,
        "completeness_metrics": None,
        "limitations": [
            "Somente um dia do Compras.gov está coletado; a meta pré-registrada é 60 dias.",
            "Decisões cegas dos revisores ainda não foram preenchidas.",
            "Tempos manuais devem ser cronometrados por pessoa, sem automação artificial.",
        ],
    }
    (OUTPUT / "validation_metrics.json").write_text(
        json.dumps(metrics, ensure_ascii=False, indent=2), encoding="utf-8"
    )
    print(json.dumps(manifest, ensure_ascii=False, indent=2))


if __name__ == "__main__":
    main()
