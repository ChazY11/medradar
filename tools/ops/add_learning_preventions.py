#!/usr/bin/env python3
"""给 CI 点名的 9 条教训补 Prevention 段。

规则来自 `tools/kernel/wkf.py`：每个 lesson 的正文必须出现 `prevent|预防|guardrail|lesson`，
否则判 FAIL（"a story without a mechanism will recur"）。这里补的是**机制**，不是套话：
每条都指向一个具体的检查、测试或流程动作。
"""
import re
from pathlib import Path

PREVENTIONS = {
    "31 条教训，只有 1 条点名了守它的测试":
        "每条教训必须点名守它的那个测试；答不出来的，写进 `KNOWN_ISSUES.md` 并在下一轮补测试，不能只留故事。",
    "一个数在对错的题目上":
        "引用任何数字前先写清分子/分母、来源表与测量窗口；审计文档里的每个数都要能指回一条命令或一张表。",
    "从 release 搬代码，会把 release 之后分支上的一切都漏掉":
        "不从 release 目录搬代码回仓库；要从分支 `git show`/`git checkout` 取，并在提交前 `git diff` 确认没有把发布版当源码。",
    "A sentence I put in a commit message":
        "提交说明里的每个断言都必须能在仓库或服务器上复现；复现不了的写「待验证」，不写结论。",
    "Auditing templates with the generator's guard":
        "生成物用**独立于生成器**的检查器审计；拿同一套规则自证等于没查。",
    "A cache that looked broken because I measured it":
        "测缓存/时效前先确认没有写者在跑（检查 load、库 mtime、进程），并把测量窗口写进结论。",
    "A page tested at the function":
        "页面级结论必须打真实路由（HTTP 200 + 关键内容），函数级测试只能证明函数，不能证明页面。",
    "Re-serialising JSON is a silent rewrite":
        "改 JSON 前先记原字节摘要；比较用 `read_bytes()`（`read_text()` 会把 CRLF 归一，掩盖差异）。",
    "`tar --overwrite` never deletes":
        "发布解包到暂存目录再整棵替换，并在发布后校验文件清单——`--overwrite` 不会删除已移除的文件。",
}


def main() -> int:
    path = Path("LEARNINGS.md")
    text = path.read_text(encoding="utf-8").replace("\r\n", "\n")
    lines = text.split("\n")
    added = 0
    out: list[str] = []
    index = 0
    while index < len(lines):
        line = lines[index]
        if line.startswith("## "):
            heading = line[3:].strip()
            # 标题带日期前缀（`## 2026-12-05 — …`），所以用包含匹配而不是前缀匹配。
            match = next((key for key in PREVENTIONS if key in heading), None)
            if match:
                # 找到该块结束位置
                end = index + 1
                while end < len(lines) and not lines[end].startswith("## "):
                    end += 1
                block = lines[index:end]
                # round 124 事故：这里曾把标题行 push 进 out 后**直接跳到块尾**，块内正文从未写回，
                # LEARNINGS.md 从 702 行掉到 490 行。现在把整块先写出去，再在块尾追加 Prevention。
                trimmed = list(block)
                if not re.search(r"(?i)prevent|预防|guardrail|lesson", "\n".join(block)):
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

    path.write_text("\n".join(out), encoding="utf-8")
    print(f"  已补 {added} 条 Prevention")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
