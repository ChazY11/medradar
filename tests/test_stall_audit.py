"""stall_audit 的 in_sync 分支：多晚混合 gap 不得判为已同步。

第 114 轮：只看最新一晚 gap==0 不够，history 里前几晚仍有 gap 说明索引还在追赶。
这条测试守住「整段 history 的 gap 都为 0 才算同步」这一分界。
"""

from __future__ import annotations

import tools.stall_audit as stall_audit


def _fake_read(payload):
    def _read(directory=None):
        return payload
    return _read


def test_mixed_history_gap_is_not_in_sync(monkeypatch):
    """最新一晚 gap==0 但前几晚有 gap：不得进 in_sync，应判停摆。"""
    payload = {
        "available": True,
        "deltas": [{
            "step": "search index",
            "streak": 4,
            "counts": {"indexed": 0, "gap": 0},
            "history": [{"gap": 0}, {"gap": 12}, {"gap": 0}],
        }],
        "steps": [],
    }
    monkeypatch.setattr("medradar.radar.nightly.read", _fake_read(payload))
    result = stall_audit.audit(nights=3)
    assert result["in_sync"] == [], result
    assert [r["step"] for r in result["stalled"]] == ["search index"], result


def test_all_zero_history_gap_is_in_sync(monkeypatch):
    """整段 history 的 gap 都为 0：进 in_sync，不算停摆。"""
    payload = {
        "available": True,
        "deltas": [{
            "step": "search index",
            "streak": 4,
            "counts": {"indexed": 0, "gap": 0},
            "history": [{"gap": 0}, {"gap": 0}, {"gap": 0}],
        }],
        "steps": [],
    }
    monkeypatch.setattr("medradar.radar.nightly.read", _fake_read(payload))
    result = stall_audit.audit(nights=3)
    assert [r["step"] for r in result["in_sync"]] == ["search index"], result
    assert result["stalled"] == [], result
