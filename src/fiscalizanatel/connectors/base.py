"""Primitivas compartilhadas pelos conectores de coleta HTTP."""

from __future__ import annotations

from dataclasses import dataclass
from pathlib import Path

DEFAULT_USER_AGENT = "FiscalizAnatel/0.1 (+https://github.com/fiscalizanatel; coleta-auditavel)"


class DownloadError(RuntimeError):
    """Indica falha de coleta sem deixar um arquivo de destino parcial."""


@dataclass(frozen=True, slots=True)
class DownloadConfig:
    """Parâmetros de rede comuns a todas as fontes."""

    connect_timeout_seconds: float = 10.0
    read_timeout_seconds: float = 120.0
    max_attempts: int = 3
    retry_wait_seconds: float = 1.0
    chunk_size_bytes: int = 1024 * 1024
    user_agent: str = DEFAULT_USER_AGENT

    def __post_init__(self) -> None:
        if self.connect_timeout_seconds <= 0 or self.read_timeout_seconds <= 0:
            raise ValueError("Timeouts devem ser positivos.")
        if self.max_attempts < 1:
            raise ValueError("max_attempts deve ser pelo menos 1.")
        if self.retry_wait_seconds < 0:
            raise ValueError("retry_wait_seconds não pode ser negativo.")
        if self.chunk_size_bytes < 1:
            raise ValueError("chunk_size_bytes deve ser pelo menos 1.")
        if not self.user_agent.strip():
            raise ValueError("User-Agent identificável é obrigatório.")

    @property
    def timeout(self) -> tuple[float, float]:
        return (self.connect_timeout_seconds, self.read_timeout_seconds)


def ensure_parent_directory(path: Path) -> None:
    """Cria somente a árvore necessária para o arquivo de destino."""

    path.parent.mkdir(parents=True, exist_ok=True)
