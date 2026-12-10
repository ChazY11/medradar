"""What data this deployment holds, how big it is, and when each piece last changed.

Every page already prints the age of the thing it shows, but there was nowhere to see them together - so a dataset
that stopped updating was invisible unless you happened to open the page that reads it. This reports one row per
dataset: size, file count where it is a directory, last modification, and how long ago that was.

Read-only by construction: `stat` and a bounded directory walk. Nothing here opens a database or parses a file, so it
cannot be the reason a page is slow or a store is locked.
"""

from __future__ import annotations

import os
import time
from pathlib import Path
from typing import Any

#: A dataset older than this is flagged in the table. Two days covers a missed nightly plus one retry.
STALE_AFTER_SECONDS = 48 * 3600

#: Which suffix identifies a **document** rather than a companion file, for the two directory datasets. A
#: clearance is `510k_summary_KXXXXXX.json` plus a `.txt`, so counting files doubles it; `papers` stores a full
#: text plus per-paper sidecars. Datasets without an entry keep the plain file count.
#:
#: Round 657. Without this, `/ops` reported 「≥60,000 个文件（只数到这里）」 for a corpus of 48,536 clearances —
#: 97,072 files, past the 60,000 walk limit — and a reader takes that for the number of filings we hold.
_DOC_SUFFIXES: dict[str, tuple[str, ...]] = {
    "corpus510k": (".json",),
    "papers": (".pdf", ".txt"),
}

#: (key, label, kind, what it answers)
DATASETS: tuple[tuple[str, str, str, str, int], ...] = (
    ("reference", "设备注册表与全部关联表", "file", "UDI 设备、批文关联、MAUDE 索引、专利、试验", 168),
    ("corpus510k", "510(k) 批文语料", "dir", "已归档的批文正文，逐份可查", 720),
    ("papers", "论文全文语料", "dir", "已归档全文与每篇的边车文件", 24),
    ("map_snapshot", "科技地图快照", "file", "公司与主题的关系，页面直接读它", 24),
    ("bodyless_cache", "无正文记录缓存", "file", "知道存在但拿不到正文的那批，一天重扫一次", 24),
    ("tunnel_state", "公网地址记录", "file", "当前地址与变更历史", 1),
    # Added in round 25: both are produced by tools and were invisible here, so a stopped generator was undetectable.
    ("k510_lineage", "510(k) 血缘", "file", "每份批文声称的前代器械，夜间重建", 24),
    ("paper_abstracts", "论文摘要缓存", "file", "降级为摘要的那批，夜间每次补 40 条", 24),
)


def _default_root(key: str) -> str:
    return {
        "reference": os.environ.get("MEDRADAR_REFERENCE_DB") or "/srv/medradar/reference_slim.db",
        "corpus510k": os.environ.get("MEDRADAR_CORPUS_DIR") or "/srv/medradar/intel/corpus510k",
        "papers": os.environ.get("MEDRADAR_PAPERS") or "/srv/medradar/intel/papers",
        "map_snapshot": (os.environ.get("MEDRADAR_RADAR_DIR") or "/srv/medradar/data/radar")
                        + "/map_page.json",
        "bodyless_cache": (os.environ.get("MEDRADAR_RADAR_DIR") or "/srv/medradar/data/radar")
                          + "/bodyless.json",
        "tunnel_state": (os.environ.get("MEDRADAR_RADAR_DIR") or "/srv/medradar/data/radar")
                        + "/public_url_history.tsv",
        # Round 78: this key was in the list and had no path, so the inventory reported 「论文摘要缓存 0.0 MB 18 分钟前更新」
        # for a file that was 351 KB and freshly written. A row with no path is a row that should not be printed.
        "paper_abstracts": (os.environ.get("MEDRADAR_RADAR_DIR") or "/srv/medradar/data/radar")
                           + "/paper_abstracts.json",
    }.get(key, "")


def _walk(path: Path, *, limit: int, suffixes: tuple[str, ...] = ()) -> tuple[int, float]:
    """Count files and the newest mtime under a directory, without following symlinks.

    Round 657. **A file count is not a document count.** corpus510k holds one .json sidecar and one .txt per
    clearance, so 48,536 clearances are 97,072 files — past the 60,000 walk limit, which made the coverage page
    say 「≥60,000 个文件（只数到这里）」 for a corpus of 48,536. A reader takes that for the number of filings we
    hold. suffixes lets a caller count the documents instead of the files: an entry only counts when its name
    ends with one of them.
    """
    count = 0
    newest = 0.0
    try:
        stack = [path]
        while stack:
            current = stack.pop()
            with os.scandir(current) as entries:
                for entry in entries:
                    try:
                        if entry.is_dir(follow_symlinks=False):
                            stack.append(Path(entry.path))
                            continue
                    except OSError:
                        continue
                    if suffixes and not entry.name.endswith(suffixes):
                        continue
                    count += 1
                    try:
                        newest = max(newest, entry.stat(follow_symlinks=False).st_mtime)
                    except OSError:
                        continue
                    if count >= limit:
                        return count, newest
    except OSError:
        return count, newest
    return count, newest


def inventory(*, now: float | None = None, limit: int = 60000) -> list[dict[str, Any]]:
    """One row per dataset. A missing path is reported as missing, never as zero bytes."""
    stamp = time.time() if now is None else float(now)
    rows: list[dict[str, Any]] = []
    for key, label, kind, purpose, expected_hours in DATASETS:
        path = Path(_default_root(key))
        row: dict[str, Any] = {"key": key, "label": label, "purpose": purpose, "path": str(path),
                               "expected_hours": int(expected_hours),
                               "present": False, "bytes": None, "files": None, "files_capped": False,
                               "updated_at": None, "age_seconds": None, "stale": False, "error": ""}
        try:
            stat = path.stat()
        except OSError as error:
            row["error"] = str(error) or type(error).__name__
            rows.append(row)
            continue
        row["present"] = True
        if kind == "dir":
            # Round 657: count documents, not files, where the dataset stores one sidecar plus one text per
            # record. corpus510k without this reported 「≥60,000 个文件」 for 48,536 clearances.
            files, newest = _walk(path, limit=limit, suffixes=_DOC_SUFFIXES.get(key, ()))
            # The walk stops at `limit` so a huge directory cannot stall the page. Reporting the cap as the count
            # would be a number the data does not support: measured 2026-11-29, the 510(k) corpus showed exactly
            # "60,000 files" because that is where the walk stopped.
            row["files"] = files
            row["files_capped"] = files >= limit
            row["bytes"] = None
            row["updated_at"] = newest or None
            row["age_seconds"] = (stamp - newest) if newest else None
        else:
            row["bytes"] = stat.st_size
            row["files"] = None
            row["updated_at"] = stat.st_mtime
            row["age_seconds"] = stamp - stat.st_mtime
        age = row["age_seconds"]
        # Stale at twice its own expected cycle: one missed run is normal, two means a stopped generator. A single
        # global window was wrong in both directions (a static archive flagged, a nightly snapshot flagged too late).
        row["stale"] = bool(age is not None and age > max(int(expected_hours), 1) * 3600 * 2)
        rows.append(row)
    return rows


def summary(rows: list[dict[str, Any]]) -> dict[str, Any]:
    present = [row for row in rows if row["present"]]
    return {"total": len(rows), "present": len(present),
            "missing": len(rows) - len(present),
            "stale": sum(1 for row in present if row["stale"])}
