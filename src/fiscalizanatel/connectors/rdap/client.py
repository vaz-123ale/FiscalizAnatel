"""Consultas RDAP explícitas sem persistir o IP consultado."""
# ruff: noqa: E501

from __future__ import annotations

import hashlib
import json
from datetime import UTC, datetime, timedelta
from pathlib import Path

import requests
from requests.adapters import HTTPAdapter
from urllib3.util.retry import Retry

from fiscalizanatel.citizen.validation import validate_asn, validate_ip

SENSITIVE_KEYS = {"email", "tel", "adr", "address", "entities", "remarks", "notices"}


def sanitize_rdap(value: object) -> object:
    if isinstance(value, dict):
        return {
            key: sanitize_rdap(item)
            for key, item in value.items()
            if key.lower() not in SENSITIVE_KEYS
        }
    if isinstance(value, list):
        return [sanitize_rdap(item) for item in value]
    return value


class RDAPClient:
    def __init__(
        self, cache_dir: Path, *, timeout: float = 15, session: requests.Session | None = None
    ) -> None:
        self.cache_dir, self.timeout = Path(cache_dir), timeout
        self.cache_dir.mkdir(parents=True, exist_ok=True)
        self.session = session or requests.Session()
        self.session.headers.update(
            {
                "Accept": "application/rdap+json",
                "User-Agent": "FiscalizAnatel/0.1 pesquisa-regulatoria",
            }
        )
        self.session.mount(
            "https://",
            HTTPAdapter(
                max_retries=Retry(
                    total=2, backoff_factor=0.5, status_forcelist=[429, 500, 502, 503, 504]
                )
            ),
        )

    def lookup_asn(self, asn: str | int) -> dict:
        number = validate_asn(asn)
        return self._query(f"https://rdap.registro.br/autnum/{number}", f"asn-{number}", "asn")

    def lookup_ip(self, ip: str) -> dict:
        address = validate_ip(ip)
        # O endereço só existe nesta pilha e na requisição; não compõe chave, arquivo ou erro.
        result = self._query(f"https://rdap.org/ip/{address}", None, "ip")
        result["full_input_persisted"] = False
        return result

    def _query(self, url: str, cache_key: str | None, resource_type: str) -> dict:
        cache = self.cache_dir / f"{cache_key}.json" if cache_key else None
        if cache and cache.exists():
            payload = json.loads(cache.read_text(encoding="utf-8"))
            payload["cache"] = "hit"
            return payload
        try:
            response = self.session.get(url, timeout=self.timeout, allow_redirects=False)
            response.raise_for_status()
            raw = response.json()
        except requests.RequestException as exc:
            raise RuntimeError("Falha controlada na consulta RDAP") from exc
        sanitized = sanitize_rdap(raw)
        prefix = raw.get("handle") or raw.get("cidr0_cidrs") or raw.get("startAddress")
        result = {
            "resource_type": resource_type,
            "prefix": prefix,
            "asn": raw.get("handle") if resource_type == "asn" else None,
            "organization": raw.get("name"),
            "country": raw.get("country"),
            "source": response.url.split("/ip/")[0].split("/autnum/")[0],
            "queried_at": datetime.now(UTC).isoformat(),
            "cache": "miss",
            "cache_until": (datetime.now(UTC) + timedelta(hours=24)).isoformat(),
            "sanitized_response": sanitized,
            "sanitized_response_hash": hashlib.sha256(
                json.dumps(sanitized, sort_keys=True).encode()
            ).hexdigest(),
            "limitations": "Titularidade do recurso não prova prestador varejista, cobertura ou município.",
        }
        if cache:
            cache.write_text(json.dumps(result, ensure_ascii=False), encoding="utf-8")
        return result
