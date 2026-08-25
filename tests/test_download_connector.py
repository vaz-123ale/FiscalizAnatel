"""Testes sem rede do conector de download auditável."""

from __future__ import annotations

import hashlib
import json
from datetime import UTC, datetime
from pathlib import Path

import pytest
import requests

from fiscalizanatel.connectors.base import DownloadConfig, DownloadError
from fiscalizanatel.connectors.download import download_file
from fiscalizanatel.connectors.metadata import DownloadRegistry


class FakeResponse:
    def __init__(
        self,
        content: bytes,
        *,
        status_code: int = 200,
        declared_length: int | None = None,
    ) -> None:
        self.content = content
        self.status_code = status_code
        self.headers = {
            "Content-Type": "application/octet-stream",
            "Content-Length": str(declared_length if declared_length is not None else len(content)),
            "ETag": '"fixture-v1"',
            "Last-Modified": "Sun, 23 Aug 2026 10:57:47 GMT",
        }

    def raise_for_status(self) -> None:
        if self.status_code >= 400:
            raise requests.HTTPError(f"HTTP {self.status_code}")

    def iter_content(self, chunk_size: int) -> list[bytes]:
        return [
            self.content[index : index + chunk_size]
            for index in range(0, len(self.content), chunk_size)
        ]


class FakeSession:
    def __init__(self, responses: list[FakeResponse]) -> None:
        self.responses = responses
        self.calls: list[dict[str, object]] = []

    def get(self, url: str, **kwargs: object) -> FakeResponse:
        self.calls.append({"url": url, **kwargs})
        return self.responses.pop(0)


class FailingSession:
    def __init__(self, error: requests.RequestException) -> None:
        self.error = error
        self.calls = 0

    def get(self, url: str, **kwargs: object) -> FakeResponse:
        self.calls += 1
        raise self.error


def fixed_clock() -> datetime:
    return datetime(2026, 8, 24, 12, 30, tzinfo=UTC)


def read_registry(path: Path) -> list[dict[str, object]]:
    return [json.loads(line) for line in path.read_text(encoding="utf-8").splitlines()]


def test_duas_coletas_identicas_preservam_arquivo_e_historico(tmp_path: Path) -> None:
    content = b"conteudo bruto sem transformacao\n"
    destination = tmp_path / "raw" / "fonte.zip"
    registry_path = tmp_path / "metadata" / "download_registry.jsonl"
    registry = DownloadRegistry(registry_path)
    session = FakeSession([FakeResponse(content), FakeResponse(content)])
    config = DownloadConfig(chunk_size_bytes=7, retry_wait_seconds=0)

    first = download_file(
        "https://dados.example/fonte.zip",
        destination,
        registry,
        config=config,
        session=session,
        clock=fixed_clock,
    )
    second = download_file(
        "https://dados.example/fonte.zip",
        destination,
        registry,
        config=config,
        session=session,
        clock=fixed_clock,
    )

    expected_hash = hashlib.sha256(content).hexdigest()
    records = read_registry(registry_path)
    assert destination.read_bytes() == content
    assert first.sha256 == second.sha256 == expected_hash
    assert [record["sha256"] for record in records] == [expected_hash, expected_hash]
    assert len(records) == 2
    assert all(call["headers"] == {"User-Agent": config.user_agent} for call in session.calls)
    assert all(call["timeout"] == config.timeout for call in session.calls)
    assert all(call["stream"] is True for call in session.calls)


def test_resposta_incompleta_nao_corrompe_destino_nem_registro(tmp_path: Path) -> None:
    destination = tmp_path / "raw" / "fonte.zip"
    destination.parent.mkdir(parents=True)
    destination.write_bytes(b"versao anterior integra")
    registry_path = tmp_path / "metadata" / "download_registry.jsonl"
    session = FakeSession([FakeResponse(b"parcial", declared_length=100)])

    with pytest.raises(DownloadError, match="Conteúdo incompleto"):
        download_file(
            "https://dados.example/fonte.zip",
            destination,
            DownloadRegistry(registry_path),
            config=DownloadConfig(retry_wait_seconds=0),
            session=session,
        )

    assert destination.read_bytes() == b"versao anterior integra"
    assert not registry_path.exists()
    assert list(destination.parent.glob(".fonte.zip.*")) == []


def test_status_transitorio_e_retentado(tmp_path: Path) -> None:
    session = FakeSession([FakeResponse(b"erro", status_code=503), FakeResponse(b"ok")])
    destination = tmp_path / "raw" / "fonte.txt"

    result = download_file(
        "https://dados.example/fonte.txt",
        destination,
        DownloadRegistry(tmp_path / "download_registry.jsonl"),
        config=DownloadConfig(max_attempts=2, retry_wait_seconds=0),
        session=session,
        clock=fixed_clock,
    )

    assert len(session.calls) == 2
    assert destination.read_bytes() == b"ok"
    assert result.http_status == 200


@pytest.mark.parametrize(
    "error", [requests.Timeout("timeout"), requests.ConnectionError("offline")]
)
def test_timeout_e_indisponibilidade_esgotam_retries_sem_arquivo(
    tmp_path: Path, error: requests.RequestException
) -> None:
    session = FailingSession(error)
    destination = tmp_path / "raw" / "fonte.zip"
    registry = tmp_path / "download_registry.jsonl"

    with pytest.raises(DownloadError, match="Falha ao coletar"):
        download_file(
            "https://dados.example/fonte.zip",
            destination,
            DownloadRegistry(registry),
            config=DownloadConfig(max_attempts=3, retry_wait_seconds=0),
            session=session,
        )

    assert session.calls == 3
    assert not destination.exists()
    assert not registry.exists()


@pytest.mark.parametrize(
    ("kwargs", "message"),
    [
        ({"connect_timeout_seconds": 0}, "Timeouts"),
        ({"read_timeout_seconds": 0}, "Timeouts"),
        ({"max_attempts": 0}, "max_attempts"),
        ({"retry_wait_seconds": -1}, "retry_wait_seconds"),
        ({"chunk_size_bytes": 0}, "chunk_size_bytes"),
        ({"user_agent": "  "}, "User-Agent"),
    ],
)
def test_configuracao_de_rede_invalida_e_rejeitada(kwargs: dict[str, object], message: str) -> None:
    with pytest.raises(ValueError, match=message):
        DownloadConfig(**kwargs)  # type: ignore[arg-type]
