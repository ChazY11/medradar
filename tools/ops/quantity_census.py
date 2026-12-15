#!/usr/bin/env python3
"""List every "N 个X" a page shows, and say which of them nothing recomputes.

Why this exists
---------------
Three rounds in a row (286-289) went the same way: a number on a page was
**correct**, but its label said something else (「集团其它法人 317」 were hospitals;
「14 个法人」 were 14 register names over 22 DUNS; 「1,678 集团级」 was one query
key, not the group). Each was found by hand, one page at a time, and each cost a
round. Hand-hunting does not scale and does not tell you when it is finished.

This is the census instead: take the pages, extract every quantity together with
the noun after it, and ask one question per noun — **does `basis_check.py`
recompute this noun anywhere?** Nouns it never mentions are the untested surface.

What it does NOT do
-------------------
* It does not decide whether a number is true. Only `basis_check` does that.
* It does not guess a noun. If a page says "1,678 在研试验", the noun recorded is
  exactly `在研试验`; a quantity with no following noun is reported as such.
* `--ambiguous` is a *reading aid*, not a judgement: it flags nouns that appear
  with **more than one distinct value on the same page**, which is the shape
  that hid all three defects above.

Usage
-----
    python tools/ops/quantity_census.py --base http://127.0.0.1:8791 \
        --pages / /device?query=70681490225747 /company?q=Medtronic /sources

Exit 0 = census printed, 3 = no page could be read (nothing to say).
"""

from __future__ import annotations

import argparse
import json
import os
import re
import sys
import urllib.request
from collections import defaultdict
from pathlib import Path

#: 检查器至少要认出这么多名词，否则「无人复算」全是假的（多半是 --basis 路径错了）。
#: 第 18 轮加了这条护栏却漏了常量定义，main() 一跑就 NameError。
MIN_CHECKED_NOUNS = 5

#: The noun has to start right after the number-ish part; Chinese has no spaces, so the
#: boundary is "as many non-space, non-punctuation characters as make a label".
_QUANTITY = re.compile(r"<b>([\d,]+)</b>\s*(?:个)?\s*([\u4e00-\u9fff][\u4e00-\u9fffA-Za-z]{0,7})?")  # 名词含量词「个」，与页面文字一致
_PLAIN = re.compile(r"(?<![\d,])([\d,]{2,})\s*(?:个)?\s*([\u4e00-\u9fff][\u4e00-\u9fffA-Za-z]{0,7})?")


def fetch(base: str, page: str, timeout: float = 60.0) -> str | None:
    url = base.rstrip("/") + "/" + page.lstrip("/")
    try:
        with urllib.request.urlopen(url, timeout=timeout) as handle:
            return handle.read().decode("utf-8", "replace")
    except Exception:  # noqa: BLE001 - a page that does not load is a reported state
        return None


def quantity_rows(html: str) -> list[dict[str, str]]:
    """Every (number, noun) pair the page shows, bold-first, deduplicated per page."""
    out: list[dict[str, str]] = []
    index: dict[tuple[str, str], int] = {}
    for pattern, strong in ((_QUANTITY, True), (_PLAIN, False)):
        for match in pattern.finditer(html):
            number = match.group(1).strip()
            noun = (match.group(2) or "").strip()
            if not noun:
                continue
            key = (number, noun)
            if key in index:
                # 粗体优先：同一 (数字, 名词) 若先被 _PLAIN 记成 strong=no，
                # 后面 _QUANTITY 的粗体命中必须把它升级，不能被去重丢掉。
                if strong:
                    out[index[key]]["strong"] = "yes"
                continue
            index[key] = len(out)
            out.append({"number": number, "noun": noun, "strong": "yes" if strong else "no"})
    return out


def checked_nouns(basis_path: Path) -> set[str]:
    """Nouns `basis_check.py` mentions at all — the only defensible "someone recomputes it"."""
    try:
        text = basis_path.read_text(encoding="utf-8")
    except OSError:
        return set()
    nouns: set[str] = set()
    for match in re.finditer(r'"([\u4e00-\u9fff][\u4e00-\u9fffA-Za-z]{1,9})"', text):
        nouns.add(match.group(1))
    return nouns


def require_usable_nouns(basis_path: Path) -> set[str]:
    """同 checked_nouns，但名词数不足 MIN_CHECKED_NOUNS 时抛错。

    第 482 轮：main() 有这条护栏，但直接调用 census() 的路径没有——空检查器下
    每行 checked=no，调用方会得出「全部无人复算」的假结论。把护栏抽成函数，
    让两条路径共用同一判据。
    """
    nouns = checked_nouns(basis_path)
    if len(nouns) < MIN_CHECKED_NOUNS:
        raise ValueError(
            f"检查器 {basis_path} 只认出 {len(nouns)} 个名词（< {MIN_CHECKED_NOUNS}），"
            f"多半是路径错了——此时「无人复算」全是假的")
    return nouns


#: 一句话里同时出现两个数、并明确对比它们——那就不是「含混」，是「已经说清的两个口径」。
#: 第 291 轮实测：`/sources` 上「扫过 946 个产品码，注册表里有 5,229 个」与
#: 「专利覆盖 960 / 3,000 条…还差 2,040 条」都被旧版报成含混，而它们恰恰是**说清了的**。
_DISAMBIGUATORS = (
    "注册表里有", "扫过", "还差", "分别", "不是", "而非",
)


def _sentences(html: str) -> list[str]:
    text = re.sub(r"<[^>]+>", " ", html)
    text = re.sub(r"\s+", " ", text)
    return [part for part in re.split(r"[。；;\n]", text) if part.strip()]


def disambiguated(html: str, values: list[str]) -> str:
    """这两个数是否在**同一句话**里被明确对比过。返回那句原文（空串 = 没有被说清）。"""
    wanted = list(dict.fromkeys(v for v in values if v))
    if len(wanted) < 2:
        return ""
    for sentence in _sentences(html):
        # 数字必须独立成词：'42' 不能因为句中有 '1,420' 就算出现。
        present = [v for v in wanted if re.search(rf"(?<![\d,]){re.escape(v)}(?![\d,])", sentence)]
        # 必须覆盖**全部** wanted 值：三个值只出现两个时，第三个的含混仍未被说清。
        if len(present) == len(wanted) and any(marker in sentence for marker in _DISAMBIGUATORS):
            # 第 944 轮：「分别」是分配词，必须紧跟数字（「分别 946 与 5,229」）才算对比；
            # 句「946 个产品码。分别统计 5,229 个」里「分别」在另一分句，不得把两个数判为说清。
            if "分别" in sentence and not re.search(r"分别[^\d]{0,6}\d", sentence):
                continue
            # 第 945 轮：「不是」「而非」也是对比词，同样必须邻接数字（「不是 5,229」），
            # 句「946 个产品码。不是 5,229 个」里对比词在另一分句，不得把两个数判为说清。
            if any(m in sentence for m in ("不是", "而非")) and not re.search(
                    r"(?:不是|而非)[^\d]{0,6}\d", sentence):
                continue
            # 第 946 轮：「注册表里有」「扫过」「还差」同样是对比词，必须邻接数字
            # （「注册表里有 5,229 个」）才算对比；句「946 个产品码。注册表里有 5,229 个」
            # 里对比词在另一分句，不得把两个数判为说清。
            if any(m in sentence for m in ("注册表里有", "扫过", "还差")) and not re.search(
                    r"(?:注册表里有|扫过|还差)[^\d]{0,6}\d", sentence):
                continue
            return sentence.strip()[:160]
    return ""


def census(base: str, pages: list[str], *, basis_path: Path) -> dict:
    # 第 802 轮：census 的契约是「检查器不可用时返回 basis_usable=False、每行 checked=no」，
    # 不是抛错——抛错会让调用方拿不到「说不了」这个结论（既有三条测试都断言返回 dict）。
    # 抛错只留给 require_usable_nouns()，供需要硬失败的调用方使用。
    # 第 804 轮：census 的契约是「检查器不可用时返回 basis_usable=False、每行 checked=no」，
    # 不是抛错——抛错会让调用方拿不到「说不了」这个结论（既有三条测试都断言返回 dict）。
    # 抛错只留给 require_usable_nouns()，供需要硬失败的调用方使用。
    covered = checked_nouns(basis_path)
    per_page: dict[str, list[dict[str, str]]] = {}
    pages_html: dict[str, str] = {}
    unreadable: list[str] = []
    for page in pages:
        html = fetch(base, page)
        if html is None:
            unreadable.append(page)
            continue
        pages_html[page] = html
        rows = quantity_rows(html)
        for row in rows:
            # 检查器认不出名词时，「无人复算」是假结论——不能把名词标成已复算，
            # 也不能把「检查器空」当成「真无人复算」。第 169 轮：空检查器下 checked 一律 no，
            # 但 basis_usable 为 False，调用方据此说「说不了」。
            row["checked"] = "yes" if (covered and row["noun"] in covered) else "no"
        per_page[page] = rows

    # A noun that carries more than one distinct number on one page is the shape that hid
    # 「14 个法人 vs 22 个 DUNS」 and 「1,678 单键 vs 1,682 名称族」.
    ambiguous: list[dict[str, str]] = []
    ambiguous_explained: list[dict[str, str]] = []
    for page, rows in per_page.items():
        by_noun: dict[str, set[str]] = defaultdict(set)
        for row in rows:
            by_noun[row["noun"]].add(row["number"])
        for noun, values in by_noun.items():
            if len(values) <= 1:
                continue
            # 第 291 轮：先问「这句话有没有把两个数对比说清」。说清了就不是含混。
            said = disambiguated(pages_html.get(page, ""), sorted(values))
            if said:
                # 第 810 轮：说清了也要说清「哪个数字是哪个名词」——只给 values 与句子，
                # 读者仍要自己猜 946 是产品码还是注册证（数字对、标签错的老坑）。
                # 第 812 轮：pairs 只列说明句里出现的数字——别句的同名词数字（如 7,777）
                # 并未被这句话说清，列进来会让读者以为它已被解释。
                # 第 814 轮：pairs 只列说明句里出现的数字，且必须属于本名词的 values——
                # 别句的同名词数字（如 7,777）即使碰巧出现在 said 句里也不得列进来。
                pairs = [f"{r['number']}→{r['noun']}" for r in rows
                         if r["noun"] == noun
                         and r["number"] in values
                         and re.search(rf"(?<![\d,]){re.escape(r['number'])}(?![\d,])", said)]
                ambiguous_explained.append({"page": page, "noun": noun,
                                            "values": "、".join(sorted(values)),
                                            "pairs": "、".join(dict.fromkeys(pairs)),
                                            "sentence": said})
                continue
            ambiguous.append({"page": page, "noun": noun, "values": "、".join(sorted(values))})

    unchecked = [{"page": page, "number": r["number"], "noun": r["noun"]}
                 for page, rows in per_page.items() for r in rows if r["checked"] == "no"]
    return {"pages": len(per_page), "unreadable": unreadable,
            "basis_usable": len(covered) >= MIN_CHECKED_NOUNS,
            "quantities": sum(len(rows) for rows in per_page.values()),
            "checked": sum(1 for rows in per_page.values() for r in rows if r["checked"] == "yes"),
            "unchecked": unchecked, "ambiguous": ambiguous,
            "ambiguous_explained": ambiguous_explained, "rows": per_page}


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(prog="quantity_census", description=__doc__,
                                     formatter_class=argparse.RawDescriptionHelpFormatter)
    parser.add_argument("--base", default=os.environ.get("MEDRADAR_BASE", "http://127.0.0.1:8791"))
    parser.add_argument("--pages", nargs="+", default=["/", "/sources", "/map"])
    parser.add_argument("--basis", default=str(Path(__file__).resolve().parents[2] / "tools" / "basis_check.py"))
    parser.add_argument("--json", action="store_true")
    args = parser.parse_args(argv)

    covered = checked_nouns(Path(args.basis))
    if len(covered) < MIN_CHECKED_NOUNS:
        print(f"  说不了：检查器 {args.basis} 只认出 {len(covered)} 个名词（< {MIN_CHECKED_NOUNS}），"
              f"多半是路径错了——此时「无人复算」全是假的，不输出普查。")
        return 3

    result = census(args.base, args.pages, basis_path=Path(args.basis))
    if args.json:
        print(json.dumps(result, ensure_ascii=False, indent=2))
    else:
        if not result["pages"]:
            print(f"  说不了：{len(result['unreadable'])} 个页面都读不到")
            return 3
        print(f"  {result['pages']} 个页面 · {result['quantities']} 个数量 · "
              f"basis_check 复算 {result['checked']} 个 · **无人复算 {len(result['unchecked'])} 个**")
        for page in result["unreadable"]:
            print(f"    读不到：{page}")
        by_noun: dict[str, int] = defaultdict(int)
        for row in result["unchecked"]:
            by_noun[row["noun"]] += 1
        for noun, count in sorted(by_noun.items(), key=lambda kv: -kv[1])[:12]:
            print(f"    无人复算 {noun} ×{count}")
        if result["ambiguous"]:
            print(f"  同一页同一名词出现多个值（最该逐字读的地方）：{len(result['ambiguous'])} 处")
            for row in result["ambiguous"][:8]:
                print(f"    {row['page']} · {row['noun']} · {row['values']}")
        if result.get("ambiguous_explained"):
            print(f"  同一句里已对比说清的（不算含混）：{len(result['ambiguous_explained'])} 处")
            for row in result["ambiguous_explained"][:4]:
                print(f"    {row['page']} · {row['noun']} · {row['values']} · 「{row['sentence'][:60]}」")
    return 0


if __name__ == "__main__":
    sys.exit(main())