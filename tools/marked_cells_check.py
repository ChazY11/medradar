#!/usr/bin/env python3
"""标记格数量的棘轮：census 看不见被标记的格子，所以**盲区本身**要有上限。

Round 105，自审。第 104 轮引入 `data-census="derived"` 是为了让检查器不再靠正则追句子；代价是那些格子从此不在 census 视野里。
实测线上共 **183** 个不同标记格，全部是体积/时间/字数/步骤备注这类「关于自己的测量」。但"今天都是测量"不等于"以后不会有人把主张也标掉"——
一个只增不减的盲区，和一个从不检查的页面是同一种失败。

所以这里做的是棘轮：数量可以变，但**必须有人明确同意**。基线存在 `marked_cells_baseline.json`，
`--update-baseline` 才会更新；平时只比对。
"""
from __future__ import annotations

import argparse
import html
import json
import re
import sys
import urllib.request
from pathlib import Path

PAGES = ("/ops", "/sources", "/preprints")
BASE = "http://127.0.0.1:8791"
BASELINE = "/srv/medradar/data/radar/marked_cells_baseline.json"


def fetch(path: str, base: str) -> str:
    request = urllib.request.Request(f"{base}{path}")
    request.add_header("X-Medradar-Selfcheck", "1")
    with urllib.request.urlopen(request, timeout=180) as response:
        return response.read().decode("utf-8", "replace")


def cells(base: str) -> list[dict[str, str]]:
    """每个标记格：(页面, 标签, 文本)。同一页里重复的行只计一次。"""
    found: list[dict[str, str]] = []
    for path in PAGES:
        try:
            page = fetch(path, base)
        except OSError:
            continue
        for tag, attrs, inner in re.findall(
                r'<([a-zA-Z]+)([^>]*)data-census="derived"[^>]*>(.*?)</\1>', page, re.S):
            text = " ".join(html.unescape(re.sub(r"<[^>]+>", " ", inner)).split())
            role = (re.search(r'class="([^"]*)"', attrs) or [None, ""])[1]
            found.append({"page": path, "tag": tag, "role": role, "text": text[:80]})
    return found


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(prog="marked_cells_check", description=__doc__)
    parser.add_argument("--base", default=BASE)
    parser.add_argument("--baseline", default=BASELINE)
    parser.add_argument("--update-baseline", action="store_true")
    args = parser.parse_args(argv)

    # Round 107: 数「格子种类」，不数「格子个数」。第 105 轮按个数做棘轮，部署后 `/preprints` 的列表从 50 行变成 52 行，
    # 总数 181 → 183 就报红——那不是盲区变大，是列表变长。把数字归一成 `#` 之后，一行和五十行算同一种格子。
    found = cells(args.base)
    # Round 110: 种类必须按**结构**分，不按文字。第 107 轮按文字归一（数字→#），于是某个步骤备注换了个措辞
    # （"0 drifted"）就被当成"盲区变大"——那是措辞变了，不是多了一类被藏起来的格子。标签 + class 才是那一格的身份。
    distinct = {(item["page"], item["tag"], item["role"]) for item in found}
    by_page: dict[str, int] = {}
    for item in found:
        by_page[item["page"]] = by_page.get(item["page"], 0) + 1

    kinds_by_page: dict[str, int] = {}
    for page, _tag, _text in distinct:
        kinds_by_page[page] = kinds_by_page.get(page, 0) + 1

    print(f"  标记格 {len(found)} 个 · 种类 {len(distinct)}（" +
          " · ".join(f"{page} {count}" for page, count in sorted(kinds_by_page.items())) + "）")

    path = Path(args.baseline)
    baseline = {}
    if path.is_file():
        try:
            baseline = json.loads(path.read_text(encoding="utf-8"))
        except ValueError:
            baseline = {}
    known = int(baseline.get("kinds") or baseline.get("distinct") or 0)

    if args.update_baseline:
        path.parent.mkdir(parents=True, exist_ok=True)
        path.write_text(json.dumps({"kinds": len(distinct), "kinds_by_page": kinds_by_page,
                                     "cells": len(found)}, ensure_ascii=False, indent=2),
                        encoding="utf-8")
        print(f"  基线已更新为 {len(distinct)}（这是一个需要有人点头的动作）")
        return 0

    if not known:
        print("  没有基线——先跑一次 --update-baseline 并确认这些格子确实都是测量")
        return 3
    # Round 106: 按页比。第 105 轮用总数比，部署后 `/preprints` 的列表短了两行，总数 183 → 181 —— 那会让"某页长了、另一页短了"互相抵消，
    # 也可能让"长的那页"因为"短的页"而被掩盖。分页比之后，每一页的涨落各自可见。
    before = baseline.get("kinds_by_page") or baseline.get("by_page") or {}
    grew = []
    for page, count in sorted(kinds_by_page.items()):
        old_count = int(before.get(page, 0))
        if count > old_count:
            grew.append((page, old_count, count))
    if grew:
        print("  盲区变大了（按页）：")
        for page, old_count, count in grew:
            print(f"    {page}: {old_count} → {count}")
        print("  每一格都要有人确认它仍是测量，不是主张。")
        for page, tag, role in sorted(distinct)[:5]:
            print(f"    {page} · <{tag} class=\"{role}\">")
        return 1
    if len(distinct) > known:
        print(f"  总数上升但按页没有单页上升（{known} → {len(distinct)}）——请核对基线")
        return 1
    if len(distinct) < known:
        print(f"  盲区缩小了：{known} → {len(distinct)}（好事，但请更新基线让数字反映现实）")
        return 0
    print(f"  与基线一致（{known} 种标记格）")
    return 0


if __name__ == "__main__":
    sys.exit(main())
