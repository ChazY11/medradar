"""Rewrite event rows whose stored `event_id` no longer matches the schema's identity rule.

Why this exists
---------------
Round 171 fixed `Event.event_id`: identity is `type | date | identifying parties`, and the party list had only `acquirer`/`target`
(written for deals) while the lanes actually use `owner`, `supplier`, `buyer`, `manufacturer`, `subject`, `product`. Measured on the
live store before the fix:

    uspto_patents    400 observations -> 250 events   (150 collapsed onto one row per day)
    health_canada      3 observations ->   2 events   (same-day recalls collapsed)

**Rewrite, never delete-and-rescan.** The first version of this tool deleted stale rows and expected the lanes to re-insert them.
That is wrong for every windowed live source: `sec_edgar`, `hkex_news`, `openfda_*` and the news lanes only look back a few days, so
their older rows would be gone for good. The row's content is right; only its identity is wrong.

What it does
------------
* recomputes the id from the row's own fields;
* where the new id is free, `UPDATE intel_event SET event_id = ...`;
* where two rows collide on the new id, keeps the **earliest detected** one (that is when we first saw the event) and removes the
  others, reporting each removal;
* `--dry` prints the plan and changes nothing.

    python tools/ops/recompute_event_ids.py --db /srv/medradar/data/radar/radar.db --dry
    python tools/ops/recompute_event_ids.py --db /srv/medradar/data/radar/radar.db --apply
"""

from __future__ import annotations

import argparse
import json
import sqlite3
import sys
from collections import Counter, defaultdict
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[2]))

from medradar.intelligence.events.schema import Entity, Event, Evidence  # noqa: E402

COLUMNS = (
    "event_id, source_id, event_type, title, summary, entities_json, evidence_json, event_date,"
    " event_date_precision, source_published_at, first_detected_at, status, confidence, importance,"
    " discovery_phase, extra_json"
)


#: The same predicate the store enforces on write (R28). Imported rather than re-implemented: a rewrite tool with
#: its own idea of "consistent" would produce rows the store then refuses to update.
from medradar.intelligence.events.integrity import title_names_a_subject  # noqa: E402


def rebuild(row: dict) -> Event | None:
    try:
        entities = [Entity(**item) for item in json.loads(row.get("entities_json") or "[]")]
        evidence = [Evidence(**item) for item in json.loads(row.get("evidence_json") or "[]")
                    if isinstance(item, dict)]
        extra = json.loads(row.get("extra_json") or "{}")
    except (json.JSONDecodeError, TypeError, ValueError):
        return None
    try:
        return Event(
            event_type=row["event_type"],
            title=row.get("title") or "",
            summary=row.get("summary") or "",
            entities=entities,
            evidence=evidence,
            event_date=row.get("event_date") or None,
            event_date_precision=row.get("event_date_precision") or "unknown",
            source_published_at=row.get("source_published_at"),
            status=row.get("status") or "completed",
            confidence=float(row.get("confidence") or 0.5),
            importance=float(row.get("importance") or 0.3),
            discovery_phase=row.get("discovery_phase") or "backfill",
            extra=extra if isinstance(extra, dict) else {},
        )
    except (KeyError, TypeError, ValueError):
        return None


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(prog="recompute_event_ids")
    parser.add_argument("--db", default="/srv/medradar/data/radar/radar.db")
    parser.add_argument("--apply", action="store_true")
    args = parser.parse_args(argv)

    connection = sqlite3.connect(args.db, timeout=60)
    connection.row_factory = sqlite3.Row
    try:
        rows = [dict(row) for row in connection.execute(f"SELECT {COLUMNS} FROM intel_event")]
        unreadable = 0
        contradictory: list[str] = []
        plans: list[tuple[str, str]] = []          # (old_id, new_id)
        for row in rows:
            event = rebuild(row)
            if event is None:
                unreadable += 1
                continue
            # Measured 2026-12-11 (R27): 8 of 1,956 rows carry a title that names one company and entities that
            # name another. Rewriting such a row's id would make the contradiction permanent, because the id is
            # what company comparison, correlation and the recall baseline join on.
            if not title_names_a_subject(str(row.get("title") or ""), event.entities):
                contradictory.append(row["event_id"])
                continue
            if event.event_id != row["event_id"]:
                plans.append((row["event_id"], event.event_id))

        # 目标 id 已被占用 → 真的重复：保留最早发现的
        target_to_rows: dict[str, list[dict]] = defaultdict(list)
        excluded = set(contradictory)
        for row in rows:
            if row["event_id"] in excluded:
                continue
            event = rebuild(row)
            if event is not None:
                target_to_rows[event.event_id].append(row)

        collisions = []
        for new_id, group in target_to_rows.items():
            if len(group) > 1:
                group.sort(key=lambda r: str(r.get("first_detected_at") or ""))
                collisions.extend(row["event_id"] for row in group[1:])

        by_source = Counter(source_id for _, source_id in
                            ((old, next((r["source_id"] for r in rows if r["event_id"] == old), "?"))
                             for old, _ in plans))
        print(f"  事件 {len(rows)} 条 · 要改写身份 {len(plans)} 条 · 真重复要删 {len(collisions)} 条"
              f" · 读不出 {unreadable} 条 · 标题与实体矛盾（跳过）{len(contradictory)} 条")
        for event_id in contradictory[:10]:
            print(f"    ! {event_id[:18]} 标题没说到实体主体，改身份只会把矛盾固化；先修内容")
        for source, count in by_source.most_common(8):
            print(f"    {source:26s} {count}")

        if not args.apply:
            print("  dry：未改动任何行（加 --apply 才写）")
            return 0

        moved = 0
        # Round 624. **The order was wrong and it crashed the first `--apply` on the live ledger.**
        #
        # Measured 2026-12-10 on `/srv/medradar/data/radar/radar.db`: 2,000 rows, 66 to rewrite, 66 real
        # duplicates to drop — and the run died at the first `UPDATE` with
        # `UNIQUE constraint failed: intel_event.event_id`.
        #
        # The old loop rewrote first and deleted second. But a row that is *already correct* still occupies its
        # id, and a row queued for rewriting into that id hits the constraint. Deleting the real duplicates
        # first frees the ids the rewrites are moving into. Both loops stay inside one transaction, so a
        # failure still leaves the ledger untouched.
        removed = 0
        for old_id in collisions:
            connection.execute("DELETE FROM intel_event WHERE event_id = ?", (old_id,))
            removed += 1
        for old_id, new_id in plans:
            if old_id in collisions:
                continue
            connection.execute("UPDATE intel_event SET event_id = ? WHERE event_id = ?", (new_id, old_id))
            moved += 1
        connection.commit()
        print(f"  已改写 {moved} 条 · 删除真重复 {removed} 条")
        return 0
    finally:
        connection.close()


if __name__ == "__main__":
    sys.exit(main())
