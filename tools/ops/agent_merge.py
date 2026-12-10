"""自动合并闸门：让常驻工程师能合并自己的 PR，但不能绕过校验。

为什么需要独立的一道闸
----------------------
放权给一个无人值守的循环去 `gh pr merge`，最容易出事的三处都在「它自己觉得没问题」：
CI 还没跑完就合并、改了 `.github/` 或 `deploy/` 这类影响发布的路径、或者一次塞进 900 行改动没人看。

所以合并动作**不交给模型直接敲命令**，而是走这个函数；模型只能请求合并，能不能合由这里判定。
`run_shell` 里对 `gh pr merge` 做了拦截——否则模型可以绕开这道闸，闸门就形同虚设。

五条判据（全部要满足才合并）
--------------------------
1. **CI 全绿**：`gh pr checks --json` 里不允许有 `pending`/`fail`/`skipping`，且至少 10 条检查；
2. **受保护路径**：`.github/**`、`deploy/**`、`tools/deploy.py`、`CONSTITUTION.md`、`**/security*` 一律不合；
3. **改动规模**：新增+删除 > `MAX_DIFF_LINES`（默认 800）不合——大改需要人看；
4. **不删测试**：diff 里出现删除的测试文件或减少 `assert` 行，一律不合；
5. **日内配额**：`MAX_MERGES_PER_DAY`（默认 6），超了就不合并在日志里说明。

任何一条不满足，返回 `(False, 原因)`，并且**不产生任何副作用**。
"""

from __future__ import annotations

import json
import os
import subprocess
from datetime import datetime, timezone
from pathlib import Path
from typing import Any

PROTECTED_PREFIXES = (
    ".github/",
    "deploy/",
    "tools/deploy.py",
    "CONSTITUTION.md",
    "docs/DATA_STRATEGY.md",
)
PROTECTED_CONTAINS = ("/security", "security_", "secrets")
MAX_DIFF_LINES = int(os.environ.get("AGENT_MAX_DIFF_LINES", "800"))
MAX_MERGES_PER_DAY = int(os.environ.get("AGENT_MAX_MERGES_PER_DAY", "6"))
MIN_CHECKS = 10


def _run(cmd: list[str], cwd: Path) -> tuple[int, str]:
    done = subprocess.run(cmd, cwd=str(cwd), capture_output=True, text=True, timeout=300)
    return done.returncode, (done.stdout or "") + (("\n" + done.stderr) if done.stderr else "")


def _merged_today(repo: Path) -> int:
    """数今天由本机合并的 PR（用 git log 的 squash 提交者时间近似）。"""
    _, out = _run(["git", "log", "--since=midnight", "--oneline", "--grep=Merge pull request"], repo)
    count = len([line for line in out.splitlines() if line.strip()])
    if count:
        return count
    # 本仓库用 squash 合并，提交信息是 "title (#N)"；用它兜底。
    _, out = _run(["git", "log", "--since=midnight", "--oneline"], repo)
    return len([line for line in out.splitlines() if "(#" in line])


def check_ready(repo: Path, pr: int) -> tuple[bool, str]:
    """只做判定，不动远端。"""
    code, out = _run(["gh", "pr", "checks", str(pr), "--json", "name,state,bucket"], repo)
    if code != 0:
        return False, f"gh pr checks failed: {out.strip()[:200]}"
    try:
        checks = json.loads(out or "[]")
    except json.JSONDecodeError:
        return False, "gh pr checks returned unparsable JSON"
    if len(checks) < MIN_CHECKS:
        return False, f"only {len(checks)} checks reported (< {MIN_CHECKS}); refusing to merge blind"
    bad = [c.get("name") for c in checks
           if str(c.get("bucket") or "").lower() not in ("pass", "")]
    if bad:
        return False, f"checks not green: {bad[:6]}"

    code, out = _run(["gh", "pr", "diff", str(pr), "--name-only"], repo)
    if code != 0:
        return False, f"gh pr diff failed: {out.strip()[:200]}"
    files = [line.strip() for line in out.splitlines() if line.strip()]
    for name in files:
        if name.startswith(PROTECTED_PREFIXES) or any(part in name for part in PROTECTED_CONTAINS):
            return False, f"protected path touched: {name}"

    code, out = _run(["gh", "pr", "diff", str(pr)], repo)
    if code != 0:
        return False, f"gh pr diff failed: {out.strip()[:200]}"
    added = sum(1 for line in out.splitlines() if line.startswith("+") and not line.startswith("+++"))
    removed = sum(1 for line in out.splitlines() if line.startswith("-") and not line.startswith("---"))
    if added + removed > MAX_DIFF_LINES:
        return False, f"diff too large: {added + removed} lines > {MAX_DIFF_LINES}"

    # git 的 diff 里，删除文件是两行：`deleted file mode …` 后跟 `--- a/<path>`。
    # 第一版把 `deleted file mode …` 那行本身当路径（line[6:]），永远匹配不到 tests/，
    # 于是「删测试」这条闸门形同不存在——测试把它抓了出来。
    deleted_tests: list[str] = []
    previous_was_deletion = False
    for line in out.splitlines():
        if line.startswith("deleted file mode"):
            previous_was_deletion = True
            continue
        if previous_was_deletion and line.startswith("--- "):
            deleted_tests.append(line[6:].strip())
            previous_was_deletion = False
    if any("/tests/" in str(name) or str(name).startswith("tests/") for name in deleted_tests):
        return False, "a test file would be deleted"
    removed_asserts = sum(1 for line in out.splitlines()
                          if line.startswith("-") and "assert " in line)
    added_asserts = sum(1 for line in out.splitlines()
                        if line.startswith("+") and "assert " in line)
    if removed_asserts > added_asserts:
        return False, (f"assertions would decrease ({removed_asserts} removed vs "
                       f"{added_asserts} added)")

    if _merged_today(repo) >= MAX_MERGES_PER_DAY:
        return False, f"daily merge quota reached ({MAX_MERGES_PER_DAY})"
    return True, "ready"


def merge(repo: Path, pr: int, *, apply: bool = False) -> dict[str, Any]:
    ok, reason = check_ready(repo, pr)
    if not ok:
        return {"merged": False, "reason": reason, "pr": pr}
    if not apply:
        return {"merged": False, "reason": "dry-run: would merge", "pr": pr}
    code, out = _run(["gh", "pr", "merge", str(pr), "--squash", "--delete-branch=false"], repo)
    if code != 0:
        return {"merged": False, "reason": f"gh pr merge failed: {out.strip()[:300]}", "pr": pr}
    return {"merged": True, "reason": "merged", "pr": pr}


def main(argv: list[str] | None = None) -> int:
    import argparse

    parser = argparse.ArgumentParser(prog="agent_merge")
    parser.add_argument("--repo", default=".")
    parser.add_argument("--pr", type=int, required=True)
    parser.add_argument("--apply", action="store_true")
    args = parser.parse_args(argv)
    result = merge(Path(args.repo).resolve(), args.pr, apply=args.apply)
    print(json.dumps(result, ensure_ascii=False))
    return 0 if result["merged"] or "dry-run" in result["reason"] else 1


if __name__ == "__main__":
    raise SystemExit(main())
