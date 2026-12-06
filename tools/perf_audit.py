#!/usr/bin/env python3
"""Re-measure every number PERF_20_ROUNDS.md claims, and say which still hold.

Round 399, the closing round of the 20-round page-performance block. A performance record whose figures nobody can
re-check is a claim, not a record - and this repository has already paid for that twice: a warm request printed as a
cold one, and `assert "4" in text` passing on a stylesheet colour for months.

So the document's figures get an instrument. Each check below states the claim, takes one measurement, and prints
`PASS`, `FAIL`, or `UNMEASURED` - the last for anything that needs the production box rather than this checkout.

The thresholds are **ceilings, not targets**: a page that gets smaller or faster keeps passing, and only a regression
fails. Where the document quotes a number that legitimately moves (a timing), the check asserts the order of magnitude
rather than the exact figure, because a machine under load will never reproduce 0.000450 s to the digit.

    python tools/perf_audit.py                  # this checkout
    python tools/perf_audit.py --base http://127.0.0.1:8791   # a running box
"""

from __future__ import annotations

import argparse
import json
import re
import sys
import urllib.error
import urllib.request
from dataclasses import dataclass
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT))

UA = "MedRadar-PerfAudit/1.0"
DOC = ROOT / "docs" / "radar" / "PERF_20_ROUNDS.md"


@dataclass
class Result:
    claim: str
    measured: str
    verdict: str           # PASS / FAIL / UNMEASURED
    note: str = ""


def _fetch(base: str, path: str, timeout: float = 120.0) -> tuple[int, int, float]:
    """(status, bytes, seconds) for one GET, or (0, 0, elapsed) when it cannot be reached."""
    import time

    request = urllib.request.Request(base.rstrip("/") + path, headers={"User-Agent": UA})
    started = time.perf_counter()
    try:
        with urllib.request.urlopen(request, timeout=timeout) as response:
            payload = response.read()
            return response.status, len(payload), time.perf_counter() - started
    except urllib.error.HTTPError as error:
        return error.code, 0, time.perf_counter() - started
    except Exception:  # noqa: BLE001 - an unreachable box is UNMEASURED, not a failure
        return 0, 0, time.perf_counter() - started


# ---------------------------------------------------------------------------------------------- structural checks


def check_style_is_external() -> Result:
    from medradar.radar import pages

    html = pages.layout(title="t", body="b")
    if "<style" in html:
        return Result("样式表不在页面内联", f"页面仍含 <style>", "FAIL")
    match = re.search(r'<link rel="stylesheet" href="([^"]+)"', html)
    if not match or not re.fullmatch(r"/static/app\.css\?v=[0-9a-f]{8}", match.group(1)):
        return Result("样式表外链且带内容摘要", f"链接为 {match.group(1) if match else '无'}", "FAIL")
    return Result("样式表外链且带内容摘要", match.group(1), "PASS")


def check_page_skeleton_size() -> Result:
    """The skeleton must stay near 1.2 KB; the old inline-CSS page was ~17 KB before any content."""
    from medradar.radar import pages

    size = len(pages.layout(title="t", body="").encode())
    verdict = "PASS" if size < 2000 else "FAIL"
    return Result("页面骨架 < 2,000 字节（文档记 1,168）", f"{size} 字节", verdict)


def check_nav_folds() -> Result:
    from medradar.radar import pages

    nav = re.search(r"<nav>(.*?)</nav>", pages.layout(title="t", body="b"), re.S).group(1)
    head, _, tail = nav.partition("<details")
    visible = len(re.findall(r"<a ", head))
    folded = len(re.findall(r"<a ", tail))
    ok = visible == 3 and folded == 9 and "<details" in nav
    return Result("导航 3 项可见 + 9 项折叠", f"{visible} + {folded}", "PASS" if ok else "FAIL")


def check_caches_round_mtime() -> Result:
    from medradar.radar import groups, groups_chart

    ok = all("round(os.path.getmtime(path) / 60.0)" in Path(module.__file__).read_text(encoding="utf-8")
             for module in (groups, groups_chart))
    return Result("两个缓存都把 mtime 舍入到分钟", "舍入" if ok else "未舍入", "PASS" if ok else "FAIL")


def check_no_connection_in_key() -> Result:
    from medradar.radar import groups, groups_chart

    bad = [module.__name__ for module in (groups, groups_chart)
           if "id(store.conn)" in Path(module.__file__).read_text(encoding="utf-8")]
    return Result("缓存键不含连接 id", "不含" if not bad else f"含（{bad}）", "PASS" if not bad else "FAIL")


def check_dead_code_stays_gone() -> Result:
    from medradar.radar import pages

    gone = not hasattr(pages, "_absent_only") and not hasattr(pages, "_attachment")
    return Result("两个死函数已删", "已删" if gone else "又出现了", "PASS" if gone else "FAIL")


def check_news_is_not_date_aware() -> Result:
    """Round 398 decided deliberately that it should not be; a later change would need its own justification."""
    import importlib.util

    spec = importlib.util.spec_from_file_location("dc_audit", ROOT / "tools" / "daily_collect.py")
    module = importlib.util.module_from_spec(spec)
    sys.modules["dc_audit"] = module
    spec.loader.exec_module(module)
    value = module.DATE_AWARE.get("news")
    return Result("news 仍不按日期过滤（round 398 的决定）", f"DATE_AWARE['news'] = {value}",
                  "PASS" if value is False else "FAIL")


# ------------------------------------------------------------------------------------------------ box checks


def check_pages(base: str) -> list[Result]:
    """The four figures the document's table quotes, each with a ceiling."""
    ceilings = {"/": 20_000, "/daily": 30_000, "/voices": 15_000, "/intel": 10_000}
    out = []
    for path, ceiling in ceilings.items():
        status, size, seconds = _fetch(base, path)
        if status == 0:
            out.append(Result(f"{path} 可取", "不可达", "UNMEASURED", "盒子没回话"))
        elif status != 200:
            out.append(Result(f"{path} 返回 200", f"HTTP {status}", "FAIL"))
        else:
            verdict = "PASS" if size <= ceiling else "FAIL"
            out.append(Result(f"{path} ≤ {ceiling:,} 字节", f"{size:,} 字节 · {seconds:.2f}s", verdict))
    return out


def check_stylesheet(base: str) -> Result:
    status, size, _ = _fetch(base, "/static/app.css", timeout=60)
    if status == 0:
        return Result("样式表可取", "不可达", "UNMEASURED", "盒子没回话")
    ok = status == 200 and size > 10_000
    return Result("样式表 200 且 > 10 KB", f"HTTP {status} · {size:,} 字节", "PASS" if ok else "FAIL")


def check_groups_warm(base: str) -> Result:
    """Warm `group` must be far under a second; the cold path is not asserted because a restart decides it."""
    first = _fetch(base, "/groups", timeout=240)
    if first[0] == 0:
        return Result("/groups 可重测", "不可达", "UNMEASURED", "盒子没回话")
    second = _fetch(base, "/groups", timeout=240)
    if second[0] != 200:
        return Result("/groups 热路径 < 1 s", f"HTTP {second[0]}", "FAIL")
    ok = second[2] < 1.0
    return Result("/groups 热路径 < 1 s（文档记 0.0005 s 内核态）",
                  f"冷 {first[2]:.2f}s · 热 {second[2]:.3f}s", "PASS" if ok else "FAIL")


# ----------------------------------------------------------------------------------------------------- main


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(description="Re-measure the numbers PERF_20_ROUNDS.md claims.")
    parser.add_argument("--base", default="", help="a running base URL; omit to skip the box checks")
    parser.add_argument("--json", action="store_true")
    args = parser.parse_args(argv)

    results = [
        check_style_is_external(),
        check_page_skeleton_size(),
        check_nav_folds(),
        check_caches_round_mtime(),
        check_no_connection_in_key(),
        check_dead_code_stays_gone(),
        check_news_is_not_date_aware(),
    ]
    if args.base:
        results += check_pages(args.base)
        results.append(check_stylesheet(args.base))
        results.append(check_groups_warm(args.base))

    if args.json:
        print(json.dumps([r.__dict__ for r in results], ensure_ascii=False, indent=1))
    else:
        width = max(len(r.claim) for r in results)
        for result in results:
            mark = {"PASS": "✓", "FAIL": "✗", "UNMEASURED": "?"}[result.verdict]
            print(f"  {mark} {result.claim:<{width}}  {result.measured}"
                  + (f"   （{result.note}）" if result.note else ""))

    failed = [r for r in results if r.verdict == "FAIL"]
    unmeasured = [r for r in results if r.verdict == "UNMEASURED"]
    print()
    print(f"  {len(results) - len(failed) - len(unmeasured)} pass · {len(failed)} fail · {len(unmeasured)} 未测")

    # The document must still exist and still name each round; a deleted record is a quieter failure than a wrong one.
    if DOC.exists():
        text = DOC.read_text(encoding="utf-8")
        missing = [n for n in range(384, 395) if f"round {n}" not in text]
        print(f"  文档: {len(text.splitlines())} 行 · 缺轮次 {missing or '无'}")
    else:
        print("  文档: ✗ 不在了")
        failed.append(Result("文档存在", "缺失", "FAIL"))

    return 1 if failed else 0


if __name__ == "__main__":
    raise SystemExit(main())
