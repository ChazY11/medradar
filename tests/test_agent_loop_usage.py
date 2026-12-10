"""成本记账：没有它，「一直跑」就无法回答「花了多少」。"""

from __future__ import annotations

import json

from tools.ops import agent_loop


def test_usage_is_recorded_per_round(tmp_path):
    log_dir = tmp_path / "agent"
    outcome = {"summary": "did a thing", "verified": True}
    agent_loop._record_usage(log_dir, {"prompt_tokens": 1200, "completion_tokens": 300,
                                       "cached_tokens": 900, "steps": 4, "tool_calls": 7}, outcome)
    rows = [json.loads(line) for line in (log_dir / "usage.jsonl").read_text().splitlines()]
    assert len(rows) == 1
    row = rows[0]
    assert row["prompt_tokens"] == 1200 and row["completion_tokens"] == 300
    assert row["cached_tokens"] == 900 and row["tool_calls"] == 7 and row["steps"] == 4
    assert row["verified"] is True and "did a thing" in row["summary"]


def test_budget_stops_a_runaway_round(monkeypatch, tmp_path):
    """超过 token 上限必须收口，而不是继续烧。"""
    call = {"id": "1", "function": {"name": "run_shell",
                                     "arguments": json.dumps({"cmd": "true"})}}
    spend = {"prompt_tokens": 500_000, "completion_tokens": 100_000}
    responses = [
        {"choices": [{"message": {"content": "", "tool_calls": [call]}}], "usage": spend},
        {"choices": [{"message": {"content": "", "tool_calls": []}}], "usage": spend},
    ]
    monkeypatch.setenv("AGENT_MAX_TOKENS_PER_ROUND", "600000")
    monkeypatch.setattr(agent_loop, "_post", lambda payload: responses.pop(0))
    monkeypatch.setattr(agent_loop, "_context", lambda repo: "state")

    outcome = agent_loop.run_round(tmp_path, "objective", max_steps=5, log_dir=tmp_path / "l")
    assert outcome["verified"] is False
    assert "token budget" in outcome["summary"], outcome

def test_a_round_that_runs_out_of_steps_still_records_usage(monkeypatch, tmp_path):
    """最贵的往往是没收口的轮次：步数耗尽也必须留下花费记录。"""
    call = {"id": "1", "function": {"name": "run_shell",
                                    "arguments": json.dumps({"cmd": "true"})}}
    spend = {"prompt_tokens": 1000, "completion_tokens": 200}
    monkeypatch.setattr(agent_loop, "_post",
                        lambda payload: {"choices": [{"message": {"content": "",
                                                                  "tool_calls": [call]}}],
                                         "usage": spend})
    monkeypatch.setattr(agent_loop, "_context", lambda repo: "state")
    monkeypatch.setenv("AGENT_MAX_TOKENS_PER_ROUND", "999999999")

    log_dir = tmp_path / "l"
    outcome = agent_loop.run_round(tmp_path, "objective", max_steps=2, log_dir=log_dir)
    assert outcome["verified"] is False
    rows = [json.loads(line) for line in (log_dir / "usage.jsonl").read_text().splitlines()]
    assert len(rows) == 1 and rows[0]["steps"] == 2 and rows[0]["tool_calls"] == 2


def test_a_bad_cwd_returns_an_error_instead_of_crashing_the_round(tmp_path):
    """模型猜错 cwd 时，循环必须活下来并让它自己纠正。

    实测：模型把 cwd 设成 /srv/medradar/repo（另一台机器的路径），
    subprocess 抛 FileNotFoundError，而当时只捕获了 TimeoutExpired → 整轮崩溃。
    """
    result = agent_loop._shell(tmp_path, "true", "/srv/medradar/repo")
    # 平台差异：Linux 抛 FileNotFoundError，Windows 抛 NotADirectoryError —— 断言「被捕获」而不是异常类名。
    assert result.startswith("error: "), result
    assert "cwd_used=" in result and "the repository root is" in result, result


def test_a_bare_gh_pr_merge_is_refused(tmp_path):
    """裸 `gh pr merge` 会绕过闸门（CI/受保护路径/规模/删测试/配额），必须直接拒绝。"""
    result = agent_loop._shell(tmp_path, "gh pr merge 42 --squash", None)
    assert result.startswith("refused:"), result
    assert "gh pr merge" in result


def test_the_loop_asks_for_finish_round_before_the_budget_runs_out(monkeypatch, tmp_path):
    """第 267 轮实测：这个 agent 最近 5 轮里 finish_round 出现 0 次，成本记不上账。

    所以步数将尽时必须**明确要求**它收口——而不是等它自觉。
    """
    seen: list[list[dict]] = []
    call = {"id": "1", "function": {"name": "run_shell", "arguments": json.dumps({"cmd": "true"})}}

    def fake_post(payload):
        seen.append(list(payload["messages"]))
        return {"choices": [{"message": {"content": "", "tool_calls": [call]}}],
                "usage": {"prompt_tokens": 10, "completion_tokens": 5}}

    monkeypatch.setattr(agent_loop, "_post", fake_post)
    monkeypatch.setattr(agent_loop, "_context", lambda repo: "state")
    monkeypatch.setenv("AGENT_MAX_TOKENS_PER_ROUND", "99999999")

    agent_loop.run_round(tmp_path, "objective", max_steps=5, log_dir=tmp_path / "l")

    nudges = [m for messages in seen for m in messages
              if m.get("role") == "user" and "finish_round NOW" in str(m.get("content"))]
    assert nudges, "步数将尽时必须出现收口要求"
    # 提醒出现在第 3 次调用（max_steps-2）之后的上下文里
    assert any("finish_round NOW" in str(m.get("content"))
               for m in seen[2]), "第 3 次调用前应当已经注入提醒"

def test_a_model_failure_still_leaves_a_usage_row(monkeypatch, tmp_path):
    """第 267 轮实测：27 个轮次文件只有 2 条 usage。

    大多数轮次是被异常（含服务重启/网络错误）打断的，而那条路径原本不记账——
    于是「花了多少」永远少算。异常必须落成一条失败的轮次。
    """
    def boom(payload):
        raise OSError("network unreachable")

    monkeypatch.setattr(agent_loop, "_post", boom)
    monkeypatch.setattr(agent_loop, "_context", lambda repo: "state")
    monkeypatch.setenv("AGENT_MAX_TOKENS_PER_ROUND", "99999999")

    log_dir = tmp_path / "l"
    outcome = agent_loop.run_round(tmp_path, "objective", max_steps=3, log_dir=log_dir)
    assert outcome["verified"] is False
    assert "model call failed" in outcome["summary"]
    rows = [json.loads(line) for line in (log_dir / "usage.jsonl").read_text().splitlines()]
    assert len(rows) == 1 and rows[0]["verified"] is False

def test_the_inflight_file_shows_the_current_round_cost(monkeypatch, tmp_path):
    """轮次跑十几分钟期间，「花了多少」必须看得见，而不是只能事后追。"""
    call = {"id": "1", "function": {"name": "run_shell", "arguments": json.dumps({"cmd": "true"})}}

    def fake_post(payload):
        return {"choices": [{"message": {"content": "", "tool_calls": [call]}}],
                "usage": {"prompt_tokens": 100, "completion_tokens": 10}}

    monkeypatch.setattr(agent_loop, "_post", fake_post)
    monkeypatch.setattr(agent_loop, "_context", lambda repo: "state")
    monkeypatch.setenv("AGENT_MAX_TOKENS_PER_ROUND", "99999999")
    log_dir = tmp_path / "l"

    agent_loop.run_round(tmp_path, "objective", max_steps=3, log_dir=log_dir)
    inflight = json.loads((log_dir / "inflight.json").read_text())
    assert inflight["prompt_tokens"] == 300, inflight     # 3 步 × 100
    assert inflight["steps"] == 3 and inflight["step"] == 3