#!/usr/bin/env python3
"""Atomic rebuild pipeline for Scholar: build -> ID enrich -> metadata enrich -> links -> replace.

The old index is kept on failure; only a verified rebuilt file replaces it.
"""
from __future__ import annotations

import argparse
import json
import os
import shutil
import sqlite3
import subprocess
import sys
import time
from pathlib import Path

ROOT = Path(__file__).resolve().parents[2]
sys.path.insert(0, str(ROOT))
from medradar.radar.scholar import DEFAULT_INDEX, DEFAULT_PAPERS, DEFAULT_REFERENCE, build_index


def run(cmd: list[str]) -> None:
    print("$", " ".join(cmd), flush=True)
    proc = subprocess.run(cmd, cwd=str(ROOT), text=True, capture_output=True)
    if proc.returncode != 0:
        print(proc.stdout[-2000:]); print(proc.stderr[-2000:], file=sys.stderr)
        raise SystemExit(proc.returncode)
    print(proc.stdout.strip()[-1500:], flush=True)


def counts(db: Path) -> dict:
    con = sqlite3.connect("file:" + str(db) + "?mode=ro", uri=True)
    try:
        row = con.execute("SELECT COUNT(*), SUM(CASE WHEN COALESCE(title,'')<>'' THEN 1 ELSE 0 END), SUM(CASE WHEN COALESCE(abstract,'')<>'' THEN 1 ELSE 0 END), SUM(CASE WHEN COALESCE(pmcid,'')<>'' THEN 1 ELSE 0 END), SUM(CASE WHEN COALESCE(pmid,'')<>'' THEN 1 ELSE 0 END), SUM(CASE WHEN COALESCE(doi,'')<>'' THEN 1 ELSE 0 END) FROM scholar_paper").fetchone()
        return dict(zip(["total", "title", "abstract", "pmcid", "pmid", "doi"], [int(x or 0) for x in row]))
    finally:
        con.close()


def main() -> int:
    ap = argparse.ArgumentParser(description=__doc__)
    ap.add_argument("--reference", default=DEFAULT_REFERENCE)
    ap.add_argument("--papers-dir", default=DEFAULT_PAPERS)
    ap.add_argument("--out", default=DEFAULT_INDEX)
    ap.add_argument("--backup-dir", default="/srv/medradar/data/radar/backups/scholar")
    ap.add_argument("--keep-backups", type=int, default=2, help="keep newest N scholar-*.db backups (0=unlimited)")
    args = ap.parse_args()
    out = Path(args.out)
    work = out.with_name(out.name + ".build")
    if work.exists():
        work.unlink()
    py = sys.executable
    build_index(reference_db=args.reference, papers_dir=args.papers_dir, out_db=str(work))
    run([py, str(ROOT / "tools/ops/enrich_scholar_identifiers.py"), "--db", str(work)])
    run([py, str(ROOT / "tools/ops/enrich_scholar_missing_metadata.py"), "--db", str(work)])
    run([py, str(ROOT / "tools/ops/refresh_scholar_links.py"), "--scholar", str(work), "--reference", args.reference])
    before = counts(work)
    if before["total"] < 7000 or before["title"] < 7000:
        raise SystemExit(f"refusing replacement: unexpected counts {before}")
    out.parent.mkdir(parents=True, exist_ok=True)
    if out.exists():
        bdir = Path(args.backup_dir); bdir.mkdir(parents=True, exist_ok=True)
        stamp = time.strftime("%Y%m%dT%H%M%SZ", time.gmtime())
        shutil.copy2(out, bdir / f"scholar-{stamp}.db")
        if args.keep_backups > 0:
            olds = sorted(bdir.glob("scholar-*.db"), key=lambda p: p.stat().st_mtime, reverse=True)
            for old in olds[args.keep_backups:]:
                try:
                    old.unlink()
                except OSError:
                    pass
    os.replace(work, out)
    print(json.dumps({"status": "replaced", "out": str(out), "counts": before}, ensure_ascii=False))
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
