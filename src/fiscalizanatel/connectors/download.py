"""Download HTTP reproduzível, sem qualquer transformação do conteúdo."""

from __future__ import annotations

import hashlib
import os
import tempfile
from pathlib import Path
from typing import Protocol

import requests
from tenacity import Retrying, retry_if_exception_type, stop_after_attempt, wait_fixed

from fiscalizanatel.connectors.base import DownloadConfig, DownloadError, ensure_parent_directory
from fiscalizanatel.connectors.metadata import (
    DownloadRecord,
    DownloadRegistry,
    UtcClock,
    format_utc,
    utc_now,
)


class HttpSession(Protocol):
    def get(self, url: str, **kwargs: object) -> requests.Response: ...


def _request(
    session: HttpSession,
    url: str,
    config: DownloadConfig,
) -> requests.Response:
    response = session.get(
        url,
        headers={"User-Agent": config.user_agent},
        timeout=config.timeout,
        stream=True,
    )
    response.raise_for_status()
    return response


def download_file(
    url: str,
    destination: Path,
    registry: DownloadRegistry,
    *,
    config: DownloadConfig | None = None,
    session: HttpSession | None = None,
    clock: UtcClock = utc_now,
) -> DownloadRecord:
    """Coleta bytes, troca o destino atomicamente e acrescenta o manifesto."""

    active_config = config or DownloadConfig()
    active_session = session or requests.Session()
    ensure_parent_directory(destination)
    temporary_path: Path | None = None

    try:
        response = Retrying(
            stop=stop_after_attempt(active_config.max_attempts),
            wait=wait_fixed(active_config.retry_wait_seconds),
            retry=retry_if_exception_type(requests.RequestException),
            reraise=True,
        )(_request, active_session, url, active_config)

        digest = hashlib.sha256()
        size_bytes = 0
        with tempfile.NamedTemporaryFile(
            mode="wb", dir=destination.parent, prefix=f".{destination.name}.", delete=False
        ) as temporary:
            temporary_path = Path(temporary.name)
            for chunk in response.iter_content(chunk_size=active_config.chunk_size_bytes):
                if not chunk:
                    continue
                temporary.write(chunk)
                digest.update(chunk)
                size_bytes += len(chunk)
            temporary.flush()
            os.fsync(temporary.fileno())

        declared_length = response.headers.get("Content-Length")
        if declared_length is not None and int(declared_length) != size_bytes:
            raise DownloadError(
                f"Conteúdo incompleto: servidor declarou {declared_length} bytes, "
                f"mas foram recebidos {size_bytes}."
            )

        os.replace(temporary_path, destination)
        temporary_path = None

        record = DownloadRecord(
            collected_at_utc=format_utc(clock()),
            url=url,
            destination=destination.as_posix(),
            size_bytes=size_bytes,
            sha256=digest.hexdigest(),
            http_status=response.status_code,
            content_type=response.headers.get("Content-Type"),
            etag=response.headers.get("ETag"),
            last_modified=response.headers.get("Last-Modified"),
            user_agent=active_config.user_agent,
        )
        registry.append(record)
        return record
    except (requests.RequestException, OSError, ValueError) as error:
        raise DownloadError(f"Falha ao coletar {url}: {error}") from error
    finally:
        if temporary_path is not None:
            temporary_path.unlink(missing_ok=True)
