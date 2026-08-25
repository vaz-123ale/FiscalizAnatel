import hashlib
import http.client
import json
from pathlib import Path
from unittest.mock import Mock

import pytest
import requests

from fiscalizanatel.connectors.pncp.classifier import classify_object
from fiscalizanatel.connectors.pncp.client import PncpClient
from fiscalizanatel.connectors.pncp.exceptions import (
    PncpConnectionError,
    PncpEmptyResponseError,
    PncpInvalidContentTypeError,
    PncpSchemaDriftError,
    PncpTimeoutError,
)
from fiscalizanatel.radar.processor import normalize_cnpj

FIXTURE = Path(__file__).parent / "fixtures/pncp/contracts_page_1.json"


def response(content: bytes, status: int = 200, content_type: str = "application/json") -> Mock:
    item = Mock()
    item.content = content
    item.status_code = status
    item.headers = {"Content-Type": content_type}
    item.history = []
    return item


def test_classifier_is_explainable() -> None:
    assert classify_object("Prestação continuada de link dedicado").result == "pertinent"
    assert classify_object("Aquisição isolada de roteadores").result == "not_pertinent"
    assert classify_object("Serviços gerais de tecnologia").result == "ambiguous"


def test_cnpj_numeric_and_alphanumeric() -> None:
    assert normalize_cnpj("11.222.333/0001-81") == "11222333000181"
    assert normalize_cnpj("AA.222.333/0001-B1") == "AA2223330001B1"


def test_client_hash_cache_and_schema(tmp_path: Path) -> None:
    raw = FIXTURE.read_bytes()
    session = Mock()
    session.get.return_value = response(raw)
    client = PncpClient(tmp_path, session=session, min_interval=0)
    first = client.fetch_page({"pagina": 1})
    second = client.fetch_page({"pagina": 1})
    assert first.content_hash == hashlib.sha256(raw).hexdigest()
    assert second.from_cache and session.get.call_count == 1


@pytest.mark.parametrize(
    "raw,content_type,error",
    [
        (b"", "application/json", PncpEmptyResponseError),
        (b"<html></html>", "text/html", PncpInvalidContentTypeError),
        (json.dumps({"data": []}).encode(), "application/json", PncpSchemaDriftError),
    ],
)
def test_controlled_content_errors(
    tmp_path: Path, raw: bytes, content_type: str, error: type
) -> None:
    session = Mock()
    session.get.return_value = response(raw, content_type=content_type)
    with pytest.raises(error):
        PncpClient(tmp_path, session=session, min_interval=0).fetch_page({}, use_cache=False)


def test_timeout_preserves_cause(tmp_path: Path) -> None:
    session = Mock()
    session.get.side_effect = requests.Timeout("network timeout")
    with pytest.raises(PncpTimeoutError) as caught:
        PncpClient(tmp_path, session=session, min_interval=0, attempts=2).fetch_page(
            {}, use_cache=False
        )
    assert isinstance(caught.value.__cause__, requests.Timeout)


def test_remote_disconnected_has_specific_controlled_error(tmp_path: Path) -> None:
    session = Mock()
    disconnected = http.client.RemoteDisconnected("closed without response")
    connection_error = requests.ConnectionError("connection aborted")
    connection_error.__cause__ = disconnected
    session.get.side_effect = connection_error
    with pytest.raises(PncpConnectionError, match="encerrou a conexão"):
        PncpClient(tmp_path, session=session, min_interval=0, attempts=1).fetch_page(
            {}, use_cache=False
        )


def test_request_metadata_exposes_safe_effective_request(tmp_path: Path) -> None:
    metadata = PncpClient(
        tmp_path, attempts=1, connection_close=True, identity_encoding=True
    ).request_metadata({"dataInicial": "20260823", "dataFinal": "20260824", "pagina": 1})
    assert metadata["method"] == "GET"
    assert "dataInicial=20260823" in metadata["prepared_url"]
    assert metadata["strategy"]["connection"] == "close"
    assert "Accept-Encoding" in metadata["header_names"]
