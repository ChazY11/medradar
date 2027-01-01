"""Scholar response cache must stay disposable and bounded, not fill the production disk."""
from __future__ import annotations

import json
import os
import time

from medradar.radar import scholar_external as se


def _age(path, seconds: int, now: float) -> None:
    stamp = now - seconds
    os.utime(path, (stamp, stamp))


def test_prune_removes_only_expired_regular_response_json(tmp_path):
    now = time.time()
    cache = tmp_path / "scholar"
    cache.mkdir()
    expired = cache / "expired.json"
    fresh = cache / "fresh.json"
    health = cache / "health.json"
    other = cache / "latest.xml"
    folder = cache / "folder.json"
    for path, text in ((expired, "{}"), (fresh, "{}"), (health, "{}"), (other, "<x/>")):
        path.write_text(text, encoding="utf-8")
    folder.mkdir()
    old = se.CACHE_TTL + se.CACHE_PRUNE_GRACE_SECONDS + 120
    _age(expired, old, now)
    _age(health, old * 2, now)
    _age(other, old * 2, now)
    _age(fresh, 60, now)

    removed = se._prune_expired_cache(cache, now=now)

    assert removed == 1
    assert not expired.exists()
    assert fresh.exists() and health.exists() and other.exists() and folder.is_dir()


def test_prune_is_bounded_to_batch_budget_per_pass(tmp_path):
    now = time.time()
    old = se.CACHE_TTL + se.CACHE_PRUNE_GRACE_SECONDS + 120
    for index in range(7):
        path = tmp_path / f"expired-{index}.json"
        path.write_text("{}", encoding="utf-8")
        _age(path, old, now)

    assert se._prune_expired_cache(tmp_path, now=now, max_remove=3) == 3
    assert len(list(tmp_path.glob("expired-*.json"))) == 4
    assert se._prune_expired_cache(tmp_path, now=now, max_remove=10) == 4
    assert not list(tmp_path.glob("expired-*.json"))


def test_get_json_runs_eviction_and_preserves_fresh_entries(tmp_path, monkeypatch):
    now = time.time()
    old = se.CACHE_TTL + se.CACHE_PRUNE_GRACE_SECONDS + 120
    stale = tmp_path / "stale.json"
    fresh = tmp_path / "fresh.json"
    stale.write_text("{}", encoding="utf-8")
    fresh.write_text("{}", encoding="utf-8")
    _age(stale, old, now)
    _age(fresh, 60, now)
    monkeypatch.setattr(se, "CACHE_DIR", tmp_path)
    monkeypatch.setattr(se, "_cache_last_prune_at", 0.0)

    class Response:
        def __enter__(self):
            return self

        def __exit__(self, *exc):
            return False

        def read(self):
            return json.dumps({"result": {"uids": ["123"]}}).encode("utf-8")

    monkeypatch.setattr(se.urllib.request, "urlopen", lambda req, timeout=None: Response())
    url = "https://example.invalid/scholar-cache-expiry"

    assert se._get_json(url) == {"result": {"uids": ["123"]}}
    assert not stale.exists(), "an expired response past TTL+grace must be evicted during retrieval"
    assert fresh.exists(), "a fresh response must survive housekeeping"
    assert se._cache_path(url).exists(), "the response just fetched must be cached"


def test_prune_is_throttled_and_housekeeping_failure_never_breaks_fetch(tmp_path, monkeypatch):
    cache = tmp_path / "scholar"
    cache.mkdir()
    monkeypatch.setattr(se, "CACHE_DIR", cache)
    monkeypatch.setattr(se, "_cache_last_prune_at", 0.0)
    calls = []
    monkeypatch.setattr(se, "_prune_expired_cache", lambda: calls.append(1) or 2)
    clock = [1000.0]
    monkeypatch.setattr(se.time, "monotonic", lambda: clock[0])

    assert se._maybe_prune_cache() == 2
    assert se._maybe_prune_cache() == 0
    assert len(calls) == 1
    clock[0] += se.CACHE_PRUNE_INTERVAL_SECONDS + 0.1
    assert se._maybe_prune_cache() == 2
    assert len(calls) == 2

    class Response:
        def __enter__(self):
            return self

        def __exit__(self, *exc):
            return False

        def read(self):
            return b"{\"ok\": true}"

    monkeypatch.setattr(se.urllib.request, "urlopen", lambda req, timeout=None: Response())
    broken = lambda: (_ for _ in ()).throw(OSError("cache housekeeping unavailable"))
    monkeypatch.setattr(se, "_maybe_prune_cache", broken)
    assert se._get_json("https://example.invalid/unavailable-cleanup") == {"ok": True}
