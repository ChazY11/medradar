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
    """Every code and its **full** text.

    The first version matched `"code": "one string"`, which silently truncated entries written as adjacent literals
    (`"a" "b"`): 21 of the 46 entries were cut mid-sentence, so every rule here judged the first fragment only. Measured
    2026-11-30 - and it made 「…而本语料从 2000 年开始」 invisible to the very check that looks for exactly that phrase.
    """
    text = (ROOT / "medradar" / "radar" / "gaps.py").read_text(encoding="utf-8")
    start = text.index("GAP_TEXT")
    body = text[start:]
    # Round 71: the file also holds GAP_ACTIONS, whose labels are UI text ("看专利线怎么补 →"), not claims about a
    # collection. Reading to the end of the module swept them in and the filter rule fired on a link label (measured:
    # three findings, all of them button text). The catalogue stops where GAP_ACTIONS begins.
    cut = body.find("GAP_ACTIONS")
    if cut > 0:
        body = body[:cut]
    # Split on top-level entry starts, then collect every quoted piece up to the next entry.
    starts = [(m.start(), m.group(1)) for m in re.finditer(r'^\s*"([a-z0-9_]+)":', body, re.M)]
    entries: dict[str, str] = {}
    for index, (position, code) in enumerate(starts):
        end = starts[index + 1][0] if index + 1 < len(starts) else len(body)
        chunk = body[position:end]
        pieces = re.findall(r'"([^"]*)"', chunk)
        # pieces[0] is the code itself; the rest is the text, however many literals it was written as.
        entries[code] = "".join(pieces[1:]).strip()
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
    # The over-claim rule must fire on the wording round 22 fixed, and spare a sentence that discloses the filter.
    old_trials = "试验库里没有匹配到这个申办方"
    if not any(name in old_trials for name, nature in COLLECTIONS.items() if nature == "filtered"):
        problems.append("抽样集合规则认不出「试验库」")
    if any(marker in old_trials for marker in FILTER_MARKERS):
        problems.append("旧措辞被判成已披露——规则太松")
    disclosed = "试验库是按 30 个公司名抓的，没有这个申办方"
    if not any(marker in disclosed for marker in FILTER_MARKERS):
        problems.append("已披露的措辞会被误判——规则太严")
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
    return {"unknown": unknown, "silent": silent, "overclaiming": overclaiming()}


#: Which collections behind these sentences are **complete** and which are **filtered by how we filled them**.
#: A gap that names a filtered collection without saying so reads as a fact about the world: "the trial table has no
#: match for this sponsor" was written when the table is filled by searching 30 company names - measured 2026-11-30, and
#: fixed in round 22 only because someone read the page. This maps the collection to its nature so a machine can check
#: it. Reviewed by hand; extend when a new collection is added.
COLLECTIONS: dict[str, str] = {
    "注册表": "complete",      # full UDI dump, 5.2 M rows - absence here means the device is not registered
    "专利表": "filtered",      # 394 patents gathered by searching company names
    "专利库": "filtered",
    "试验库": "filtered",      # filled by searching 30 company names
    "语料": "filtered",        # PMC harvest subset
    "论文索引": "filtered",
    "图谱": "filtered",        # built from a named source set
    "maude": "complete",       # full monthly feed for swept product codes
    "失效索引": "filtered",    # swept product codes only
}
#: Words that disclose the filter: without one of these, a sentence about a filtered collection over-claims.
FILTER_MARKERS = ("按", "名单", "样本", "部分", "覆盖", "只收录", "检索", "搜过", "已扫过", "抓过",
                  "未收录", "不一定", "子集",
                  # These say "we have not built/loaded it yet", which is a disclosure of our own state:
                  "构建", "导入", "生成", "未指向", "不在这台机器上", "本语料", "只覆盖")


def overclaiming() -> list[dict[str, str]]:
    """Entries that name a filtered collection and do not disclose the filter."""
    problems: list[dict[str, str]] = []
    for code, text in sorted(catalogue().items()):
        filtered = [name for name, nature in COLLECTIONS.items()
                    if nature == "filtered" and name in text]
        if not filtered:
            continue
        if any(marker in text for marker in FILTER_MARKERS):
            continue
        problems.append({"code": code, "collections": "、".join(filtered), "text": text[:110]})
    return problems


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
    over = result.get("overclaiming") or []
    if args.json:
        print(json.dumps({"unknown": unknown, "silent": silent, "overclaiming": over,
                          "total": len(catalogue())}, ensure_ascii=False, indent=2))
        return 1 if (unknown or silent or over) else 0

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
    if over:
        print(f"  命名了抽样集合但没交代抽样：{len(over)}")
        for row in over:
            print(f"    {row['code']:<34} 集合 {row['collections']} · {row['text'][:60]}")
    else:
        print("  命名了抽样集合但没交代抽样：0")
    return 1 if (unknown or silent or over) else 0


if __name__ == "__main__":
    raise SystemExit(main())

