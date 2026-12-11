#!/usr/bin/env python3
"""Keep the trigram indexes in step with `udi_device`.

Round 24 added two fts5 trigram indexes because substring search over 5.26 M rows cost 1.3-1.8 s per request and two scrapers were taking 42% of
the site's traffic. An index built once is a snapshot: a device ingested tomorrow would not be findable, and the page would say "not in the
register" about a row that is in the register - the exact class of false statement this product exists to avoid.

Rowids in `udi_device` are append-only in practice (the ingest writes new rows, it does not renumber), so the refresh is "index everything above
the highest rowid already indexed". It reports what it did rather than asserting freshness it cannot know:

    {"model": {"indexed": 120, "max_rowid": 5258279}, "brand": {...}, "ok": true}

If a rowid gap ever appears (a delete or a rebuild), the counts differ from `udi_device` and this says so with `gap`, so the next session can
decide between a full rebuild and an investigation - rather than a silent half-index.
"""

from __future__ import annotations

import argparse
import json
import sqlite3
import sys
from typing import Any

TABLES = (("udi_model_fts", "version_or_model"), ("udi_brand_fts", "brand_name"))


def _max_rowid(connection: sqlite3.Connection, table: str) -> int:
    row = connection.execute(f"SELECT COALESCE(MAX(rowid), 0) FROM {table}").fetchone()
    return int(row[0] or 0)


def refresh(db: str, *, rebuild: bool = False) -> dict[str, Any]:
    connection = sqlite3.connect(db, timeout=600)
    connection.execute("PRAGMA journal_mode=WAL")
    out: dict[str, Any] = {"ok": True, "tables": {}}
    try:
        total = int(connection.execute("SELECT COUNT(*) FROM udi_device").fetchone()[0])
        for table, column in TABLES:
            entry: dict[str, Any] = {}
            try:
                if rebuild:
                    connection.execute(f"DELETE FROM {table}")
                before = _max_rowid(connection, table)
                cursor = connection.execute(
                    f"INSERT INTO {table}(rowid, {column}) "
                    f"SELECT rowid, {column} FROM udi_device WHERE rowid > ? AND {column} IS NOT NULL",
                    (before,))
                connection.commit()
                entry["indexed"] = int(cursor.rowcount if cursor.rowcount >= 0 else 0)
                entry["max_rowid"] = _max_rowid(connection, table)
                entry["rows"] = int(connection.execute(f"SELECT COUNT(*) FROM {table}").fetchone()[0])
                # Exact, not a percentage. The column legitimately has NULLs (28 rows have no model number), so the baseline is the non-null
                # count; anything below that means a row was removed or renumbered under the index, and the page could then say
                # 「注册表里没有」 about a row that is there. A 99.9% threshold hid that in a small table - it was the fixture test that found it.
                expected = int(connection.execute(
                    f"SELECT COUNT(*) FROM udi_device WHERE {column} IS NOT NULL").fetchone()[0])
                entry["expected"] = expected
                # Both directions are lies. Fewer rows than the column means "not in the register" about a row that is there; **more**
                # rows means the index still holds a device that was deleted - a findable row that no longer exists. `gap` is signed:
                # negative = stale entries, positive = missing entries.
                if entry["rows"] != expected:
                    entry["gap"] = expected - entry["rows"]
                    out["ok"] = False
            except sqlite3.Error as error:
                entry["error"] = f"{type(error).__name__}: {error}"
                out["ok"] = False
            out["tables"][table] = entry
    finally:
        connection.close()
    out["udi_device_rows"] = total
    # 第 283 轮：把「同步状态」放在顶层，因为账本只记每张表的第一个 `"indexed"` 数——
    # 于是一张**已经同步完的**索引永远显示 `indexed: 0`，而 `stall_audit` 把它读成「连续 11 晚无新增」。
    # 实测：udi_model_fts rows == expected == 5,258,131，索引是完好的，0 是正确答案。
    # `total_gap` 让下游能分清「没活干」与「没干活」。
    out["total_gap"] = sum(int(entry.get("gap") or 0) for entry in out["tables"].values())
    out["in_sync"] = out["ok"] and out["total_gap"] == 0
    return out


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--db", default="/srv/medradar/reference_slim.db")
    parser.add_argument("--rebuild", action="store_true", help="drop and reindex from scratch")
    parser.add_argument("--json", action="store_true")
    args = parser.parse_args(argv)

    result = refresh(args.db, rebuild=args.rebuild)
    if args.json:
        print(json.dumps(result, ensure_ascii=False))
    else:
        for table, entry in result["tables"].items():
            print(f"  {table}: {entry}")
    return 0 if result.get("ok") else 1


if __name__ == "__main__":
    raise SystemExit(main())
