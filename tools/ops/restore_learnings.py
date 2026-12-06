#!/usr/bin/env python3
"""恢复被 round 123 的 Prevention 脚本删掉的教训正文，并**正确地**补上 Prevention。

事故：`tools/ops/add_learning_preventions.py` 的循环在写入标题行后直接跳到块尾（`index = end`），
中间的正文行从未被写回——`LEARNINGS.md` 从 702 行掉到 490 行，212 行教训正文被删。

恢复来源：`98dc0a95^`（事故提交的父提交）。补 Prevention 时**保留块内所有行**，只在块尾追加一段。
"""
from __future__ import annotations

import re
import subprocess
from pathlib import Path

REPO = Path(__file__).resolve().parents[2]
TARGET = REPO / "LEARNINGS.md"
PARENT = "98dc0a95^"

PREVENTIONS = {
    "31 条教训，只有 1 条点名了守它的测试":
        "每条教训必须点名守它的那个测试；答不出来的，写进 `KNOWN_ISSUES.md` 并在下一轮补测试，不能只留故事。",
    "一个数在对错的题目上":
        "引用任何数字前先写清分子/分母、来源表与测量窗口；审计文档里的每个数都要能指回一条命令或一张表。",
    "从 release 搬代码，会把 release 之后分支上的一切都漏掉":
        "不从 release 目录搬代码回仓库；从分支 `git show`/`git checkout` 取，并在提交前 `git diff` 确认没把发布版当源码。",
    "A sentence I put in a commit message":
        "提交说明里的每个断言都必须能在仓库或服务器上复现；复现不了的写「待验证」，不写结论。",
    "Auditing templates with the generator's guard":
        "生成物用**独立于生成器**的检查器审计；拿同一套规则自证等于没查。",
    "A cache that looked broken because I measured it":
        "测缓存/时效前先确认没有写者在跑（检查 load、库 mtime、进程），并把测量窗口写进结论。",
    "A page tested at the function":
        "页面级结论必须打真实路由（HTTP 200 + 关键内容）；函数级测试只能证明函数，不能证明页面。",
    "Re-serialising JSON is a silent rewrite":
        "改 JSON 前先记原字节摘要；比较用 `read_bytes()`（`read_text()` 会把 CRLF 归一，掩盖差异）。",
    "`tar --overwrite` never deletes":
        "发布解包到暂存目录再整棵替换，并在发布后校验文件清单——`--overwrite` 不会删除已移除的文件。",
}


def main() -> int:
    raw = subprocess.run(["git", "show", f"{PARENT}:LEARNINGS.md"], cwd=str(REPO),
                         capture_output=True, check=True).stdout
    text = raw.decode("utf-8")
    before_lines = len(text.split("\n"))
    lines = text.split("\n")

    out: list[str] = []
    index = 0
    added = 0
    while index < len(lines):
        line = lines[index]
        if line.startswith("## "):
            heading = line[3:].strip()
            end = index + 1
            while end < len(lines) and not lines[end].startswith("## "):
                end += 1
            block = lines[index:end]
            match = next((key for key in PREVENTIONS if key in heading), None)
            needs = match and not re.search(r"(?i)prevent|预防|guardrail|lesson", "\n".join(block))
            if needs:
                trimmed = list(block)
                while trimmed and trimmed[-1].strip() == "":
                    trimmed.pop()
                out.extend(trimmed)
                out.append("")
                out.append(f"**Prevention:** {PREVENTIONS[match]}")
                out.append("")
                added += 1
            else:
                out.extend(block)
            index = end
            continue
        out.append(line)
        index += 1

    TARGET.write_text("\n".join(out), encoding="utf-8")
    after_lines = len(TARGET.read_text(encoding="utf-8").split("\n"))
    print(f"  恢复源 {before_lines} 行 → 写入 {after_lines} 行（补 {added} 条 Prevention，正文全部保留）")
    for probe in ("已落库 0（六页）", "第一次计时读 156 秒"):
        print(f"  含「{probe}」: {probe in TARGET.read_text(encoding='utf-8')}")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
