"""stall_audit 的 gap 分支：gap==0 是「已同步」，gap>0 是「还在追赶」。

第 283 轮实测：`search index` 连续 11 晚 `indexed: 0` 被判成停摆，而索引是完好的
（rows == expected）。修复是让步骤自己报 `gap`：gap 为 0 说明已同步，不是停了。
这条分界必须由测试守住——条件写反时停摆检查会静默失效。
"""

from __future__ import annotations

import json
from pathlib import Path

from tools.stall_audit import audit


def _write_ledger(tmp_path: Path, deltas: list[dict]) -> Path:
    """写一份最小夜间账本：available、非 dry、非 interrupted、有 deltas。"""
    ledger = {
        "available": True,
        "dry": False,
        "interrupted": False,
        "run": "2026-12-13T02:00:00",
        "steps": [{"step": row["step"]} for row in deltas],
        "deltas": deltas,
    }
    path = tmp_path / "nightly.json"
    path.write_text(json.dumps(ledger, ensure_ascii=False), encoding="utf-8")
    return path


def test_gap_zero_whole_history_is_in_sync_not_stalled(tmp_path, monkeypatch):
    """gap 全为 0：进 in_sync，不进 stalled。"""
    deltas = [{
        "step": "search index", "streak": 11,
        "counts": {"indexed": 0, "gap": 0},
        "history": [{"gap": 0}, {"gap": 0}, {"gap": 0}],
    }]
    path = _write_ledger(tmp_path, deltas)
    monkeypatch.setattr("medradar.radar.nightly.read", lambda _d: json.loads(path.read_text(encoding="utf-8")))
    result = audit(tmp_path, nights=3)
    assert [row["step"] for row in result["in_sync"]] == ["search index"], result
    assert result["stalled"] == [], result


def test_gap_positive_is_stalled_not_in_sync(tmp_path, monkeypatch):
    """gap>0：索引还在追赶，必须进 stalled，绝不能进 in_sync。"""
    deltas = [{
        "step": "search index", "streak": 11,
        "counts": {"indexed": 0, "gap": 42},
        "history": [{"gap": 42}, {"gap": 42}, {"gap": 42}],
    }]
    path = _write_ledger(tmp_path, deltas)
    monkeypatch.setattr("medradar.radar.nightly.read", lambda _d: json.loads(path.read_text(encoding="utf-8")))
    result = audit(tmp_path, nights=3)
    assert result["in_sync"] == [], result
    assert [row["step"] for row in result["stalled"]] == ["search index"], result


def test_gap_zero_latest_but_history_positive_is_stalled(tmp_path, monkeypatch):
    """最新一晚 gap==0 但 history 里仍有 gap：还在追赶，必须进 stalled。"""
    deltas = [{
        "step": "search index", "streak": 11,
        "counts": {"indexed": 0, "gap": 0},
        "history": [{"gap": 0}, {"gap": 7}, {"gap": 0}],
    }]
    path = _write_ledger(tmp_path, deltas)
    monkeypatch.setattr("medradar.radar.nightly.read", lambda _d: json.loads(path.read_text(encoding="utf-8")))
    result = audit(tmp_path, nights=3)
    assert result["in_sync"] == [], result
    assert [row["step"] for row in result["stalled"]] == ["search index"], result
