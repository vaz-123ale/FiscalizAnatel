"""CLI auditável do pipeline PNCP, sem traceback para falhas externas esperadas."""

from __future__ import annotations

import argparse
import hashlib
import json
import os
import shutil
import socket
import ssl
import sys
import uuid
from datetime import UTC, date, datetime, timedelta
from pathlib import Path

import pandas as pd
import requests

from fiscalizanatel.connectors.anatel_postes.client import (
    FILENAME as POSTES_FILENAME,
)
from fiscalizanatel.connectors.anatel_postes.client import (
    PUBLIC_LISTING_URL as POSTES_URL,
)
from fiscalizanatel.connectors.anatel_postes.client import (
    SCHEMA_VERSION as POSTES_SCHEMA_VERSION,
)
from fiscalizanatel.connectors.anatel_postes.client import (
    SOURCE_PAGE as POSTES_SOURCE_PAGE,
)
from fiscalizanatel.connectors.anatel_postes.client import (
    AnatelPostesClient,
)
from fiscalizanatel.connectors.anatel_postes.exceptions import AnatelPostesError
from fiscalizanatel.connectors.anatel_postes.processor import process_workbook
from fiscalizanatel.connectors.compras_gov.client import (
    BASE as COMPRAS_BASE,
)
from fiscalizanatel.connectors.compras_gov.client import (
    FILES as COMPRAS_FILES,
)
from fiscalizanatel.connectors.compras_gov.client import (
    SCHEMA_VERSION as COMPRAS_SCHEMA_VERSION,
)
from fiscalizanatel.connectors.compras_gov.client import (
    ComprasGovClient,
)
from fiscalizanatel.connectors.compras_gov.exceptions import ComprasGovError
from fiscalizanatel.connectors.compras_gov.processor import process_files
from fiscalizanatel.connectors.pncp.client import BASE_URL, REQUIRED_PAGE_KEYS, PncpClient
from fiscalizanatel.connectors.pncp.exceptions import (
    PncpConnectionError,
    PncpError,
    PncpInvalidJsonError,
    PncpSchemaDriftError,
)
from fiscalizanatel.observability.mlab import diagnose_mlab_access
from fiscalizanatel.radar.processor import load_payload, process_payload
from fiscalizanatel.radar.repository import RadarRepository, ensure_radar_tables, json_text

ROOT = Path(__file__).resolve().parents[3]
DATABASE = ROOT / "data/fiscalizanatel.duckdb"
FIXTURE = ROOT / "tests/fixtures/pncp/contracts_page_1.json"
DEFAULT_INBOX = ROOT / "data/inbox/pncp"
LOG_DIR = ROOT / "data/logs"
MANUAL_RAW = ROOT / "data/raw/pncp/manual"
COMPRAS_RAW = ROOT / "data/raw/compras_gov"
COMPRAS_FIXTURE = ROOT / "tests/fixtures/compras_gov"
POSTES_RAW = ROOT / "data/raw/anatel_postes"


def _new_run_id(connector: str = "pncp") -> str:
    return f"{connector}-run:{uuid.uuid4()}"


def _run_record(
    run_id: str,
    *,
    mode: str,
    status: str,
    started: datetime,
    stats: dict[str, object],
    cutoff: str,
    payload_hash: str = "",
    error: str = "",
    parameters: dict[str, object] | None = None,
    connector: str = "pncp",
) -> pd.DataFrame:
    return pd.DataFrame(
        [
            {
                "run_id": run_id,
                "connector": connector,
                "started_at": started,
                "finished_at": datetime.now(UTC),
                "status": status,
                "rows_received": stats.get("received", 0),
                "rows_accepted": stats.get("accepted", 0),
                "rows_rejected": stats.get("rejected", 0),
                "new_candidates": stats.get("new_candidates", 0),
                "changed_candidates": stats.get("changed_candidates", 0),
                "schema_version": "radar-0.2.0",
                "error_summary": error[:500],
                "source_cutoff": cutoff,
                "snapshot_hash": payload_hash,
                "run_mode": mode,
                "parameters_json": json_text(parameters or {"cutoff": cutoff}),
            }
        ]
    )


_LOG_PREFIXES = ("compras_gov", "anatel_postes", "mlab")


def _write_log(action: str, run_id: str, payload: dict[str, object]) -> Path:
    LOG_DIR.mkdir(parents=True, exist_ok=True)
    timestamp = datetime.now(UTC)
    prefix = next(
        (candidate for candidate in _LOG_PREFIXES if action.startswith(candidate)), "pncp"
    )
    target = LOG_DIR / f"{prefix}_{action}_{timestamp:%Y%m%dT%H%M%SZ}_{run_id[-8:]}.json"
    target.write_text(
        json.dumps({"run_id": run_id, "action": action, **payload}, indent=2, ensure_ascii=False),
        encoding="utf-8",
    )
    return target


def _validate_payload(path: Path) -> tuple[dict, str]:
    if not path.exists() or not path.is_file():
        raise FileNotFoundError(f"Arquivo não encontrado: {path}")
    try:
        payload, digest = load_payload(path)
    except json.JSONDecodeError as error:
        raise PncpInvalidJsonError(f"JSON inválido: {path}") from error
    if not isinstance(payload, dict) or not REQUIRED_PAGE_KEYS.issubset(payload):
        raise PncpSchemaDriftError(f"Arquivo incompatível com o esquema PNCP: {path}")
    if not isinstance(payload.get("data"), list):
        raise PncpSchemaDriftError(f"Campo data incompatível no arquivo: {path}")
    return payload, digest


def execute_payload(
    path: Path,
    *,
    mode: str,
    run_id: str | None = None,
    preserve_manual_raw: bool = False,
) -> dict[str, object]:
    ensure_radar_tables(DATABASE)
    started = datetime.now(UTC)
    run_id = run_id or _new_run_id()
    payload, digest = _validate_payload(path)
    if mode == "manual_official_import":
        fixture_digest = hashlib.sha256(FIXTURE.read_bytes()).hexdigest()
        if digest == fixture_digest or any(
            isinstance(item, dict) and item.get("is_synthetic") is not None
            for item in payload["data"]
        ):
            raise ValueError("Fixture ou payload sintético não pode ser importado como oficial.")
        if preserve_manual_raw:
            MANUAL_RAW.mkdir(parents=True, exist_ok=True)
            raw_target = MANUAL_RAW / f"pncp_{digest}.json"
            if not raw_target.exists():
                shutil.copy2(path, raw_target)
    frames, stats = process_payload(
        payload,
        database=DATABASE,
        run_id=run_id,
        synthetic=mode == "offline_fixture",
        payload_hash=digest,
    )
    collected_at = datetime.fromtimestamp(path.stat().st_mtime, UTC)
    frames["source_snapshot"] = pd.DataFrame(
        [
            {
                "source_snapshot_id": f"pncp:{digest}",
                "evidence_id": f"pncp:{digest}",
                "source_id": "pncp_fixture" if mode == "offline_fixture" else "pncp_contracts",
                "collected_at": collected_at,
                "url": BASE_URL,
                "sha256": digest,
                "license": "Dado público; termos do PNCP devem ser observados.",
                "file_path": str(path),
                "period_start": None,
                "period_end": None,
                "schema_version": "pncp-contracts-v1",
                "limitations_json": json_text(
                    ["Registro contratual não comprova execução, cobertura ou irregularidade."]
                ),
            }
        ]
    )
    repository = RadarRepository(DATABASE)
    inserted = repository.persist(frames)
    stats["inserted"] = inserted
    stats["new_candidates"] = inserted.get("candidate_entity", 0)
    stats["duplicates"] = max(0, int(stats["accepted"]) - int(stats["new_candidates"]))
    repository.persist(
        {
            "pipeline_run": _run_record(
                run_id,
                mode=mode,
                status="success",
                started=started,
                stats=stats,
                cutoff=str(date.today()),
                payload_hash=digest,
                parameters={
                    "cutoff": str(date.today()),
                    "input_file": str(path),
                    "method": mode,
                    "sha256": digest,
                    "collected_at": collected_at.isoformat(),
                },
            )
        }
    )
    stats["run_id"] = run_id
    stats["sha256"] = digest
    return stats


def fetch(days: int, output: Path, max_pages: int = 2) -> tuple[Path, dict[str, object]]:
    end = date.today()
    start = end - timedelta(days=days)
    client = PncpClient(ROOT / "data/cache/pncp")
    records: list[dict] = []
    total_pages = 1
    hashes: list[str] = []
    request_metadata: dict[str, object] = {}
    for page in range(1, max_pages + 1):
        if page > total_pages:
            break
        result = client.fetch_page(
            {
                "dataInicial": start.strftime("%Y%m%d"),
                "dataFinal": end.strftime("%Y%m%d"),
                "pagina": page,
            }
        )
        records.extend(result.payload["data"])
        hashes.append(result.content_hash)
        total_pages = int(result.payload["totalPaginas"])
        request_metadata = result.request_metadata or {}
    payload = {
        "data": records,
        "totalRegistros": len(records),
        "totalPaginas": 1,
        "numeroPagina": 1,
        "paginasRestantes": 0,
        "empty": not records,
        "collectionHashes": hashes,
    }
    output.mkdir(parents=True, exist_ok=True)
    target = output / f"pncp_{start}_{end}.json"
    temporary = target.with_suffix(".tmp")
    temporary.write_text(json.dumps(payload, ensure_ascii=False), encoding="utf-8")
    os.replace(temporary, target)
    return target, request_metadata


def _manual_commands(url: str) -> dict[str, str]:
    user_agent = "FiscalizAnatel/0.1 contato-projeto-academico"
    curl = (
        "curl.exe -v --connect-timeout 15 --max-time 60 `\n"
        '  -H "Accept: application/json" `\n'
        f'  -H "User-Agent: {user_agent}" `\n  "{url}"'
    )
    invoke = (
        "Invoke-WebRequest `\n"
        f'  -Uri "{url}" `\n'
        '  -Headers @{ Accept = "application/json"; '
        f'"User-Agent" = "{user_agent}" }} `\n'
        '  -TimeoutSec 60 `\n  -OutFile "data\\inbox\\pncp\\pncp_manual.json"'
    )
    return {"curl": curl, "invoke_web_request": invoke}


def diagnose(*, verbose: bool = False, run_id: str | None = None) -> tuple[Path, dict]:
    started = datetime.now(UTC)
    run_id = run_id or _new_run_id()
    end = date.today()
    start = end - timedelta(days=1)
    params = {
        "dataInicial": start.strftime("%Y%m%d"),
        "dataFinal": end.strftime("%Y%m%d"),
        "pagina": 1,
    }
    client = PncpClient(ROOT / "data/cache/pncp", attempts=1)
    request = client.request_metadata(params)
    report: dict[str, object] = {
        "generated_at": started.isoformat(),
        "run_id": run_id,
        "connector": "pncp",
        "dns": False,
        "tcp_https": False,
        "tls": False,
        "proxy_configured": bool(requests.utils.get_environ_proxies(BASE_URL)),
        "request": request,
        "documentation": {},
        "openapi": {},
        "query": {},
        "failure_category": None,
    }
    failures: list[str] = []
    try:
        socket.getaddrinfo("pncp.gov.br", 443)
        report["dns"] = True
        with socket.create_connection(("pncp.gov.br", 443), timeout=8) as sock:
            report["tcp_https"] = True
            with ssl.create_default_context().wrap_socket(sock, server_hostname="pncp.gov.br"):
                report["tls"] = True
        for name, url in [
            ("documentation", "https://pncp.gov.br/api/consulta/swagger-ui/index.html"),
            ("openapi", "https://pncp.gov.br/api/consulta/v3/api-docs"),
        ]:
            then = datetime.now(UTC)
            try:
                response = requests.get(url, timeout=(8, 20), allow_redirects=True)
                report[name] = {
                    "status": response.status_code,
                    "content_type": response.headers.get("Content-Type"),
                    "bytes": len(response.content),
                    "redirects": len(response.history),
                    "final_url": response.url,
                    "seconds": (datetime.now(UTC) - then).total_seconds(),
                }
            except requests.RequestException as error:
                report[name] = {"failure": type(error).__name__, "cause": str(error)[:300]}
                failures.append(type(error).__name__)
        try:
            page = client.fetch_page(params, use_cache=False)
            report["query"] = {
                **(page.request_metadata or request),
                "status": page.status_code,
                "content_type": page.content_type,
                "records": len(page.payload["data"]),
                "seconds": page.elapsed_seconds,
            }
        except PncpError as error:
            report["query"] = {
                **request,
                "failure": type(error).__name__,
                "cause": str(error)[:300],
            }
            failures.append(type(error).__name__)
    except OSError as error:
        failures.append(type(error).__name__)
        report["cause"] = str(error)[:300]
    report["failure_category"] = ",".join(failures) or None
    if verbose:
        report["external_commands"] = _manual_commands(str(request["prepared_url"]))
    target = LOG_DIR / f"pncp_diagnostic_{started:%Y%m%dT%H%M%SZ}.json"
    target.parent.mkdir(parents=True, exist_ok=True)
    target.write_text(json.dumps(report, indent=2, ensure_ascii=False), encoding="utf-8")
    return target, report


def _category(error: BaseException) -> str:
    message = str(error).lower()
    if "encerrou a conexão" in message:
        return "conexão encerrada pelo servidor remoto"
    if "tempo limite" in message:
        return "tempo limite"
    if isinstance(error, FileNotFoundError):
        return "arquivo inexistente"
    if isinstance(error, PncpInvalidJsonError):
        return "JSON inválido"
    if isinstance(error, PncpSchemaDriftError):
        return "arquivo incompatível"
    if isinstance(error, PncpConnectionError):
        return "falha de conexão"
    return type(error).__name__


def _record_failure(
    action: str, mode: str, run_id: str, started: datetime, error: BaseException
) -> Path:
    ensure_radar_tables(DATABASE)
    RadarRepository(DATABASE).persist(
        {
            "pipeline_run": _run_record(
                run_id,
                mode=mode,
                status="failed",
                started=started,
                stats={},
                cutoff=str(date.today()),
                error=f"{type(error).__name__}: {error}",
                parameters={"action": action, "category": _category(error)},
                connector="compras-gov" if action == "compras_gov" else "pncp",
            )
        }
    )
    return _write_log(
        action,
        run_id,
        {
            "status": "failed",
            "category": _category(error),
            "error_type": type(error).__name__,
            "message": str(error),
            "snapshot_preserved": True,
        },
    )


def _print_failure(error: BaseException, run_id: str, log: Path, service: str = "PNCP") -> None:
    print(f"{service} não retornou uma resposta utilizável.", file=sys.stderr)
    print(f"Categoria: {_category(error)}", file=sys.stderr)
    print(f"Execução: {run_id}", file=sys.stderr)
    print("Último snapshot válido preservado: sim", file=sys.stderr)
    print(f"Log: {log}", file=sys.stderr)
    print("Próxima ação: repetir posteriormente ou importar um payload oficial.", file=sys.stderr)


def _import_payloads(input_path: Path, *, confirmed: bool) -> tuple[int, dict[str, object]]:
    run_id = _new_run_id()
    if not input_path.exists():
        raise FileNotFoundError(f"Caminho de importação não encontrado: {input_path}")
    paths = [input_path] if input_path.is_file() else sorted(input_path.glob("*.json"))
    summary: dict[str, object] = {
        "run_id": run_id,
        "files_found": len(paths),
        "valid_files": 0,
        "rejected_files": 0,
        "records_processed": 0,
        "candidates_created": 0,
        "duplicates": 0,
        "errors": [],
    }
    if not paths:
        print(f"Nenhum payload PNCP encontrado em {input_path}.")
        print("Nenhuma alteração foi realizada.")
        print(f"Execução: {run_id}")
        return 0, summary
    if not confirmed:
        raise ValueError(
            "Importação oficial exige --official-source-confirmed para registrar "
            "a origem declarada."
        )
    for path in paths:
        try:
            stats = execute_payload(
                path, mode="manual_official_import", run_id=_new_run_id(), preserve_manual_raw=True
            )
            summary["valid_files"] = int(summary["valid_files"]) + 1
            summary["records_processed"] = int(summary["records_processed"]) + int(
                stats["received"]
            )
            summary["candidates_created"] = int(summary["candidates_created"]) + int(
                stats["new_candidates"]
            )
            summary["duplicates"] = int(summary["duplicates"]) + int(stats["duplicates"])
        except (OSError, ValueError, PncpError, json.JSONDecodeError) as error:
            summary["rejected_files"] = int(summary["rejected_files"]) + 1
            summary["errors"].append({"file": str(path), "category": _category(error)})
    log = _write_log("import", run_id, summary)
    print(f"Arquivos encontrados: {summary['files_found']}")
    print(f"Arquivos válidos: {summary['valid_files']}")
    print(f"Arquivos rejeitados: {summary['rejected_files']}")
    print(f"Registros processados: {summary['records_processed']}")
    print(f"Candidatos criados: {summary['candidates_created']}")
    print(f"Duplicados: {summary['duplicates']}")
    print(f"Execução: {run_id}")
    print(f"Log: {log}")
    return (1 if summary["rejected_files"] else 0), summary


def _compras_pair(input_path: Path) -> tuple[Path, Path]:
    directory = input_path.parent if input_path.is_file() else input_path
    purchases = sorted(directory.glob("*FT_PNCP_COMPRA-*.csv"))
    results = sorted(directory.glob("*DM_PNCP_ITEM_RESULTADO-*.csv"))
    if not purchases or not results:
        raise FileNotFoundError(
            "Par compra/resultado do Compras.gov.br não encontrado no diretório informado."
        )
    return purchases[-1], results[-1]


def _compras_run(
    purchases: Path,
    results: Path,
    *,
    synthetic: bool,
    chunk_size: int,
    max_rows: int | None,
    run_id: str,
) -> dict[str, object]:
    started = datetime.now(UTC)
    ensure_radar_tables(DATABASE)
    frames, stats = process_files(
        purchases,
        results,
        database=DATABASE,
        run_id=run_id,
        synthetic=synthetic,
        chunk_size=chunk_size,
        max_rows=max_rows,
    )
    collected_at = datetime.fromtimestamp(
        max(purchases.stat().st_mtime, results.stat().st_mtime), UTC
    )
    snapshot_id = f"comprasgov:{stats['purchase_hash']}:{stats['result_hash']}"
    frames["source_snapshot"] = pd.DataFrame(
        [
            {
                "source_snapshot_id": snapshot_id,
                "evidence_id": snapshot_id,
                "source_id": "compras_gov_fixture" if synthetic else "compras_gov_open_data",
                "collected_at": collected_at,
                "url": COMPRAS_BASE,
                "sha256": f"{stats['purchase_hash']}:{stats['result_hash']}",
                "license": (
                    "Dados abertos oficiais do Governo Federal; verificar termos do repositório."
                ),
                "file_path": f"{purchases};{results}",
                "period_start": "2026-01-26",
                "period_end": "2026-01-26",
                "schema_version": COMPRAS_SCHEMA_VERSION,
                "limitations_json": json_text(
                    [
                        "Cobertura dos sistemas federais integrados; não representa todo o PNCP.",
                        "Município da unidade compradora não comprova local de execução.",
                    ]
                ),
            }
        ]
    )
    repository = RadarRepository(DATABASE)
    inserted = repository.persist(frames)
    stats["new_candidates"] = inserted.get("candidate_entity", 0)
    stats["duplicates"] = max(0, int(stats["suppliers"]) - int(stats["new_candidates"]))
    stats["duration_seconds"] = (datetime.now(UTC) - started).total_seconds()
    run_stats = {
        "received": stats["received"],
        "accepted": int(stats["pertinent"]) + int(stats["ambiguous"]),
        "rejected": stats["rejected"],
        "new_candidates": stats["new_candidates"],
    }
    repository.persist(
        {
            "pipeline_run": _run_record(
                run_id,
                mode="offline_fixture" if synthetic else "compras_gov_open_data",
                status="success",
                started=started,
                stats=run_stats,
                cutoff="2026-01-26",
                payload_hash=str(stats["purchase_hash"]),
                parameters={
                    "source_type": "compras_gov_open_data",
                    "source_name": "Compras.gov.br – Dados Abertos",
                    "purchases": str(purchases),
                    "results": str(results),
                    "chunk_size": chunk_size,
                    "max_rows": max_rows,
                    "result_hash": stats["result_hash"],
                },
                connector="compras-gov",
            )
        }
    )
    stats["run_id"] = run_id
    stats.pop("decisions", None)
    return stats


def _print_compras(stats: dict[str, object], files: dict[str, object] | None = None) -> None:
    if files:
        for kind, result in files.items():
            print(
                f"{kind}: URL={result.url} · arquivo={result.path.name} · "
                f"tamanho={result.size} · SHA-256={result.sha256}"
            )
    labels = [
        ("Linhas lidas", "received"),
        ("Linhas válidas", "valid"),
        ("Linhas rejeitadas", "rejected"),
        ("Pertinentes", "pertinent"),
        ("Não pertinentes", "not_pertinent"),
        ("Ambíguas", "ambiguous"),
        ("Fornecedores", "suppliers"),
        ("Candidatos novos", "new_candidates"),
        ("Duplicados", "duplicates"),
        ("Localizados na Anatel", "matched_anatel"),
        ("Não localizados no snapshot", "not_located"),
    ]
    for label, key in labels:
        print(f"{label}: {stats.get(key, 0)}")
    print(f"Duração: {stats.get('duration_seconds', 0):.3f}s")
    print(f"Execução: {stats['run_id']}")


def _main_compras(args: argparse.Namespace) -> int:
    run_id = _new_run_id("compras-gov")
    started = datetime.now(UTC)
    try:
        client = ComprasGovClient(COMPRAS_RAW)
        if args.action == "diagnose":
            availability = []
            for kind, filename in COMPRAS_FILES.items():
                url = f"{COMPRAS_BASE}/{filename}"
                response = requests.get(url, headers={"Range": "bytes=0-0"}, timeout=(15, 30))
                availability.append(
                    {
                        "kind": kind,
                        "url": url,
                        "status": response.status_code,
                        "content_range": response.headers.get("Content-Range"),
                    }
                )
            log = _write_log(
                "compras_gov_diagnose",
                run_id,
                {
                    "status": "success",
                    "source": "Compras.gov.br – Dados Abertos",
                    "availability": availability,
                },
            )
            print("Compras.gov.br disponível para o snapshot validado.")
            print(f"Execução: {run_id}\nLog: {log}")
            return 0
        files = None
        if args.offline_fixture:
            purchases, results = _compras_pair(COMPRAS_FIXTURE)
        elif args.action in {"fetch", "run"}:
            files = client.fetch_validated_pair()
            purchases, results = files["purchases"].path, files["results"].path
            if args.action == "fetch":
                for result in files.values():
                    print(
                        f"URL: {result.url}\nArquivo: {result.path}\nData nominal: "
                        f"{result.nominal_date}\nTamanho: {result.size}\nSHA-256: {result.sha256}"
                    )
                print(f"Execução: {run_id}")
                return 0
        else:
            purchases, results = _compras_pair(args.input)
        stats = _compras_run(
            purchases,
            results,
            synthetic=args.offline_fixture,
            chunk_size=args.chunk_size,
            max_rows=args.max_rows,
            run_id=run_id,
        )
        _print_compras(stats, files)
        return 0
    except (OSError, ValueError, ComprasGovError) as error:
        log = _record_failure("compras_gov", args.action, run_id, started, error)
        _print_failure(error, run_id, log, "Compras.gov.br")
        if args.debug:
            raise
        return 2


def _postes_run(path: Path, *, synthetic: bool, run_id: str) -> dict[str, object]:
    started = datetime.now(UTC)
    ensure_radar_tables(DATABASE)
    frames, stats = process_workbook(path, database=DATABASE, run_id=run_id, synthetic=synthetic)
    digest = str(stats["sha256"])
    collected = datetime.fromtimestamp(path.stat().st_mtime, UTC)
    snapshot_id = f"anatel-postes:{digest}"
    frames["source_snapshot"] = pd.DataFrame(
        [
            {
                "source_snapshot_id": snapshot_id,
                "evidence_id": snapshot_id,
                "source_id": "anatel_postes_fixture" if synthetic else "anatel_postes_public",
                "collected_at": collected,
                "url": POSTES_URL,
                "sha256": digest,
                "license": "CC BY-ND 3.0 conforme a página institucional da Anatel.",
                "file_path": str(path),
                "period_start": None,
                "period_end": None,
                "schema_version": POSTES_SCHEMA_VERSION,
                "limitations_json": json_text(
                    [
                        "Integração parcial: arquivo não contém município, UF, "
                        "contrato ou vigência.",
                        "Ano do processo não representa data nem validade do contrato.",
                        "Registro documental não comprova ocupação física atual "
                        "ou prestação de SCM.",
                    ]
                ),
            }
        ]
    )
    repository = RadarRepository(DATABASE)
    inserted = repository.persist(frames)
    stats["new_candidates"] = inserted.get("candidate_entity", 0)
    stats["duplicates"] = int(stats["unique_cnpjs"]) - int(stats["new_candidates"])
    repository.persist(
        {
            "pipeline_run": _run_record(
                run_id,
                mode="offline_fixture" if synthetic else "anatel_postes_public",
                status="success",
                started=started,
                stats=stats,
                cutoff="snapshot_without_date",
                payload_hash=digest,
                connector="anatel-postes",
                parameters={
                    "source_page": POSTES_SOURCE_PAGE,
                    "public_listing": POSTES_URL,
                    "input_file": str(path),
                    "viability": "partial",
                },
            )
        }
    )
    stats["run_id"] = run_id
    return stats


def _print_postes(stats: dict[str, object]) -> None:
    labels = [
        ("Registros", "received"),
        ("Aceitos", "accepted"),
        ("Com CNPJ da solicitante", "records_with_cnpj"),
        ("CNPJs únicos", "unique_cnpjs"),
        ("Localizados na Anatel", "matched_anatel"),
        ("Não localizados", "not_located"),
        ("Ambíguos", "identity_ambiguous"),
        ("Cruzamentos Compras.gov", "compras_gov_matches"),
        ("Sem território", "territory_missing"),
        ("Referências históricas", "historical_links"),
    ]
    for label, key in labels:
        print(f"{label}: {stats.get(key, 0)}")
    print(f"SHA-256: {stats['sha256']}\nExecução: {stats['run_id']}")


def _main_postes(args: argparse.Namespace) -> int:
    run_id = _new_run_id("anatel-postes")
    started = datetime.now(UTC)
    try:
        client = AnatelPostesClient(POSTES_RAW)
        if args.action == "diagnose":
            response = requests.get(POSTES_URL, headers={"Range": "bytes=0-3"}, timeout=(15, 45))
            response.raise_for_status()
            xlsx = response.content[:4] == b"PK\x03\x04"
            print(f"Anatel Postes: HTTP {response.status_code} · XLSX={xlsx} · viabilidade=parcial")
            print(f"URL: {POSTES_URL}\nExecução: {run_id}")
            return 0 if xlsx else 2
        if args.action in {"fetch", "run"}:
            result = client.download()
            path = result.path
            if args.action == "fetch":
                print(f"URL: {result.url}\nArquivo: {result.path}\nTamanho: {result.size}")
                print(f"SHA-256: {result.sha256}\nCache: {result.from_cache}\nExecução: {run_id}")
                return 0
        else:
            path = args.input
            if path.is_dir():
                path = path / POSTES_FILENAME
        stats = _postes_run(path, synthetic=args.offline_fixture, run_id=run_id)
        _print_postes(stats)
        return 0
    except (OSError, ValueError, AnatelPostesError) as error:
        log = _record_failure("anatel_postes", args.action, run_id, started, error)
        _print_failure(error, run_id, log, "Anatel Postes")
        if args.debug:
            raise
        return 2


def _main_mlab(args: argparse.Namespace) -> int:
    run_id = _new_run_id("mlab")
    if args.action != "diagnose":
        print(
            "Somente 'diagnose' está disponível para --connector mlab nesta versão.",
            file=sys.stderr,
        )
        print(
            "A execução real depende do estado query_ready no diagnóstico "
            "(Parte 3: dry-run explícito).",
            file=sys.stderr,
        )
        return 2
    report = diagnose_mlab_access(args.billing_project, probe_days=args.days)
    payload = report.as_dict()
    payload["run_id"] = run_id
    payload["connector"] = "mlab"
    log = _write_log("mlab_diagnose", run_id, payload)
    print(f"Estado: {report.state}")
    for step in report.steps:
        print(f"  [{'ok' if step.ok else 'falhou'}] {step.name}: {step.detail}")
    if report.next_action:
        print("Ação manual necessária:")
        for key, value in report.next_action.items():
            print(f"  {key}: {value}")
    if report.estimated_bytes is not None:
        print(f"Bytes estimados (dry-run): {report.estimated_bytes}")
    print(f"Execução: {run_id}")
    print(f"Log: {log}")
    # Nenhum estado é tratado como "fonte inviável": query_ready e schema_available
    # são sucesso; os demais indicam uma ação manual pendente, não uma conclusão.
    return 0 if report.state in {"query_ready", "schema_available"} else 1


def build_parser() -> argparse.ArgumentParser:
    parser = argparse.ArgumentParser()
    sub = parser.add_subparsers(dest="action", required=True)
    for action in ("run", "fetch", "import", "diagnose"):
        command = sub.add_parser(action)
        command.add_argument(
            "--connector",
            choices=["pncp", "compras-gov", "anatel-postes", "mlab"],
            required=True,
        )
        command.add_argument("--debug", action="store_true")
        command.add_argument("--days", type=int, default=30)
        command.add_argument("--offline-fixture", action="store_true")
        command.add_argument("--output", type=Path, default=DEFAULT_INBOX)
        command.add_argument("--input", type=Path, default=DEFAULT_INBOX)
        command.add_argument("--official-source-confirmed", action="store_true")
        command.add_argument("--verbose", action="store_true")
        command.add_argument("--latest", action="store_true")
        command.add_argument("--max-rows", type=int)
        command.add_argument("--chunk-size", type=int, default=10_000)
        command.add_argument(
            "--billing-project",
            default=None,
            help=(
                "Projeto Google Cloud a faturar pela consulta BigQuery (obrigatório "
                "para --connector mlab; nunca é inferido automaticamente)."
            ),
        )
    return parser


def main(argv: list[str] | None = None) -> int:
    raw = list(argv if argv is not None else sys.argv[1:])
    if raw and raw[0] in {"status", "plan", "verify", "retry-failed"}:
        from fiscalizanatel.pipeline.automation import circuit_state, load_state, plan, verify

        action = raw[0]
        payload = (
            {
                "state": load_state(),
                "pncp_circuit": circuit_state("pncp"),
                "source_health": __import__(
                    "fiscalizanatel.sources", fromlist=["source_health_table"]
                ).source_health_table(DATABASE, ROOT / "data/metadata/pipeline_state.json"),
            }
            if action == "status"
            else plan(due_only="--due" in raw)
            if action == "plan"
            else verify()
            if action == "verify"
            else {"retryable": [item for item in plan(due_only=True) if item["executable"]]}
        )
        print(json.dumps(payload, ensure_ascii=False, indent=2, default=str))
        return 0 if not isinstance(payload, dict) or payload.get("status") != "failed" else 2
    if raw and raw[0] == "run" and ({"--all", "--due"} & set(raw)):
        from fiscalizanatel.pipeline.automation import run_due

        print(json.dumps(run_due(all_sources="--all" in raw), ensure_ascii=False, indent=2))
        return 0
    args = build_parser().parse_args(raw)
    if args.connector == "anatel-postes":
        return _main_postes(args)
    if args.connector == "compras-gov":
        return _main_compras(args)
    if args.connector == "mlab":
        return _main_mlab(args)
    run_id = _new_run_id()
    started = datetime.now(UTC)
    try:
        if args.action == "diagnose":
            target, report = diagnose(verbose=args.verbose, run_id=run_id)
            category = report.get("failure_category") or "sem falha detectada"
            print(f"Diagnóstico PNCP concluído. Categoria: {category}")
            print(f"Execução: {run_id}")
            print(f"Log: {target}")
            if args.verbose:
                commands = report.get("external_commands", {})
                print("\nTeste equivalente com curl.exe:\n" + str(commands.get("curl", "")))
                print(
                    "\nTeste equivalente com Invoke-WebRequest:\n"
                    + str(commands.get("invoke_web_request", ""))
                )
            return 1 if report.get("failure_category") else 0
        if args.action == "import":
            code, _ = _import_payloads(args.input, confirmed=args.official_source_confirmed)
            return code
        if args.action == "fetch":
            path, request = fetch(args.days, args.output)
            log = _write_log(
                "fetch",
                run_id,
                {"status": "success", "file": str(path), "request": request},
            )
            print(f"Payload PNCP salvo: {path}")
            print(f"Execução: {run_id}")
            print(f"Log: {log}")
            return 0
        if args.offline_fixture:
            stats = execute_payload(FIXTURE, mode="offline_fixture", run_id=run_id)
        else:
            path, _ = fetch(args.days, args.output)
            stats = execute_payload(path, mode="live_query", run_id=run_id)
        log = _write_log("run", run_id, {"status": "success", "stats": stats})
        print(f"Pipeline PNCP concluído. Registros processados: {stats['received']}")
        print(f"Candidatos criados: {stats['new_candidates']} · duplicados: {stats['duplicates']}")
        print(f"Execução: {run_id}")
        print(f"Log: {log}")
        return 0
    except (OSError, ValueError, PncpError, json.JSONDecodeError) as error:
        log = _record_failure(args.action, args.action, run_id, started, error)
        _print_failure(error, run_id, log)
        if args.debug:
            raise
        return 2


if __name__ == "__main__":
    raise SystemExit(main())
