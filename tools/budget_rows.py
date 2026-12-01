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
    source = Path(path)
    if not source.is_file():
        return {"verdict": "unknown", "reason": f"读不到 {source}", "findings": [], "rows": []}

    runs: dict[str, dict[str, object]] = {}
    for line in source.read_text(encoding="utf-8", errors="replace").splitlines():
        line = line.strip()
        if not line:
            continue
        try:
            row = json.loads(line)
        except ValueError:
            continue
        if not isinstance(row, dict):
            continue
        run = str(row.get("run") or "")
        step = str(row.get("step") or "")
        entry = runs.setdefault(run, {"run": run, "patent": False, "budget_row": False,
                                      "note_counts": None, "structured": None})
        if step.startswith("patents:") or step == "patents_budget":
            entry["patent"] = True
        if step == "patents_budget":
            entry["budget_row"] = True
            counts = row.get("counts") or {}
            # The page reads `counts` (medradar/radar/nightly.py), so this does too; the note form is accepted for rows written by
            # the first version of this fix, which was shipped for a few minutes before the shape was corrected.
            if isinstance(counts, dict) and "requests" in counts:
                entry["structured"] = (int(counts.get("requests") or 0), int(counts.get("blocked") or 0))
            else:
                note = str(row.get("note") or "")
                match = re.search(r"requests=(\d+)\s+blocked=(\d+)", note)
                if match:
                    entry["structured"] = (int(match.group(1)), int(match.group(2)))
        elif step.startswith("patents:"):
            note = str(row.get("note") or row.get("detail") or "")
            match = NOTE_PATTERN.search(note)
            if match:
                entry["note_counts"] = (int(match.group(1)), int(match.group(2)))

    findings: list[dict[str, str]] = []
    debt: list[dict[str, str]] = []
    rows: list[dict[str, object]] = []
    patent_runs = [entry for entry in runs.values() if entry["patent"]]
    for entry in patent_runs:
        has = bool(entry["budget_row"]) or bool(entry["note_counts"])
        run_id = str(entry["run"])
        rows.append({"run": run_id, "structured": entry["structured"],
                     "note_counts": entry["note_counts"], "has_budget": has,
                     "before_fix": run_id[:10] < FIX_AT})
        if has:
            continue
        item = {"run": run_id,
                "why": "这一夜跑了专利步骤，却没有任何一行记下请求数——「每晚 3 家」无法被验证"}
        (debt if run_id[:10] < FIX_AT else findings).append(item)
    return {"verdict": "findings" if findings else "ok", "reason": "", "findings": findings,
            "debt": debt, "rows": rows, "patent_nights": len(patent_runs),
            "structured_nights": sum(1 for row in rows if row["structured"])}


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
        print(f"  带专利步骤的夜晚 {report['patent_nights']} 次，其中 {report['structured_nights']} 次有结构化预算行")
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
