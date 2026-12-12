"""in_sync 分支：只有整段 history 的 gap 都为 0 才算「已同步」。

第 114 轮注释：只看最新一晚 gap==0 不够——history 里前几晚仍有 gap，
说明索引还在追赶，不是「已同步」。这条判据没有测试守住，一旦被改回
只看最新一晚，追赶中的索引会被误报成同步，正是 stall_audit 要防的假结论。
"""

from __future__ import annotations

import tools.stall_audit as stall_audit


def _fake_read(payload):
    def read(_directory=None):
        return payload
    return read


def _payload(history):
    return {
        "available": True,
        "dry": False,
        "interrupted": False,
        "deltas": [
            {"step": "search index", "streak": 5, "counts": {"indexed": 0, "gap": 0},
             "history": history},
        ],
        "steps": [],
    }


def test_in_sync_when_all_history_gap_zero(monkeypatch):
    """整段 history 的 gap 都为 0：判为已同步，不进 stalled。"""
    import medradar.radar.nightly as nightly
    monkeypatch.setattr(nightly, "read", _fake_read(_payload([{"gap": 0}, {"gap": 0}, {"gap": 0}])))
    result = stall_audit.audit("/nonexistent", nights=3)
    assert result["verdict"] == "ok", result
    assert [row["step"] for row in result["in_sync"]] == ["search index"], result
    assert result["stalled"] == [], result


def test_not_in_sync_when_history_has_gap(monkeypatch):
    """history 里前几晚仍有 gap：索引还在追赶，不能算已同步，应进 stalled。"""
    import medradar.radar.nightly as nightly
    monkeypatch.setattr(nightly, "read", _fake_read(_payload([{"gap": 0}, {"gap": 12}, {"gap": 0}])))
    result = stall_audit.audit("/nonexistent", nights=3)
    assert result["in_sync"] == [], result
    assert [row["step"] for row in result["stalled"]] == ["search index"], result
