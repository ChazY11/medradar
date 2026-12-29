#!/usr/bin/env python3
"""Plan or apply safe canonical duplicate merges. Dry-run is the default.

Phase III audit 009: automatic merge is limited to groups with one source_id
and one normalised title. Cross-source/different-title groups are printed for
manual review and left untouched. --apply requires --backup PATH (must not exist).
"""
import argparse, json, sqlite3, sys
from pathlib import Path
sys.path.insert(0, str(Path(__file__).resolve().parents[2]))
from medradar.intelligence.events.dedupe import apply_plan, plan

def main() -> int:
    ap = argparse.ArgumentParser()
    ap.add_argument("--store", required=True, help="SQLite radar database path")
    ap.add_argument("--apply", action="store_true", help="write changes (default: read-only plan)")
    ap.add_argument("--backup", help="new backup file path; required with --apply")
    ap.add_argument("--decisions", help="JSON mapping canonical_key -> chosen survivor event_id for manually reviewed ambiguous groups")
    args = ap.parse_args()
    if args.apply and not args.backup:
        ap.error("--apply requires --backup NEW_PATH")
    if args.backup and not args.apply:
        ap.error("--backup requires --apply")
    con = sqlite3.connect(("file:" + str(Path(args.store).resolve()) + "?mode=ro") if not args.apply else args.store)
    con.row_factory = sqlite3.Row
    decisions = {}
    if args.decisions:
        raw = json.loads(Path(args.decisions).read_text(encoding="utf-8"))
        decisions = {str(k): str(v) for k, v in (raw.get("resolutions", raw) if isinstance(raw, dict) else {}).items()}
    p = plan(con, manual_resolutions=decisions)
    out = {k:v for k,v in p.items() if k not in ("_safe", "_resolved")}
    if args.apply:
        out["applied"] = apply_plan(con, plan_data=p, backup_path=args.backup)
    con.close()
    print(json.dumps(out, ensure_ascii=False, indent=2))
    return 0

if __name__ == "__main__":
    raise SystemExit(main())
