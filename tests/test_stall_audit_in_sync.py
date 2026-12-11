"""stall_audit 的 in_sync 分支：gap=0 是「已同步」，不是「停了」。

第 283 轮实测：`search index` 连续 11 晚 `indexed: 0` 被判成停摆，而索引是完好的
（udi_model_fts rows == expected == 5,258,131）。这段分支此前没有测试。
"""

from __future__ import annotations

import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))

from tools import stall_audit  # noqa: E402


def _ledger(monkeypatch, deltas):
    """让 audit() 读到一份假账本，不碰真实目录。"""
    import medradar.radar.nightly as nightly

    monkeypatch.setattr(nightly, "read", lambda _dir: {
        "available": True, "dry": False, "interrupted": False,
        "deltas": deltas, "steps": [{"step": row["step"]} for row in deltas],
        "run": "2026-01-01",
    })


def test_gap_zero_is_in_sync_not_stalled(monkeypatch):
    _ledger(monkeypatch, [
        {"step": "search index", "streak": 11, "counts": {"indexed": 0, "gap": 0}},
    ])
    result = stall_audit.audit("/nonexistent", nights=3)
    assert result["verdict"] == "ok"
    assert result["stalled"] == []
    assert [row["step"] for row in result["in_sync"]] == ["search index"]


def test_gap_positive_is_still_stalled(monkeypatch):
    """gap>0 说明索引缺行——那才是真停摆，不能被 in_sync 分支吞掉。"""
    _ledger(monkeypatch, [
        {"step": "search index", "streak": 11, "counts": {"indexed": 0, "gap": 42}},
    ])
    result = stall_audit.audit("/nonexistent", nights=3)
    assert result["verdict"] == "stalled"
    assert [row["step"] for row in result["stalled"]] == ["search index"]
    assert result["in_sync"] == []
