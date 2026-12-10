"""Count graph assertions that cite an observation the ledger does not have. **Read-only, on purpose.**

Round 723. The graph in `graph.db` is a projection of the ledger: every assertion is derived from one observation
version. When an observation's identity changes, the assertions already recorded keep naming the old id.

**They cannot be deleted.** The store protects its own history:

```
nodes_no_delete / edges_no_delete / nodes_no_update   'TKG history is append-only: … rejected'
idempotency_no_resubmit                               'idempotency key already recorded'
```

Measured on production 2026-12-11, after round 721 moved 1,357 observations onto their canonical id:

```
nodes  2,400 assertions whose attrs.observation_id is not in observation
edges    204
```

The first version of this file tried to delete them and was rejected by `nodes_no_delete` — correctly: an
append-only store that lets a maintenance script erase history is not append-only. So the fix went where it belongs
(`graph.py` now keys evidence by `observation_id:version_id`, so a re-keyed record becomes a new assertion instead
of a permanent conflict), and this tool exists to keep the residue visible instead of pretending it is gone.

    python tools/ops/audit_graph_observation_refs.py            # human table, exit 1 if any stale reference
    python tools/ops/audit_graph_observation_refs.py --json     # machine readable

**The number is not a defect count.** A stale assertion is a true statement about what the projection believed before
the id changed. What it must never do is be counted as current evidence, so the reading is: *how many assertions on
this store name a record the ledger does not have, and is the number growing?* Growing means something is moving ids
again and the cause is upstream.
"""

from __future__ import annotations

import argparse
import json
import sqlite3
import sys
from pathlib import Path


def audit(graph_path: Path, radar_path: Path) -> dict:
    radar = sqlite3.connect(f"file:{radar_path}?mode=ro", uri=True, timeout=60)
    try:
        live = {row[0] for row in radar.execute("SELECT observation_id FROM observation")}
    finally:
        radar.close()

    graph = sqlite3.connect(f"file:{graph_path}?mode=ro", uri=True, timeout=60)
    try:
        report: dict[str, object] = {"live_observations": len(live), "tables": {}}
        stale_ids: set[str] = set()
        for table in ("nodes", "edges"):
            total = stale = 0
            for attrs, in graph.execute(f"SELECT attrs FROM {table}"):
                total += 1
                try:
                    payload = json.loads(attrs or "{}")
                except (TypeError, ValueError):
                    continue
                observation_id = payload.get("observation_id")
                if observation_id and observation_id not in live:
                    stale += 1
                    stale_ids.add(observation_id)
            report["tables"][table] = {"total": total, "stale": stale}
        report["stale_observations"] = len(stale_ids)
        report["stale_total"] = sum(entry["stale"] for entry in report["tables"].values())
        return report
    finally:
        graph.close()


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(prog="audit_graph_observation_refs")
    parser.add_argument("--graph", default="/srv/medradar/data/radar/graph.db")
    parser.add_argument("--radar", default="/srv/medradar/data/radar/radar.db")
    parser.add_argument("--json", action="store_true")
    args = parser.parse_args(argv)

    if not Path(args.graph).exists() or not Path(args.radar).exists():
        print("both databases must exist", file=sys.stderr)
        return 2

    report = audit(Path(args.graph), Path(args.radar))
    if args.json:
        print(json.dumps(report, indent=2, sort_keys=True))
    else:
        print(f"ledger observations            {report['live_observations']:>10,}")
        for table, entry in report["tables"].items():
            print(f"{table:<8s} assertions          {entry['total']:>10,}   stale {entry['stale']:>8,}")
        print(f"distinct stale observation ids {report['stale_observations']:>10,}")
        print(f"total stale assertions         {report['stale_total']:>10,}")
    return 1 if report["stale_total"] else 0


if __name__ == "__main__":
    sys.exit(main())
