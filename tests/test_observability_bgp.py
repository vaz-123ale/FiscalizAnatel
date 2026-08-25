from datetime import UTC, datetime

import pytest

from fiscalizanatel.observability.bgp import BgpObservation, RouteViewsClient, summarize_bgp
from fiscalizanatel.observability.config import FeatureDisabled, ObservabilitySettings


class FakeResponse:
    def __init__(self, payload):
        self.payload = payload

    def raise_for_status(self):
        return None

    def json(self):
        return self.payload


class FakeSession:
    def __init__(self):
        self.urls = []

    def get(self, url, **kwargs):
        self.urls.append((url, kwargs))
        if "/asn/64500" in url:
            return FakeResponse(["192.0.2.0/24", "2001:db8::/32"])
        return FakeResponse(
            [
                {
                    "prefix": "192.0.2.0/24",
                    "origin_asn": 64500,
                    "reporting_peers": [
                        {"collector": "ix-br2.gru", "timestamp": "2026-08-01T12:00:00Z"}
                    ],
                }
            ]
        )


def test_disabled_routeviews_never_calls_network():
    session = FakeSession()
    client = RouteViewsClient(ObservabilitySettings(), session=session, sleeper=lambda _: None)
    with pytest.raises(FeatureDisabled):
        client.observe_asn(64500, source_id="snapshot")
    assert session.urls == []


def test_routeviews_caps_prefix_queries_and_parses_snapshot():
    session = FakeSession()
    settings = ObservabilitySettings(routeviews_enabled=True, routeviews_max_prefixes_per_asn=1)
    rows = RouteViewsClient(settings, session=session, sleeper=lambda _: None).observe_asn(
        64500, source_id="rv-202608"
    )
    assert len(session.urls) == 2
    assert "strict-match=yes" in session.urls[1][0]
    assert rows[0].collector == "ix-br2.gru"
    assert rows[0].source_id == "rv-202608"
    assert not hasattr(rows[0], "municipality")


def test_routeviews_caps_asn_batch():
    settings = ObservabilitySettings(routeviews_enabled=True, routeviews_max_asns=1)
    client = RouteViewsClient(settings, session=FakeSession(), sleeper=lambda _: None)
    with pytest.raises(ValueError, match="limite"):
        client.observe_asns([64500, 64501], source_id="snapshot")


def test_bgp_metrics_use_frozen_snapshots():
    rows = [
        BgpObservation(64500, "192.0.2.0/24", 64500, datetime(2026, 7, 1, tzinfo=UTC), "a", "s1"),
        BgpObservation(64500, "192.0.2.0/24", 64501, datetime(2026, 8, 1, tzinfo=UTC), "b", "s2"),
        BgpObservation(64500, "2001:db8::/32", 64500, datetime(2026, 8, 2, tzinfo=UTC), "a", "s2"),
    ]
    result = summarize_bgp(rows)[0]
    assert result.announced_prefixes == 2
    assert result.persistence_months == 2
    assert result.origin_asn_changes == 1
    assert result.collector_count == 2
