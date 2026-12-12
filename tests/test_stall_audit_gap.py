"""stall_audit 的 in_sync 分支：多晚混合 gap 不能算「已同步」。

第 114 轮：`search index` 连续多晚 indexed:0，但 history 里前几晚仍有 gap>0，
说明索引还在追赶，不是同步完成。旧逻辑只看最新一晚 gap==0 就判 in_sync，
会把追赶中的索引静默记成「已同步」。这条测试守住修复。
"""

from __future__ import annotations

import medradar.radar.nightly as nightly
from tools.stall_audit import audit


def _fake_read(payload):
    def _read(directory):
        return payload
    return _read


def _base_payload(deltas):
    return {
        "available": True,
        "dry": False,
        "interrupted": False,
        "deltas": deltas,
        "steps": [],
        "run": "2026-12-12",
    }


def test_mixed_history_gap_is_not_in_sync(monkeypatch):
    """最新一晚 gap==0，但 history 里前几晚 gap>0——仍在追赶，不能算已同步。"""
    deltas = [{
        "step": "search index",
        "streak": 5,
        "counts": {"indexed": 0, "gap": 0},
        "history": [{"gap": 0}, {"gap": 120}, {"gap": 0}],
    }]
    monkeypatch.setattr(nightly, "read", _fake_read(_base_payload(deltas)))
    result = audit("/nonexistent", nights=3)
    assert result["in_sync"] == []
    assert [row["step"] for row in result["stalled"]] == ["search index"]


def test_all_history_gap_zero_is_in_sync(monkeypatch):
    """整段 history 的 gap 都为 0——真正同步完成，进 in_sync 不进 stalled。"""
    deltas = [{
        "step": "search index",
        "streak": 5,
        "counts": {"indexed": 0, "gap": 0},
        "history": [{"gap": 0}, {"gap": 0}, {"gap": 0}],
    }]
    monkeypatch.setattr(nightly, "read", _fake_read(_base_payload(deltas)))
    result = audit("/nonexistent", nights=3)
    assert [row["step"] for row in result["in_sync"]] == ["search index"]
    assert result["stalled"] == []
