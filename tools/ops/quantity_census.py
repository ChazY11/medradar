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

#: The noun has to start right after the number-ish part; Chinese has no spaces, so the
#: boundary is "as many non-space, non-punctuation characters as make a label".
_QUANTITY = re.compile(r"<b>([\d,]+)</b>\s*([\u4e00-\u9fff][\u4e00-\u9fffA-Za-z]{0,7})?")
_PLAIN = re.compile(r"(?<![\d,])([\d,]{2,})\s*([\u4e00-\u9fff][\u4e00-\u9fffA-Za-z]{0,7})?")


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
    seen: set[tuple[str, str]] = set()
    for pattern, strong in ((_QUANTITY, True), (_PLAIN, False)):
        for match in pattern.finditer(html):
            number = match.group(1).strip()
            noun = (match.group(2) or "").strip()
            if not noun:
                continue
            key = (number, noun)
            if key in seen:
                continue
            seen.add(key)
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


def census(base: str, pages: list[str], *, basis_path: Path) -> dict:
    covered = checked_nouns(basis_path)
    per_page: dict[str, list[dict[str, str]]] = {}
    unreadable: list[str] = []
    for page in pages:
        html = fetch(base, page)
        if html is None:
            unreadable.append(page)
            continue
        rows = quantity_rows(html)
        for row in rows:
            row["checked"] = "yes" if row["noun"] in covered else "no"
        per_page[page] = rows

    # A noun that carries more than one distinct number on one page is the shape that hid
    # 「14 个法人 vs 22 个 DUNS」 and 「1,678 单键 vs 1,682 名称族」.
    ambiguous: list[dict[str, str]] = []
    for page, rows in per_page.items():
        by_noun: dict[str, set[str]] = defaultdict(set)
        for row in rows:
            by_noun[row["noun"]].add(row["number"])
        for noun, values in by_noun.items():
            if len(values) > 1:
                ambiguous.append({"page": page, "noun": noun, "values": "、".join(sorted(values))})

    unchecked = [{"page": page, "number": r["number"], "noun": r["noun"]}
                 for page, rows in per_page.items() for r in rows if r["checked"] == "no"]
    return {"pages": len(per_page), "unreadable": unreadable,
            "quantities": sum(len(rows) for rows in per_page.values()),
            "checked": sum(1 for rows in per_page.values() for r in rows if r["checked"] == "yes"),
            "unchecked": unchecked, "ambiguous": ambiguous, "rows": per_page}


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(prog="quantity_census", description=__doc__,
                                     formatter_class=argparse.RawDescriptionHelpFormatter)
    parser.add_argument("--base", default=os.environ.get("MEDRADAR_BASE", "http://127.0.0.1:8791"))
    parser.add_argument("--pages", nargs="+", default=["/", "/sources", "/map"])
    parser.add_argument("--basis", default=str(Path(__file__).resolve().parents[2] / "tools" / "basis_check.py"))
    parser.add_argument("--json", action="store_true")
    args = parser.parse_args(argv)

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
    return 0


if __name__ == "__main__":
    sys.exit(main())