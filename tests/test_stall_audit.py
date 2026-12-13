"""stall_audit 的 in_sync 分支：只有整段 history 的 gap 都为 0 才算已同步。

第 114 轮修过一次：只看最新一晚 gap==0 会把「索引还在追赶」误判成「已同步」，
从而把真停摆从 stalled 里放走。这条分界必须由测试守住。
"""

from __future__ import annotations

import tools.stall_audit as stall_audit


def _fake_read(data):
    def read(_directory=None):
        return data
    return read


def test_in_sync_requires_all_history_gap_zero(monkeypatch):
    """history 里有一晚 gap>0 时，不能进 in_sync，必须进 stalled。"""
    data = {
        "available": True,
        "deltas": [{
            "step": "search index",
            "streak": 5,
            "counts": {"indexed": 0, "gap": 0},
            "history": [{"gap": 0}, {"gap": 12}, {"gap": 0}],
        }],
        "steps": [{"step": "search index"}],
    }
    monkeypatch.setattr("medradar.radar.nightly.read", _fake_read(data))
    result = stall_audit.audit("/nonexistent", nights=3)
    assert result["in_sync"] == [], result
    assert [row["step"] for row in result["stalled"]] == ["search index"], result


def test_in_sync_when_every_night_gap_zero(monkeypatch):
    """整段 history 的 gap 都为 0 时，进 in_sync，不进 stalled。"""
    data = {
        "available": True,
        "deltas": [{
            "step": "search index",
            "streak": 5,
            "counts": {"indexed": 0, "gap": 0},
            "history": [{"gap": 0}, {"gap": 0}, {"gap": 0}],
        }],
        "steps": [{"step": "search index"}],
    }
    monkeypatch.setattr("medradar.radar.nightly.read", _fake_read(data))
    result = stall_audit.audit("/nonexistent", nights=3)
    assert [row["step"] for row in result["in_sync"]] == ["search index"], result
    assert result["stalled"] == [], result


def test_mixed_steps_split_between_in_sync_and_stalled(monkeypatch):
    """同一晚两个索引步骤：一个 history 全 0、一个含 gap>0，必须分别落位。"""
    data = {
        "available": True,
        "deltas": [
            {
                "step": "search index",
                "streak": 5,
                "counts": {"indexed": 0, "gap": 0},
                "history": [{"gap": 0}, {"gap": 0}, {"gap": 0}],
            },
            {
                "step": "udi index",
                "streak": 4,
                "counts": {"indexed": 0, "gap": 0},
                "history": [{"gap": 0}, {"gap": 7}, {"gap": 0}],
            },
        ],
        "steps": [{"step": "search index"}, {"step": "udi index"}],
    }
    monkeypatch.setattr("medradar.radar.nightly.read", _fake_read(data))
    result = stall_audit.audit("/nonexistent", nights=3)
    assert [row["step"] for row in result["in_sync"]] == ["search index"], result
    assert [row["step"] for row in result["stalled"]] == ["udi index"], result
