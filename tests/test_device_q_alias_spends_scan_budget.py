"""The public /device?q= alias must spend the same scan tokens as ?query=.

Incident 2026-12-30 evening: distributed /device scans kept workers busy and
made /healthz exceed 10 s. The site's own links use /device?q=, but the
middleware only checked for the word `query`, so that alias skipped
SEARCH_BUDGET and had only the wider per-address gate.
"""
from __future__ import annotations

from medradar.radar.expensive import is_scanning_request


def test_both_device_scan_spellings_are_budgeted():
    for path in ("/device", "/device/"):
        assert is_scanning_request(path, {"q": "K250854"}) is True
        assert is_scanning_request(path, {"query": "K250854"}) is True
        assert is_scanning_request(path, {"q": "", "query": ""}) is True


def test_json_api_device_projections_spend_the_same_scan_budget():
    for path in ("/api/radar/device", "/api/radar/device/", "/api/radar/device/view"):
        assert is_scanning_request(path, {"q": "K250854"}) is True
        assert is_scanning_request(path, {"query": "K250854"}) is True
        assert is_scanning_request(path, {}) is False


def test_health_landing_and_unrelated_queries_stay_free():
    assert is_scanning_request("/healthz", {}) is False
    assert is_scanning_request("/device", {}) is False
    assert is_scanning_request("/device", {"limit": "5"}) is False
    assert is_scanning_request("/company", {"q": "Medtronic"}) is False
    assert is_scanning_request("/download", {}) is False
    assert is_scanning_request("/download", {"q": "K250854"}) is True


def test_public_http_alias_is_rejected_after_budget_is_spent(tmp_path):
    try:
        from fastapi.testclient import TestClient
    except ImportError:
        return  # optional web stack in the offline unittest environment
    from medradar.product.api import create_app
    from medradar.radar.expensive import SEARCH_BUDGET

    client = TestClient(create_app(radar_dir=tmp_path), raise_server_exceptions=False)
    try:
        for spelling in ("q", "query"):
            SEARCH_BUDGET.reset()
            for _ in range(12):
                first = client.get("/device", params={spelling: "K250854"})
                assert first.status_code != 429, (spelling, first.text[:160])
            blocked = client.get("/device", params={spelling: "K250854"})
            assert blocked.status_code == 429, spelling
            assert "连续发起需要全库扫描的检索" in blocked.text
            assert blocked.headers.get("retry-after")
            # The landing and health routes do not scan and stay outside the bucket.
            assert client.get("/healthz").status_code == 200
    finally:
        SEARCH_BUDGET.reset()
