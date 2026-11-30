"""How many MAUDE events sit under the product codes a company registers devices in.

Why this number exists at all
-----------------------------
Measured 2026-11-30 on the live company page for BIOMET: section 2 showed **2** events, from matching the company's own brand
strings against MAUDE. The same company registers devices under **299** product codes, and those codes carry **80,527**
events in the index. Both numbers are true, and the page presented the small one as 「它的品牌报过哪些失效」 with no hint that
a 40,000× larger population existed one column over.

The distinction that must not be lost
-------------------------------------
A product code is shared. `FSM` covers bone cement from many manufacturers, so events under a company's codes include
**other companies' devices**. That is why this table is not called "this company's failures": it answers "events in the
codes this company files under", which is a scope, not an attribution. The page says exactly that, and keeps the
brand-name number separate.

Why it is a table and not a page query
--------------------------------------
The join through `json_each(udi_device.product_codes)` costs 4.8 s for one company - too slow for a 0.5 s page. This
materialises every company's row once, nightly, so the page reads one indexed row.

    python tools/maude_code_scope.py --refresh           # rebuild
    python tools/maude_code_scope.py --show BIOMET      # read one row
"""

from __future__ import annotations

import argparse
import json
import sqlite3
import sys
import time
from pathlib import Path
from typing import Any

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))

DEFAULT_REFERENCE = "/srv/medradar/reference_slim.db"

TABLE = """
CREATE TABLE IF NOT EXISTS maude_code_scope (
    company_key  TEXT PRIMARY KEY,   -- upper(company_name) as it appears in udi_device
    codes        INTEGER NOT NULL,   -- distinct product codes this company registers under
    events       INTEGER NOT NULL,   -- MAUDE events in those codes (NOT this company's own failures)
    by_event     TEXT,               -- JSON: {"Malfunction": n, ...}
    swept_codes  INTEGER NOT NULL,   -- how many of those codes have been swept by us
    computed_at  TEXT NOT NULL
);
"""


def ensure(connection: sqlite3.Connection) -> None:
    connection.executescript(TABLE)


def refresh(connection: sqlite3.Connection, *, progress: Any = None) -> dict[str, Any]:
    """Rebuild the whole table. One pass over the device table, one join, then a group-by."""
    started = time.time()
    ensure(connection)
    connection.execute("DELETE FROM maude_code_scope")
    # The pairs table is temporary: it exists only to make the join cheap and to avoid repeating a 4.8 s subquery per
    # company. Codes arrive as a JSON array in the register, so json_each is the correct reader, not string splitting.
    connection.executescript("""
    DROP TABLE IF EXISTS temp.code_scope_pairs;
    CREATE TEMP TABLE code_scope_pairs AS
      SELECT UPPER(d.company_name) AS company_key,
             UPPER(REPLACE(j.value, '"', '')) AS code
      FROM udi_device d, json_each(d.product_codes) j
      WHERE j.value IS NOT NULL AND TRIM(REPLACE(j.value, '"', '')) <> '';
    CREATE INDEX temp.idx_scope_company ON code_scope_pairs(company_key);
    """)
    if progress:
        progress("pairs built", time.time() - started)

    connection.executescript("""
    INSERT INTO maude_code_scope (company_key, codes, events, by_event, swept_codes, computed_at)
    SELECT p.company_key,
           COUNT(DISTINCT p.code),
           COALESCE(SUM(m.n), 0),
           NULL,
           (SELECT COUNT(DISTINCT s.product_code) FROM failure_sweep s
              WHERE s.product_code IN (SELECT code FROM temp.code_scope_pairs q WHERE q.company_key = p.company_key)),
           strftime('%Y-%m-%dT%H:%M:%SZ','now')
    FROM (SELECT DISTINCT company_key, code FROM temp.code_scope_pairs) p
    LEFT JOIN (SELECT product_code, COUNT(*) AS n FROM maude_failure_index GROUP BY product_code) m
           ON m.product_code = p.code
    GROUP BY p.company_key;
    """)
    if progress:
        progress("totals written", time.time() - started)

    # Type breakdown, per company, in one more pass. It is a JSON blob so the page does not need three queries.
    breakdown: dict[str, dict[str, int]] = {}
    for key, event_type, count in connection.execute("""
            SELECT p.company_key, m.event_type, COUNT(*)
            FROM (SELECT DISTINCT company_key, code FROM temp.code_scope_pairs) p
            JOIN maude_failure_index m ON m.product_code = p.code
            GROUP BY p.company_key, m.event_type"""):
        breakdown.setdefault(str(key), {})[str(event_type or "unknown")] = int(count)
    for key, data in breakdown.items():
        connection.execute("UPDATE maude_code_scope SET by_event = ? WHERE company_key = ?",
                           (json.dumps(data, ensure_ascii=False), key))
    connection.execute("DROP TABLE IF EXISTS temp.code_scope_pairs")
    connection.commit()
    total = connection.execute("SELECT COUNT(*) FROM maude_code_scope").fetchone()[0]
    summary = {"companies": int(total), "seconds": round(time.time() - started, 1)}
    if progress:
        progress("done", summary["seconds"])
    return summary


def scope(connection: sqlite3.Connection, company: str) -> dict[str, Any] | None:
    """One company's row, or None when it has not been computed (which the page reports as such)."""
    try:
        row = connection.execute(
            "SELECT company_key, codes, events, by_event, swept_codes, computed_at"
            " FROM maude_code_scope WHERE company_key = ?", (str(company).upper(),)).fetchone()
    except sqlite3.OperationalError:
        return None
    if not row:
        return None
    try:
        by_event = json.loads(row[3]) if row[3] else {}
    except ValueError:
        by_event = {}
    return {"company_key": row[0], "codes": int(row[1] or 0), "events": int(row[2] or 0),
            "by_event": by_event, "swept_codes": int(row[4] or 0), "computed_at": row[5]}


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--reference", default=DEFAULT_REFERENCE)
    parser.add_argument("--refresh", action="store_true", help="rebuild the table")
    parser.add_argument("--show", metavar="COMPANY", help="print one company's row")
    parser.add_argument("--json", action="store_true")
    args = parser.parse_args(argv)

    connection = sqlite3.connect(args.reference, timeout=120)
    try:
        if args.refresh:
            summary = refresh(connection, progress=lambda stage, t: print(f"  {stage} · {t:.1f}s", file=sys.stderr))
            print(json.dumps(summary, ensure_ascii=False))
            return 0
        if args.show:
            row = scope(connection, args.show)
            print(json.dumps(row, ensure_ascii=False, indent=2))
            return 0 if row else 1
        parser.print_help()
        return 2
    finally:
        connection.close()


if __name__ == "__main__":
    raise SystemExit(main())
