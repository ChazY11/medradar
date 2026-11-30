"""Reading `maude_code_scope`: how big the population under a company's product codes is.

The table is built by `tools/maude_code_scope.py`; this module only reads it, and turns an absent row into "not computed"
rather than into a zero. The distinction matters: a company with no row has an unknown scope, not an empty one.
"""

from __future__ import annotations

import json
import sqlite3
from typing import Any


def _row(store: Any, key: str) -> dict[str, Any] | None:
    try:
        row = store.conn.execute(
            "SELECT company_key, codes, events, by_event, swept_codes, computed_at"
            " FROM maude_code_scope WHERE company_key = ?", (key,)).fetchone()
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


def scope(store: Any, company: str) -> dict[str, Any] | None:
    """This legal entity's row, matched on the full name the register uses."""
    return _row(store, str(company or "").strip().upper())


def family(store: Any, company: str, *, exclude: str = "", limit: int = 5) -> list[dict[str, Any]]:
    """Other legal entities whose name contains this one, largest first.

    Never summed into a total: product codes are shared, so adding rows counts the same code once per entity. The page says
    that in words instead of printing a number that would be wrong by construction.
    """
    needle = f"%{str(company or '').strip().upper()}%"
    try:
        rows = store.conn.execute(
            "SELECT company_key, codes, events FROM maude_code_scope"
            " WHERE company_key LIKE ? AND company_key <> ?"
            " ORDER BY events DESC LIMIT ?", (needle, str(exclude or "").strip().upper(), int(limit))).fetchall()
    except sqlite3.OperationalError:
        return []
    return [{"company_key": row[0], "codes": int(row[1] or 0), "events": int(row[2] or 0)} for row in rows]


__all__ = ["family", "scope"]
