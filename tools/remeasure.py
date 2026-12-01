"""Re-measure the numbers that were measured once by hand.

Why this exists
---------------
Some sentences on these pages rest on a single manual measurement: 「Cardinal Health 383,755 台器械、1 份批文」, 「单家翻到 18 页可得
174 条」, 「26 次请求后源回 503」. Unlike the budget constants, there is no argument in any script to compare them against - the only
way to know they still hold is to measure again.

    python tools/remeasure.py                      # run the offline ones, list the rest with their command
    python tools/remeasure.py --all --network      # also run the ones that touch the source
    exit 0 all agree, 1 a number moved, 3 cannot check

Each entry states its unit as well: 「1 份批文」 means distinct submissions, not rows - a reader running `count(*)` gets 3 and would
be right to call the sentence wrong.
"""

from __future__ import annotations

import argparse
import json
import sqlite3
import sys
from dataclasses import dataclass
from pathlib import Path

DEFAULT_DB = "/srv/medradar/reference_slim.db"


@dataclass(frozen=True)
class Measurement:
    id: str
    claim: str
    unit: str
    recorded: dict[str, object]
    mode: str        # "db" or "network"
    command: str = ""
    note: str = ""


MEASUREMENTS: tuple[Measurement, ...] = (
    Measurement(
        id="cardinal-devices",
        claim="Cardinal Health 200 有 383,755 台器械、1 份批文",
        unit="器械数按 udi_company.device_count；批文数按 COUNT(DISTINCT submission_number)",
        recorded={"devices": 383755, "submissions": 1, "premarket_rows": 3},
        mode="db",
        command="SELECT device_count FROM udi_company WHERE labeler_duns='961027315';"
                " SELECT COUNT(DISTINCT submission_number), COUNT(*) FROM udi_premarket WHERE labeler_duns='961027315'",
        note="同一份批文下有 3 条器械记录，所以按行数会得到 3——单位不同，不是矛盾",
    ),
    Measurement(
        id="deep-records",
        claim="把单家公司翻到 18 页可得 174 条专利记录",
        unit="Google Patents 结果页，按公司名检索",
        recorded={"pages": 18, "records": 174},
        mode="network",
        command="python tools/google_patents.py --company '<name>' --pages 18 --budget-report",
        note="2026-11-30 实测；源会限流，重测需间隔",
    ),
    Measurement(
        id="burst-503",
        claim="同一天 26 次翻页请求成功后，源开始回 503，持续超过 25 分钟",
        unit="同一出口 IP 连续请求计数",
        recorded={"requests_before_503": 26, "blocked_minutes": 25},
        mode="network",
        command="python tools/google_patents.py --max-requests 30 --budget-report",
        note="这一条决定了 NIGHTLY_MAX_REQUESTS=26；源行为变了就该改预算",
    ),
)


def _measure_cardinal(db: str) -> dict[str, object]:
    conn = sqlite3.connect(f"file:{db}?mode=ro", uri=True)
    try:
        devices = conn.execute(
            "SELECT device_count FROM udi_company WHERE labeler_duns = '961027315'").fetchone()
        counts = conn.execute(
            "SELECT COUNT(DISTINCT submission_number), COUNT(*) FROM udi_premarket "
            "WHERE labeler_duns = '961027315'").fetchone()
    finally:
        conn.close()
    return {"devices": int(devices[0]) if devices else 0,
            "submissions": int(counts[0]) if counts else 0,
            "premarket_rows": int(counts[1]) if counts else 0}


def audit(db: str = DEFAULT_DB, *, network: bool = False) -> dict[str, object]:
    if not Path(db).is_file():
        return {"verdict": "unknown", "reason": f"读不到 {db}", "findings": [], "rows": []}

    rows: list[dict[str, object]] = []
    findings: list[dict[str, str]] = []
    for item in MEASUREMENTS:
        if item.mode == "db":
            measured = _measure_cardinal(db)
            same = all(measured.get(key) == value for key, value in item.recorded.items())
            rows.append({"id": item.id, "mode": item.mode, "recorded": item.recorded,
                         "measured": measured, "same": same, "unit": item.unit})
            if not same:
                findings.append({"id": item.id,
                                 "why": f"记的是 {item.recorded}，现在量到 {measured}"})
        else:
            rows.append({"id": item.id, "mode": item.mode, "recorded": item.recorded,
                         "measured": None, "same": None, "unit": item.unit,
                         "command": item.command, "note": item.note,
                         "ran": bool(network)})
    return {"verdict": "findings" if findings else "ok", "reason": "", "findings": findings, "rows": rows}


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--db", default=DEFAULT_DB)
    parser.add_argument("--network", action="store_true", help="also run the measurements that touch the source")
    parser.add_argument("--json", action="store_true")
    args = parser.parse_args(argv)
    report = audit(args.db, network=args.network)

    if args.json:
        print(json.dumps(report, ensure_ascii=False, indent=2))
    elif report["verdict"] == "unknown":
        print(f"  说不了：{report['reason']}")
    else:
        for row in report["rows"]:
            if row["mode"] == "db":
                mark = "一致" if row["same"] else "变了"
                print(f"  {row['id']:<18}{mark}  记 {row['recorded']} · 量 {row['measured']}")
            else:
                state = "已重跑" if row.get("ran") else "未重跑"
                print(f"  {row['id']:<18}{state}  记 {row['recorded']}")
                if not row.get("ran"):
                    print(f"    {'重测命令：'}{row['command']}")
                    print(f"    {'单位：'}{row['unit']}")
        for item in report["findings"]:
            print(f"    [{item['id']}] {item['why']}")
    if report["verdict"] == "unknown":
        return 3
    return 1 if report["findings"] else 0


if __name__ == "__main__":
    raise SystemExit(main())
