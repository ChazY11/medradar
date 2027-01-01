r"""A new outside reading must appear at once without invalidating the expensive /ops base page.

Round 202 keyed the whole /ops render on outside_probe.json identity. That made fresh beacons visible
but invalidated coverage/selfcheck/nightly/inventory work on every five-minute update, leaving /ops
cold (real 7.2s). Round 206 caches the expensive base with a unique placeholder and injects only the
small outside block after the cache lookup on every request.
"""
from __future__ import annotations

import json
import os
import sys
import time
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
if str(ROOT) not in sys.path:
    sys.path.insert(0, str(ROOT))

from medradar.radar import pages  # noqa: E402


def _write_beacon(directory: Path, observer: str, last_ms: int) -> Path:
    path = directory / "outside_probe.json"
    path.write_text(json.dumps({
        "observer": observer,
        "received_at": time.strftime("%Y-%m-%dT%H:%M:%SZ", time.gmtime()),
        "streak": 0,
        "routes": {
            "/": {"status": 200, "last_ms": last_ms, "median_ms": last_ms},
            "/ops": {"status": 200, "last_ms": last_ms + 1, "median_ms": last_ms + 1},
        },
    }), encoding="utf-8")
    return path


def test_injector_refreshes_first_and_replaced_beacon_on_the_same_base(tmp_path):
    base = "<main>expensive</main>" + pages.OPS_OUTSIDE_SLOT + "<footer>end</footer>"
    empty = pages._fill_ops_outside(base, tmp_path)
    assert pages.OPS_OUTSIDE_SLOT not in empty and "还没有站外持续观测" in empty
    path = _write_beacon(tmp_path, "tc2-first", 111)
    first_stat = path.stat()
    first = pages._fill_ops_outside(base, tmp_path)
    assert "tc2-first" in first and "111" in first and "<footer>end</footer>" in first
    path = _write_beacon(tmp_path, "tc2-other", 222)
    second_stat = path.stat()
    assert second_stat.st_size == first_stat.st_size
    bumped = first_stat.st_mtime_ns + 1_250_000
    os.utime(path, ns=(first_stat.st_atime_ns, bumped))
    second = pages._fill_ops_outside(base, tmp_path)
    assert "tc2-other" in second and "tc2-first" not in second
    assert pages.OPS_OUTSIDE_SLOT not in second and second.count("<footer>end</footer>") == 1


def test_cached_base_render_count_stays_one_while_real_readings_change_each_request(tmp_path):
    cache: dict = {}
    renders: list[int] = []

    def serve() -> str:
        def render_base() -> str:
            renders.append(1)
            return "<main>expensive base</main>" + pages.OPS_OUTSIDE_SLOT

        base = pages.single_flight(cache, "ops:base", pages.OPS_BASE_TTL, render_base)
        return pages._fill_ops_outside(base, tmp_path)

    assert "还没有站外持续观测" in serve()
    assert len(renders) == 1 and list(cache) == ["ops:base"]
    path = _write_beacon(tmp_path, "tc2-first", 123)
    first_stat = path.stat()
    assert "tc2-first" in serve()
    assert "tc2-first" in serve()  # unchanged file / unchanged base still a cache hit
    assert len(renders) == 1 and len(cache) == 1
    _write_beacon(tmp_path, "tc2-other", 456)
    assert path.stat().st_size == first_stat.st_size
    os.utime(path, ns=(first_stat.st_atime_ns, first_stat.st_mtime_ns + 1_250_000))
    latest = serve()
    assert "tc2-other" in latest and "tc2-first" not in latest
    # The expensive base was rendered once; only the small outside block changed for the new beacon.
    assert len(renders) == 1 and len(cache) == 1


def test_ops_route_uses_stable_base_cache_and_injects_outside_after_lookup():
    source = (ROOT / "medradar" / "radar" / "pages.py").read_text(encoding="utf-8")
    assert 'body = cached("ops:base", OPS_BASE_TTL, render)' in source
    assert "body = _fill_ops_outside(body, radar_dir)" in source
    assert "outside_html=OPS_OUTSIDE_SLOT)" in source
    assert "_outside_file_stamp" not in source and "ops:outside=" not in source
    assert 'cache.pop("ops:base", None)' in source
    lookup = source.index('body = cached("ops:base", OPS_BASE_TTL, render)')
    inject = source.index("body = _fill_ops_outside(body, radar_dir)")
    assert lookup < inject


def test_base_ttl_spans_observer_gap_and_warm_selfcheck_refreshes_it():
    # Live warm cadence is 9min plus up to2min accuracy; 360s expired before the next warm reached
    # both workers on 2027-01-02 03:06.  Fifteen minutes covers cadence plus reach time; the outside
    # reading itself is injected fresh after the cached base lookup.
    assert pages.OPS_BASE_TTL == 900.0
    assert pages.OPS_BASE_TTL > 9 * 60 + 2 * 60
    source = (ROOT / "medradar" / "radar" / "pages.py").read_text(encoding="utf-8")
    assert 'request.headers.get("x-medradar-selfcheck")' in source
    warm = (ROOT / "tools" / "warm_pages.py").read_text(encoding="utf-8")
    assert '"X-Medradar-Selfcheck": "1"' in warm
    # The guarded warm service hits /ops after every beacon, so the explicit refresh bounds base age
    # to roughly one observer cycle rather than retaining an arbitrarily old operator snapshot.


def test_ops_page_leaves_slot_for_injection_when_called_by_the_cached_renderer(tmp_path):
    rendered = pages.ops_page(data={}, outside_html=pages.OPS_OUTSIDE_SLOT)
    assert rendered.count(pages.OPS_OUTSIDE_SLOT) == 1
    assert "还没有站外持续观测" not in rendered
    _write_beacon(tmp_path, "tc2-injected", 333)
    filled = pages._fill_ops_outside(rendered, tmp_path)
    assert pages.OPS_OUTSIDE_SLOT not in filled and "tc2-injected" in filled


def test_ops_page_default_still_renders_outside_directly_from_environment(tmp_path, monkeypatch):
    _write_beacon(tmp_path, "tc2-direct-default", 444)
    monkeypatch.setenv("MEDRADAR_RADAR_DIR", str(tmp_path))
    rendered = pages.ops_page(data={})
    assert "tc2-direct-default" in rendered and pages.OPS_OUTSIDE_SLOT not in rendered


def test_real_fastapi_ops_route_accepts_dependency_injected_request(tmp_path, monkeypatch):
    """Regression: unresolved postponed Request annotation made /ops answer HTTP422 in production."""
    import pytest

    pytest.importorskip("fastapi")
    from fastapi.testclient import TestClient

    from medradar.product.api import create_app

    monkeypatch.setenv("MEDRADAR_RADAR_DIR", str(tmp_path))
    _write_beacon(tmp_path, "tc2-http-route", 555)
    client = TestClient(create_app(radar_dir=tmp_path))
    for headers in ({}, {"X-Medradar-Selfcheck": "1"}):
        response = client.get("/ops", headers=headers)
        assert response.status_code == 200, response.text[:300]
        assert "运维状态" in response.text and "tc2-http-route" in response.text
        assert pages.OPS_OUTSIDE_SLOT not in response.text
