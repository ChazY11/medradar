"""Migrate observations whose id the ledger would not derive, and remove the history orphaned by them.

Round 721. Read `tools/ops/version_row.py::canonical_observation_id` and
`medradar/radar/ledger.py::LedgerIdentityConflict` first: this file is the repair, those two are the reason.

## What was measured, on production `radar.db`, 2026-12-11

```
observation                   82,426      of which 1,357 carry a non-canonical id (1.6%)
  uspto_patents                  830      a writer hashed source|record_id|payload
  usaspending_procurement        304
  epo_publication_server         121
  cninfo_announcements            63
  mhra_alerts                     12 · news_mpo 10 · news_odt 10 · health_canada 3
  news_devicetalks 3 · news_medcity 1
observation_change           626,629      of which 542,605 reference no observation (86.6%)
observation_status_history    623,674      of which 542,605 reference no observation
observation_version            84,504      of which 500 reference no observation
```

All 542,605 orphan change rows and all 623,674 orphan status rows carry
`run_id = reclassify:radar-rules-2026.11.3`, and they are concentrated on **500** observation ids
(300 procurement + 200 patents). That is the shape of a loop, not a one-off: the reclassifier wrote history for the
canonical id, the observation kept its old id, the mapping it wrote was therefore invisible, and the next batch
picked the same 500 rows again. The count grew with the number of batches, not with the number of events.

## The schema fights back, and it is right to

Two rules make the naive repair impossible, both of them deliberate:

```
trg_obs_identity_immutable   BEFORE UPDATE OF observation_id, source, source_record_id, first_observed_at, …
                             RAISE(ABORT, 'observation identity and first_observed_at are immutable')
trg_change_no_delete / trg_version_no_delete / trg_status_no_delete / …
                             RAISE(ABORT, '… is append-only: DELETE rejected')
```

So this is not a cleanup: it rewrites an identity and deletes derived history. Both are decisions, not maintenance,
and `DECISIONS.md` carries the entry that authorises them ("2026-12-11 — A derived row written for an identity that
does not exist is deleted, once, with a copy"). The tool therefore:

* **refuses to run without `--allow-append-only-rewrite`**, and prints the triggers it will suspend;
* **suspends the guards inside the transaction and reinstates them in the same transaction**, so a crash leaves
  either the whole repair or none of it - never a database with the guards missing;
* **deletes only rows that have no parent observation**, never a row whose observation exists.

The 1,357 observations keep their `first_observed_at`, their versions and their payloads: what changes is the id,
which was never theirs to choose.

Default is a dry run: it prints the same measurements and changes nothing.

    python tools/ops/repair_observation_ids.py --db /srv/medradar/data/radar/radar.db          # report
    python tools/ops/repair_observation_ids.py --db /srv/medradar/data/radar/radar.db --apply  # repair

**Take a copy first** — `cp radar.db radar.db.before-repair-$(date +%Y%m%dT%H%M%S)` — because step 1 deletes rows
and step 2 rewrites primary keys. The tool refuses `--apply` unless `--i-have-a-backup` is also given, which is a
speed bump and not a substitute for the copy.
"""

from __future__ import annotations

import argparse
import hashlib
import sqlite3
import sys
from pathlib import Path

#: Every table whose rows are keyed by the observation they describe. `observation` is the parent and is handled
#: separately. Measured from `sqlite_master` on the production database, not from memory: 12 tables mention the
#: column, and a table that is missed here is a row that keeps pointing at an id nothing else has.
CHILD_TABLES = (
    "observation_version",
    "observation_change",
    "observation_status_history",
    "observation_mapping",
    "observation_identifier",
    "observation_facet",
    "ai_candidate",
    "processing_queue",
    "graph_materialization",
    "observation_admission",
    "admission_current",
    "admission_workqueue",
)


def canonical(source: str, record_id: str) -> str:
    """The ledger's identity, spelled out here so the repair does not import the package it repairs."""
    return hashlib.sha256(f"{source}|{record_id}".encode("utf-8")).hexdigest()[:32]


def _tables(con: sqlite3.Connection) -> list[str]:
    names = {row[0] for row in con.execute("SELECT name FROM sqlite_master WHERE type='table'")}
    return [t for t in CHILD_TABLES if t in names]


def _guards(con: sqlite3.Connection) -> list[tuple[str, str]]:
    """Every trigger whose name says it protects identity or append-only history: (name, create SQL)."""
    rows = con.execute(
        "SELECT name, sql FROM sqlite_master WHERE type='trigger' AND sql IS NOT NULL"
        " AND (name LIKE '%no_delete%' OR name LIKE '%no_update%' OR name LIKE '%identity_immutable%')"
    ).fetchall()
    return [(name, sql) for name, sql in rows]


def measure(con: sqlite3.Connection) -> dict:
    children = _tables(con)
    mismatched: dict[str, int] = {}
    for oid, src, srid in con.execute("SELECT observation_id, source, source_record_id FROM observation"):
        if canonical(src, srid) != oid:
            mismatched[src] = mismatched.get(src, 0) + 1
    orphans = {}
    for table in children:
        orphans[table] = int(con.execute(
            f"SELECT count(*) FROM {table} c WHERE NOT EXISTS"
            f" (SELECT 1 FROM observation o WHERE o.observation_id = c.observation_id)"
        ).fetchone()[0])
    orphan_parents = {}
    for table in children:
        for oid, n in con.execute(
            f"SELECT c.observation_id, count(*) FROM {table} c WHERE NOT EXISTS"
            f" (SELECT 1 FROM observation o WHERE o.observation_id = c.observation_id)"
            f" GROUP BY c.observation_id ORDER BY 2 DESC LIMIT 1000"
        ):
            orphan_parents[oid] = orphan_parents.get(oid, 0) + n
    return {
        "observations": int(con.execute("SELECT count(*) FROM observation").fetchone()[0]),
        "mismatched": mismatched,
        "mismatched_total": sum(mismatched.values()),
        "orphans": orphans,
        "orphans_total": sum(orphans.values()),
        "orphan_parents": len(orphan_parents),
        "orphan_parent_rows": orphan_parents,
    }


def report(measured: dict) -> None:
    print(f"observations                     {measured['observations']:>10,}")
    print(f"  with a non-canonical id        {measured['mismatched_total']:>10,}")
    for source, count in sorted(measured["mismatched"].items(), key=lambda kv: -kv[1]):
        print(f"    {source:<28s}{count:>10,}")
    print(f"orphan child rows                {measured['orphans_total']:>10,}")
    for table, count in sorted(measured["orphans"].items(), key=lambda kv: -kv[1]):
        if count:
            print(f"    {table:<28s}{count:>10,}")
    print(f"distinct orphan parents          {measured['orphan_parents']:>10,}")


def repair(con: sqlite3.Connection, measured: dict) -> dict:
    """Delete orphaned history, then move mis-keyed observations to their canonical id. One transaction.

    The append-only and identity triggers are suspended for exactly the statements that need it and reinstated
    before the commit, so the guards are never absent from a committed database state.
    """
    children = _tables(con)
    guards = _guards(con)
    deleted = {}
    moved = {"observations": 0, "children": 0}
    con.execute("BEGIN IMMEDIATE")
    try:
        for name, _sql in guards:
            con.execute(f"DROP TRIGGER {name}")
        for table in children:
            cursor = con.execute(
                f"DELETE FROM {table} WHERE NOT EXISTS"
                f" (SELECT 1 FROM observation o WHERE o.observation_id = {table}.observation_id)"
            )
            deleted[table] = cursor.rowcount
        # After the delete, an orphan parent id can only collide with a canonical id we are about to create if the
        # delete missed a table. Say so rather than overwrite.
        for oid, src, srid in con.execute(
            "SELECT observation_id, source, source_record_id FROM observation"
        ).fetchall():
            want = canonical(src, srid)
            if want == oid:
                continue
            if con.execute("SELECT 1 FROM observation WHERE observation_id = ?", (want,)).fetchone():
                raise SystemExit(
                    f"refusing: {src}/{srid} would move to {want}, which already exists. "
                    f"Investigate before repairing; nothing was changed."
                )
            con.execute("UPDATE observation SET observation_id = ? WHERE observation_id = ?", (want, oid))
            moved["observations"] += 1
            for table in children:
                cursor = con.execute(
                    f"UPDATE {table} SET observation_id = ? WHERE observation_id = ?", (want, oid)
                )
                moved["children"] += cursor.rowcount
        for _name, sql in guards:
            con.execute(sql)
        con.commit()
    except Exception:
        con.rollback()
        raise
    return {"deleted": deleted, "moved": moved, "guards": [name for name, _ in guards]}


def verify(con: sqlite3.Connection) -> dict:
    after = measure(con)
    ok = after["mismatched_total"] == 0 and after["orphans_total"] == 0
    return {"ok": ok, "after": after}


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(prog="repair_observation_ids")
    parser.add_argument("--db", default="/srv/medradar/data/radar/radar.db")
    parser.add_argument("--apply", action="store_true", help="write the repair (default: report only)")
    parser.add_argument("--i-have-a-backup", action="store_true",
                        help="required with --apply: this deletes rows and rewrites primary keys")
    parser.add_argument("--allow-append-only-rewrite", action="store_true",
                        help="required with --apply: the schema's own append-only and identity guards reject this"
                             " repair, and suspending them is a decision recorded in DECISIONS.md")
    parser.add_argument("--vacuum", action="store_true", help="reclaim the freed pages after a repair")
    args = parser.parse_args(argv)

    path = Path(args.db)
    if not path.exists():
        print(f"no database at {path}", file=sys.stderr)
        return 2
    if args.apply and not args.i_have_a_backup:
        print("--apply deletes rows and rewrites primary keys; pass --i-have-a-backup once the copy exists",
              file=sys.stderr)
        return 2
    if args.apply and not args.allow_append_only_rewrite:
        print("--apply needs --allow-append-only-rewrite: this repair suspends the schema's append-only and"
              " identity guards for one transaction. Run without --apply to see exactly what it would change.",
              file=sys.stderr)
        return 2

    con = sqlite3.connect(str(path), timeout=120, isolation_level=None)
    try:
        before = measure(con)
        report(before)
        guards = _guards(con)
        print(f"guards that reject a repair   {len(guards):>10,}")
        for name, _sql in guards:
            print(f"    {name}")
        if not args.apply:
            print("\ndry run: nothing changed."
                  " Re-run with --apply --i-have-a-backup --allow-append-only-rewrite to repair.")
            return 0
        if before["mismatched_total"] == 0 and before["orphans_total"] == 0:
            print("\nnothing to repair.")
            return 0

        result = repair(con, before)
        print("\nrepair applied")
        for table, count in sorted(result["deleted"].items(), key=lambda kv: -kv[1]):
            if count:
                print(f"  deleted orphans in {table:<26s}{count:>10,}")
        print(f"  moved observations             {result['moved']['observations']:>10,}")
        print(f"  moved child rows               {result['moved']['children']:>10,}")
        reinstated = {name for name, _ in _guards(con)}
        missing = [name for name in result["guards"] if name not in reinstated]
        print(f"  guards reinstated              {len(reinstated):>10,}"
              + (f"  MISSING: {missing}" if missing else ""))

        checked = verify(con)
        print("\nafter")
        report(checked["after"])
        if args.vacuum:
            con.execute("VACUUM")
            print("vacuumed")
        if not checked["ok"]:
            print("\nVERIFY FAILED: the repair left the ledger inconsistent. Nothing else was changed.",
                  file=sys.stderr)
            return 1
        print("\nOK: 0 non-canonical ids, 0 orphan child rows.")
        return 0
    finally:
        con.close()


if __name__ == "__main__":
    sys.exit(main())
