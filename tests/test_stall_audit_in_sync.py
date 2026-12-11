"""`search index` 连续多晚 indexed:0 但 gap==0 时，是「已同步」不是「停摆」。

第 283 轮实测：udi_model_fts rows == expected == 5,258,131，0 新增正是同步完成后的
正确答案，旧版却把它判成停摆。这条测试守住那个分支。
"""

from __future__ import annotations

import tools.stall_audit as stall_audit


def _fake_read(payload):
    def read(_directory=None):
        return payload

    return read


def test_gap_zero_is_in_sync_not_stalled(monkeypatch):
    payload = {
        "available": True,
        "deltas": [
            {"step": "search index", "streak": 11, "counts": {"indexed": 0, "gap": 0}},
        ],
        "steps": [{"step": "search index"}],
    }
    monkeypatch.setattr("medradar.radar.nightly.read", _fake_read(payload))
    result = stall_audit.audit("/nonexistent", nights=3)
    assert result["verdict"] == "ok"
    assert result["stalled"] == []
    assert [row["step"] for row in result["in_sync"]] == ["search index"]


def test_gap_positive_still_counts_as_stalled(monkeypatch):
    payload = {
        "available": True,
        "deltas": [
            {"step": "search index", "streak": 11, "counts": {"indexed": 0, "gap": 42}},
        ],
        "steps": [{"step": "search index"}],
    }
    monkeypatch.setattr("medradar.radar.nightly.read", _fake_read(payload))
    result = stall_audit.audit("/nonexistent", nights=3)
    assert result["verdict"] == "stalled"
    assert [row["step"] for row in result["stalled"]] == ["search index"]
    assert result["in_sync"] == []
