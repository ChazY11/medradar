"""stall_audit 的 in_sync 分支：gap=0 是「已同步」，不是「停了」。

第 283 轮实测：`search index` 连续 11 晚 `indexed: 0` 被判成停摆，而索引是完好的
（rows == expected == 5,258,131）。现在它自己报 `gap`，gap 为 0 说明已同步。
这条分支没有测试守着，改坏了就会重新误报。
"""

from __future__ import annotations

import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))

from tools.stall_audit import audit  # noqa: E402


def _fake_nightly(monkeypatch, deltas):
    """把 medradar.radar.nightly.read 换成返回一份已完成的账本。"""
    import medradar.radar.nightly as nightly

    monkeypatch.setattr(nightly, "read", lambda directory=None: {
        "available": True, "dry": False, "interrupted": False,
        "deltas": deltas, "steps": [{"step": row["step"]} for row in deltas],
        "run": "2026-01-01",
    })


def test_gap_zero_is_in_sync_not_stalled(monkeypatch):
    """gap=0 且连续多晚无新增：进 in_sync，不进 stalled，verdict 仍是 ok。"""
    _fake_nightly(monkeypatch, [
        {"step": "search index", "streak": 11, "counts": {"indexed": 0, "gap": 0}},
    ])
    result = audit("/nonexistent", nights=3)
    assert result["verdict"] == "ok"
    assert result["stalled"] == []
    assert [row["step"] for row in result["in_sync"]] == ["search index"]


def test_gap_positive_is_stalled(monkeypatch):
    """gap>0 说明索引落后，连续多晚无新增就是真停摆。"""
    _fake_nightly(monkeypatch, [
        {"step": "search index", "streak": 11, "counts": {"indexed": 0, "gap": 42}},
    ])
    result = audit("/nonexistent", nights=3)
    assert result["verdict"] == "stalled"
    assert [row["step"] for row in result["stalled"]] == ["search index"]
    assert result["in_sync"] == []
