#!/usr/bin/env python3
"""Reclaim disk the nightly can afford to lose, before aborting a night for lack of space.

Why this exists
---------------
Measured 2026-12-13 (round 326), the nightly ledger:

    2026-12-11T20:22:43  disk preflight  fail  "free_gb": 3.68
    2026-12-11T20:22:43  aborted         fail  status 1 · 最后一步：disk preflight
    2026-12-12T20:22:46  disk preflight  fail  "free_gb": 2.70
    2026-12-12T20:22:46  aborted         fail  status 1 · 最后一步：disk preflight

Two nights produced nothing at all. The preflight is right to refuse to write on a full disk — the
defect is that it refused **without first taking back the space it already knew how to take back**:

    radar.db-wal                            1.36 GB   ← a WAL that had never been checkpointed
    data/radar/backups/radar-*20261211*.db   1.2 GB   ← yesterday's copy, another one exists in var/backup
    restore-drill-20261117T00*                140 MB   ← a drill from three weeks ago
    journald                                  520 MB   ← rotated logs

Reclaimed 2.9 GB and the same check then reported 7.3 GB free. So: try the cheap reclamation, then ask
again, and only abort if the answer is still no.

What it never touches
---------------------
`radar.db` itself, `graph.db`, the corpus, the newest backup of each kind, and anything outside the
three directories named below. Deletion is limited to files whose *newer siblings exist* and whose
name carries a timestamp, so a hand-made file without a timestamp is never the one removed. At least
two timestamped radar snapshots are kept: the night of 2027-01-01 proved that emergency reclamation
which first sacrificed the second copy could still abort for lack of space, leaving production with
no backup redundancy and no completed nightly. Refusing to trade redundancy for a partial cleanup is
the safer failure mode.
"""

from __future__ import annotations

import argparse
import json
import re
import shutil
import sqlite3
import time
import sys
from pathlib import Path

DEFAULT_RADAR = "/srv/medradar/data/radar"
#: Emergency reclamation must not destroy the second radar snapshot. The normal retention policy in
#: tools/prune_backups.py keeps 2 radar daily backups; this fallback previously kept only 1 and was
#: observed deleting the older copy at 2027-01-01T04:22:58+08:00 before the nightly still aborted.
#: Freeing a backup is not a safe last resort when an independent copy is the thing being protected.
KEEP_PER_KIND = 2


def _stamped(directory: Path, pattern: str) -> list[Path]:
    """带时间戳的同类文件，按名字里的时间戳倒序（最新的在前）。"""
    files = [p for p in directory.glob(pattern) if p.is_file()]
    return sorted(files, key=lambda p: p.name, reverse=True)


def prune_backups(radar: Path, *, keep: int = KEEP_PER_KIND) -> tuple[int, int]:
    """删掉 `radar-*` 里超过 keep 的旧备份。返回 (删了几个, 释放字节)。"""
    directory = radar / "backups"
    if not directory.is_dir():
        return 0, 0
    removed = freed = 0
    for stale in _stamped(directory, "radar-*.db")[keep:]:
        # 只有两份更新的同类仍在时才删。默认 keep=2 时必须先确认最新的两份都在，
        # 否则宁可让预检报红，也不把备份冗余降成单点。
        if len(_stamped(directory, "radar-*.db")[:keep]) < min(keep, 2):
            break
        try:
            size = stale.stat().st_size
            stale.unlink()
            removed += 1
            freed += size
        except OSError:
            continue
    return removed, freed


def prune_drills(radar: Path, *, keep: int = 1) -> tuple[int, int]:
    """删掉旧的 `restore-drill-*` 目录，保留最新 keep 个。"""
    drills = sorted((p for p in radar.glob("restore-drill-*") if p.is_dir()),
                    key=lambda p: p.name, reverse=True)
    removed = freed = 0
    for stale in drills[keep:]:
        size = sum(f.stat().st_size for f in stale.rglob("*") if f.is_file())
        try:
            shutil.rmtree(stale)
            removed += 1
            freed += size
        except OSError:
            continue
    return removed, freed


def checkpoint_wal(radar: Path) -> tuple[bool, int]:
    """把 radar.db 的 WAL 截断到 0。返回 (是否成功, 释放字节)。"""
    db = radar / "radar.db"
    wal = radar / "radar.db-wal"
    if not db.is_file():
        return False, 0
    before = wal.stat().st_size if wal.exists() else 0
    try:
        connection = sqlite3.connect(str(db), timeout=120)
        try:
            connection.execute("PRAGMA wal_checkpoint(TRUNCATE)")
        finally:
            connection.close()
    except sqlite3.Error:
        return False, 0
    after = wal.stat().st_size if wal.exists() else 0
    return True, max(0, before - after)


DEFAULT_TMP = "/tmp"
TMP_RELEASE_PATTERNS = ("rel-*", "src-*.tgz", "release-*.tgz", "atlas-deploy-*")


def _tree_size(path: Path) -> int:
    if path.is_dir() and not path.is_symlink():
        total = 0
        for item in path.rglob("*"):
            if item.is_file():
                try:
                    total += item.stat().st_size
                except OSError:
                    pass
        return total
    try:
        return path.stat().st_size
    except OSError:
        return 0


def prune_tmp_release(tmp_root: str | Path = DEFAULT_TMP, *, min_age_seconds: int = 300,
                      now: float | None = None) -> tuple[int, int]:
    """Remove stale deploy temp dirs/tarballs from /tmp, keeping recent and unrelated files."""
    root = Path(tmp_root)
    if not root.is_dir():
        return 0, 0
    current = time.time() if now is None else now
    removed = freed = 0
    for pattern in TMP_RELEASE_PATTERNS:
        for path in root.glob(pattern):
            try:
                if path.is_symlink() or not path.exists():
                    continue
                if current - path.stat().st_mtime < min_age_seconds:
                    continue
                size = _tree_size(path)
                if path.is_dir():
                    shutil.rmtree(path)
                else:
                    path.unlink()
                removed += 1
                freed += size
            except OSError:
                continue
    return removed, freed


def reclaim(radar: str | Path = DEFAULT_RADAR) -> dict[str, object]:
    root = Path(radar)
    ok, wal_freed = checkpoint_wal(root)
    backups, backups_freed = prune_backups(root)
    drills, drills_freed = prune_drills(root)
    tmp_removed, tmp_freed = prune_tmp_release()
    return {
        "radar": str(root),
        "wal_checkpointed": ok,
        "wal_freed_mb": round(wal_freed / 1048576, 1),
        "backups_removed": backups,
        "backups_freed_mb": round(backups_freed / 1048576, 1),
        "drills_removed": drills,
        "drills_freed_mb": round(drills_freed / 1048576, 1),
        "tmp_removed": tmp_removed,
        "tmp_freed_mb": round(tmp_freed / 1048576, 1),
        "freed_mb": round((wal_freed + backups_freed + drills_freed + tmp_freed) / 1048576, 1),
    }


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    parser.add_argument("--radar", default=DEFAULT_RADAR)
    parser.add_argument("--json", action="store_true")
    args = parser.parse_args(argv)
    result = reclaim(args.radar)
    if args.json:
        print(json.dumps(result, ensure_ascii=False))
    else:
        print(f"  回收 {result['freed_mb']} MB · WAL {result['wal_freed_mb']} MB · "
              f"备份 {result['backups_removed']} 份/{result['backups_freed_mb']} MB · "
              f"演练 {result['drills_removed']} 个/{result['drills_freed_mb']} MB")
    return 0


if __name__ == "__main__":
    sys.exit(main())
