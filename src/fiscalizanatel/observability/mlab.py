"""Plano seguro de consulta agregada ao M-Lab NDT7 no BigQuery."""

from __future__ import annotations

import json
import os
import re
import shutil
import subprocess
from collections.abc import Callable
from dataclasses import dataclass
from datetime import date
from pathlib import Path

from fiscalizanatel.observability.config import FeatureDisabled, ObservabilitySettings

MLAB_NDT7_VIEW = "measurement-lab.ndt.ndt7"
UNIFIED_DOWNLOADS_VIEW = "measurement-lab.ndt.unified_downloads"
MLAB_DISCUSS_GROUP_URL = "https://groups.google.com/a/measurementlab.net/g/discuss"
MLAB_QUICKSTART_URL = "https://measurementlab.net/data/docs/bq/quickstart/"

# Colunas agregadas permitidas na sonda geográfica (Parte 3): nunca IP, UUID,
# latitude/longitude individuais ou identificador de usuário.
ALLOWED_AGGREGATE_COLUMNS = frozenset(
    {
        "date",
        "municipality",
        "asn",
        "measurement_count",
        "distinct_days",
        "postal_code_count",
        "median_download_mbps",
        "median_min_rtt_ms",
        "median_loss_rate",
        "first_observed",
        "last_observed",
    }
)
FORBIDDEN_INDIVIDUAL_COLUMNS = frozenset(
    {"ip", "uuid", "latitude", "longitude", "user_id", "client_ip"}
)

DIAGNOSIS_STATES = (
    "no_google_credentials",
    "no_project",
    "no_quota_project",
    "bigquery_api_disabled",
    "mlab_group_access_required",
    "access_denied",
    "billing_required",
    "schema_available",
    "query_ready",
)


def build_unified_downloads_probe_query(
    *,
    days: int = 30,
    country: str = "BR",
    region: str = "Rio de Janeiro",
    cities: tuple[str, ...] = ("Rio de Janeiro", "Nova Iguaçu"),
) -> str:
    """Consulta agregada mínima (Parte 3): apenas ASN, cidade, CEP agregado e medianas.

    Nunca seleciona IP, UUID, latitude/longitude individuais nem identificador de usuário.
    """

    city_list = ", ".join(f"'{city}'" for city in cities)
    return f"""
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
FROM `{UNIFIED_DOWNLOADS_VIEW}`
WHERE date BETWEEN DATE_SUB(CURRENT_DATE(), INTERVAL {int(days)} DAY) AND CURRENT_DATE()
  AND client.Geo.countryCode = '{country}'
  AND client.Geo.Subdivision1Name = '{region}'
  AND client.Geo.city IN ({city_list})
  AND client.Network.ASNumber IS NOT NULL
GROUP BY municipality, asn
""".strip()


@dataclass(frozen=True, slots=True)
class DiagnosisStep:
    name: str
    ok: bool
    detail: str = ""


@dataclass(frozen=True, slots=True)
class DiagnosisReport:
    state: str
    billing_project: str
    steps: tuple[DiagnosisStep, ...]
    next_action: dict[str, str] | None = None
    estimated_bytes: int | None = None

    def as_dict(self) -> dict[str, object]:
        return {
            "state": self.state,
            "billing_project": self.billing_project,
            "steps": [{"name": s.name, "ok": s.ok, "detail": s.detail} for s in self.steps],
            "next_action": self.next_action,
            "estimated_bytes": self.estimated_bytes,
        }


CommandRunner = Callable[[list[str]], "subprocess.CompletedProcess[str]"]


def _default_runner(command: list[str]) -> subprocess.CompletedProcess[str]:
    return subprocess.run(  # noqa: S603
        command, capture_output=True, text=True, timeout=90, check=False
    )


def _adc_path() -> Path:
    appdata = os.environ.get("APPDATA")
    if appdata:
        return Path(appdata) / "gcloud" / "application_default_credentials.json"
    return Path.home() / ".config" / "gcloud" / "application_default_credentials.json"


def _parse_estimated_bytes(message: str) -> int | None:
    match = re.search(r"process\s+([\d,]+)\s+bytes", message)
    if not match:
        return None
    return int(match.group(1).replace(",", ""))


def diagnose_mlab_access(
    billing_project: str | None,
    *,
    runner: CommandRunner = _default_runner,
    probe_days: int = 30,
) -> DiagnosisReport:
    """Diagnostica passo a passo o acesso ao M-Lab via BigQuery (Parte 2).

    O projeto de faturamento nunca é inferido: deve ser passado explicitamente em
    ``billing_project``. Cada etapa é verificada e registrada separadamente; o
    diagnóstico para no primeiro bloqueio real encontrado, sem classificar a fonte
    como inviável — apenas relata o estado exato e a ação manual necessária.
    """

    steps: list[DiagnosisStep] = []

    gcloud_path = shutil.which("gcloud")
    bq_path = shutil.which("bq")
    steps.append(
        DiagnosisStep(
            "google_cloud_sdk_installed",
            bool(gcloud_path and bq_path),
            f"gcloud={gcloud_path or 'ausente'}; bq={bq_path or 'ausente'}",
        )
    )
    if not gcloud_path or not bq_path:
        return DiagnosisReport(
            state="no_google_credentials",
            billing_project=billing_project or "",
            steps=tuple(steps),
            next_action={
                "reason": "Google Cloud SDK não encontrado no PATH.",
                "url": "https://cloud.google.com/sdk/docs/install",
            },
        )

    auth_result = runner([gcloud_path, "auth", "list", "--format=json"])
    try:
        accounts = json.loads(auth_result.stdout or "[]")
    except json.JSONDecodeError:
        accounts = []
    active = [account for account in accounts if account.get("status") == "ACTIVE"]
    steps.append(
        DiagnosisStep(
            "gcloud_account_active",
            bool(active),
            active[0]["account"] if active else "nenhuma conta ativa",
        )
    )
    if not active:
        return DiagnosisReport(
            state="no_google_credentials",
            billing_project=billing_project or "",
            steps=tuple(steps),
            next_action={"command": "gcloud auth login --update-adc", "url": None},
        )

    adc_exists = _adc_path().exists()
    steps.append(
        DiagnosisStep("application_default_credentials", adc_exists, str(_adc_path()))
    )

    if not billing_project:
        return DiagnosisReport(
            state="no_quota_project",
            billing_project="",
            steps=tuple(steps),
            next_action={
                "reason": (
                    "Nenhum --billing-project informado; o projeto nunca é inferido "
                    "automaticamente."
                ),
                "command": (
                    "python -m fiscalizanatel.pipeline diagnose --connector mlab "
                    "--billing-project SEU_PROJETO_ID"
                ),
            },
        )

    project_result = runner(
        [gcloud_path, "projects", "describe", billing_project, "--format=json"]
    )
    project_ok = project_result.returncode == 0
    steps.append(
        DiagnosisStep(
            "project_accessible",
            project_ok,
            (project_result.stdout if project_ok else project_result.stderr)[:300],
        )
    )
    if not project_ok:
        return DiagnosisReport(
            state="no_project",
            billing_project=billing_project,
            steps=tuple(steps),
            next_action={
                "reason": f"A conta ativa não tem acesso ao projeto '{billing_project}'.",
                "command": "gcloud projects list --format=json",
            },
        )

    trivial = runner(
        [
            bq_path,
            "query",
            f"--project_id={billing_project}",
            "--dry_run",
            "--use_legacy_sql=false",
            "SELECT 1",
        ]
    )
    trivial_ok = trivial.returncode == 0
    trivial_message = (trivial.stdout or trivial.stderr or "")[:300]
    steps.append(DiagnosisStep("bigquery_api_reachable", trivial_ok, trivial_message))
    if not trivial_ok:
        lowered = trivial_message.lower()
        state = "billing_required" if "billing" in lowered else "bigquery_api_disabled"
        return DiagnosisReport(
            state=state,
            billing_project=billing_project,
            steps=tuple(steps),
            next_action={
                "command": (
                    f"gcloud services enable bigquery.googleapis.com "
                    f"--project={billing_project}"
                ),
                "url": (
                    "https://console.cloud.google.com/apis/library/"
                    f"bigquery.googleapis.com?project={billing_project}"
                ),
            },
        )

    schema_probe = runner(
        [
            bq_path,
            "show",
            f"--project_id={billing_project}",
            "--format=json",
            UNIFIED_DOWNLOADS_VIEW.replace(".", ":", 1),
        ]
    )
    schema_ok = schema_probe.returncode == 0
    schema_message = (schema_probe.stdout or schema_probe.stderr or "")[:400]
    steps.append(DiagnosisStep("schema_available", schema_ok, schema_message))
    if not schema_ok:
        lowered = schema_message.lower()
        if "access denied" in lowered and "measurement-lab" in lowered:
            return DiagnosisReport(
                state="mlab_group_access_required",
                billing_project=billing_project,
                steps=tuple(steps),
                next_action={
                    "reason": (
                        "A conta autenticada não pertence ao grupo M-Lab Discuss, "
                        "exigido pela documentação oficial para consultar measurement-lab.ndt."
                    ),
                    "url": MLAB_DISCUSS_GROUP_URL,
                    "after_joining": "gcloud config set project measurement-lab",
                },
            )
        if "billing" in lowered:
            return DiagnosisReport(
                state="billing_required",
                billing_project=billing_project,
                steps=tuple(steps),
                next_action={
                    "url": (
                        "https://console.cloud.google.com/billing/linkedaccount"
                        f"?project={billing_project}"
                    )
                },
            )
        return DiagnosisReport(
            state="access_denied",
            billing_project=billing_project,
            steps=tuple(steps),
            next_action={"reason": schema_message},
        )

    query = build_unified_downloads_probe_query(days=probe_days)
    query_probe = runner(
        [
            bq_path,
            "query",
            f"--project_id={billing_project}",
            "--dry_run",
            "--use_legacy_sql=false",
            query,
        ]
    )
    query_ok = query_probe.returncode == 0
    query_message = (query_probe.stdout or query_probe.stderr or "")[:400]
    steps.append(DiagnosisStep("query_dry_run", query_ok, query_message))
    if not query_ok:
        lowered = query_message.lower()
        if "access denied" in lowered and "measurement-lab" in lowered:
            return DiagnosisReport(
                state="mlab_group_access_required",
                billing_project=billing_project,
                steps=tuple(steps),
                next_action={
                    "url": MLAB_DISCUSS_GROUP_URL,
                    "after_joining": "gcloud config set project measurement-lab",
                },
            )
        return DiagnosisReport(
            state="access_denied",
            billing_project=billing_project,
            steps=tuple(steps),
            next_action={"reason": query_message},
        )

    return DiagnosisReport(
        state="query_ready",
        billing_project=billing_project,
        steps=tuple(steps),
        estimated_bytes=_parse_estimated_bytes(query_message),
    )


@dataclass(frozen=True, slots=True)
class MlabQueryPlan:
    sql: str
    parameters: dict[str, object]
    maximum_bytes_billed: int


def build_mlab_query(
    start_date: date,
    end_date: date,
    asns: list[int],
    settings: ObservabilitySettings,
) -> MlabQueryPlan:
    """Gera agregacao mensal sem selecionar IP ou linha individual."""

    if not settings.mlab_enabled:
        raise FeatureDisabled("M-Lab esta desativado por feature flag.")
    if end_date < start_date:
        raise ValueError("A data final deve ser igual ou posterior a inicial.")
    days = (end_date - start_date).days + 1
    if days > settings.mlab_max_days:
        raise ValueError(f"Periodo excede o limite de {settings.mlab_max_days} dias.")
    clean_asns = sorted(set(asns))
    if not clean_asns or any(asn < 1 or asn > 4_294_967_294 for asn in clean_asns):
        raise ValueError("Informe pelo menos um ASN valido.")

    sql = f"""
SELECT
  DATE_TRUNC(date, MONTH) AS reference_month,
  client.Network.ASNumber AS client_asn,
  COUNT(*) AS test_count,
  SAFE_DIVIDE(
    COUNTIF(client.Geo.CountryCode IS NOT NULL AND client.Geo.Subdivision1ISOCode IS NOT NULL),
    COUNT(*)
  ) AS geolocation_quality,
  APPROX_QUANTILES(a.MeanThroughputMbps, 100)[OFFSET(50)] AS median_throughput_mbps,
  APPROX_QUANTILES(a.MinRTT, 100)[OFFSET(50)] AS median_min_rtt_ms
FROM `{MLAB_NDT7_VIEW}`
WHERE date BETWEEN @start_date AND @end_date
  AND client.Network.ASNumber IN UNNEST(@asns)
GROUP BY reference_month, client_asn
ORDER BY reference_month, client_asn
""".strip()
    return MlabQueryPlan(
        sql=sql,
        parameters={"start_date": start_date, "end_date": end_date, "asns": clean_asns},
        maximum_bytes_billed=settings.mlab_max_bytes_billed,
    )
