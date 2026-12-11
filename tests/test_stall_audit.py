"""stall_audit 的「说不了」分支：演练、未跑完、无计数都不能算停摆。

这些分支的共同点是**不产出 stalled**——一旦被删或顺序被改，一次演练夜
就会被页面写成「管道停了」，运维去查一条根本没真跑的采集器。
"""

from __future__ import annotations

import tools.stall_audit as stall_audit


def _patch_read(monkeypatch, payload):
    import medradar.radar.nightly as nightly

    monkeypatch.setattr(nightly, "read", lambda directory=None: payload)


def test_a_dry_run_is_not_evidence_of_a_stall(monkeypatch):
    """演练（dry）夜不能判停摆：三次相同计数的演练曾让工具报停摆。"""
    _patch_read(monkeypatch, {
        "available": True,
        "dry": True,
        "deltas": [{"step": "preprints", "streak": 5, "counts": {"stored": 0}}],
    })
    result = stall_audit.audit("/nonexistent", nights=3)
    assert result["verdict"] == "unknown"
    assert result["stalled"] == []
    assert "演练" in result["reason"]


def test_an_interrupted_run_is_not_a_stall(monkeypatch):
    """没跑完的夜不算停摆：把被杀掉的作业算成源停了，会冤枉源。"""
    _patch_read(monkeypatch, {
        "available": True,
        "interrupted": True,
        "deltas": [{"step": "preprints", "streak": 5, "counts": {"stored": 0}}],
    })
    result = stall_audit.audit("/nonexistent", nights=3)
    assert result["verdict"] == "unknown"
    assert result["stalled"] == []


def test_no_recorded_counts_is_unknown_not_ok(monkeypatch):
    """一次运行没记任何计数时是「说不了」，不能当成 ok（没测量不等于没产出）。"""
    _patch_read(monkeypatch, {"available": True, "deltas": []})
    result = stall_audit.audit("/nonexistent", nights=3)
    assert result["verdict"] == "unknown"
    assert result["stalled"] == []
