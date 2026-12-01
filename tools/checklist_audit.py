"""Verify the round-135 review of the checks against the code, not against my memory.

    python tools/checklist_audit.py            # exit 0 all claims hold, 1 a claim or a coverage gap, 3 cannot check

What it verifies - and only this:

- every check in `selfcheck.CHECKS` has exactly one review entry (an unreviewed check is a gap, not a pass);
- every entry's `evidence` string occurs in the file that check runs;
- no entry names a check that does not exist (the first draft named five that did not).

What it does **not** verify: whether the judgement (结构 vs 文本) is right. That judgement is mine; a heuristic to check it would itself
be a text heuristic judging text heuristics, which is the mistake the review exists to find.
"""

from __future__ import annotations

import argparse
import json
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
if __package__ in (None, ""):
    if str(ROOT) not in sys.path:
        sys.path.insert(0, str(ROOT))


def audit(root: str | Path = ROOT) -> dict[str, object]:
    base = Path(root)
    if str(base) not in sys.path:
        sys.path.insert(0, str(base))
    try:
        from tools.selfcheck import CHECKS  # type: ignore[import-not-found]
        from medradar.radar.checklist_review import REVIEWS, by_check
    except Exception as error:  # noqa: BLE001
        return {"verdict": "unknown", "reason": f"读不到清单（{type(error).__name__}）", "findings": [], "rows": []}

    findings: list[dict[str, str]] = []
    rows: list[dict[str, object]] = []
    reviews = by_check()
    for name, argv, _meaning, _slow in CHECKS:
        review = reviews.get(str(name))
        if review is None:
            findings.append({"check": str(name), "why": "这项检查没有被评审——缺评审就是缺口，不是通过"})
            continue
        tool = ""
        for item in argv:
            if isinstance(item, str) and item.endswith(".py"):
                tool = item
                break
        if not tool:
            rows.append({"check": str(name), "selects": review.selects, "unit": review.unit, "evidence": "内联"})
            continue
        source = Path(tool)
        if not source.is_absolute():
            source = base / "tools" / Path(tool).name
        try:
            text = source.read_text(encoding="utf-8", errors="replace")
        except OSError as error:
            findings.append({"check": str(name), "why": f"读不到 {source.name}（{type(error).__name__}）"})
            continue
        present = review.evidence in text
        rows.append({"check": str(name), "selects": review.selects, "unit": review.unit,
                     "evidence": review.evidence, "present": present})
        if not present:
            findings.append({"check": str(name),
                             "why": f"评审说这一项基于「{review.evidence}」，但 {source.name} 里没有这段——评审与代码不符"})

    known = {str(case[0]) for case in CHECKS}
    for extra in reviews:
        if extra not in known:
            findings.append({"check": extra, "why": "评审里写了这一项，但自检里没有——评审描述了一个不存在的检查"})

    return {"verdict": "findings" if findings else "ok", "reason": "", "findings": findings, "rows": rows}


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--root", default=str(ROOT))
    parser.add_argument("--json", action="store_true")
    args = parser.parse_args(argv)
    report = audit(args.root)

    if args.json:
        print(json.dumps(report, ensure_ascii=False, indent=2))
    elif report["verdict"] == "unknown":
        print(f"  说不了：{report['reason']}")
    else:
        textual = [row for row in report["rows"] if row["selects"] == "文本"]
        print(f"  评审 {len(report['rows'])} 项检查：{len(report['rows']) - len(textual)} 项按结构选集合，"
              f"{len(textual)} 项按文本选")
        for row in textual:
            print(f"    [文本] {row['check']} —— 被检查的对象本身就是文本，合规但已写明")
        for item in report["findings"]:
            print(f"    [{item['check']}] {item['why']}")
        if report["verdict"] == "ok":
            print("  每条评审都能在代码里找到它声称的依据，且没有漏评审的检查")
    if report["verdict"] == "unknown":
        return 3
    return 1 if report["findings"] else 0


if __name__ == "__main__":
    raise SystemExit(main())
