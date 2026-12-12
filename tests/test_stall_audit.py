"""stall_audit 的 in_sync 分支：gap 为 0 才算已同步，缺 gap 或 gap>0 仍是停摆。

第 283 轮给 `search index` 加了 gap 判据：连续多晚 indexed 0 但 gap==0 是同步完成，
不是停摆。这条分界若被改坏，真停摆会被静默记成「已同步」而消失——正是它要防的错。
"""

from __future__ import annotations

from tools.stall_audit import audit


def _fake_read(payload):
    def read(_directory=None):
        return payload
    return read


def test_gap_zero_is_in_sync_not_stalled(monkeypatch):
    """gap==0 且 streak>=nights：进 in_sync，不进 stalled。"""
    import medradar.radar.nightly as nightly
    payload = {"available": True, "deltas": [
        {"step": "search index", "streak": 5, "counts": {"indexed": 0, "gap": 0}},
    ], "steps": []}
    monkeypatch.setattr(nightly, "read", _fake_read(payload))
    result = audit("/nonexistent", nights=3)
    assert result["verdict"] == "ok"
    assert [r["step"] for r in result["in_sync"]] == ["search index"]
    assert result["stalled"] == []


def test_gap_positive_is_stalled(monkeypatch):
    """gap>0 说明真有缺口，即使 streak>=nights 也必须进 stalled。"""
    import medradar.radar.nightly as nightly
    payload = {"available": True, "deltas": [
        {"step": "search index", "streak": 5, "counts": {"indexed": 0, "gap": 42}},
    ], "steps": []}
    monkeypatch.setattr(nightly, "read", _fake_read(payload))
    result = audit("/nonexistent", nights=3)
    assert result["verdict"] == "stalled"
    assert [r["step"] for r in result["stalled"]] == ["search index"]
    assert result["in_sync"] == []


def test_missing_gap_key_is_stalled(monkeypatch):
    """旧账本没有 gap 键：不能当成已同步，必须进 stalled。"""
    import medradar.radar.nightly as nightly
    payload = {"available": True, "deltas": [
        {"step": "search index", "streak": 5, "counts": {"indexed": 0}},
    ], "steps": []}
    monkeypatch.setattr(nightly, "read", _fake_read(payload))
    result = audit("/nonexistent", nights=3)
    assert result["verdict"] == "stalled"
    assert [r["step"] for r in result["stalled"]] == ["search index"]
    assert result["in_sync"] == []
