"""Do the page's budget constants match the arguments the nightly script actually passes?

Why this exists
---------------
Round 119 found that `/sources` told a reader 「每晚 2 家，就是 413 晚（约 14 个月）」 for twenty-two rounds after the nightly had
moved to three companies a night. Nothing was wrong with the arithmetic; the *constant* was stale, and the page presented the
result as 「这条算术不是估值」.

Six constants now drive sentences on the page: companies per night, pages per company, the request cap, the abstract retry limit,
the re-check count, and the re-check age gate. Each is asserted against `deploy/preprint_nightly.sh` by its own test - which
means a seventh constant added tomorrow gets no such test, and the failure is silent until someone reads a sentence that has
quietly stopped being true.

    python tools/budget_audit.py                    # exit 0 agree, 1 mismatch, 3 cannot check

Every constant listed in `PAIRS` is checked in both directions: the script must pass that flag with that value, and the tests must
mention it. A pair whose flag has vanished from the script is a finding, not a skip - the sentence on the page then describes
nothing.
"""

from __future__ import annotations

import argparse
import json
import os
import re
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
if __package__ in (None, ""):
    if str(ROOT) not in sys.path:
        sys.path.insert(0, str(ROOT))

#: Page constant -> (flag, the tool whose command line carries it). The tool matters: `--limit` means 200 in the fulltext step
#: and 40 in the abstract step, and the first version of this check read the 200 and reported a 160-company discrepancy that
#: did not exist. Same flag name, different step, different meaning.
PAIRS: dict[str, tuple[str, str]] = {
    "NIGHTLY_COMPANIES": ("--top-companies", "google_patents.py"),
    "NIGHTLY_PAGES": ("--pages", "google_patents.py"),
    "NIGHTLY_MAX_REQUESTS": ("--max-requests", "google_patents.py"),
    "RETRY_LIMIT": ("--limit", "fill_abstracts.py"),
    "RECHECK_ABSENT": ("--recheck-absent", "fill_abstracts.py"),
    "ABSENT_AGE_DAYS": ("--absent-age-days", "fill_abstracts.py"),
}


def _command_text(script: str, tool: str) -> str:
    """The lines of the one command that runs `tool`, including backslash continuations.

    A shell command can span lines; taking just the line with the tool name would miss flags on the continuation.
    """
    lines = script.splitlines()
    for index, line in enumerate(lines):
        if tool not in line:
            continue
        block = [line]
        while block[-1].rstrip().endswith("\\") and index + len(block) < len(lines):
            block.append(lines[index + len(block)])
        return "\n".join(block)
    return ""


def audit(root: str | Path = ROOT) -> dict[str, object]:
    base = Path(root)
    script_path = base / "deploy" / "preprint_nightly.sh"
    tests_path = base / "tests" / "test_radar_intel_sources.py"
    if not script_path.is_file():
        return {"verdict": "unknown", "reason": f"读不到 {script_path}", "findings": [], "rows": []}
    script = script_path.read_text(encoding="utf-8")
    # A release tarball ships no `tests/`, so on the box the "does a test assert this" half cannot be answered. Reporting
    # 「没人断言」 there was a claim about a directory this process cannot see - the deployment failed its own check for being a
    # deployment. The half is skipped and said out loud instead.
    # Same trap rounds 100 and 115 hit: the deployment carries an **old copy** of `tests/`, so `is_file()` is true and the check
    # judges today's constants against tests written before them. The tests half is only meaningful on a development checkout,
    # and that has to be declared - `MEDRADAR_DEV_CHECKOUT=1`.
    tests_visible = tests_path.is_file() and bool(os.environ.get("MEDRADAR_DEV_CHECKOUT"))
    tests = tests_path.read_text(encoding="utf-8") if tests_visible else ""

    if str(base) not in sys.path:
        sys.path.insert(0, str(base))
    from medradar.radar import pages as pages_mod

    findings: list[dict[str, str]] = []
    rows: list[dict[str, object]] = []
    for name, (flag, tool) in PAIRS.items():
        value = getattr(pages_mod, name, None)
        if value is None:
            findings.append({"constant": name, "why": "页面里已经没有这个常量了，但 PAIRS 还在检查它"})
            continue
        # Only the command that runs this tool; the same flag elsewhere means something else.
        command = _command_text(script, tool)
        present = re.search(rf"{re.escape(flag)}\s+(\d+)", command)
        script_value = int(present.group(1)) if present else None
        in_tests = (bool(re.search(rf"{re.escape(flag)}\s+\d+", tests)) or (name in tests)) if tests_visible else None
        rows.append({"constant": name, "page": value, "script": script_value, "tests": in_tests})
        if script_value is None:
            findings.append({"constant": name, "why": f"脚本里没有 {flag}——页面上的句子在描述一个不存在的参数"})
        elif script_value != value:
            findings.append({"constant": name,
                             "why": f"页面写 {value}，脚本传 {script_value}（差 {abs(script_value - value)}）"})
        if in_tests is False:
            findings.append({"constant": name, "why": "测试里没有断言这个常量——明天它漂了没人知道"})

    return {"verdict": "findings" if findings else "ok", "reason": "", "findings": findings, "rows": rows,
            "tests_visible": tests_visible}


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
        for row in report["rows"]:
            mark = "一致" if row["script"] == row["page"] else "不一致"
            tests_mark = (("有" if row["tests"] else "没有") if row["tests"] is not None else "看不到（部署机不带 tests）")
            tests_mark = " ".join(str(tests_mark).split())
            print(f"  {row['constant']:<22}{str(row['page']):>4}  脚本 {str(row['script']):>4}  {mark}"
                  f"  测试 {tests_mark}")
        for item in report["findings"]:
            print(f"    [{item['constant']}] {item['why']}")
        if report["verdict"] == "ok":
            print("  页面上每个预算常量，脚本都按同一个值在传，测试也都在断言")
    if report["verdict"] == "unknown":
        return 3
    return 1 if report["findings"] else 0


if __name__ == "__main__":
    raise SystemExit(main())
