"""stall_audit 的 in_sync 分支：gap=0 是「已同步」，不是「停了」。

第 283 轮实测：`search index` 连续 11 晚 `indexed: 0` 被判成停摆，而索引是完好的
（udi_model_fts rows == expected == 5,258,131）。现在它自己报 `gap`，gap 为 0 说明
同步完成，必须进 in_sync 而不是 stalled。这条测试守住那个分支。
"""

from __future__ import annotations

from tools.stall_audit import audit


def _ledger(deltas, steps=None):
    return {
        "available": True,
        "dry": False,
        "interrupted": False,
        "deltas": deltas,
        "steps": steps or [],
        "run": "2026-01-01",
    }


def test_gap_zero_is_in_sync_not_stalled(monkeypatch):
    """gap=0 的步骤连续多晚无新增，必须进 in_sync，不能进 stalled。"""
    import medradar.radar.nightly as nightly

    ledger = _ledger([
        {"step": "search index", "streak": 11, "counts": {"indexed": 0, "gap": 0}},
    ])
    monkeypatch.setattr(nightly, "read", lambda directory=None: ledger)

    result = audit("/nonexistent", nights=3)
    assert result["verdict"] == "ok"
    assert result["stalled"] == []
    assert [row["step"] for row in result["in_sync"]] == ["search index"]


def test_gap_positive_is_stalled(monkeypatch):
    """gap>0 说明确实落后，连续多晚无新增就是真停摆。"""
    import medradar.radar.nightly as nightly

    ledger = _ledger([
        {"step": "search index", "streak": 5, "counts": {"indexed": 0, "gap": 42}},
    ])
    monkeypatch.setattr(nightly, "read", lambda directory=None: ledger)

    result = audit("/nonexistent", nights=3)
    assert result["verdict"] == "stalled"
    assert [row["step"] for row in result["stalled"]] == ["search index"]
    assert result["in_sync"] == []
