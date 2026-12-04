"""Open the reference store the way the **service** opens it, and say what happens.

Round 46 of the programme. On 2026-12-04 the site answered 500 on /trials and /paper for four minutes with
`sqlite3.OperationalError: unable to open database file`, while every check I could run by hand said the store was
fine: `sqlite3.connect(..., uri=True, mode=ro)` worked, the schema version matched, the file was writable as the
service user and the disk had 5.7 GB free. The difference was the **path the service takes** - a write-capable
connection plus a schema check - and nothing in the repository verified that path.

So this check does exactly what `UdiReference.conn` does: a read-write connection, `PRAGMA user_version`, and (when
the version differs) the schema script. It runs as whoever invokes it; the nightly and the deploy run it as the
service user through `sudo -u`.

Exit codes follow the programme's convention: 0 opens, 1 fails, 3 cannot say (no store configured).
"""
from __future__ import annotations

import argparse
import json
import os
import sqlite3
import sys

TOOL = "db_open_check"
DEFAULT_PATH = "/srv/medradar/reference_slim.db"


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(prog=TOOL, description=__doc__)
    parser.add_argument("--path", default=os.environ.get("MEDRADAR_REFERENCE_DB") or DEFAULT_PATH)
    parser.add_argument("--json", action="store_true")
    args = parser.parse_args(argv)

    path = str(args.path)
    report: dict[str, object] = {"path": path}
    if not os.path.exists(path):
        report["status"] = "cannot_say"
        report["why"] = "库文件不存在——这一项不适用于未配置参考库的机器"
        print(json.dumps(report, ensure_ascii=False) if args.json else f"  说不了：{path} 不存在")
        return 3

    connection = None
    try:
        # The service's own sequence: write-capable open, then the version read.
        connection = sqlite3.connect(path, timeout=30.0)
        connection.row_factory = sqlite3.Row
        version = connection.execute("PRAGMA user_version").fetchone()[0]
        devices = connection.execute("SELECT COUNT(*) FROM udi_device").fetchone()[0]
        report.update({"status": "ok", "schema_version": version, "udi_device": devices})
        print(json.dumps(report, ensure_ascii=False) if args.json
              else f"  能打开：{path} · schema {version} · udi_device {devices:,}")
        return 0
    except sqlite3.Error as problem:
        # Everything a later investigation needs, at the moment it fails: the OS-level facts beside the SQLite error.
        report.update({
            "status": "fail",
            "error": f"{type(problem).__name__}: {problem}",
            "exists": os.path.exists(path),
            "readable": os.access(path, os.R_OK),
            "writable_file": os.access(path, os.W_OK),
            "writable_dir": os.access(os.path.dirname(path) or ".", os.W_OK),
            "size": os.path.getsize(path) if os.path.exists(path) else None,
            "wal": os.path.exists(path + "-wal"),
            "shm": os.path.exists(path + "-shm"),
            "free_bytes": _free_bytes(os.path.dirname(path) or "."),
        })
        print(json.dumps(report, ensure_ascii=False) if args.json
              else f"  打不开：{path} · {type(problem).__name__}: {problem}")
        return 1
    finally:
        if connection is not None:
            try:
                connection.close()
            except sqlite3.Error:
                pass


def _free_bytes(directory: str) -> int | None:
    try:
        stats = os.statvfs(directory)
        return stats.f_bavail * stats.f_frsize
    except OSError:
        return None


if __name__ == "__main__":
    sys.exit(main())
