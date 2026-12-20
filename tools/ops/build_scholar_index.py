#!/usr/bin/env python3
"""Build the MedRadar Scholar local paper index (SQLite FTS5)."""
from __future__ import annotations

import argparse
import json
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[2]))
from medradar.radar.scholar import DEFAULT_INDEX, DEFAULT_PAPERS, DEFAULT_REFERENCE, build_index


def main() -> int:
    ap = argparse.ArgumentParser(description=__doc__)
    ap.add_argument("--reference", default=DEFAULT_REFERENCE)
    ap.add_argument("--papers-dir", default=DEFAULT_PAPERS)
    ap.add_argument("--out", default=DEFAULT_INDEX)
    args = ap.parse_args()
    stats = build_index(reference_db=args.reference, papers_dir=args.papers_dir, out_db=args.out)
    print(json.dumps(stats, ensure_ascii=False, indent=2))
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
