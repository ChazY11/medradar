"""A count must describe the population it names, not the slice that happened to be printed.

The defect this guards against, measured three times in this project:

* round 46 - `/sources` said 「55 条」 where the table stopped at 50;
* round 78 - `/preprints` said 「其中 24 条已经降级」 on a page whose total was 291: 24 was the statistic of the 50 rows
  on screen, and the first fix then printed 「-241 条还没有查过」 (full-list counters over a sliced denominator);
* round 80 - `/trials` cut the rows to `limit` and the sentence above them described "all".

How it decides
--------------
Static, per function: find `name = something[:N]` (a display slice), then find `len(name)` / `n(len(name))` in the same
function. That alone is a **candidate**, because a page may legitimately print the length of the visible list - as long as
it says so, or as long as the same function also keeps the uncapped number. So the checker looks, in the same function,
for one of: a `*_total` / `before_` / `matched_n` / `uncapped` / `capped` variable, or the words 「前 N」 / 「本页」 /
「显示」 near the count. A candidate with neither is reported.

What it does not do
-------------------
It does not read the rendered sentence. A page can satisfy it and still be wrong in a way no static rule catches; this
tool only removes the shape that has actually bitten three times.

    python tools/truncation_audit.py           # exit 0 = no candidate without a total, 1 = findings, 3 = nothing scanned
"""

from __future__ import annotations

import argparse
import ast
import json
import re
from pathlib import Path
from typing import Any

ROOT = Path(__file__).resolve().parents[1]
#: The modules whose numbers reach a reader. Only these are judged, because only here does "a count that describes the
#: slice" become a sentence someone acts on.
TARGETS = ("medradar/radar/pages.py",)

#: Scanned and **listed but not judged**. Round 90's audit measured 30 more functions with the same shape (a slice, then a
#: `len()` of it) across 20 modules - including `report.py` and `product/brief.py`, which do produce figures. Calling the
#: run "clean" while only looking at one file would be the same mistake as a search hit counted as an applicant.
CONTEXT_TARGETS = (
    "medradar/radar/answer.py",
    "medradar/radar/intelligence.py",
    "medradar/radar/ledger.py",
    "medradar/radar/preprint_meta.py",
    "medradar/product/brief.py",
    "medradar/frontier.py",
    "medradar/report.py",
)

#: A function that keeps both numbers is fine; these names are how it says so.
TOTAL_HINTS = re.compile(r"\b(\w*_total\w*|before_\w+|matched_n|uncapped\w*|capped|total_?\w*)\b")
#: And these words say "this is the visible part".
SLICE_WORDS = ("前", "本页", "显示", "最多", "top", "limit")


#: Every candidate outside the judged module, with a verdict and the evidence for it. Round 94 turned the soft "listed for
#: review" list into a gate: a shape that is not in this table is reported, so a new one cannot join the list unnoticed.
#:
#: Verdict `ok` means the number is the count of what is listed, or the payload also carries the uncapped figure.
#: Verdict `ok-internal` means the slice is a batch/chunk size that never reaches a reader.
TRIAGE: dict[tuple[str, str], tuple[str, str]] = {
    ("medradar/radar/intelligence.py", "build_brief"):
        ("ok", "overflow（超上限未展示条数）在切片前算好，并进 payload 的 items_overflow_over_max，"
               "由简报 §5「本期没有进入简报的内容」渲染"),
    ("medradar/product/brief.py", "comparison_findings"):
        ("ok", "文案自带「在展示范围内 / in the shown set」，明说了这是被展示的子集"),
    ("medradar/frontier.py", "build_frontier"):
        ("ok-internal", "len(events) 统计的是传入的这一批事件，本身就是调用方的输入规模"),
    ("medradar/radar/ledger.py", "admission_pending"):
        ("ok-internal", "batch 是每轮取用的大小，不是对外数字"),
    ("medradar/radar/ledger.py", "_admissions_for"):
        ("ok-internal", "同上：batch 是取用规模"),
    ("medradar/radar/ledger.py", "existing_record_ids"):
        ("ok-internal", "同上：batch 是取用规模"),
    ("medradar/radar/preprint_meta.py", "scan"):
        ("ok", "扫到的是目录里的文件；payload 另带 total 与 scanned，页面用后者"),
    ("medradar/report.py", "_auto_conclusions"):
        ("ok", "len(top) 数的是 top = companies[:3] 里列出来的公司，句子说的就是这三家"),
    ("medradar/report.py", "_svg_track_bars"):
        ("ok", "len(rows) 只决定图高；Round 93 起图内注明「图中前 12 个（共 N 个）」"),
    ("medradar/report.py", "_svg_family_bars"):
        ("ok", "同上"),
    ("medradar/radar/answer.py", "search"):
        ("ok", "devices 线的 total 是完整累加计数（编号/型号/公司别名），rows 仅按 sample 取前 N 条示例；页面显示总数并注明示例"),
}


def _slice_caps(fn: ast.FunctionDef) -> dict[str, tuple[int, str]]:
    caps: dict[str, tuple[int, str]] = {}
    for node in ast.walk(fn):
        if isinstance(node, ast.Assign) and isinstance(node.value, ast.Subscript):
            cut = node.value.slice
            if isinstance(cut, ast.Slice) and cut.upper is not None:
                for target in node.targets:
                    if isinstance(target, ast.Name):
                        caps[target.id] = (node.lineno, ast.unparse(cut)[:24])
    return caps


def _len_uses(fn: ast.FunctionDef) -> list[tuple[int, str]]:
    out = []
    for node in ast.walk(fn):
        if isinstance(node, ast.Call) and isinstance(node.func, ast.Name) and node.func.id in ("len", "n"):
            for arg in node.args:
                if isinstance(arg, ast.Call) and isinstance(arg.func, ast.Name) and arg.func.id == "len" and arg.args:
                    arg = arg.args[0]
                if isinstance(arg, ast.Name):
                    out.append((node.lineno, arg.id))
    return out


def audit(paths: tuple[str, ...] | None = None) -> dict[str, Any]:
    scanned = 0
    candidates = 0
    findings: list[dict[str, Any]] = []
    for module in (paths or TARGETS):
        path = ROOT / module if not Path(module).is_absolute() else Path(module)
        if not path.is_file():
            continue
        module = str(module)
        source = path.read_text(encoding="utf-8")
        tree = ast.parse(source)
        lines = source.splitlines()
        for fn in [n for n in ast.walk(tree) if isinstance(n, ast.FunctionDef)]:
            scanned += 1
            caps = _slice_caps(fn)
            if not caps:
                continue
            names = {name for _line, name in _len_uses(fn)}
            body = ast.get_source_segment(source, fn) or ""
            has_total = bool(TOTAL_HINTS.search(body))
            for name, (line, cut) in caps.items():
                if name not in names:
                    continue
                candidates += 1
                if has_total:
                    continue
                # No total-tracking variable: the page must qualify the number in words near it.
                window = "\n".join(lines[max(0, line - 3):line + 3])
                near = any(word in window for word in SLICE_WORDS)
                if not near:
                    findings.append({"module": module, "function": fn.name, "line": line,
                                     "variable": name, "slice": cut,
                                     "detail": f"{name} 在第 {line} 行被切 {cut}，随后被当总数用，而这个函数里没有全量计数"})
    if not scanned:
        return {"verdict": "unknown", "reason": "一个函数都没扫到——检查器自己坏了",
                "findings": [], "functions": 0, "candidates": 0}

    # Not judged, but named: a reader of this output must not conclude the repository is clean.
    unreviewed: list[dict[str, Any]] = []
    for module in CONTEXT_TARGETS:
        path = ROOT / module
        if not path.is_file():
            continue
        try:
            tree = ast.parse(path.read_text(encoding="utf-8"))
        except SyntaxError:
            continue
        for fn in [n for n in ast.walk(tree) if isinstance(n, ast.FunctionDef)]:
            caps = _slice_caps(fn)
            if not caps:
                continue
            names = {name for _line, name in _len_uses(fn)}
            hit = sorted(set(caps) & names)
            if hit:
                verdict, reason = TRIAGE.get((module, fn.name), ("untriaged", ""))
                unreviewed.append({"module": module, "function": fn.name, "variables": hit,
                                   "verdict": verdict, "reason": reason})

    # Round 94: a shape that nobody has judged is a finding, not a footnote. The soft list was the audit's own answer to
    # "listed but not judged"; making it a gate means a new one cannot join the list quietly.
    untriaged = [item for item in unreviewed if item.get("verdict") == "untriaged"]
    return {"verdict": "findings" if (findings or untriaged) else "ok", "reason": "",
            "findings": findings + [
                {"module": item["module"], "function": item["function"], "line": 0, "variable": ",".join(item["variables"]),
                 "slice": "", "detail": f"{item['module']} {item['function']}() 有切片计数但没有人判过它"}
                for item in untriaged],
            "functions": scanned, "candidates": candidates,
            "judged": list(TARGETS), "unreviewed": unreviewed, "untriaged": len(untriaged)}


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--json", action="store_true")
    parser.add_argument("--path", action="append", default=None,
                        help="module to scan (repeatable); defaults to medradar/radar/pages.py")
    args = parser.parse_args(argv)
    report = audit(tuple(args.path) if args.path else None)

    if args.json:
        print(json.dumps(report, ensure_ascii=False, indent=2))
    else:
        print("  scanned %d functions, %d sliced-then-len uses" % (report["functions"], report["candidates"]))
        # Say what was judged and what was only listed - otherwise "no findings" reads as "the whole repository is clean".
        judged = "、".join(report.get("judged") or [])
        pending = report.get("unreviewed") or []
        triaged = [item for item in pending if item.get("verdict") != "untriaged"]
        print(f"  判定范围：{judged}；另有 {len(pending)} 处在其它模块里，其中 {len(triaged)} 处已判定")
        for item in pending:
            mark = "待审" if item.get("verdict") == "untriaged" else "已判"
            print(f"    [{mark}] {item['module']} {item['function']}(): {', '.join(item['variables'])}"
                  + (f" —— {item['reason'][:60]}" if item.get("reason") else ""))
        for item in report["findings"]:
            print(f"    [{item['function']}] 第 {item['line']} 行：{item['detail']}")
        if report["verdict"] == "ok":
            print("  no count describes a slice while claiming the population")

    if report["verdict"] == "unknown":
        print(f"  说不了：{report['reason']}")
        return 3
    return 1 if report["findings"] else 0


if __name__ == "__main__":
    raise SystemExit(main())
