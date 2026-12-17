#!/usr/bin/env python3
"""Print a JSON quality summary of the latest research records (all / device / event).

Reuses the same quality_summary() that powers the /research page, so the CLI and the page
cannot disagree about section coverage. Read-only; no writes."""
from __future__ import annotations

import argparse
import json
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[2]))

from medradar.radar.research_pages import quality_summary  # noqa: E402


def build_report(radar_db: str) -> dict:
    return {name: quality_summary(radar_db, kind=kind)
            for name, kind in (("all", ""), ("device", "device"), ("event", "event"))}


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(prog="research_quality_report")
    parser.add_argument("--radar-db", default="/srv/medradar/data/radar/radar.db")
    parser.add_argument("--pretty", action="store_true")
    args = parser.parse_args(argv)
    report = build_report(args.radar_db)
    print(json.dumps(report, ensure_ascii=False, indent=2 if args.pretty else None))
    return 0


if __name__ == "__main__":
    sys.exit(main())
