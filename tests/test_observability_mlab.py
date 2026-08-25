import subprocess
from datetime import date

import pytest

from fiscalizanatel.observability.config import FeatureDisabled, ObservabilitySettings
from fiscalizanatel.observability.mlab import (
    build_mlab_query,
    build_unified_downloads_probe_query,
    diagnose_mlab_access,
)


def _completed(
    returncode: int = 0, stdout: str = "", stderr: str = ""
) -> subprocess.CompletedProcess:
    return subprocess.CompletedProcess(args=[], returncode=returncode, stdout=stdout, stderr=stderr)


def test_mlab_disabled_does_not_build_query():
    with pytest.raises(FeatureDisabled):
        build_mlab_query(date(2026, 8, 1), date(2026, 8, 2), [64500], ObservabilitySettings())


def test_mlab_query_is_aggregated_parameterized_and_has_cost_cap():
    settings = ObservabilitySettings(mlab_enabled=True, mlab_max_bytes_billed=123456)
    plan = build_mlab_query(date(2026, 8, 1), date(2026, 8, 20), [64501, 64500, 64500], settings)
    lowered = plan.sql.lower()
    assert "count(*) as test_count" in lowered
    assert "group by" in lowered
    assert "@start_date" in lowered and "@asns" in lowered
    assert "clientip" not in lowered and "client_count" not in lowered
    assert plan.parameters["asns"] == [64500, 64501]
    assert plan.maximum_bytes_billed == 123456


def test_mlab_rejects_unbounded_period():
    settings = ObservabilitySettings(mlab_enabled=True, mlab_max_days=7)
    with pytest.raises(ValueError, match="Periodo excede"):
        build_mlab_query(date(2026, 1, 1), date(2026, 2, 1), [64500], settings)


def test_unified_downloads_probe_query_never_selects_forbidden_fields():
    sql = build_unified_downloads_probe_query(days=30)
    lowered = sql.lower()
    for forbidden in ("clientip", " ip ", "uuid", "latitude", "longitude", "user_id"):
        assert forbidden not in lowered
    assert "measurement-lab.ndt.unified_downloads" in lowered
    assert "median_download_mbps" in lowered
    assert "'rio de janeiro'" in lowered and "'nova iguaçu'" in lowered


def test_diagnose_requires_explicit_billing_project(monkeypatch: pytest.MonkeyPatch):
    monkeypatch.setattr("shutil.which", lambda name: f"/usr/bin/{name}")
    calls = [_completed(stdout='[{"account": "user@example.com", "status": "ACTIVE"}]')]
    report = diagnose_mlab_access(None, runner=lambda _cmd: calls.pop(0))
    assert report.state == "no_quota_project"
    assert report.next_action is not None
    assert "--billing-project" in report.next_action["command"]


def test_diagnose_detects_missing_sdk(monkeypatch: pytest.MonkeyPatch):
    monkeypatch.setattr("shutil.which", lambda _name: None)
    report = diagnose_mlab_access("any-project", runner=lambda _cmd: _completed())
    assert report.state == "no_google_credentials"


def test_diagnose_detects_mlab_group_access_required(monkeypatch: pytest.MonkeyPatch):
    monkeypatch.setattr("shutil.which", lambda name: f"/usr/bin/{name}")
    responses = [
        _completed(stdout='[{"account": "user@example.com", "status": "ACTIVE"}]'),
        _completed(stdout='{"projectId": "demo"}'),
        _completed(stdout="Query successfully validated. 0 bytes."),
        _completed(
            returncode=1,
            stderr=(
                "BigQuery error in show operation: Access Denied: Table measurement-"
                "lab:ndt.unified_downloads: Permission bigquery.tables.get denied."
            ),
        ),
    ]
    report = diagnose_mlab_access("demo-project", runner=lambda _cmd: responses.pop(0))
    assert report.state == "mlab_group_access_required"
    assert report.next_action["url"].startswith("https://groups.google.com/a/measurementlab.net")


def test_diagnose_reaches_query_ready(monkeypatch: pytest.MonkeyPatch):
    monkeypatch.setattr("shutil.which", lambda name: f"/usr/bin/{name}")
    responses = [
        _completed(stdout='[{"account": "user@example.com", "status": "ACTIVE"}]'),
        _completed(stdout='{"projectId": "demo"}'),
        _completed(stdout="Query successfully validated. 0 bytes."),
        _completed(stdout='{"id": "measurement-lab:ndt.unified_downloads"}'),
        _completed(
            stdout=(
                "Query successfully validated. running this query will "
                "process 1,234 bytes of data."
            )
        ),
    ]
    report = diagnose_mlab_access("demo-project", runner=lambda _cmd: responses.pop(0))
    assert report.state == "query_ready"
    assert report.estimated_bytes == 1234
