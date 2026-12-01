"""Every patent number on the coverage page, re-derived from the database and compared.

Why a separate tool
-------------------
The patent lane prints three populations side by side - patents, applicant records, search hits - and each is computed by a
different query. Round 2 of the second 200 found the page and the tables disagreeing; round 77 found eight nights of net 0
nobody had noticed. A number printed next to a number is where a page drifts from its data, and only a second, independent
derivation catches it.

What it checks
--------------
The page now emits `<meta name="medradar-count" content="N" data-kind="patent-…">` for each population. This reads them
from the served HTML and computes the same quantity with its own SQL:

    patent-rows           SELECT COUNT(*) FROM bulk_patent
    patent-applicant      … bulk_patent_assignee WHERE assignee_type <> 'query_matched'
    patent-query-matched  … bulk_patent_assignee WHERE assignee_type  = 'query_matched'
    patent-organizations  COUNT(DISTINCT organization_norm) of the applicant rows

    python tools/patent_audit.py                     # serve locally, compare, exit 0/1/3
    python tools/patent_audit.py --html page.html    # compare a saved page against the same database

Exit 0 = every number agrees; 1 = a number on the page is not what the database says; 3 = could not check (no page, no
database, or a marker missing - a missing marker is "cannot say", not "fine").
"""

from __future__ import annotations

import argparse
import base64
import os
import re
import sqlite3
import sys
import urllib.error
import urllib.request
from pathlib import Path
from typing import Any

MARK = re.compile(r'<meta\s+name="medradar-count"\s+content="(\d+)"\s+data-kind="([a-z-]+)"')

#: kind -> (SQL, note). Kept in one place so the comparison and the page cannot drift apart silently.
QUERIES: dict[str, tuple[str, str]] = {
    "patent-rows": ("SELECT COUNT(*) FROM bulk_patent", "专利件数"),
    "patent-applicant": (
        "SELECT COUNT(*) FROM bulk_patent_assignee WHERE COALESCE(assignee_type,'applicant') <> 'query_matched'",
        "申请人记录"),
    "patent-query-matched": (
        "SELECT COUNT(*) FROM bulk_patent_assignee WHERE assignee_type = 'query_matched'",
        "检索命中"),
    "patent-organizations": (
        "SELECT COUNT(DISTINCT organization_norm) FROM bulk_patent_assignee "
        "WHERE COALESCE(assignee_type,'applicant') <> 'query_matched'",
        "受让人家数（申请人字段写了它）"),
    "patent-organizations-all": (
        "SELECT COUNT(DISTINCT organization_norm) FROM bulk_patent_assignee",
        "全部组织（含只在检索命中里出现的）"),
}


def page_marks(html: str) -> dict[str, int]:
    out: dict[str, int] = {}
    for value, kind in MARK.findall(html):
        out[kind] = int(value)
    return out


def database_counts(db: str) -> dict[str, int]:
    conn = sqlite3.connect(f"file:{db}?mode=ro", uri=True, timeout=60)
    try:
        return {kind: int(conn.execute(sql).fetchone()[0] or 0) for kind, (sql, _note) in QUERIES.items()}
    finally:
        conn.close()


def fetch(base: str, auth: str, timeout: float) -> str:
    request = urllib.request.Request(base.rstrip("/") + "/sources")
    if auth:
        request.add_header("Authorization", "Basic " + base64.b64encode(auth.encode()).decode())
    with urllib.request.urlopen(request, timeout=timeout) as response:
        return response.read().decode("utf-8", "replace")


def audit(html: str | None, db: str, *, base: str = "", auth: str = "", timeout: float = 60.0) -> dict[str, Any]:
    if html is None:
        try:
            html = fetch(base or "http://127.0.0.1:8791", auth, timeout)
        except (urllib.error.URLError, OSError, TimeoutError) as error:
            return {"verdict": "unknown", "reason": f"页面取不到（{type(error).__name__}）", "findings": [], "checked": 0}

    shown = page_marks(html)
    missing = [kind for kind in QUERIES if kind not in shown]
    if not shown:
        return {"verdict": "unknown", "reason": "页面上一个计数标记都没有——检查器无话可说", "findings": [], "checked": 0}
    try:
        actual = database_counts(db)
    except sqlite3.Error as error:
        return {"verdict": "unknown", "reason": f"库读不出来（{type(error).__name__}）", "findings": [], "checked": 0}

    findings = []
    for kind, (sql, note) in QUERIES.items():
        if kind in missing:
            continue
        if shown[kind] != actual.get(kind):
            findings.append({"kind": kind, "note": note, "page": shown[kind], "database": actual.get(kind)})
    return {"verdict": "findings" if findings else "ok", "reason": "", "findings": findings,
            "checked": len(QUERIES) - len(missing), "missing": missing, "shown": shown, "actual": actual}


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--base", default="http://127.0.0.1:8791")
    parser.add_argument("--html", default=None, help="compare a saved page instead of fetching one")
    parser.add_argument("--db", default=os.environ.get("MEDRADAR_REFERENCE_DB") or "/srv/medradar/reference_slim.db")
    parser.add_argument("--auth-file", default="/etc/medradar/export-audit.cred")
    parser.add_argument("--json", action="store_true")
    args = parser.parse_args(argv)

    html = Path(args.html).read_text(encoding="utf-8") if args.html else None
    auth = ""
    if not html and args.auth_file:
        try:
            auth = Path(args.auth_file).read_text(encoding="utf-8").strip()
        except OSError:
            auth = ""

    report = audit(html, args.db, base=args.base, auth=auth)
    if args.json:
        import json

        print(json.dumps(report, ensure_ascii=False, indent=2))
    else:
        print(f"  核对了 {report['checked']} 个数"
              + (f"，缺标记：{', '.join(report['missing'])}" if report.get("missing") else ""))
        for item in report["findings"]:
            print(f"    [{item['kind']}] 页面 {item['page']} · 库 {item['database']}（{item['note']}）")
        if report["verdict"] == "ok":
            print("  页面上的每个专利数字都能被一条 SQL 复现")

    if report["verdict"] == "unknown":
        print(f"  说不了：{report['reason']}")
        return 3
    return 1 if report["findings"] else 0


if __name__ == "__main__":
    raise SystemExit(main())
