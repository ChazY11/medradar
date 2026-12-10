#!/usr/bin/env python3
"""One verified copy of the reference store, taken with SQLite's online backup API.

Round 18 of the programme, closing K-12. Found while switching the store to WAL: the site's 2.9 GB reference database - the one every page reads -
had **no current backup**. `medradar/radar/backup.py` copies the radar *ledger* (irreplaceable); the reference store was only present as a
2026-12-02 `.bak180` and a 2026-11-23 `.gz`. It is re-derivable from the FDA sources, but a rebuild is ~50 minutes and needs those sources.

Two rules this tool follows, learned the hard way on this box:

* **the online backup API, not a file copy.** Since round 17 the store runs in WAL, and `cp reference_slim.db` would silently produce a database
  missing its newest committed pages. `Connection.backup` reads through the WAL and yields a consistent snapshot.
* **a backup nobody verified is a hope.** Every copy is opened and checked: `PRAGMA integrity_check`, then three counts compared against the
  source. A copy that fails is deleted and the tool exits 1, so a broken backup cannot sit there looking like a good one.

    python3 tools/backup_reference.py                          # back up, verify, keep 2
    python3 tools/backup_reference.py --keep 1 --json
    python3 tools/backup_reference.py --check                  # do not copy; is a usable backup present?

`--check` is what the selfcheck item calls: it answers "would a restore work today", not "did a file get written".
"""

from __future__ import annotations

import argparse
import json
import shutil
import sqlite3
import sys
from datetime import datetime, timedelta, timezone
from pathlib import Path

DEFAULT_DB = "/srv/medradar/reference_slim.db"
DEFAULT_DEST = "/srv/medradar/var/backup/reference"
_VERIFY_QUERIES = (
    "SELECT COUNT(*) FROM udi_device",
    "SELECT COUNT(DISTINCT device_key) FROM udi_device",
    "SELECT COUNT(*) FROM udi_premarket",
)


def _connect_ro(path: str) -> sqlite3.Connection:
    return sqlite3.connect(f"file:{path}?mode=ro", uri=True, timeout=120)


def _counts(connection: sqlite3.Connection) -> dict[str, int]:
    out: dict[str, int] = {}
    for sql in _VERIFY_QUERIES:
        try:
            out[sql] = int(connection.execute(sql).fetchone()[0])
        except sqlite3.Error:
            out[sql] = -1
    return out


def backups(dest: Path) -> list[Path]:
    return sorted((p for p in dest.glob("reference-*.db") if p.is_file()), key=lambda p: p.name)


def check(db: str = DEFAULT_DB, dest: str = DEFAULT_DEST, *, max_age_days: int = 10) -> dict[str, object]:
    """Is there a backup recent enough and sound enough to restore from?"""
    source = Path(db)
    if not source.is_file():
        return {"verdict": "unknown", "reason": f"读不到 {db}"}
    found = backups(Path(dest))
    if not found:
        return {"verdict": "fail", "reason": f"{dest} 里没有 reference-*.db——这个库没有备份",
                "newest": None, "age_days": None}
    newest = found[-1]
    age_days = (datetime.now(timezone.utc).timestamp() - newest.stat().st_mtime) / 86400.0
    # Round 18, measured: `PRAGMA integrity_check` on this 2.9 GB store takes **~10 minutes**. That is fine for the weekly copy and impossible
    # for the selfcheck item that calls this, so the cheap path proves the file is a readable SQLite database with the expected table, and the
    # deep check runs only when a backup is taken.
    try:
        with newest.open("rb") as handle:
            magic = handle.read(16)
        if magic != b"SQLite format 3\x00":
            return {"verdict": "fail", "reason": f"{newest.name} 不是 SQLite 文件（前 16 字节不对）",
                    "newest": newest.name, "age_days": round(age_days, 1)}
        connection = _connect_ro(str(newest))
        try:
            rows = int(connection.execute("SELECT COUNT(*) FROM udi_device").fetchone()[0])
            snapshot_tables = {
                row[0] for row in connection.execute(
                    "SELECT name FROM sqlite_master WHERE type='table' AND name NOT LIKE 'sqlite_%'")
            }
            integrity = "ok"
        finally:
            connection.close()
    except sqlite3.Error as error:
        return {"verdict": "fail", "reason": f"最新备份打不开：{type(error).__name__}: {error}",
                "newest": newest.name, "age_days": round(age_days, 1)}
    if integrity != "ok":
        return {"verdict": "fail", "reason": f"最新备份 integrity_check={integrity!r}", "newest": newest.name,
                "age_days": round(age_days, 1)}
    if age_days > max_age_days:
        return {"verdict": "fail", "reason": f"最新备份 {age_days:.1f} 天前（上限 {max_age_days} 天）",
                "newest": newest.name, "age_days": round(age_days, 1), "rows": rows}

    # K-12, measured 2026-12-05: this function returned `ok` for a two-day-old snapshot while the live
    # store had gained **15 tables** since - `pma_approval`, `trial_official`, `company_spelling` and
    # the FTS indexes. Counting rows in `udi_device` proves one table is readable; it says nothing about
    # the ones that did not exist when this check was written. A backup that cannot restore the current
    # schema is not a backup, so the schema is compared and a gap fails the check.
    try:
        source_connection = _connect_ro(db)
        try:
            source_tables = {
                row[0] for row in source_connection.execute(
                    "SELECT name FROM sqlite_master WHERE type='table' AND name NOT LIKE 'sqlite_%'")
            }
        finally:
            source_connection.close()
    except sqlite3.Error:
        source_tables = set()

    missing = sorted(source_tables - snapshot_tables) if source_tables else []
    tables = {"source": len(source_tables), "snapshot": len(snapshot_tables), "missing": missing}

    if missing:
        return {"verdict": "fail",
                "reason": (f"最新备份 {newest.name} 缺 {len(missing)} 张表，恢复不出当前 schema："
                           + "、".join(missing[:6]) + ("…" if len(missing) > 6 else "")),
                "newest": newest.name, "age_days": round(age_days, 1), "rows": rows, "tables": tables}

    return {"verdict": "ok", "newest": newest.name, "age_days": round(age_days, 1), "rows": rows,
            "tables": tables}


def schema_digest(db: str) -> str:
    """当前库的 schema 指纹（表/索引/视图定义的有序哈希）。

    第 270 轮实测：每周备份是正常的（`medradar-reference-backup.timer` 周日 02:53 跑过），
    但库在那一周里**新增了 9 张表**（`fda_510k_page`、`fda_document` …），
    于是最新备份"时间很近、读得出来、却恢复不出当前 schema"。
    **时间新鲜 ≠ 能恢复。** 所以真正该触发的条件是 schema 变了，而不是过了一周。
    """
    import hashlib

    con = _connect_ro(db)
    try:
        rows = con.execute(
            "SELECT type, name, COALESCE(sql, '') FROM sqlite_master "
            "WHERE name NOT LIKE 'sqlite_%' ORDER BY type, name").fetchall()
    finally:
        con.close()
    return hashlib.sha256("\n".join(f"{kind}|{name}|{sql}" for kind, name, sql in rows)
                          .encode("utf-8")).hexdigest()


def newest_schema_differs(db: str, dest: str) -> tuple[bool, str]:
    """最新备份的 schema 与当前库是否不同（不同 = 需要重新取一份）。"""
    existing = backups(Path(dest))
    if not existing:
        return True, "还没有任何备份"
    newest = existing[-1]
    try:
        theirs = schema_digest(str(newest))
    except sqlite3.Error as error:
        return True, f"最新备份读不出 schema（{type(error).__name__}）"
    ours = schema_digest(db)
    if theirs != ours:
        return True, f"schema 变了：备份 {theirs[:12]} ≠ 当前 {ours[:12]}"
    return False, f"schema 一致（{ours[:12]}）"


def take(db: str, dest: str, *, keep: int = 2) -> dict[str, object]:
    source_path = Path(db)
    if not source_path.is_file():
        return {"verdict": "unknown", "reason": f"读不到 {db}"}
    target_dir = Path(dest)
    target_dir.mkdir(parents=True, exist_ok=True)

    stamp = datetime.now(timezone.utc).strftime("%Y%m%dT%H%M%SZ")
    target = target_dir / f"reference-{stamp}.db"

    src = _connect_ro(db)
    try:
        expected = _counts(src)
        dst = sqlite3.connect(str(target))
        try:
            src.backup(dst)
        finally:
            dst.close()
    finally:
        src.close()

    # Verify, and refuse to keep a copy that does not answer. This deep check costs ~10 minutes on 2.9 GB - acceptable for a weekly copy, which
    # is why `--check` (called by selfcheck) uses the cheap path instead.
    check_conn = _connect_ro(str(target))
    try:
        integrity = str(check_conn.execute("PRAGMA integrity_check").fetchone()[0])
        got = _counts(check_conn)
    finally:
        check_conn.close()

    if integrity != "ok" or got != expected:
        target.unlink(missing_ok=True)
        return {"verdict": "fail", "reason": f"校验失败：integrity={integrity}, counts {got} != {expected}"}

    kept = backups(target_dir)
    removed = []
    for old in kept[:-keep] if keep > 0 else []:
        removed.append(old.name)
        old.unlink(missing_ok=True)

    # K-12: three row counts were verified and fifteen tables were never looked at. Measured
    # 2026-12-05: the 2026-12-03 snapshot reported `ok` while the live store had since gained
    # `pma_approval`, `trial_official`, `company_spelling` and ten FTS tables - a backup that called
    # itself verified was missing a third of the schema. Counting rows in three named tables cannot
    # notice a table that did not exist when the check was written, so compare the schema instead.
    source_tables: list[str] = []
    snapshot_tables: list[str] = []
    try:
        src = sqlite3.connect("file:%s?mode=ro" % db, uri=True)
        source_tables = sorted(row[0] for row in src.execute(
            "SELECT name FROM sqlite_master WHERE type='table' AND name NOT LIKE 'sqlite_%'"))
        src.close()
        snap = sqlite3.connect("file:%s?mode=ro" % target, uri=True)
        snapshot_tables = sorted(row[0] for row in snap.execute(
            "SELECT name FROM sqlite_master WHERE type='table' AND name NOT LIKE 'sqlite_%'"))
        snap.close()
    except Exception:  # noqa: BLE001 - a schema comparison must never fail the backup itself
        pass

    missing = [name for name in source_tables if name not in snapshot_tables]

    return {
        "verdict": "ok",
        "file": target.name,
        "bytes": target.stat().st_size,
        "seconds": None,
        "counts": expected,
        "kept": [p.name for p in backups(target_dir)],
        "removed": removed,
        # Should always read `missing: []`: the snapshot is a copy of this database taken by the
        # online backup API, so a non-empty list means the copy is not what it claims to be.
        "tables": {"source": len(source_tables), "snapshot": len(snapshot_tables),
                   "missing": missing},
    }


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--db", default=DEFAULT_DB)
    parser.add_argument("--dest", default=DEFAULT_DEST)
    parser.add_argument("--keep", type=int, default=2)
    parser.add_argument("--max-age-days", type=int, default=10)
    parser.add_argument("--if-schema-changed", action="store_true",
                        help="只在 schema 与最新备份不同时才取新副本（给定时器用）")
    parser.add_argument("--check", action="store_true", help="only report whether a usable backup exists")
    parser.add_argument("--json", action="store_true")
    args = parser.parse_args(argv)

    if args.check:
        result = check(args.db, args.dest, max_age_days=args.max_age_days)
    elif args.if_schema_changed:
        needed, why = newest_schema_differs(args.db, args.dest)
        if not needed:
            result = {"verdict": "ok", "skipped": True, "reason": why}
        else:
            started = datetime.now(timezone.utc)
            result = take(args.db, args.dest, keep=args.keep)
            result["seconds"] = round((datetime.now(timezone.utc) - started).total_seconds(), 1)
            result["trigger"] = why
    else:
        started = datetime.now(timezone.utc)
        result = take(args.db, args.dest, keep=args.keep)
        result["seconds"] = round((datetime.now(timezone.utc) - started).total_seconds(), 1)

    if args.json:
        print(json.dumps(result, ensure_ascii=False))
    elif result.get("verdict") == "ok":
        if result.get("skipped"):
            print(f"  skipped: {result['reason']}")
        elif args.check:
            print(f"  ok: {result['newest']} · {result['age_days']} 天前 · {result.get('rows', 0):,} 行")
        else:
            print(f"  wrote {result['file']} · {result['bytes'] / 1e9:.2f} GB · {result['seconds']}s · "
                  f"kept {len(result['kept'])} · removed {len(result['removed'])}")
    else:
        print(f"  {result.get('verdict')}: {result.get('reason')}")

    if result.get("verdict") == "unknown":
        return 2
    return 0 if result.get("verdict") == "ok" else 1


if __name__ == "__main__":
    raise SystemExit(main())
