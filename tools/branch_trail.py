#!/usr/bin/env python3
"""What the trail looks like **after** the merge, per page, before the merge happens.

Round 320. `trail_gate` measures the deployment and `group_regression` measures twenty rendered pages. Neither
answers the question a merge review asks: **of the 116 unlinked identifiers production carries, how many does this
branch already fix, and which ones does it leave?**

This renders each of `DEFAULT_URLS` on the branch, in process, and counts the same way the audit does - so the
number is comparable to the gate's, page by page.

**It cannot render every page**, and says so rather than guessing. `sources_page`, `map_page`, `paper_page`,
`radar_page` and the rest need payloads the service assembles from snapshots and config; a branch render without
them would measure a page nobody ships. Those come back as `cannot say`, which is the same distinction the gate's
third exit code makes.

Measured 2026-12-05 - see the table it printed, and `docs/radar/DEPLOYED_VS_BRANCH.md` for the deployed side.
"""

from __future__ import annotations

import argparse
import json
import sqlite3
import sys
from pathlib import Path
from urllib.parse import unquote

ROOT = Path(__file__).resolve().parents[1]
for candidate in (ROOT, ROOT / "tools"):
    if str(candidate) not in sys.path:
        sys.path.insert(0, str(candidate))

import first_party_audit  # noqa: E402


def _query(url: str) -> str:
    return unquote(url.split("=", 1)[1]) if "=" in url else ""


def build_page(url: str, *, store, pages, groups, device_view):
    """Render one URL's page on this branch, or raise LookupError when it needs a payload we do not have."""
    from medradar.radar import groups_chart

    if url == "/trials" or url.startswith("/trials?"):
        return pages.trials_page(query=_query(url) if "?" in url else "")
    if url == "/lineage" or url.startswith("/lineage?"):
        return pages.lineage_page(_query(url) if "?" in url else "")
    if url.startswith("/code?code="):
        return pages.code_page(_query(url), store=store)
    if url.startswith("/device?query="):
        q = _query(url)
        timeline = device_view.build(store, q)
        return pages.device_dossier(timeline, query=q, store=store)
    if url.startswith("/company?q="):
        # `_company_data` resolves the group aliases itself, so a group name renders the hub (round 286).
        data = pages._company_data(store, _query(url), snapshot={})
        return pages.company_page(data=data)
    if url == "/groups":
        rows, codes = [], {}
        for group in groups.GROUPS:
            summary = groups.summary(store, group)
            queries = summary.get("queries") or []
            harvested = any(item.get("searched") is not False for item in queries)
            rows.append({"key": group.key, "label": group.label,
                         "devices": summary.get("devices"), "clearances": summary.get("clearances"),
                         "pma": (summary.get("pma") or {}).get("numbers"),
                         "failures": (summary.get("failures") or {}).get("total"),
                         "studies": summary.get("studies") if harvested else None})
            codes[group.label] = groups_chart.product_codes(store, group)
        return groups_chart.chart_page(rows=rows, overlap_result=groups_chart.overlap(codes))
    raise LookupError("this page needs a payload the service assembles; a bare render would measure a page "
                      "nobody ships")


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    parser.add_argument("--db", default="/srv/medradar/reference_slim.db")
    parser.add_argument("--json", action="store_true")
    args = parser.parse_args(argv)

    from medradar.radar import device_view, groups, pages

    class Store:
        def __init__(self, conn):
            self.conn = conn

    conn = sqlite3.connect(f"file:{args.db}?mode=ro", uri=True)
    store = Store(conn)
    rows = []
    try:
        for url in first_party_audit.DEFAULT_URLS:
            try:
                html = build_page(url, store=store, pages=pages, groups=groups, device_view=device_view)
            except LookupError as error:
                rows.append({"url": url, "state": "cannot say", "detail": str(error)[:90]})
                continue
            except Exception as error:  # noqa: BLE001 - a builder failure is a cannot-say, not a zero
                rows.append({"url": url, "state": "cannot say",
                             "detail": f"{type(error).__name__}: {error}"[:90]})
                continue
            counts = first_party_audit._counts(html)
            excused = first_party_audit._excused(url, counts)
            unlinked = sum(v["bare"] for k, v in counts.items() if k not in excused)
            missing = [finding for finding in first_party_audit._page_findings(url)
                       if finding["needs"] not in html]
            rows.append({"url": url, "state": "ok", "bytes": len(html),
                         "counts": counts, "excused": sorted(excused),
                         "unlinked": unlinked, "page_assertions_missing": missing})
    finally:
        conn.close()

    if args.json:
        print(json.dumps({"rows": rows}, ensure_ascii=False, indent=2))
        return 0

    print(f"  {'url':<34} {'branch unlinked':>16}  note")
    known = blocked = 0
    for row in rows:
        if row["state"] != "ok":
            print(f"  {row['url'][:34]:<34} {'cannot say':>16}")
            blocked += 1
            continue
        total = int(row.get("unlinked") or 0) + len(row.get("page_assertions_missing") or [])
        known += total
        note = ""
        if row.get("page_assertions_missing"):
            note = "; ".join("missing " + f["needs"] for f in row["page_assertions_missing"])
        elif row.get("excused"):
            note = "excused " + ",".join(row["excused"])
        print(f"  {row['url'][:34]:<34} {total:>16}  {note}")
    print()
    print(f"  branch total across {len(rows) - blocked} renderable page(s): {known}")
    if blocked:
        print(f"  cannot say for {blocked} page(s) - they need a payload the service assembles")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
