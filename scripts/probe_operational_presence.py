"""Prova mínima de presença operacional agregada, sem persistir dados individuais."""

from __future__ import annotations

import argparse
import hashlib
import json
from datetime import UTC, datetime
from pathlib import Path

import pandas as pd

ROOT = Path(__file__).resolve().parents[1]
OUTPUT = ROOT / "data/metadata/operational_presence_probe.json"
ALLOWED_COLUMNS = {
    "date",
    "municipality",
    "asn",
    "measurement_count",
    "distinct_days",
    "postal_code_count",
    "median_download_mbps",
    "median_min_rtt_ms",
    "median_loss_rate",
}
FORBIDDEN = {"ip", "uuid", "latitude", "longitude", "user_id", "client_ip"}

QUERY = """
SELECT
  client.Geo.city AS municipality,
  client.Network.ASNumber AS asn,
  COUNT(*) AS measurement_count,
  COUNT(DISTINCT date) AS distinct_days,
  MIN(date) AS first_observed,
  MAX(date) AS last_observed,
  COUNT(DISTINCT client.Geo.postalCode) AS postal_code_count,
  APPROX_QUANTILES(a.MeanThroughputMbps, 100)[SAFE_ORDINAL(50)] AS median_download_mbps,
  APPROX_QUANTILES(a.MinRTT, 100)[SAFE_ORDINAL(50)] AS median_min_rtt_ms,
  APPROX_QUANTILES(a.LossRate, 100)[SAFE_ORDINAL(50)] AS median_loss_rate
FROM `measurement-lab.ndt.unified_downloads`
WHERE date BETWEEN @start_date AND @end_date
  AND client.Geo.countryCode = 'BR'
  AND client.Geo.Subdivision1Name = 'Rio de Janeiro'
  AND client.Geo.city IN ('Rio de Janeiro', 'Nova Iguaçu')
  AND client.Network.ASNumber IS NOT NULL
GROUP BY municipality, asn
""".strip()


def validate_aggregated(frame: pd.DataFrame) -> pd.DataFrame:
    lower = {column.casefold() for column in frame.columns}
    if lower & FORBIDDEN:
        raise ValueError("Campos individuais ou sensíveis são proibidos.")
    required = {"municipality", "asn", "measurement_count", "distinct_days"}
    if not required.issubset(lower):
        raise ValueError("Agregado sem campos mínimos.")
    unexpected = lower - ALLOWED_COLUMNS - {"first_observed", "last_observed"}
    if unexpected:
        raise ValueError(f"Campos não autorizados: {sorted(unexpected)}")
    result = frame.copy()
    result["asn"] = pd.to_numeric(result["asn"], errors="coerce")
    result["measurement_count"] = pd.to_numeric(result["measurement_count"], errors="coerce")
    result["distinct_days"] = pd.to_numeric(result["distinct_days"], errors="coerce")
    result["passes_exploratory_threshold"] = (
        result["asn"].between(1, 4_294_967_295)
        & result["measurement_count"].ge(5)
        & result["distinct_days"].ge(3)
        & result["municipality"].isin(["Rio de Janeiro", "Nova Iguaçu"])
    )
    return result


def file_hash(path: Path) -> str:
    return hashlib.sha256(path.read_bytes()).hexdigest()


def main() -> None:
    parser = argparse.ArgumentParser()
    parser.add_argument("--aggregated-csv", type=Path)
    args = parser.parse_args()
    payload: dict[str, object] = {
        "probe_version": "1.0.0",
        "generated_at": datetime.now(UTC).isoformat(),
        "scope": ["Rio de Janeiro", "Nova Iguaçu"],
        "target_days": 30,
        "fallback_days": 90,
        "query": QUERY,
        "privacy": {
            "aggregation": "ASN, município e período",
            "forbidden_persistence": sorted(FORBIDDEN),
            "individual_measurements_persisted": False,
        },
        "threshold": {"measurements": 5, "distinct_days": 3},
        "measured": {},
        "inferred": {},
    }
    if args.aggregated_csv:
        frame = validate_aggregated(pd.read_csv(args.aggregated_csv))
        accepted = frame[frame["passes_exploratory_threshold"]]
        payload.update(
            status="PARTIAL" if len(accepted) else "SEM_OBSERVACAO_ACIMA_DO_LIMIAR",
            access="aggregated_official_export",
            source_file=str(args.aggregated_csv),
            source_sha256=file_hash(args.aggregated_csv),
            measured={
                "aggregated_rows": len(frame),
                "unique_asns": int(frame["asn"].nunique()),
                "asns_above_threshold": int(accepted["asn"].nunique()),
            },
            limitation=(
                "A identidade ASN↔CNPJ e a comparação Anatel ainda exigem "
                "enriquecimento determinístico."
            ),
        )
    else:
        payload.update(
            status="NAO_EXECUTADA",
            access="blocked_before_query",
            blocking_error=(
                "Nenhum --aggregated-csv informado; a consulta BigQuery não foi "
                "executada nesta chamada do script."
            ),
            measured={
                "measurements_received": 0,
                "unique_asns": 0,
                "asns_above_threshold": 0,
                "exact_identities": 0,
                "anatel_matches": 0,
                "municipal_declarations": 0,
                "observed_divergences": 0,
            },
            limitation=(
                "Não houve acesso ao agregado M-Lab; nenhuma observação operacional "
                "real foi criada."
            ),
            decision=(
                "Configurar projeto de faturamento BigQuery e repetir o dry-run antes de integrar."
            ),
        )
    OUTPUT.write_text(json.dumps(payload, ensure_ascii=False, indent=2), encoding="utf-8")
    print(json.dumps(payload, ensure_ascii=False, indent=2))


if __name__ == "__main__":
    main()
