"""Metadados imutáveis e registro histórico das coletas."""

from __future__ import annotations

import json
import os
from collections.abc import Callable
from dataclasses import asdict, dataclass
from datetime import UTC, datetime
from pathlib import Path

from fiscalizanatel.connectors.base import ensure_parent_directory

UtcClock = Callable[[], datetime]


def utc_now() -> datetime:
    return datetime.now(UTC)


def format_utc(value: datetime) -> str:
    if value.tzinfo is None:
        raise ValueError("A data da coleta precisa conter fuso horário.")
    return value.astimezone(UTC).isoformat(timespec="seconds").replace("+00:00", "Z")


@dataclass(frozen=True, slots=True)
class DownloadRecord:
    """Uma observação de coleta; registros anteriores nunca são alterados."""

    collected_at_utc: str
    url: str
    destination: str
    size_bytes: int
    sha256: str
    http_status: int
    content_type: str | None
    etag: str | None
    last_modified: str | None
    user_agent: str

    def to_json(self) -> str:
        return json.dumps(asdict(self), ensure_ascii=False, sort_keys=True)


class DownloadRegistry:
    """Manifesto JSON Lines somente de acréscimo."""

    def __init__(self, path: Path) -> None:
        self.path = path

    def append(self, record: DownloadRecord) -> None:
        ensure_parent_directory(self.path)
        line = f"{record.to_json()}\n".encode()
        with self.path.open("ab") as registry:
            registry.write(line)
            registry.flush()
            os.fsync(registry.fileno())
