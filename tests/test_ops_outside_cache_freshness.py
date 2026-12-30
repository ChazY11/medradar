r"""A delivered outside reading must appear on /ops at once, not after the 300 s page cache.

Round 202. Production accepted real tc2 beacons and the public API returned `answering` immediately,
while the cached /ops HTML still said no outside observation existed. `/ops` used a fixed `"ops"` key,
so only a TTL expiry or process restart could show a newly written `outside_probe.json`. The beacon
file identity (mtime_ns and size) now belongs in the key, exactly as a new daily brief does for `/`.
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


def test_missing_beacon_is_a_stable_key_and_a_present_one_carries_file_identity(tmp_path):
    assert pages._outside_file_stamp(tmp_path) == "none"
    assert pages._outside_file_stamp(tmp_path) == "none"
    path = _write_beacon(tmp_path, "tc2-shaper", 321)
    stat = path.stat()
    stamp = pages._outside_file_stamp(tmp_path)
    assert stamp == f"{stat.st_mtime_ns}:{stat.st_size}"
    assert pages._outside_file_stamp(tmp_path) == stamp


def test_env_fallback_resolves_the_same_beacon_for_the_key_and_the_reader(tmp_path, monkeypatch):
    _write_beacon(tmp_path, "tc2-env", 777)
    monkeypatch.setenv("MEDRADAR_RADAR_DIR", str(tmp_path))
    stamp = pages._outside_file_stamp()
    assert stamp != "none"
    assert pages._outside_file_stamp(".") == stamp
    assert pages._outside_file_stamp(tmp_path) == stamp
    html = pages._outside_block(".")
    assert "tc2-env" in html and "777" in html


def test_first_and_replaced_beacon_are_visible_without_waiting_for_ttl(tmp_path):
    cache: dict = {}

    def serve() -> str:
        key = f"ops:outside={pages._outside_file_stamp(tmp_path)}"
        return pages.single_flight(cache, key, pages.PAGE_TTL, lambda: pages._outside_block(tmp_path))

    # The old defect: an unmeasured page is cached first, then the first beacon arrives.
    assert "还没有站外持续观测" in serve()
    path = _write_beacon(tmp_path, "tc2-first", 111)
    first_stat = path.stat()
    first_key = f"ops:outside={pages._outside_file_stamp(tmp_path)}"
    first = serve()
    assert "tc2-first" in first and "111" in first
    assert len(cache) == 2  # none, then the first file identity

    # Unchanged file still hits its own cache entry.
    assert serve() == first
    assert len(cache) == 2

    # Atomic beacon replacements normally change mtime_ns. Pin a change even when the new JSON has
    # exactly the same byte length, so size alone cannot be what refreshes the page.
    path = _write_beacon(tmp_path, "tc2-other", 222)
    second_stat = path.stat()
    assert second_stat.st_size == first_stat.st_size
    bumped = first_stat.st_mtime_ns + 1_250_000
    os.utime(path, ns=(first_stat.st_atime_ns, bumped))
    assert path.stat().st_mtime_ns == bumped
    second_key = f"ops:outside={pages._outside_file_stamp(tmp_path)}"
    assert second_key != first_key
    second = serve()
    assert "tc2-other" in second and "222" in second
    assert len(cache) == 3  # new identity, without waiting for PAGE_TTL


def test_ops_route_no_longer_uses_a_fixed_cache_key():
    source = (ROOT / "medradar" / "radar" / "pages.py").read_text(encoding="utf-8")
    assert 'cached("ops", PAGE_TTL' not in source
    assert 'ops_key = f"ops:outside={_outside_file_stamp(radar_dir)}"' in source
    assert "body = cached(ops_key, PAGE_TTL, render)" in source
    # Each replacement drops older ops identities instead of retaining one rendered page per beacon.
    assert 'stale_key.startswith("ops:outside=") and stale_key != ops_key' in source
