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


def test_invalid_cli_explains_release_crossing_in_the_last_line_selfcheck_keeps(tmp_path, capsys):
    """Measured selfcheck showed only '不是 ok 的步骤：release', hiding why exit3 was unknown."""
    now = datetime.now(timezone.utc)
    at = lambda minutes: (now - timedelta(minutes=minutes)).isoformat()  # noqa: E731
    _write(tmp_path / "nightly.jsonl", [
        {"at": at(30), "step": "release", "ok": False, "run": "r-cli", "status": "warn",
         "note": "运行期间部署变了：a → b"},
        {"at": at(5), "step": "done", "ok": True, "run": "r-cli", "note": "9 records"},
    ])
    assert night_verdict.main(["--dir", str(tmp_path)]) == 3
    lines = [line.strip() for line in capsys.readouterr().out.splitlines() if line.strip()]
    assert lines[-1] == night_verdict.verdict(tmp_path)["reason"]
    assert "跨了一次发布" in lines[-1] and "重跑一次才知道" in lines[-1]
    assert "不是 ok 的步骤：release" in lines
    # JSON callers still get the structured verdict only.
    assert night_verdict.main(["--dir", str(tmp_path), "--json"]) == 3
    payload = json.loads(capsys.readouterr().out)
    assert payload["verdict"] == "invalid" and payload["failed"] == ["release"]


def test_plain_failures_still_fail(tmp_path):
    now = datetime.now(timezone.utc)
    at = lambda minutes: (now - timedelta(minutes=minutes)).isoformat()  # noqa: E731
    _write(tmp_path / "nightly.jsonl", [
        {"at": at(30), "step": "map", "ok": False, "run": "r2", "note": ""},
        {"at": at(5), "step": "done", "ok": True, "run": "r2", "note": ""},
    ])
    assert night_verdict.verdict(tmp_path)["verdict"] == "failed"

def test_a_step_that_says_it_could_not_measure_is_not_a_failure(tmp_path):
    """`deploy drift` 的备注写着「这次没有量到 drift（不是「有 drift」）」——那是量不了。"""
    now = datetime.now(timezone.utc)
    at = lambda minutes: (now - timedelta(minutes=minutes)).isoformat()  # noqa: E731
    _write(tmp_path / "nightly.jsonl", [
        {"at": at(30), "step": "deploy drift", "ok": False, "run": "r3",
         "note": "deploy_drift.py 退出 1，这次没有量到 drift（不是「有 drift」）"},
        {"at": at(5), "step": "done", "ok": True, "run": "r3", "note": ""},
    ])
    result = night_verdict.verdict(tmp_path)
    assert result["verdict"] == "invalid", result
    assert "量不了" in result["reason"]


def test_a_real_failure_still_fails_even_next_to_a_cannot_say(tmp_path):
    now = datetime.now(timezone.utc)
    at = lambda minutes: (now - timedelta(minutes=minutes)).isoformat()  # noqa: E731
    _write(tmp_path / "nightly.jsonl", [
        {"at": at(30), "step": "deploy drift", "ok": False, "run": "r4",
         "note": "这次没有量到 drift（不是「有 drift」）"},
        {"at": at(20), "step": "papers:index", "ok": False, "run": "r4", "note": "写入失败"},
        {"at": at(5), "step": "done", "ok": True, "run": "r4", "note": ""},
    ])
    assert night_verdict.verdict(tmp_path)["verdict"] == "failed"
