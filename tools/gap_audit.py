#!/usr/bin/env python3
"""Every gap code a page can print must exist in the catalogue, and must say whose fact it is.

Audit 20 fixed one instance of a shape: a status about **our** behaviour (`failed`, `empty_record`) used to explain a
fact about **the data** (no abstract). This tool checks the same shape across the gap catalogue:

1. **Unknown codes.** `gap_note` falls back to printing the raw code when it is not in `GAP_TEXT`, so a reader sees
   `product_code_not_swept` instead of a sentence, and nothing complains.
2. **Codes about our own progress that do not say so.** A code named `*_not_swept`, `*_not_fetched`, `*_absent` or
   `*_stopped` describes what we have not done yet. Its text must say that, or a reader will read it as "the data has
   none" - the exact inversion audit 20 found.

    python3 tools/gap_audit.py            # report
    python3 tools/gap_audit.py --json
"""

from __future__ import annotations

import argparse
import json
import re
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]

#: Markers that make it clear the sentence is about our own state rather than the world's. The first version listed
#: only 我们/还没/… and flagged five codes that plainly said 「这台部署没有…」 or 「读不到…」 - the check was too narrow to be
#: trustworthy, which is the same failure mode as round 5's export auditor.
OUR_STATE_MARKERS = ("我们", "还没", "没有扫", "进度", "正在", "尚未", "没有抓", "没有导入", "审核",
                     "这台部署", "这台机器", "本机", "读不到", "未配置", "没有配置", "不在这台")
#: A code whose name says "we have not done this yet".
#: `_not_classified` was in the first list and should not be: a product code missing from the FDA classification table
#: is a fact about the register, not about us.
OUR_STATE_SUFFIXES = ("_not_swept", "_not_fetched", "_absent", "_stopped", "_unavailable",
                      "_not_indexed", "_not_built", "_not_imported", "_needs_credential")


def catalogue() -> dict[str, str]:
    text = (ROOT / "medradar" / "radar" / "gaps.py").read_text(encoding="utf-8")
    start = text.index("GAP_TEXT")
    body = text[start:]
    # entries look like  "code": "text",  or  "code": ("text" "more"),
    entries: dict[str, str] = {}
    for match in re.finditer(r'"([a-z0-9_]+)":\s*(\([^)]*\)|"[^"]*")', body, re.S):
        code, raw = match.group(1), match.group(2)
        entries[code] = " ".join(re.findall(r'"([^"]*)"', raw))
    return entries


def used_codes() -> dict[str, list[str]]:
    """Codes that can actually reach a page: `gap_note(...)` calls and `"gap": "..."` literals."""
    found: dict[str, list[str]] = {}
    files = list((ROOT / "medradar" / "radar").glob("*.py")) + list((ROOT / "medradar" / "product").glob("*.py"))
    for path in files:
        text = path.read_text(encoding="utf-8", errors="replace")
        for match in re.finditer(r'gap_note\(\s*f?"([a-z0-9_]+)"', text):
            found.setdefault(match.group(1), []).append(path.name)
        for match in re.finditer(r'"gap"\s*:\s*f?"([a-z0-9_]+)"', text):
            found.setdefault(match.group(1), []).append(path.name)
        for match in re.finditer(r'["\']gap["\']\s*,\s*f?"([a-z0-9_]+)"', text):
            found.setdefault(match.group(1), []).append(path.name)
    return found


def self_test() -> list[str]:
    """Prove the rules fire both ways. A check that reports zero and cannot report anything else is decoration."""
    problems: list[str] = []
    bad_code, bad_text = "something_not_swept", "这一项没有说明是谁的事"
    if not (bad_code.endswith(OUR_STATE_SUFFIXES)
            and not any(marker in bad_text for marker in OUR_STATE_MARKERS)):
        problems.append("合成的坏例子不会被命中——规则失效")
    good_code, good_text = "other_not_swept", "我们还没扫过这个产品码"
    if not (good_code.endswith(OUR_STATE_SUFFIXES)
            and any(marker in good_text for marker in OUR_STATE_MARKERS)):
        problems.append("合成的好例子会被误判——规则过严")
    # And a code that is a fact about the register must not be dragged into the our-state rule.
    if "code_not_classified".endswith(OUR_STATE_SUFFIXES):
        problems.append("注册表事实被当成我们的状态")
    return problems


def audit() -> dict[str, list[dict[str, str]]]:
    entries = catalogue()
    used = used_codes()
    unknown = [{"code": code, "used_in": ", ".join(sorted(set(files)))}
               for code, files in sorted(used.items()) if code not in entries]
    silent = []
    for code, text in sorted(entries.items()):
        if not code.endswith(OUR_STATE_SUFFIXES):
            continue
        if any(marker in text for marker in OUR_STATE_MARKERS):
            continue
        silent.append({"code": code, "text": text[:110],
                       "why": "名字说的是我们还没做，句子没说这件事"})
    return {"unknown": unknown, "silent": silent}


def main() -> int:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--json", action="store_true")
    parser.add_argument("--self-test", action="store_true", help="prove the rules can fire")
    args = parser.parse_args()

    if args.self_test:
        problems = self_test()
        for line in problems:
            print(f"  自测失败：{line}")
        print("  自测：规则可以命中" if not problems else "  自测：规则不可靠")
        return 1 if problems else 0

    result = audit()
    unknown, silent = result["unknown"], result["silent"]
    if args.json:
        print(json.dumps({"unknown": unknown, "silent": silent,
                          "total": len(catalogue())}, ensure_ascii=False, indent=2))
        return 1 if (unknown or silent) else 0

    entries = catalogue()
    print(f"  缺口码目录：{len(entries)} 个")
    if unknown:
        print(f"  未登记的码（页面上会直接印出机器码）：{len(unknown)}")
        for row in unknown:
            print(f"    {row['code']:<40} {row['used_in']}")
    else:
        print("  未登记的码：0")
    if silent:
        print(f"  名字说「我们还没做」但句子没说的：{len(silent)}")
        for row in silent:
            print(f"    {row['code']:<40} {row['text'][:70]}")
    else:
        print("  名字说「我们还没做」但句子没说的：0")
    return 1 if (unknown or silent) else 0


if __name__ == "__main__":
    raise SystemExit(main())
