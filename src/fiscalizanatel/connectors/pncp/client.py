"""Cliente PNCP paginado, auditável e com falhas externas controladas."""

from __future__ import annotations

import hashlib
import json
import os
import time
from dataclasses import dataclass
from pathlib import Path

import requests

from fiscalizanatel.connectors.base import DEFAULT_USER_AGENT
from fiscalizanatel.connectors.pncp.exceptions import (
    PncpConnectionError,
    PncpEmptyResponseError,
    PncpHttpError,
    PncpInvalidContentTypeError,
    PncpInvalidJsonError,
    PncpRateLimitError,
    PncpSchemaDriftError,
    PncpTimeoutError,
)

BASE_URL = "https://pncp.gov.br/api/consulta/v1/contratos"
REQUIRED_PAGE_KEYS = {"data", "totalPaginas", "numeroPagina"}


@dataclass(frozen=True, slots=True)
class PncpPage:
    payload: dict
    content_hash: str
    status_code: int
    content_type: str
    elapsed_seconds: float
    from_cache: bool = False
    request_metadata: dict[str, object] | None = None


class PncpClient:
    def __init__(
        self,
        cache_dir: Path,
        *,
        timeout: tuple[float, float] = (8, 25),
        attempts: int = 3,
        min_interval: float = 0.5,
        session: requests.Session | None = None,
        connection_close: bool = False,
        identity_encoding: bool = False,
    ) -> None:
        self.cache_dir = cache_dir
        self.timeout = timeout
        self.attempts = attempts
        self.min_interval = min_interval
        self.session = session or requests.Session()
        self.connection_close = connection_close
        self.identity_encoding = identity_encoding
        self._last_call = 0.0

    def _headers(self) -> dict[str, str]:
        headers = {"Accept": "application/json", "User-Agent": DEFAULT_USER_AGENT}
        if self.connection_close:
            headers["Connection"] = "close"
        if self.identity_encoding:
            headers["Accept-Encoding"] = "identity"
        return headers

    def request_metadata(self, params: dict[str, object]) -> dict[str, object]:
        prepared = requests.Request(
            "GET", BASE_URL, params=params, headers=self._headers()
        ).prepare()
        return {
            "base_url": "https://pncp.gov.br",
            "path": "/api/consulta/v1/contratos",
            "method": "GET",
            "parameters": dict(params),
            "prepared_url": prepared.url,
            "header_names": sorted(self._headers()),
            "http_version": "negotiated by urllib3; normally HTTP/1.1",
            "allow_redirects": True,
            "timeout_seconds": list(self.timeout),
            "attempts": self.attempts,
            "minimum_interval_seconds": self.min_interval,
            "strategy": {
                "connection": "close" if self.connection_close else "session",
                "accept": "application/json",
                "accept_encoding": "identity" if self.identity_encoding else "default",
                "user_agent": DEFAULT_USER_AGENT,
            },
        }

    def fetch_page(self, params: dict[str, object], *, use_cache: bool = True) -> PncpPage:
        metadata = self.request_metadata(params)
        key = hashlib.sha256(json.dumps(params, sort_keys=True).encode()).hexdigest()
        cache = self.cache_dir / f"{key}.json"
        if use_cache and cache.exists():
            raw = cache.read_bytes()
            return PncpPage(
                self._decode(raw, "application/json"),
                hashlib.sha256(raw).hexdigest(),
                200,
                "application/json",
                0.0,
                True,
                metadata,
            )
        for attempt in range(self.attempts):
            time.sleep(max(0, self.min_interval - (time.monotonic() - self._last_call)))
            started = time.monotonic()
            try:
                response = self.session.get(
                    BASE_URL,
                    params=params,
                    headers=self._headers(),
                    timeout=self.timeout,
                    allow_redirects=True,
                )
                self._last_call = time.monotonic()
            except (requests.ReadTimeout, requests.ConnectTimeout, requests.Timeout) as error:
                if attempt + 1 < self.attempts:
                    time.sleep(2**attempt)
                    continue
                raise PncpTimeoutError("Tempo limite na consulta ao PNCP.") from error
            except requests.ConnectionError as error:
                names = _exception_chain_names(error)
                if "RemoteDisconnected" in names:
                    message = "O servidor remoto encerrou a conexão sem enviar resposta."
                elif "ProtocolError" in names:
                    message = "Falha de protocolo durante a conexão com o PNCP."
                else:
                    message = "Falha de conexão com o PNCP."
                if attempt + 1 < self.attempts:
                    time.sleep(2**attempt)
                    continue
                raise PncpConnectionError(message) from error
            if response.status_code == 429:
                if attempt + 1 == self.attempts:
                    raise PncpRateLimitError("Limite de requisições do PNCP atingido.")
                try:
                    delay = min(float(response.headers.get("Retry-After", 2**attempt)), 30)
                except ValueError:
                    delay = float(2**attempt)
                time.sleep(delay)
                continue
            if response.status_code >= 500 and attempt + 1 < self.attempts:
                time.sleep(2**attempt)
                continue
            if response.status_code >= 400:
                raise PncpHttpError(f"PNCP retornou HTTP {response.status_code}.")
            raw = response.content
            payload = self._decode(raw, response.headers.get("Content-Type", ""))
            self.cache_dir.mkdir(parents=True, exist_ok=True)
            temporary = cache.with_suffix(".tmp")
            temporary.write_bytes(raw)
            os.replace(temporary, cache)
            response_request = getattr(response, "request", None)
            return PncpPage(
                payload,
                hashlib.sha256(raw).hexdigest(),
                response.status_code,
                response.headers.get("Content-Type", ""),
                time.monotonic() - started,
                False,
                {
                    **metadata,
                    "prepared_url": getattr(response_request, "url", metadata["prepared_url"]),
                    "redirect_count": len(getattr(response, "history", [])),
                    "response_http_version": getattr(
                        getattr(response, "raw", None), "version", None
                    ),
                },
            )
        raise PncpConnectionError("Consulta PNCP não concluída.")

    @staticmethod
    def _decode(raw: bytes, content_type: str) -> dict:
        if not raw:
            raise PncpEmptyResponseError("O PNCP retornou corpo vazio.")
        if "json" not in content_type.lower():
            raise PncpInvalidContentTypeError("O PNCP não retornou JSON.")
        try:
            payload = json.loads(raw)
        except json.JSONDecodeError as error:
            raise PncpInvalidJsonError("JSON PNCP inválido.") from error
        if not isinstance(payload, dict) or not REQUIRED_PAGE_KEYS.issubset(payload):
            raise PncpSchemaDriftError("Estrutura PNCP diferente do contrato esperado.")
        if not isinstance(payload["data"], list):
            raise PncpSchemaDriftError("O campo data não é uma lista.")
        return payload


def _exception_chain_names(error: BaseException) -> set[str]:
    names: set[str] = set()
    pending: list[BaseException] = [error]
    while pending:
        current = pending.pop()
        name = type(current).__name__
        if name in names:
            continue
        names.add(name)
        for nested in (current.__cause__, current.__context__, *current.args):
            if isinstance(nested, BaseException):
                pending.append(nested)
    return names
