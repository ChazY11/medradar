"""R54: graph.summary() 走 snapshot_cached（原来直接 snapshot() 在生产量到 34.6 秒，/api/radar/health 超时 502）."""
from __future__ import annotations

import sys
from types import SimpleNamespace

sys.path.insert(0, ".")
from medradar.radar.graph import TechnologyGraph  # noqa: E402


class _Query:
    def snapshot(self):
        raise AssertionError("summary() 不应调用慢的 snapshot()")

    def snapshot_cached(self):
        return {"known_at": "2026-12-14T00:00:00Z",
                "nodes": [{"node_type": "company"}, {"node_type": "company"}, {"node_type": "device"}],
                "edges": [{"edge_type": "MANUFACTURES", "attrs": {"confirmation": "confirmed"}}]}


def test_summary_uses_the_cached_snapshot_path():
    graph = TechnologyGraph.__new__(TechnologyGraph)
    graph.query = _Query()
    graph.taxonomy = SimpleNamespace(version="v1", fingerprint="fp")
    graph.store = SimpleNamespace(count=lambda kind: 7)
    out = graph.summary()
    assert out["nodes"] == 3
    assert out["edges"] == 1
    assert out["nodes_by_type"]["company"] == 2
    assert out["edges_by_type"]["MANUFACTURES"] == 1
