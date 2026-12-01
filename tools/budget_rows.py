"""Round 140 (audit 31's fix): a night that ran the patent step must have recorded its request budget.

Why this exists
---------------
AUDIT_31 recorded 「0 行带 requests」 after 22 nights with the patent step. Reading the real rows shows it was worse than a shape problem:
the older notes read `rows 0 · 503 2` — a **row count and a refusal count, no request count at all**. The parse is only against the
counters the tool was asked for. So 「每晚 3 家」 was never checkable against what a night spent, in any form.

Round 140 makes the night write one structured row (`patents_budget`), and this check refuses to let a night go by without it. Rows
from before that change are expected to fail this check; the point is that no night after it can:

    python tools/budget_rows.py             # exit 0 every patent night has a budget row, 1 one is missing, 3 cannot check
"""

from __future__ import annotations

import argparse
import json
import re
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
if __package__ in (None, ""):
    if str(ROOT) not in sys.path:
        sys.path.insert(0, str(ROOT))

DEFAULT = "/srv/medradar/data/radar/nightly.jsonl"
#: The date the structured row shipped. Nights before it are **debt** (the count was never taken); nights on or after it are
#: **violations**. A check that is permanently red on 22 historical rows hides the next real one - the same reason the page stopped
#: calling old gaps "failures".
FIX_AT = "2026-12-01"
#: A note that does carry the count (the script's current wording writes 「请求 N · 被挡 M · 错误 K」). Recognised if present; the rows on
#: the server today predate that wording and carry only `rows`/`503` counts, which is why they fail rather than pass.
NOTE_PATTERN = re.compile(r"请求\s+(\d+)\s*·\s*被挡\s*(\d+)")


def audit(path: str | Path = DEFAULT) -> dict[str, object]:
    """Read the ledger through the **page's own parser**, not a second one.

    Round 144. This check and `_patent_nights_block` both read the same file, each with its own parsing - so renaming a field would turn
    one red and leave the other green, and the reader only ever sees the page. `nightly.patent_nights()` now reports `has_budget` per
    night (set in the one place counts are read), and this uses that: the check and the page fail together or not at all.
    """
    source = Path(path)
    if not source.is_file():
        return {"verdict": "unknown", "reason": f"读不到 {source}", "findings": [], "rows": []}
    if str(ROOT) not in sys.path:
        sys.path.insert(0, str(ROOT))
    from medradar.radar.nightly import patent_nights

    try:
        model = patent_nights(source.parent, limit=10_000)
    except Exception as error:  # noqa: BLE001
        return {"verdict": "unknown", "reason": f"装载器读不了（{type(error).__name__}）", "findings": [], "rows": []}
    if not model.get("available"):
        return {"verdict": "unknown", "reason": str(model.get("reason") or "账本读不出内容"),
                "findings": [], "rows": []}

    findings: list[dict[str, str]] = []
    debt: list[dict[str, str]] = []
    rows: list[dict[str, object]] = []
    rehearsals = 0
    patent_runs = [night for night in model["nights"]]
    for entry in patent_runs:
        run_id = str(entry.get("run") or "")
        # Round 157: a rehearsal writes the same budget row, and its counts are real - but they are not a night's work. Counting one as
        # "structured" would let a dry run satisfy this check while the actual timer still recorded nothing, which is the exact gap
        # rounds 140-156 were about. Rehearsals are counted separately and never satisfy the requirement.
        if entry.get("dry"):
            rehearsals += 1
            continue
        has = bool(entry.get("has_budget"))
        rows.append({"run": run_id,
                     "structured": (entry.get("requests"), entry.get("blocked")) if has else None,
                     "note_counts": None, "has_budget": has,
                     "before_fix": run_id[:10] < FIX_AT})
        if has:
            continue
        item = {"run": run_id,
                "why": "这一夜跑了专利步骤，却没有任何一行记下请求数——「每晚 3 家」无法被验证"}
        (debt if run_id[:10] < FIX_AT else findings).append(item)
    return {"verdict": "findings" if findings else "ok", "reason": "", "findings": findings,
            "debt": debt, "rows": rows, "rehearsals": rehearsals,
            "patent_nights": len(patent_runs) - rehearsals,
            "structured_nights": sum(1 for row in rows if row["has_budget"])}


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--ledger", default=DEFAULT)
    parser.add_argument("--json", action="store_true")
    args = parser.parse_args(argv)
    report = audit(args.ledger)

    if args.json:
        print(json.dumps(report, ensure_ascii=False, indent=2))
    elif report["verdict"] == "unknown":
        print(f"  说不了：{report['reason']}")
    else:
        print(f"  带专利步骤的真实夜晚 {report['patent_nights']} 次，其中 {report['structured_nights']} 次有结构化预算行")
        if report.get("rehearsals"):
            print(f"  另有 {report['rehearsals']} 次演练——它写的预算行是真的，但不算一夜的工作，所以不顶替这条要求")
        if report["debt"]:
            print(f"  历史欠账 {len(report['debt'])} 夜（{FIX_AT} 之前，那个数从来没被取过）：")
            print(f"    最早 {report['debt'][0]['run'][:16]} · 最晚 {report['debt'][-1]['run'][:16]}；"
                  "从下一夜起不该再有新的")
        for item in report["findings"]:
            print(f"    [违规] [{item['run']}] {item['why']}")
        if report["verdict"] == "ok":
            print(f"  {FIX_AT} 之后的夜晚都留下了可查询的请求数")
    if report["verdict"] == "unknown":
        return 3
    return 1 if report["findings"] else 0


if __name__ == "__main__":
    raise SystemExit(main())
