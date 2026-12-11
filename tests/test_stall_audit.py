"""stall_audit 的 in_sync 分支：gap 为 0 是「已同步」，不是「停了」。

第 283 轮实测：`search index` 连续 11 晚 `indexed: 0` 被判成停摆，而索引是完好的
（udi_model_fts rows == expected == 5,258,131）。现在它自己报 `gap`，gap 为 0 说明
同步完成，必须进 in_sync 而不是 stalled。这条分支此前没有测试守着。
"""

from __future__ import annotations

import tools.stall_audit as stall_audit


def _fake_read(data):
    def read(directory=None):
        return data
    return read


def test_gap_zero_goes_to_in_sync_not_stalled(monkeypatch):
    """gap == 0 的步骤必须进 in_sync，且 verdict 不能是 stalled。"""
    import medradar.radar.nightly as nightly

    data = {
        "available": True,
        "dry": False,
        "interrupted": False,
        "deltas": [
            {"step": "search index", "streak": 11, "counts": {"indexed": 0, "gap": 0}},
        ],
        "steps": [{"step": "search index"}],
    }
    monkeypatch.setattr(nightly, "read", _fake_read(data))

    result = stall_audit.audit("/nonexistent", nights=3)
    assert result["verdict"] == "ok"
    assert [row["step"] for row in result["in_sync"]] == ["search index"]
    assert result["stalled"] == []


def test_gap_positive_still_counts_as_stalled(monkeypatch):
    """gap > 0 说明确实没同步完，必须仍进 stalled——否则真停摆会被放过。"""
    import medradar.radar.nightly as nightly

    data = {
        "available": True,
        "dry": False,
        "interrupted": False,
        "deltas": [
            {"step": "search index", "streak": 11, "counts": {"indexed": 0, "gap": 42}},
        ],
        "steps": [{"step": "search index"}],
    }
    monkeypatch.setattr(nightly, "read", _fake_read(data))

    result = stall_audit.audit("/nonexistent", nights=3)
    assert result["verdict"] == "stalled"
    assert [row["step"] for row in result["stalled"]] == ["search index"]
    assert result["in_sync"] == []
