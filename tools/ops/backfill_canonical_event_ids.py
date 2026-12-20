#!/usr/bin/env python3
"""Backfill intel_event.canonical_event_id from extra_json (idempotent; never deletes rows)."""
import argparse, json, sqlite3, sys
from pathlib import Path
sys.path.insert(0, str(Path(__file__).resolve().parents[2]))
from medradar.intelligence.events.schema import canonical_event_id

def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--store", default="/srv/medradar/data/radar/radar.db")
    args = ap.parse_args()
    con = sqlite3.connect(args.store, timeout=30)
    con.row_factory = sqlite3.Row
    cols = {r[1] for r in con.execute('pragma table_info(intel_event)')}
    if 'canonical_event_id' not in cols:
        con.execute('ALTER TABLE intel_event ADD COLUMN canonical_event_id TEXT')
        con.commit()
    updated = 0; groups = {}
    for row in con.execute("SELECT event_id, extra_json, canonical_event_id FROM intel_event"):
        try: extra = json.loads(row["extra_json"] or "{}")
        except Exception: extra = {}
        cid = canonical_event_id(extra)
        if cid and cid != row["canonical_event_id"]:
            con.execute("UPDATE intel_event SET canonical_event_id=? WHERE event_id=?", (cid, row["event_id"])); updated += 1
        if cid: groups.setdefault(cid, []).append(row["event_id"])
    con.commit()
    dup = {k: v for k, v in groups.items() if len(v) > 1}
    print(json.dumps({"updated": updated, "canonical_groups": len(groups), "duplicate_groups": len(dup), "duplicate_events": sum(len(v)-1 for v in dup.values())}, ensure_ascii=False))

if __name__ == "__main__":
    main()
