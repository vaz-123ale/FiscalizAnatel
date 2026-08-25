"""Contrato de experiência do CLI PNCP."""

import json
from pathlib import Path

import duckdb
import pytest

from fiscalizanatel.connectors.pncp.exceptions import PncpConnectionError
from fiscalizanatel.pipeline import __main__ as cli


def _empty_database(path: Path) -> None:
    with duckdb.connect(str(path)) as connection:
        connection.execute("CREATE TABLE legal_entity(cnpj VARCHAR, legal_name VARCHAR)")


def test_fetch_failure_has_no_traceback_and_nonzero_exit(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch, capsys: pytest.CaptureFixture[str]
) -> None:
    database = tmp_path / "test.duckdb"
    monkeypatch.setattr(cli, "DATABASE", database)
    monkeypatch.setattr(cli, "LOG_DIR", tmp_path / "logs")
    monkeypatch.setattr(
        cli,
        "fetch",
        lambda *_args, **_kwargs: (_ for _ in ()).throw(
            PncpConnectionError("O servidor remoto encerrou a conexão sem enviar resposta.")
        ),
    )
    code = cli.main(["fetch", "--connector", "pncp", "--output", str(tmp_path)])
    captured = capsys.readouterr()
    assert code != 0
    assert "Categoria: conexão encerrada pelo servidor remoto" in captured.err
    assert "Execução: pncp-run:" in captured.err
    assert "Traceback" not in captured.err


def test_debug_preserves_traceback_semantics(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    monkeypatch.setattr(cli, "DATABASE", tmp_path / "test.duckdb")
    monkeypatch.setattr(cli, "LOG_DIR", tmp_path / "logs")
    monkeypatch.setattr(
        cli,
        "fetch",
        lambda *_args, **_kwargs: (_ for _ in ()).throw(
            PncpConnectionError("Falha de conexão com o PNCP.")
        ),
    )
    with pytest.raises(PncpConnectionError):
        cli.main(["fetch", "--connector", "pncp", "--debug"])


def test_empty_import_is_explicit(tmp_path: Path, capsys: pytest.CaptureFixture[str]) -> None:
    code, summary = cli._import_payloads(tmp_path, confirmed=True)
    output = capsys.readouterr().out
    assert code == 0
    assert summary["files_found"] == 0
    assert "Nenhum payload PNCP encontrado" in output
    assert "Nenhuma alteração foi realizada" in output


def test_missing_import_path_is_controlled(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch, capsys: pytest.CaptureFixture[str]
) -> None:
    monkeypatch.setattr(cli, "DATABASE", tmp_path / "test.duckdb")
    monkeypatch.setattr(cli, "LOG_DIR", tmp_path / "logs")
    code = cli.main(
        [
            "import",
            "--connector",
            "pncp",
            "--input",
            str(tmp_path / "missing"),
            "--official-source-confirmed",
        ]
    )
    assert code != 0
    captured = capsys.readouterr()
    assert "arquivo inexistente" in captured.err
    assert "Traceback" not in captured.err


def test_invalid_json_import_is_reported(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch, capsys: pytest.CaptureFixture[str]
) -> None:
    database = tmp_path / "test.duckdb"
    _empty_database(database)
    invalid = tmp_path / "invalid.json"
    invalid.write_text("{invalid", encoding="utf-8")
    monkeypatch.setattr(cli, "DATABASE", database)
    monkeypatch.setattr(cli, "LOG_DIR", tmp_path / "logs")
    code, summary = cli._import_payloads(tmp_path, confirmed=True)
    assert code != 0
    assert summary["rejected_files"] == 1
    assert "Arquivos rejeitados: 1" in capsys.readouterr().out


def test_fixture_cannot_be_imported_as_official(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    database = tmp_path / "test.duckdb"
    _empty_database(database)
    renamed = tmp_path / "official.json"
    renamed.write_bytes(cli.FIXTURE.read_bytes())
    monkeypatch.setattr(cli, "DATABASE", database)
    monkeypatch.setattr(cli, "MANUAL_RAW", tmp_path / "raw")
    with pytest.raises(ValueError, match="Fixture"):
        cli.execute_payload(renamed, mode="manual_official_import", preserve_manual_raw=True)


def test_official_import_hash_preservation_and_idempotence(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    database = tmp_path / "test.duckdb"
    _empty_database(database)
    payload = json.loads(cli.FIXTURE.read_text(encoding="utf-8"))
    payload["data"][0]["numeroControlePNCP"] = "OFICIAL-TESTE-001"
    payload["data"] = payload["data"][:1]
    official = tmp_path / "pncp_manual.json"
    official.write_text(json.dumps(payload, ensure_ascii=False), encoding="utf-8")
    monkeypatch.setattr(cli, "DATABASE", database)
    monkeypatch.setattr(cli, "MANUAL_RAW", tmp_path / "raw")
    first = cli.execute_payload(official, mode="manual_official_import", preserve_manual_raw=True)
    second = cli.execute_payload(official, mode="manual_official_import", preserve_manual_raw=True)
    assert first["new_candidates"] == 1
    assert second["new_candidates"] == 0
    assert second["duplicates"] == 1
    assert (tmp_path / "raw" / f"pncp_{first['sha256']}.json").exists()
