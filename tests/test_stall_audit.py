"""stall_audit 的 dry 分支：演练夜不能算停摆。

stall_audit.audit() 在账本标记 dry 时返回 verdict=unknown，理由写明「最近一次是演练」。
若有人删掉这条分支，一次演练（计数与上次完全相同）会被判成 stalled，运维去追一条
根本没真正运行的管道——这正是第 75 轮实测踩过的形状。
"""

from __future__ import annotations

import tools.stall_audit as stall_audit


def test_dry_run_is_not_a_stall(monkeypatch):
    """账本 dry=True 时，即便有连续多晚相同的计数，也必须判 unknown 而非 stalled。"""

    def fake_read(_directory):
        return {
            "available": True,
            "dry": True,
            "deltas": [
                {"step": "preprints", "streak": 5, "counts": {"stored": 0}},
            ],
            "steps": [{"step": "preprints"}],
        }

    monkeypatch.setattr("medradar.radar.nightly.read", fake_read)
    result = stall_audit.audit("/nonexistent", nights=3)
    assert result["verdict"] == "unknown"
    assert result["stalled"] == []
    assert "演练" in result["reason"]


def test_dry_branch_precedes_interrupted_and_deltas(monkeypatch):
    """dry 分支必须在 interrupted / deltas 判断之前返回，否则演练夜会被后续逻辑误判。"""

    def fake_read(_directory):
        return {
            "available": True,
            "dry": True,
            "interrupted": True,
            "deltas": [{"step": "x", "streak": 9, "counts": {"n": 0}}],
            "steps": [],
        }

    monkeypatch.setattr("medradar.radar.nightly.read", fake_read)
    result = stall_audit.audit("/nonexistent", nights=3)
    assert result["verdict"] == "unknown"
    assert result["stalled"] == []
