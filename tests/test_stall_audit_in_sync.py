"""「索引已同步」不是「停了」。

第 283 轮实测：`search index` 连续 11 晚报 `indexed: 0`，`stall_audit` 判它停摆。
而索引是完好的——`udi_model_fts` 的 rows == expected == 5,258,131，
**0 新增正是同步完成后的正确答案**。判据要能分清「没活干」与「没干活」。
"""

from __future__ import annotations

import json
from datetime import datetime, timedelta, timezone

from tools import stall_audit


def _ledger(tmp_path, rows):
    (tmp_path / "nightly.jsonl").write_text(
        "\n".join(json.dumps(r, ensure_ascii=False) for r in rows) + "\n", encoding="utf-8")


def _row(at, step, counts):
    return {"at": at, "step": step, "ok": True, "run": "r1", "note": "", "counts": counts}


def test_a_synced_index_is_not_a_stall(tmp_path):
    now = datetime.now(timezone.utc)
    at = lambda d: (now - timedelta(days=d)).isoformat()  # noqa: E731
    _ledger(tmp_path, [
        _row(at(3), "search index", {"st": 0, "gap": 0}),
        _row(at(2), "search index", {"st": 0, "gap": 0}),
        _row(at(1), "search index", {"st": 0, "gap": 0}),
        {"at": at(0), "step": "done", "ok": True, "run": "r1", "note": ""},
    ])
    result = stall_audit.audit(tmp_path, nights=3)
    names = {row["step"] for row in result["stalled"]}
    assert "search index" not in names, result
    assert any(row["step"] == "search index" for row in result["in_sync"])


def test_a_flat_count_with_a_real_gap_still_stalls(tmp_path):
    now = datetime.now(timezone.utc)
    at = lambda d: (now - timedelta(days=d)).isoformat()  # noqa: E731
    _ledger(tmp_path, [
        _row(at(3), "search index", {"st": 0, "gap": 12}),
        _row(at(2), "search index", {"st": 0, "gap": 12}),
        _row(at(1), "search index", {"st": 0, "gap": 12}),
        {"at": at(0), "step": "done", "ok": True, "run": "r1", "note": ""},
    ])
    result = stall_audit.audit(tmp_path, nights=3)
    assert "search index" in {row["step"] for row in result["stalled"]}, result