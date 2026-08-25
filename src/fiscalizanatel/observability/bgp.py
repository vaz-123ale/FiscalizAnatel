"""Observacao BGP atual e limitada pela API oficial do RouteViews.

Este modulo nunca baixa MRT e nao possui qualquer campo municipal: BGP observa
roteamento de prefixos, nao cobertura geografica de um provedor.
"""

from __future__ import annotations

import ipaddress
import time
from collections import defaultdict
from collections.abc import Callable, Iterable
from dataclasses import dataclass
from datetime import datetime
from typing import Any, Protocol
from urllib.parse import quote

import requests
from tenacity import Retrying, retry_if_exception_type, stop_after_attempt, wait_fixed

from fiscalizanatel.connectors.base import DEFAULT_USER_AGENT
from fiscalizanatel.observability.config import FeatureDisabled, ObservabilitySettings

ROUTEVIEWS_API = "https://api.routeviews.org"


class JsonSession(Protocol):
    def get(self, url: str, **kwargs: object) -> requests.Response: ...


@dataclass(frozen=True, slots=True)
class BgpObservation:
    queried_asn: int
    prefix: str
    origin_asn: int
    observed_at: datetime
    collector: str
    source_id: str


@dataclass(frozen=True, slots=True)
class BgpMetrics:
    asn: int
    announced_prefixes: int
    first_observed_at: datetime
    last_observed_at: datetime
    persistence_months: int
    origin_asn_changes: int
    collector_count: int


class RouteViewsClient:
    """Cliente de baixo volume; historico surge de snapshots locais sucessivos."""

    def __init__(
        self,
        settings: ObservabilitySettings,
        *,
        session: JsonSession | None = None,
        sleeper: Callable[[float], None] = time.sleep,
    ) -> None:
        self.settings = settings
        self.session = session or requests.Session()
        self.sleeper = sleeper

    def _get_json(self, path: str) -> Any:
        headers = {"User-Agent": DEFAULT_USER_AGENT}
        if self.settings.routeviews_api_key:
            headers["Api-Key"] = self.settings.routeviews_api_key

        def request() -> Any:
            response = self.session.get(
                f"{ROUTEVIEWS_API}{path}", headers=headers, timeout=(10.0, 30.0)
            )
            response.raise_for_status()
            return response.json()

        result = Retrying(
            stop=stop_after_attempt(3),
            wait=wait_fixed(1),
            retry=retry_if_exception_type(requests.RequestException),
            reraise=True,
        )(request)
        interval = (
            0
            if self.settings.routeviews_api_key
            else self.settings.routeviews_guest_interval_seconds
        )
        self.sleeper(interval)
        return result

    def observe_asn(self, asn: int, *, source_id: str) -> list[BgpObservation]:
        if not self.settings.routeviews_enabled:
            raise FeatureDisabled("RouteViews esta desativado por feature flag.")
        if not 1 <= asn <= 4_294_967_294:
            raise ValueError("ASN fora da faixa valida.")
        prefixes = self._get_json(f"/asn/{asn}")
        if not isinstance(prefixes, list):
            raise ValueError("Resposta inesperada do endpoint /asn.")

        observations: list[BgpObservation] = []
        limit = self.settings.routeviews_max_prefixes_per_asn
        for raw_prefix in prefixes[:limit]:
            prefix = str(ipaddress.ip_network(str(raw_prefix), strict=False))
            encoded = quote(prefix, safe=":/")
            routes = self._get_json(f"/prefix/{encoded}?strict-match=yes")
            if not isinstance(routes, list):
                raise ValueError("Resposta inesperada do endpoint /prefix.")
            for route in routes:
                for peer in route.get("reporting_peers", []):
                    observations.append(
                        BgpObservation(
                            queried_asn=asn,
                            prefix=str(ipaddress.ip_network(route["prefix"], strict=False)),
                            origin_asn=int(route["origin_asn"]),
                            observed_at=_parse_utc(peer["timestamp"]),
                            collector=str(peer["collector"]),
                            source_id=source_id,
                        )
                    )
        return observations

    def observe_asns(self, asns: Iterable[int], *, source_id: str) -> list[BgpObservation]:
        """Observa lote pequeno e recusa silenciosamente ampliar o escopo."""

        unique_asns = list(dict.fromkeys(asns))
        if len(unique_asns) > self.settings.routeviews_max_asns:
            raise ValueError(f"Lote excede o limite de {self.settings.routeviews_max_asns} ASNs.")
        observations: list[BgpObservation] = []
        for asn in unique_asns:
            observations.extend(self.observe_asn(asn, source_id=source_id))
        return observations


def _parse_utc(value: str) -> datetime:
    parsed = datetime.fromisoformat(value.replace("Z", "+00:00"))
    if parsed.tzinfo is None:
        raise ValueError("Timestamp BGP deve informar fuso horario.")
    return parsed


def summarize_bgp(observations: Iterable[BgpObservation]) -> list[BgpMetrics]:
    """Resume snapshots guardados; nao faz inferencia territorial."""

    grouped: dict[int, list[BgpObservation]] = defaultdict(list)
    for observation in observations:
        grouped[observation.queried_asn].append(observation)

    summaries: list[BgpMetrics] = []
    for asn, rows in sorted(grouped.items()):
        timestamps = [row.observed_at for row in rows]
        prefix_origins: dict[str, set[int]] = defaultdict(set)
        for row in rows:
            prefix_origins[row.prefix].add(row.origin_asn)
        summaries.append(
            BgpMetrics(
                asn=asn,
                announced_prefixes=len(prefix_origins),
                first_observed_at=min(timestamps),
                last_observed_at=max(timestamps),
                persistence_months=len({(stamp.year, stamp.month) for stamp in timestamps}),
                origin_asn_changes=sum(
                    max(0, len(origins) - 1) for origins in prefix_origins.values()
                ),
                collector_count=len({row.collector for row in rows}),
            )
        )
    return summaries
