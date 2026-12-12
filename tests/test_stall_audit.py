"""stall_audit 的 in_sync 分支：gap==0 是「已同步」，gap>0 才是真停摆。

第 283 轮实测：`search index` 连续 11 晚 `indexed: 0` 被判成停摆，而索引是完好的
（rows == expected）。现在它自己报 `gap`，gap 为 0 说明已同步。

这条测试守的是**混合形状**：同一轮里既有 gap==0 的同步步骤，又有 gap>0 的真停摆
步骤。若分支写错（把整轮判成 in_sync），真停摆会被静默吞掉。
"""

from __future__ import annotations

import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))

from tools import stall_audit


def _fake_read(payload):
    def read(_directory=None):
        return payload
    return read


def test_gap_zero_is_in_sync_and_gap_positive_is_stalled(monkeypatch):
    """同一轮：gap==0 进 in_sync，gap>0 进 stalled，两者不能互相吞掉。"""
    payload = {
        "available": True,
        "dry": False,
        "interrupted": False,
        "deltas": [
            {"step": "search index", "streak": 5, "counts": {"indexed": 0, "gap": 0}},
            {"step": "recalls", "streak": 4, "counts": {"stored": 0, "gap": 12}},
        ],
        "steps": [],
        "run": "2026-12-12",
    }
    monkeypatch.setattr("medradar.radar.nightly.read", _fake_read(payload))
    result = stall_audit.audit("/nonexistent", nights=3)
    assert result["verdict"] == "stalled"
    stalled_steps = [row["step"] for row in result["stalled"]]
    in_sync_steps = [row["step"] for row in result["in_sync"]]
    assert "recalls" in stalled_steps
    assert "search index" not in stalled_steps
    assert "search index" in in_sync_steps
    assert "recalls" not in in_sync_steps


def test_all_gap_zero_is_ok_not_stalled(monkeypatch):
    """全部 gap==0：verdict 是 ok，不是 stalled。"""
    payload = {
        "available": True,
        "dry": False,
        "interrupted": False,
        "deltas": [
            {"step": "search index", "streak": 6, "counts": {"indexed": 0, "gap": 0}},
        ],
        "steps": [],
        "run": "2026-12-12",
    }
    monkeypatch.setattr("medradar.radar.nightly.read", _fake_read(payload))
    result = stall_audit.audit("/nonexistent", nights=3)
    assert result["verdict"] == "ok"
    assert result["stalled"] == []
    assert [row["step"] for row in result["in_sync"]] == ["search index"]
