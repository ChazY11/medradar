"""stall_audit 的 in_sync 判据：整段 history 的 gap 都为 0 才算已同步。

第 698 轮：audit() 里 in_sync 分支要求 `all(int(h.get("gap") or 0) == 0 for h in history)`
（第 114 轮注释）。若实现退化成只看最新一晚 gap==0，索引仍在追赶的管道会被
记进 in_sync 而不是 stalled，停摆被静默吞掉——正是这个工具要防的假结论。
"""

from __future__ import annotations

import medradar.radar.nightly as nightly
import tools.stall_audit as stall_audit


def _fake_read(payload):
    def read(directory=None):
        return payload
    return read


def test_gap_zero_all_history_is_in_sync(monkeypatch):
    """整段 history 的 gap 都为 0：记进 in_sync，不算停摆。"""
    payload = {
        "available": True,
        "deltas": [{
            "step": "search index", "streak": 5,
            "counts": {"indexed": 0, "gap": 0},
            "history": [{"gap": 0}, {"gap": 0}, {"gap": 0}],
        }],
        "steps": [{"step": "search index"}],
    }
    monkeypatch.setattr(nightly, "read", _fake_read(payload))
    result = stall_audit.audit("/nonexistent", nights=3)
    assert result["verdict"] == "ok", result
    assert [r["step"] for r in result["in_sync"]] == ["search index"], result
    assert result["stalled"] == [], result


def test_gap_zero_latest_but_history_has_gap_is_stalled(monkeypatch):
    """最新一晚 gap==0 但 history 里前几晚仍有 gap：索引还在追赶，必须算停摆。

    若实现退化成只看最新一晚，这条管道会被记进 in_sync，停摆被静默吞掉。
    """
    payload = {
        "available": True,
        "deltas": [{
            "step": "search index", "streak": 5,
            "counts": {"indexed": 0, "gap": 0},
            "history": [{"gap": 0}, {"gap": 120}, {"gap": 0}],
        }],
        "steps": [{"step": "search index"}],
    }
    monkeypatch.setattr(nightly, "read", _fake_read(payload))
    result = stall_audit.audit("/nonexistent", nights=3)
    assert result["in_sync"] == [], result
    assert [r["step"] for r in result["stalled"]] == ["search index"], result
