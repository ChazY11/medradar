"""自动合并闸门：任何一条判据不满足都必须拒绝，且不产生副作用。"""

from __future__ import annotations

import json

from tools.ops import agent_merge


def _stub(monkeypatch, *, checks, files, diff, merged_today=0):
    def fake_run(cmd, cwd):
        joined = " ".join(cmd)
        if "pr checks" in joined:
            return 0, json.dumps(checks)
        if "--name-only" in joined:
            return 0, "\n".join(files)
        if "pr diff" in joined:
            return 0, diff
        return 0, ""

    monkeypatch.setattr(agent_merge, "_run", fake_run)
    monkeypatch.setattr(agent_merge, "_merged_today", lambda repo: merged_today)


def _green(n=15):
    return [{"name": f"job{i}", "state": "SUCCESS", "bucket": "pass"} for i in range(n)]


def test_green_ci_and_small_diff_is_ready(monkeypatch, tmp_path):
    _stub(monkeypatch, checks=_green(), files=["medradar/radar/x.py"],
          diff="+a\n-b")
    ok, reason = agent_merge.check_ready(tmp_path, 1)
    assert ok and reason == "ready", reason


def test_pending_or_failed_checks_block(monkeypatch, tmp_path):
    checks = _green(14) + [{"name": "slow", "state": "IN_PROGRESS", "bucket": "pending"}]
    _stub(monkeypatch, checks=checks, files=["a.py"], diff="+a")
    ok, reason = agent_merge.check_ready(tmp_path, 2)
    assert not ok and "not green" in reason, reason


def test_too_few_checks_blocks(monkeypatch, tmp_path):
    _stub(monkeypatch, checks=_green(3), files=["a.py"], diff="+a")
    ok, reason = agent_merge.check_ready(tmp_path, 3)
    assert not ok and "refusing to merge blind" in reason, reason


def test_protected_paths_block(monkeypatch, tmp_path):
    for path in (".github/workflows/ci.yml", "deploy/systemd/x.service", "tools/deploy.py",
                 "docs/DATA_STRATEGY.md"):
        _stub(monkeypatch, checks=_green(), files=[path], diff="+a")
        ok, reason = agent_merge.check_ready(tmp_path, 4)
        assert not ok and "protected path" in reason, (path, reason)


def test_large_diff_blocks(monkeypatch, tmp_path):
    _stub(monkeypatch, checks=_green(), files=["a.py"], diff="+x\n" * 900)
    ok, reason = agent_merge.check_ready(tmp_path, 5)
    assert not ok and "too large" in reason, reason


def test_deleting_a_test_file_blocks(monkeypatch, tmp_path):
    # 真实 git diff 的删除是三行：diff --git / deleted file mode / --- a/<path>
    diff = ("diff --git a/tests/test_x.py b/tests/test_x.py\n"
            "deleted file mode 100644\n"
            "--- a/tests/test_x.py\n"
            "+++ /dev/null\n")
    _stub(monkeypatch, checks=_green(), files=["tests/test_x.py"], diff=diff)
    ok, reason = agent_merge.check_ready(tmp_path, 6)
    assert not ok and "test file" in reason, reason


def test_fewer_assertions_blocks(monkeypatch, tmp_path):
    _stub(monkeypatch, checks=_green(), files=["tests/test_y.py"],
          diff="+def test_a():\n+    pass\n-    assert x == 1\n-    assert y == 2\n")
    ok, reason = agent_merge.check_ready(tmp_path, 7)
    assert not ok and "assertions would decrease" in reason, reason


def test_daily_quota_blocks(monkeypatch, tmp_path):
    _stub(monkeypatch, checks=_green(), files=["a.py"], diff="+a",
          merged_today=agent_merge.MAX_MERGES_PER_DAY)
    ok, reason = agent_merge.check_ready(tmp_path, 8)
    assert not ok and "quota" in reason, reason


def test_dry_run_never_merges(monkeypatch, tmp_path):
    _stub(monkeypatch, checks=_green(), files=["a.py"], diff="+a")
    called = {"n": 0}

    def fake_run(cmd, cwd):
        joined = " ".join(cmd)
        if "pr merge" in joined:
            called["n"] += 1
            return 0, ""
        if "pr checks" in joined:
            return 0, json.dumps(_green())
        if "--name-only" in joined:
            return 0, "a.py"
        return 0, "+a"

    monkeypatch.setattr(agent_merge, "_run", fake_run)
    monkeypatch.setattr(agent_merge, "_merged_today", lambda repo: 0)
    result = agent_merge.merge(tmp_path, 9, apply=False)
    assert result["merged"] is False and "dry-run" in result["reason"]
    assert called["n"] == 0, "dry-run 不许真的调用 gh pr merge"

def test_the_quota_counts_only_this_node(tmp_path):
    """配额只数本机账本，不数别人合进 main 的提交。

    实测踩过：第一版数 `git log --since=midnight` 里的 squash 提交，把人和其它会话的也算了，
    第一次 dry-run 就误报 `quota reached (6)`，而本机一次都没合过。
    """
    assert agent_merge._merged_today(tmp_path) == 0
    ledger = tmp_path / "logs" / "agent" / "merges.jsonl"
    ledger.parent.mkdir(parents=True)
    ledger.write_text("{\"at\": \"2000-01-01T00:00:00Z\", \"pr\": 1}\n", encoding="utf-8")
    assert agent_merge._merged_today(tmp_path) == 0, "历史日期不算今天"
    agent_merge._record_merge(tmp_path, 2)
    assert agent_merge._merged_today(tmp_path) == 1


def test_the_merge_ledger_lives_at_the_repo_toplevel_not_the_cwd(monkeypatch, tmp_path):
    """第 266 轮实测：在 worktree 里合并时账本会写错地方，配额因此可被绕过。"""
    toplevel = tmp_path / "toplevel"
    nested = toplevel / "some" / "worktree"
    nested.mkdir(parents=True)
    monkeypatch.delenv("AGENT_LEDGER_ROOT", raising=False)
    monkeypatch.setattr(agent_merge, "_run",
                        lambda cmd, cwd: (0, f"{toplevel}\n"))
    assert agent_merge._ledger(nested) == toplevel / "logs" / "agent" / "merges.jsonl"


def test_the_ledger_root_can_be_pinned_by_env(monkeypatch, tmp_path):
    monkeypatch.setenv("AGENT_LEDGER_ROOT", str(tmp_path))
    assert agent_merge._ledger(tmp_path / "elsewhere") == tmp_path / "logs" / "agent" / "merges.jsonl"