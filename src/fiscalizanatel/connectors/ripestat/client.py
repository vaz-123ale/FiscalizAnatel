"""Endpoints técnicos explícitos, com cache e falha controlada."""
# ruff: noqa: E501

from __future__ import annotations

import json
import time
from datetime import UTC, datetime, timedelta
from pathlib import Path

import requests

from fiscalizanatel.citizen.validation import validate_asn


class RIPEstatClient:
    BASE = "https://stat.ripe.net/data"

    def __init__(
        self, cache_dir: Path, *, timeout: float = 15, session: requests.Session | None = None
    ) -> None:
        self.cache_dir, self.timeout = Path(cache_dir), timeout
        self.cache_dir.mkdir(parents=True, exist_ok=True)
        self.session = session or requests.Session()
        self.session.headers.update({"User-Agent": "FiscalizAnatel/0.1 pesquisa-regulatoria"})

    def as_overview(self, asn: str | int) -> dict:
        number = validate_asn(asn)
        return self._query("as-overview", f"AS{number}")

    def routing_status(self, asn: str | int) -> dict:
        number = validate_asn(asn)
        return self._query("routing-status", f"AS{number}")

    def prefix_overview(self, prefix: str) -> dict:
        return self._query("prefix-overview", prefix)

    def _query(self, endpoint: str, resource: str) -> dict:
        safe_key = resource.replace("/", "_").replace(":", "_")
        path = self.cache_dir / f"{endpoint}-{safe_key}.json"
        if path.exists():
            result = json.loads(path.read_text(encoding="utf-8"))
            result["cache"] = "hit"
            return result
        error = None
        for attempt in range(3):
            try:
                response = self.session.get(
                    f"{self.BASE}/{endpoint}/data.json",
                    params={"resource": resource},
                    timeout=self.timeout,
                )
                response.raise_for_status()
                payload = response.json()
                break
            except requests.RequestException as exc:
                error = exc
                if attempt < 2:
                    time.sleep(0.25 * (2**attempt))
        else:
            raise RuntimeError("Falha controlada na consulta RIPEstat") from error
        result = {
            "endpoint": endpoint,
            "resource": resource,
            "data": payload.get("data", {}),
            "source": "RIPEstat Data API",
            "queried_at": datetime.now(UTC).isoformat(),
            "cache": "miss",
            "cache_until": (datetime.now(UTC) + timedelta(hours=24)).isoformat(),
            "methodology": "Consulta unitária acionada explicitamente; sem inferência territorial.",
            "limitations": "BGP indica roteamento observado, não identidade varejista nem cobertura municipal.",
        }
        path.write_text(json.dumps(result, ensure_ascii=False), encoding="utf-8")
        return result
