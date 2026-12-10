"""自主轮次驱动：让一台机器在没有人的时候也能按仓库纪律推进一轮。

为什么自己写而不套现成 CLI
--------------------------
实测过两条路，都堵住了（2026-12-10 记录）：
* `opencode run -m deepseek/...` 在 init 之后静默挂起（90 秒无输出，退出码 124）；
* `codex exec` 0.175 强制 `wire_api = "responses"`，而 DeepSeek 只提供 chat completions。

而 DeepSeek 的 chat completions **支持 function calling**（已实测返回 `tool_calls`）。
所以这个驱动只用一条稳定协议：模型给 JSON 工具调用，我们执行、把结果喂回去，直到它 `finish_round`。

设计约束（每条都对应一次真实事故）
----------------------------------
1. **绝不推 main**：`run_shell` 拦截 `git push … main` 与 `git push --force`，直接返回拒绝理由。
2. **密钥不进仓库**：本文件不读写任何密钥；密钥只由运行环境 `DEEPSEEK_API_KEY` 提供。
3. **每轮可复核**：每轮写一份 `logs/agent/round-<时间>.md`（提示、工具调用、输出、退出原因）。
4. **步数上限**：`--max-steps`（默认 40），防止模型在同一个错误上无限打转烧钱。
5. **失败不装成功**：`finish_round` 必须带 `verified`（是否真的跑过验证）与 `evidence` 字段。

用法：
    export DEEPSEEK_API_KEY=…        # 只在环境里
    python tools/ops/agent_loop.py --repo /home/medradar/medradar \\
        --objective-file docs/AGENT_OBJECTIVE.md --rounds 1 --max-steps 12

    # 常驻（由 systemd 拉起，见 deploy/systemd/medradar-agent.service）
    python tools/ops/agent_loop.py --repo … --objective-file … --rounds 0
"""

from __future__ import annotations

import argparse
import json
import os
import subprocess
import sys
import time
import urllib.error
import urllib.request
from datetime import datetime, timezone
from pathlib import Path
from typing import Any

API_URL = os.environ.get("DEEPSEEK_BASE_URL", "https://api.deepseek.com/v1").rstrip("/")
MODEL = os.environ.get("MEDRADAR_AGENT_MODEL", "deepseek-flash")
TIMEOUT = 180
FORBIDDEN = ("git push origin main", "git push --force", "git push -f", "git reset --hard origin/main",
             # 合并必须走 merge_pr 闸门（CI/受保护路径/规模/删测试/配额），裸命令等于绕过。
             "gh pr merge")

TOOLS = [
    {"type": "function", "function": {
        "name": "read_file", "description": "Read a UTF-8 file (max 2000 lines).",
        "parameters": {"type": "object", "properties": {
            "path": {"type": "string"}, "offset": {"type": "integer"}, "limit": {"type": "integer"}},
            "required": ["path"]}}},
    {"type": "function", "function": {
        "name": "write_file", "description": "Create or replace a file with full content.",
        "parameters": {"type": "object", "properties": {
            "path": {"type": "string"}, "content": {"type": "string"}},
            "required": ["path", "content"]}}},
    {"type": "function", "function": {
        "name": "run_shell", "description": "Run a shell command in the repo (600s max). "
                                            "git push to main and force-push are refused.",
        "parameters": {"type": "object", "properties": {
            "cmd": {"type": "string"}, "cwd": {"type": "string"}},
            "required": ["cmd"]}}},
    {"type": "function", "function": {
        "name": "merge_pr",
        "description": "Ask the gate to merge a PR you opened. The gate re-checks CI, protected paths, "
                       "diff size, deleted tests and the daily quota; it can refuse.",
        "parameters": {"type": "object", "properties": {"pr": {"type": "integer"}},
                       "required": ["pr"]}}},
    {"type": "function", "function": {
        "name": "finish_round", "description": "End this round. Be honest: verified=false if you did "
                                               "not actually run the check you claim.",
        "parameters": {"type": "object", "properties": {
            "summary": {"type": "string"}, "changed": {"type": "string"},
            "verified": {"type": "boolean"}, "evidence": {"type": "string"},
            "remaining": {"type": "string"}},
            "required": ["summary", "verified", "evidence"]}}},
]


def _now() -> str:
    return datetime.now(timezone.utc).strftime("%Y-%m-%dT%H:%M:%SZ")


def _post(payload: dict[str, Any]) -> dict[str, Any]:
    key = os.environ.get("DEEPSEEK_API_KEY", "").strip()
    if not key:
        raise SystemExit("DEEPSEEK_API_KEY is not set")
    request = urllib.request.Request(
        f"{API_URL}/chat/completions",
        data=json.dumps(payload).encode("utf-8"),
        headers={"Authorization": f"Bearer {key}", "Content-Type": "application/json"},
        method="POST")
    with urllib.request.urlopen(request, timeout=TIMEOUT) as response:
        return json.loads(response.read().decode("utf-8"))


def _shell(repo: Path, cmd: str, cwd: str | None) -> str:
    lowered = " ".join(cmd.lower().split())
    for pattern in FORBIDDEN:
        if pattern in lowered:
            return f"refused: '{pattern}' is not allowed from the autonomous loop (branch + PR only)"
    workdir = (repo / cwd) if cwd else repo
    try:
        done = subprocess.run(cmd, shell=True, cwd=str(workdir), capture_output=True,
                              text=True, timeout=600)
    except subprocess.TimeoutExpired:
        return "timeout after 600s"
    except OSError as error:
        # 实测：模型会把 cwd 猜成别的机器上的路径（例如 /srv/medradar/repo），
        # 而 subprocess 的 FileNotFoundError 不在 TimeoutExpired 里——不捕获就会**崩掉整轮**。
        # 返回一条可读的错误，让模型自己纠正，而不是让循环停摆。
        return (f"error: {type(error).__name__}: {error}; cwd_used={workdir}; "
                f"the repository root is {repo}")
    out = (done.stdout or "") + (("\n[stderr]\n" + done.stderr) if done.stderr else "")
    return f"exit={done.returncode}\n{out[-12000:]}"


def _context(repo: Path) -> str:
    parts = []
    for name in ("AGENTS.md", "docs/DATA_STRATEGY.md", "KNOWN_ISSUES.md"):
        path = repo / name
        if path.is_file():
            text = path.read_text(encoding="utf-8", errors="replace")
            parts.append(f"### {name} (first 6000 chars)\n{text[:6000]}")
    for cmd in ("git log --oneline -8", "git status --porcelain", "git rev-parse --abbrev-ref HEAD"):
        parts.append(f"### $ {cmd}\n{_shell(repo, cmd, None)}")
    return "\n\n".join(parts)


SYSTEM = (
    "You are the resident engineer of the MedRadar repository on a Linux box. "
    "Work in ONE round: pick the highest-value verifiable improvement, implement it, verify it with real "
    "commands, then call finish_round. Rules that outrank convenience: never push to main, never delete "
    "tests or weaken assertions, never fabricate a number, never write secrets into the repository, and "
    "never claim a check you did not run. If you cannot verify something, say so in evidence and set "
    "verified=false. Prefer small, complete changes over large speculative ones."
)


def _record_usage(log_dir: Path, usage: dict[str, int], final: dict[str, Any]) -> None:
    """每轮一行 JSONL，便于事后算「单份有效研究的资源成本」。"""
    try:
        log_dir.mkdir(parents=True, exist_ok=True)
        row = {"at": _now(), **usage, "verified": bool(final.get("verified")),
               "summary": str(final.get("summary", ""))[:300]}
        with (log_dir / "usage.jsonl").open("a", encoding="utf-8") as handle:
            handle.write(json.dumps(row, ensure_ascii=False) + "\n")
    except OSError:
        pass


def run_round(repo: Path, objective: str, max_steps: int, log_dir: Path) -> dict[str, Any]:
    messages: list[dict[str, Any]] = [
        {"role": "system", "content": SYSTEM},
        {"role": "user", "content": (
            f"## Objective for this round\n{objective}\n\n"
            f"## Repository state\n{_context(repo)}\n\n"
            "Start by reading whatever you need, make the change, run the real check, then finish_round. "
            "As soon as you have the evidence the objective asks for, call finish_round in that same "
            "turn - do not keep exploring after the evidence exists.")},
    ]
    transcript: list[str] = [f"# round started {_now()}"]
    log_dir.mkdir(parents=True, exist_ok=True)
    round_log = log_dir / f"round-{_now().replace(':', '')}.md"

    def flush() -> None:
        """每步落盘：无人值守时，'正在做什么' 必须能在磁盘上看到，而不是只在进程内存里。"""
        try:
            round_log.write_text("\n".join(transcript) + "\n", encoding="utf-8")
        except OSError:
            pass
    final: dict[str, Any] = {"summary": "", "verified": False, "evidence": ""}
    # 成本记账：没人看着的时候，「一直跑」必须能回答「花了多少」。
    usage = {"prompt_tokens": 0, "completion_tokens": 0, "cached_tokens": 0,
             "steps": 0, "tool_calls": 0}
    max_tokens = int(os.environ.get("AGENT_MAX_TOKENS_PER_ROUND", "600000"))

    nudge_at = max(1, max_steps - 2)
    recorded = False

    def record_once() -> None:
        nonlocal recorded
        if recorded:
            return
        recorded = True
        transcript.append(f"\n## usage\n{json.dumps(usage, ensure_ascii=False)}")
        _record_usage(log_dir, usage, final)
        print(f"  usage: in={usage['prompt_tokens']} out={usage['completion_tokens']} "
              f"cached={usage['cached_tokens']} tools={usage['tool_calls']} steps={usage['steps']}",
              flush=True)
        flush()

    for step in range(1, max_steps + 1):
        # 第 267 轮实测：这个 agent 很少自己收口——最近 5 轮的 `finish_round` 出现次数是 **0**，
        # 于是一轮跑满 40 步、usage.jsonl 里却不留记录（成本账本滞后于真实消耗）。
        # 所以在步数将尽时**明确要求它收口**，而不是等它自觉。
        if step == nudge_at:
            messages.append({"role": "user", "content": (
                "Step budget is nearly exhausted. Stop exploring and call finish_round NOW with what "
                "you actually have: summary, changed, verified (true only if you ran the check), "
                "evidence with the command output, and remaining. Do not call any other tool.")})
            transcript.append(f"\n## nudge at step {step}: ask for finish_round")
            flush()
        print(f"  step {step}: calling model ({len(messages)} messages)", flush=True)
        try:
            response = _post({"model": MODEL, "messages": messages, "tools": TOOLS,
                              "tool_choice": "auto", "max_tokens": 8192})
        except Exception as error:
            # 第 267 轮实测：27 个轮次文件只有 2 条 usage —— 大多数轮次是被异常（含服务重启）打断的，
            # 而那条路径原本不记账。异常要落成一条「失败的轮次」，而不是凭空消失。
            transcript.append(f"\n## model call failed at step {step}: {type(error).__name__}: {error}")
            final = {"summary": f"model call failed: {type(error).__name__}",
                     "verified": False, "evidence": str(error)[:300]}
            record_once()
            return final
        reported = response.get("usage") or {}
        usage["steps"] += 1
        usage["prompt_tokens"] += int(reported.get("prompt_tokens") or 0)
        usage["completion_tokens"] += int(reported.get("completion_tokens") or 0)
        details = reported.get("prompt_tokens_details") or {}
        usage["cached_tokens"] += int(details.get("cached_tokens") or 0)
        total = usage["prompt_tokens"] + usage["completion_tokens"]
        # 轮次结束才写 usage.jsonl（那是账本），但一轮可能跑 10 分钟以上——
        # 期间「花了多少」必须看得见，否则只能事后追。这行把当前轮累计写到 inflight 文件。
        try:
            (log_dir / "inflight.json").write_text(
                json.dumps({"at": _now(), **usage, "step": step}, ensure_ascii=False),
                encoding="utf-8")
        except OSError:
            pass
        if total > max_tokens:
            print(f"  budget: {total} tokens > {max_tokens}; closing the round", flush=True)
            transcript.append(f"\n## budget exhausted ({total} tokens > {max_tokens})")
            final = {"summary": f"stopped by token budget ({total} > {max_tokens})",
                     "verified": False, "evidence": f"usage={json.dumps(usage)}"}
            record_once()
            return final

        message = (response.get("choices") or [{}])[0].get("message") or {}
        calls = message.get("tool_calls") or []
        messages.append({"role": "assistant", "content": message.get("content") or "",
                         "tool_calls": calls})
        transcript.append(f"\n## step {step}\nassistant: {(message.get('content') or '')[:1500]}")
        flush()

        if not calls:
            transcript.append("no tool calls -> asking for finish_round")
            messages.append({"role": "user",
                             "content": "Call finish_round now with what you actually verified."})
            continue

        for call in calls:
            usage["tool_calls"] += 1
            name = (call.get("function") or {}).get("name")
            raw_args = (call.get("function") or {}).get("arguments") or "{}"
            try:
                args = json.loads(raw_args)
            except json.JSONDecodeError:
                args = {}
            if name == "read_file":
                path = repo / str(args.get("path", ""))
                try:
                    lines = path.read_text(encoding="utf-8", errors="replace").splitlines()
                    offset = int(args.get("offset") or 1)
                    limit = int(args.get("limit") or 2000)
                    result = "\n".join(lines[offset - 1: offset - 1 + limit])
                except Exception as error:  # noqa: BLE001 - the model must see the failure
                    result = f"error: {type(error).__name__}: {error}"
            elif name == "write_file":
                path = repo / str(args.get("path", ""))
                path.parent.mkdir(parents=True, exist_ok=True)
                path.write_text(str(args.get("content", "")), encoding="utf-8")
                result = f"wrote {path.relative_to(repo)} ({len(str(args.get('content', '')))} chars)"
            elif name == "run_shell":
                result = _shell(repo, str(args.get("cmd", "")), args.get("cwd"))
            elif name == "merge_pr":
                from tools.ops import agent_merge as _merge

                result = _merge.merge(repo, int(args.get("pr") or 0), apply=True)
                result_text = json.dumps(result, ensure_ascii=False)
            elif name == "finish_round":
                final = {"summary": str(args.get("summary", "")),
                         "verified": bool(args.get("verified", False)),
                         "evidence": str(args.get("evidence", "")),
                         "changed": str(args.get("changed", "")),
                         "remaining": str(args.get("remaining", ""))}
                transcript.append(f"\n## finish_round\n{json.dumps(final, ensure_ascii=False)}")
                record_once()
                return final
            else:
                result = f"unknown tool {name!r}"
            transcript.append(f"tool {name}: {result[:1500]}")
            print(f"  step {step}: {name} -> {result[:120]}", flush=True)
            flush()
            messages.append({"role": "tool", "tool_call_id": call.get("id"), "content": result[:20000]})

    # 步数耗尽同样是「这一轮花了多少」的事实，必须记账——否则最贵的那些轮次恰好没有记录。
    final["summary"] = final.get("summary") or "step budget exhausted without finish_round"
    record_once()
    return final


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(prog="agent_loop")
    parser.add_argument("--repo", required=True)
    parser.add_argument("--objective-file", required=True)
    parser.add_argument("--rounds", type=int, default=1, help="0 = run forever")
    parser.add_argument("--max-steps", type=int, default=40)
    parser.add_argument("--sleep", type=int, default=60, help="seconds between rounds")
    args = parser.parse_args(argv)

    repo = Path(args.repo).resolve()
    objective_path = (repo / args.objective_file) if not Path(args.objective_file).is_absolute() \
        else Path(args.objective_file)
    log_dir = repo / "logs" / "agent"

    round_index = 0
    while True:
        round_index += 1
        objective = objective_path.read_text(encoding="utf-8") if objective_path.is_file() else ""
        if not objective.strip():
            print(f"  objective file is empty: {objective_path}", flush=True)
            return 2
        print(f"  === round {round_index} @ {_now()} ===", flush=True)
        try:
            outcome = run_round(repo, objective, args.max_steps, log_dir)
        except Exception as error:  # noqa: BLE001 - a broken round must not kill the loop
            print(f"  round failed: {type(error).__name__}: {error}", flush=True)
            outcome = {"summary": f"crashed: {type(error).__name__}", "verified": False}
        print(f"  verified={outcome.get('verified')} · {str(outcome.get('summary'))[:200]}", flush=True)
        if args.rounds and round_index >= args.rounds:
            return 0
        time.sleep(max(5, args.sleep))


if __name__ == "__main__":
    sys.exit(main())
