#!/usr/bin/env python3
"""Write tonight's ops snapshot: self-check totals, dataset ages, nightly steps, deployed commit.

Called by the nightly after the self-check it is recording. Everything is read from what already exists - the
self-check's own JSON, `data_inventory`, the nightly ledger - so this adds a line, not another source of truth.

    python3 tools/ops_snapshot.py                     # append one line
    python3 tools/ops_snapshot.py --show --days 7     # read back the summary
"""

from __future__ import annotations

import argparse
import json
import os
import subprocess
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT))

from medradar.radar import ops_history  # noqa: E402 - after the path insert


def _selfcheck() -> dict[str, int]:
    """Run the self-check and read its totals.

    `--skip-selfcheck` exists because of a recursion that cost a 60-second timeout on the first run: `selfcheck` includes
    the tool smoke, the tool smoke runs this script, and this script runs `selfcheck`. The flag lets the smoke case record
    a snapshot without re-entering the sequence it is part of.
    """
    try:
        finished = subprocess.run([sys.executable, str(ROOT / "tools" / "selfcheck.py"), "--json"],
                                  capture_output=True, text=True, timeout=900)
        payload = json.loads(finished.stdout or "{}")
    except (OSError, subprocess.SubprocessError, ValueError):
        return {"failed": -1, "total": 0}          # -1 means "could not measure", not "zero failures"
    return {"failed": int(payload.get("failed") or 0), "total": int(payload.get("total") or 0)}


def _ages() -> dict[str, float]:
    from medradar.radar.data_inventory import inventory

    out: dict[str, float] = {}
    for row in inventory():
        if row.get("present") and row.get("age_seconds") is not None:
            out[str(row["key"])] = round(float(row["age_seconds"]) / 3600.0, 1)
    return out


def _capabilities() -> dict[str, int]:
    """The size of each lane, measured from where it lives.

    Round 27: the snapshot recorded health but not capability, so "did this segment's work accumulate" had to be counted
    by hand in a database every time. Each number keeps its own denominator next to it - an applicant-row count without
    the assignee count, or an edge count without the filings that claim one, is a number without context.
    """
    import json
    import sqlite3

    out: dict[str, int] = {}
    # The four database counters are always written: a missing or unreadable database gives -1, never a missing key and
    # never a zero. Round 29 found the first version omitting them entirely when the connection failed, which is the same
    # mistake as recording 0 - an unknown that looks like an absence.
    db_keys = ("patent_applicant_rows", "patent_assignees", "trials_total", "trials_active")
    db = os.environ.get("MEDRADAR_REFERENCE_DB") or "/srv/medradar/reference_slim.db"
    try:
        con = sqlite3.connect(f"file:{db}?mode=ro", uri=True, timeout=30)

        def scalar(sql: str) -> int:
            try:
                return int(con.execute(sql).fetchone()[0] or 0)
            except sqlite3.Error:
                return -1                    # -1 is "could not measure", never a zero

        out["patent_applicant_rows"] = scalar(
            "SELECT COUNT(*) FROM bulk_patent_assignee"
            " WHERE COALESCE(assignee_type,'applicant') <> 'query_matched'")
        out["patent_assignees"] = scalar(
            "SELECT COUNT(DISTINCT organization_norm) FROM bulk_patent_assignee"
            " WHERE COALESCE(assignee_type,'applicant') <> 'query_matched'")
        out["trials_total"] = scalar("SELECT COUNT(*) FROM trial")
        out["trials_active"] = scalar(
            "SELECT COUNT(*) FROM trial WHERE status IN ('RECRUITING','ACTIVE_NOT_RECRUITING')")
        con.close()
        for name in db_keys:
            out.setdefault(name, -1)
    except sqlite3.Error:
        for name in db_keys:
            out.setdefault(name, -1)
    radar = Path(os.environ.get("MEDRADAR_RADAR_DIR") or "/srv/medradar/data/radar")
    try:
        lineage = json.loads((radar / "k510_lineage.json").read_text(encoding="utf-8"))
        out["lineage_edges"] = int((lineage.get("stats") or {}).get("edges") or 0)
        out["lineage_filings"] = int((lineage.get("stats") or {}).get("filings_with_claims") or 0)
    except (OSError, ValueError):
        pass
    try:
        abstracts = json.loads((radar / "paper_abstracts.json").read_text(encoding="utf-8"))
        out["abstracts_with_text"] = sum(1 for v in abstracts.values()
                                         if isinstance(v, dict) and v.get("abstract"))
        out["abstracts_absent"] = sum(1 for v in abstracts.values()
                                      if isinstance(v, dict) and v.get("no_abstract"))
    except (OSError, ValueError):
        pass
    return out


def _nightly() -> dict[str, int]:
    from medradar.radar.nightly import read

    data = read()
    steps = data.get("steps") or []
    return {"ok": sum(1 for step in steps if step.get("ok")),
            "total": int(data.get("total_steps") or len(steps))}


def _commit() -> str:
    for path in (ROOT / "DEPLOYED_SHA", Path("/srv/medradar/radar/DEPLOYED_SHA")):
        try:
            return path.read_text(encoding="utf-8").strip()[:12]
        except OSError:
            continue
    return ""


def main() -> int:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--radar-dir", default="")
    parser.add_argument("--skip-selfcheck", action="store_true",
                        help="record without running selfcheck (used by tools/tool_smoke.py, which selfcheck itself runs)")
    parser.add_argument("--show", action="store_true")
    parser.add_argument("--days", type=int, default=7)
    parser.add_argument("--json", action="store_true")
    args = parser.parse_args()

    radar = args.radar_dir or None
    if args.show:
        data = ops_history.summarise(ops_history.load(radar, days=args.days))
        if args.json:
            print(json.dumps(data, ensure_ascii=False, indent=2))
            return 0
        if not data.get("available"):
            print("  还没有任何运维快照")
            return 2
        print(f"  {data['nights']} 晚（{data['first']} → {data['last']}）· 缺 {len(data['holes'])} 晚"
              + (f"：{'、'.join(data['holes'][:5])}" if data["holes"] else ""))
        print(f"  自检失败 {data['selfcheck_failed']} 次 / 共 {data['selfcheck_total']} 项")
        print(f"  夜间步骤 ok {data['steps_ok']} / {data['steps_total']}")
        print(f"  平均年龄（小时）: {data['mean_age_hours']}")
        return 0

    check = {"failed": -1, "total": 0} if args.skip_selfcheck else _selfcheck()
    steps = _nightly()
    entry = {"selfcheck_failed": check["failed"], "selfcheck_total": check["total"],
             "steps_ok": steps["ok"], "steps_total": steps["total"],
             "age_hours": _ages(), "commit": _commit(), "capabilities": _capabilities()}
    path = ops_history.record(radar, entry)
    print(f"  appended {path}: 自检失败 {check['failed']}/{check['total']} · 步骤 {steps['ok']}/{steps['total']}")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
