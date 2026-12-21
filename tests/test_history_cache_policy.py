"""My Radar history API gets one public cache header; other pages stay no-store."""
from medradar.radar.alpha_gate import cache_policy


def test_history_has_public_cache_policy():
    assert cache_policy("/api/radar/my-radar/history") == b"public, max-age=300"
    assert cache_policy("/api/radar/my-radar/history?days=30") == b"public, max-age=300"
    assert cache_policy("/daily") == b"no-store"
    assert cache_policy("/api/meta") == b"no-store"
