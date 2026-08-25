"""Download streaming, atômico e auditável de arquivos do Compras.gov.br."""

from __future__ import annotations

import hashlib
import os
import time
from dataclasses import dataclass
from pathlib import Path

import requests

from fiscalizanatel.connectors.base import DEFAULT_USER_AGENT
from fiscalizanatel.connectors.compras_gov.exceptions import (
    ComprasGovError,
    DownloadSizeError,
    IncompleteDownloadError,
)

BASE = "https://repositorio.dados.gov.br/seges/comprasgov/diario/2026/01/26"
FILES = {
    "purchases": "comprasGOV-diario-VW_FT_PNCP_COMPRA-2026-01-26.csv",
    "results": "comprasGOV-diario-VW_DM_PNCP_ITEM_RESULTADO-2026-01-26.csv",
}
SCHEMA_VERSION = "compras-gov-daily-2026.1"


@dataclass(frozen=True, slots=True)
class DownloadResult:
    path: Path
    url: str
    size: int
    sha256: str
    from_cache: bool
    duration_seconds: float
    nominal_date: str = "2026-01-26"


class ComprasGovClient:
    def __init__(
        self,
        raw_dir: Path,
        *,
        timeout: tuple[float, float] = (15, 60),
        attempts: int = 3,
        max_bytes: int = 50_000_000,
        block_size: int = 65_536,
        session: requests.Session | None = None,
    ) -> None:
        self.raw_dir = raw_dir
        self.timeout = timeout
        self.attempts = attempts
        self.max_bytes = max_bytes
        self.block_size = block_size
        self.session = session or requests.Session()

    def download(self, url: str, *, filename: str | None = None) -> DownloadResult:
        target = self.raw_dir / (filename or url.rsplit("/", 1)[-1])
        if target.exists() and target.stat().st_size:
            return DownloadResult(target, url, target.stat().st_size, _hash_file(target), True, 0.0)
        self.raw_dir.mkdir(parents=True, exist_ok=True)
        temporary = target.with_suffix(target.suffix + ".part")
        for attempt in range(self.attempts):
            started = time.monotonic()
            try:
                with self.session.get(
                    url,
                    headers={"User-Agent": DEFAULT_USER_AGENT, "Accept": "text/csv,*/*"},
                    timeout=self.timeout,
                    stream=True,
                ) as response:
                    response.raise_for_status()
                    declared = int(response.headers.get("Content-Length", 0) or 0)
                    if declared > self.max_bytes:
                        raise DownloadSizeError(
                            f"Arquivo declarado com {declared} bytes; limite {self.max_bytes}."
                        )
                    digest = hashlib.sha256()
                    size = 0
                    with temporary.open("wb") as output:
                        for block in response.iter_content(self.block_size):
                            if not block:
                                continue
                            size += len(block)
                            if size > self.max_bytes:
                                raise DownloadSizeError(
                                    "Limite máximo excedido durante o streaming."
                                )
                            digest.update(block)
                            output.write(block)
                    if declared and size != declared:
                        raise IncompleteDownloadError(
                            f"Download incompleto: esperado {declared}, recebido {size}."
                        )
                    os.replace(temporary, target)
                    return DownloadResult(
                        target,
                        url,
                        size,
                        digest.hexdigest(),
                        False,
                        time.monotonic() - started,
                    )
            except (requests.RequestException, OSError) as error:
                temporary.unlink(missing_ok=True)
                if attempt + 1 == self.attempts:
                    raise ComprasGovError("Falha no download oficial do Compras.gov.br.") from error
                time.sleep(2**attempt)
            except (DownloadSizeError, IncompleteDownloadError):
                temporary.unlink(missing_ok=True)
                raise
        raise ComprasGovError("Download não concluído.")

    def fetch_validated_pair(self) -> dict[str, DownloadResult]:
        return {
            kind: self.download(f"{BASE}/{filename}", filename=filename)
            for kind, filename in FILES.items()
        }


def _hash_file(path: Path) -> str:
    digest = hashlib.sha256()
    with path.open("rb") as source:
        for block in iter(lambda: source.read(1024 * 1024), b""):
            digest.update(block)
    return digest.hexdigest()
