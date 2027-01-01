"""Round 293: warm generations refresh /ops once per worker; /sources TTL spans the probe gap."""
from __future__ import annotations

from pathlib import Path

from tools import warm_pages

ROOT = Path(__file__).resolve().parents[1]


def test_warm_headers_carry_generation_alongside_legacy_refresh_flags():
    first = warm_pages.warm_headers(True, "run-A")
    assert first[warm_pages.WARM_GENERATION_HEADER] == "run-A"
    assert warm_pages.WARM_OPS_REFRESH_HEADER not in first
    later = warm_pages.warm_headers(False, "run-A")
    assert later[warm_pages.WARM_OPS_REFRESH_HEADER] == "0"
    assert later[warm_pages.WARM_GENERATION_HEADER] == "run-A"
    # Legacy callers and --check send no generation token.
    assert warm_pages.WARM_GENERATION_HEADER not in warm_pages.warm_headers(True)
    assert warm_pages.WARM_GENERATION_HEADER not in warm_pages.warm_headers(False)


def test_each_non_check_run_uses_one_fresh_generation_for_all_passes(monkeypatch, tmp_path):
    beacon = tmp_path / "outside_probe.json"
    beacon.write_text("{}", encoding="utf-8")
    seen = []

    def fake_fetch(base, path, auth, timeout, **kwargs):
        seen.append((path, kwargs.get("ops_refresh", True), kwargs.get("warm_generation", "")))
        return 200, 0.01, 100

    monkeypatch.setattr(warm_pages, "outside_window_wait", lambda path: (123, "fresh"))
    monkeypatch.setattr(warm_pages, "outside_window_stop_reason", lambda *a, **k: None)
    monkeypatch.setattr(warm_pages, "_safe_fetch", fake_fetch)
    monkeypatch.setattr(warm_pages.time, "time_ns", lambda: 987654321)
    monkeypatch.setattr(warm_pages.os, "getpid", lambda: 4321)
    code = warm_pages.main(["--ignore-pressure", "--repeat", "2", "--auth-file", "",
                            "--outside-beacon", str(beacon)])
    page_count = len(warm_pages.DEFAULT_PAGES) + len(warm_pages.daily_pages())
    assert code == 0 and len(seen) == page_count * 2
    tokens = {generation for _, _, generation in seen}
    assert tokens == {"4321-987654321"}
    ops = [(refresh, generation) for path, refresh, generation in seen if path == "/ops"]
    assert ops == [(True, "4321-987654321"), (False, "4321-987654321")]


def test_ops_route_rebuilds_base_once_per_worker_generation(tmp_path, monkeypatch):
    import pytest

    pytest.importorskip("fastapi")
    from fastapi.testclient import TestClient

    from medradar.product.api import create_app
    from medradar.radar import pages

    monkeypatch.setenv("MEDRADAR_RADAR_DIR", str(tmp_path))
    calls = []
    real_ops_page = pages.ops_page

    def counting_ops_page(*args, **kwargs):
        calls.append(1)
        return real_ops_page(*args, **kwargs)

    monkeypatch.setattr(pages, "ops_page", counting_ops_page)
    client = TestClient(create_app(radar_dir=tmp_path))
    generation_a = {"X-Medradar-Selfcheck": "1", "X-Medradar-Warm-Generation": "run-A"}
    for _ in range(4):
        response = client.get("/ops", headers=generation_a)
        assert response.status_code == 200
    assert len(calls) == 1, "four passes reaching one worker rebuild ops:base only once in that worker"
    # A later pass carries opt-out=0 historically, but the same run generation still serves the fresh base.
    later = {**generation_a, "X-Medradar-Ops-Refresh": "0"}
    assert client.get("/ops", headers=later).status_code == 200
    assert len(calls) == 1
    # A new run generation represents the other worker/next cycle reaching this same cache: rebuild once.
    generation_b = {"X-Medradar-Selfcheck": "1", "X-Medradar-Warm-Generation": "run-B"}
    for _ in range(3):
        assert client.get("/ops", headers=generation_b).status_code == 200
    assert len(calls) == 2
    # Existing opt-out/check and legacy forced-refresh contracts remain intact.
    assert client.get("/ops", headers={"X-Medradar-Selfcheck": "1", "X-Medradar-Ops-Refresh": "0"}).status_code == 200
    assert len(calls) == 2
    assert client.get("/ops", headers={"X-Medradar-Selfcheck": "1"}).status_code == 200
    assert len(calls) == 3


def test_sources_cache_ttl_spans_measured_probe_gap():
    from medradar.radar import pages

    assert pages.PAGE_TTL == 300.0, "other pages keep their existing freshness policy"
    # The live warm timer is 9min with up to2min accuracy; the cache must survive until the next run reaches both workers.
    assert pages.SOURCES_PAGE_TTL == 900.0
    assert pages.OPS_BASE_TTL == 900.0
    assert pages.SOURCES_PAGE_TTL > 9 * 60 + 2 * 60
    source = (ROOT / "medradar" / "radar" / "pages.py").read_text(encoding="utf-8")
    assert 'cached("sources", SOURCES_PAGE_TTL, render)' in source
    assert 'cached("ops:base", OPS_BASE_TTL, render)' in source
