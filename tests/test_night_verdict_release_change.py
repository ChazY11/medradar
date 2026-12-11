"""夜间运行撞上 deploy 时，结论必须是「量不了」，不是「失败了」。

第 274 轮实测：`map` / `radar run` / `deploy drift` 三步非 ok，时间点全部落在 deploy 切换
`releases/app-intel` 符号链接的窗口里。那次运行读到半旧半新的代码——它的结论无效，
但旧判定印成「跑完了，但有 3 步不是 ok」，看起来像数据失败。
"""

from __future__ import annotations

import json
from datetime import datetime, timedelta, timezone

from tools import night_verdict


def _write(path, rows):
    path.write_text("\n".join(json.dumps(r, ensure_ascii=False) for r in rows) + "\n", encoding="utf-8")


def test_a_release_change_makes_the_run_invalid_not_failed(tmp_path):
    now = datetime.now(timezone.utc)
    at = lambda minutes: (now - timedelta(minutes=minutes)).isoformat()  # noqa: E731
    _write(tmp_path / "nightly.jsonl", [
        {"at": at(30), "step": "map", "ok": False, "run": "r1", "note": ""},
        {"at": at(20), "step": "radar run", "ok": False, "run": "r1", "note": "退出 1"},
        {"at": at(10), "step": "release", "ok": False, "run": "r1",
         "note": "运行期间 release 变了：a → b"},
        {"at": at(5), "step": "done", "ok": True, "run": "r1", "note": "9 records"},
    ])
    result = night_verdict.verdict(tmp_path)
    assert result["verdict"] == "invalid", result
    assert "跨了一次发布" in result["reason"]


def test_plain_failures_still_fail(tmp_path):
    now = datetime.now(timezone.utc)
    at = lambda minutes: (now - timedelta(minutes=minutes)).isoformat()  # noqa: E731
    _write(tmp_path / "nightly.jsonl", [
        {"at": at(30), "step": "map", "ok": False, "run": "r2", "note": ""},
        {"at": at(5), "step": "done", "ok": True, "run": "r2", "note": ""},
    ])
    assert night_verdict.verdict(tmp_path)["verdict"] == "failed"