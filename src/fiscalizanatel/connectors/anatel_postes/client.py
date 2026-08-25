"""Download conservador, atômico e reproduzível da listagem pública da Anatel."""

from __future__ import annotations

import hashlib
import os
import time
from dataclasses import dataclass
from pathlib import Path

import requests

from fiscalizanatel.connectors.anatel_postes.exceptions import PostesDownloadError
from fiscalizanatel.connectors.base import DEFAULT_USER_AGENT

SOURCE_PAGE = (
    "https://www.gov.br/anatel/pt-br/dados/infraestrutura/"
    "coleta-de-dados-contratos-de-uso-de-postes"
)
PUBLIC_LISTING_URL = (
    "https://sistemas.anatel.gov.br/anexar-api/publico/anexos/download/"
    "70fe7a0fb838f42f40f89171d49b605c"
)
FILENAME = "Tabela_Contratos_Atualizacao_SCM.xlsx"
SCHEMA_VERSION = "anatel-postes-known-records-2026.1"


@dataclass(frozen=True, slots=True)
class DownloadResult:
    path: Path
    url: str
    size: int
    sha256: str
    from_cache: bool
    duration_seconds: float


def hash_file(path: Path) -> str:
    digest = hashlib.sha256()
    with path.open("rb") as source:
        for block in iter(lambda: source.read(1024 * 1024), b""):
            digest.update(block)
    return digest.hexdigest()


class AnatelPostesClient:
    def __init__(
        self,
        raw_dir: Path,
        *,
        timeout: tuple[float, float] = (15, 90),
        attempts: int = 3,
        max_bytes: int = 25_000_000,
        session: requests.Session | None = None,
    ) -> None:
        self.raw_dir = raw_dir
        self.timeout = timeout
        self.attempts = attempts
        self.max_bytes = max_bytes
        self.session = session or requests.Session()

    def download(self, *, force: bool = False) -> DownloadResult:
        target = self.raw_dir / FILENAME
        if target.exists() and target.stat().st_size and not force:
            return DownloadResult(
                target, PUBLIC_LISTING_URL, target.stat().st_size, hash_file(target), True, 0.0
            )
        self.raw_dir.mkdir(parents=True, exist_ok=True)
        partial = target.with_suffix(".xlsx.part")
        for attempt in range(self.attempts):
            started = time.monotonic()
            try:
                with self.session.get(
                    PUBLIC_LISTING_URL,
                    headers={
                        "User-Agent": DEFAULT_USER_AGENT,
                        "Accept": (
                            "application/vnd.openxmlformats-officedocument.spreadsheetml.sheet"
                        ),
                    },
                    timeout=self.timeout,
                    stream=True,
                ) as response:
                    response.raise_for_status()
                    size = 0
                    digest = hashlib.sha256()
                    with partial.open("wb") as output:
                        for block in response.iter_content(65_536):
                            if not block:
                                continue
                            size += len(block)
                            if size > self.max_bytes:
                                raise PostesDownloadError("Arquivo excede o limite de segurança.")
                            digest.update(block)
                            output.write(block)
                    if size < 4 or partial.read_bytes()[:4] != b"PK\x03\x04":
                        raise PostesDownloadError("Resposta não é um XLSX válido.")
                    os.replace(partial, target)
                    return DownloadResult(
                        target,
                        PUBLIC_LISTING_URL,
                        size,
                        digest.hexdigest(),
                        False,
                        time.monotonic() - started,
                    )
            except (requests.RequestException, OSError, PostesDownloadError) as error:
                partial.unlink(missing_ok=True)
                if attempt + 1 == self.attempts:
                    raise PostesDownloadError("Falha no download público da Anatel.") from error
                time.sleep(2**attempt)
        raise PostesDownloadError("Download não concluído.")
