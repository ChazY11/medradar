#!/usr/bin/env python3
"""Per-source, per-scope progress - because one source runs several scopes and only some of them ingest.

R114 found `openfda_recall` 「healthy」 while four days of recalls were missing. The evidence was not in
`source_state` (whose single `last_checked_at` was fresh) but in `sync_checkpoint`: the **window** scope stopped on
2026-12-08 while a cheap probe kept refreshing the shared timestamp.

**一个来源有多个 scope，进度必须按 scope 读。** 只看 `source_state` 的一个时间戳，会把「探针还在跑」读成「数据还在进来」。

用法：
    python tools/ops/source_scope_progress.py --source openfda_recall
    python tools/ops/source_scope_progress.py --source openfda_recall --source pubmed --json
"""
from __future__ import annotations

import argparse
import json
import sqlite3
import sys
from datetime import datetime, timezone

DEFAULT_RADAR = "/srv/medradar/data/radar/radar.db"


def _parse(text: str | None) -> datetime | None:
    if not text:
        return None
    try:
        return datetime.fromisoformat(str(text).replace("Z", "+00:00"))
    except ValueError:
        return None


def scopes(radar: str, source: str, *, now: datetime | None = None) -> list[dict]:
    """Last checkpoint per scope, with the age and the record count of that run."""
    moment = now or datetime.now(timezone.utc)
    connection = sqlite3.connect(f"file:{radar}?mode=ro", uri=True, timeout=30)
    connection.row_factory = sqlite3.Row
    try:
        rows = connection.execute(
            "SELECT scope_id, max(saved_at) AS last_saved FROM sync_checkpoint"
            " WHERE source = ? GROUP BY scope_id ORDER BY last_saved DESC", (source,)).fetchall()
        out = []
        for row in rows:
            detail = connection.execute(
                "SELECT records_seen, run_id FROM sync_checkpoint"
                " WHERE source = ? AND scope_id = ? ORDER BY saved_at DESC LIMIT 1",
                (source, row["scope_id"])).fetchone()
            saved = _parse(row["last_saved"])
            age = ((moment - saved).total_seconds() / 3600) if saved else None
            out.append({"scope": str(row["scope_id"]),
                        "last_saved": str(row["last_saved"])[:19],
                        "age_hours": (round(age, 1) if age is not None else None),
                        "records_seen": int((detail or {})["records_seen"] or 0),
                        "run_id": str((detail or {})["run_id"] or "")})
        return out
    finally:
        connection.close()


def state(radar: str, source: str) -> dict:
    connection = sqlite3.connect(f"file:{radar}?mode=ro", uri=True, timeout=30)
    connection.row_factory = sqlite3.Row
    try:
        row = connection.execute(
            "SELECT last_checked_at, last_success_check_at, watermark, observations_total,"
            " cadence_hours FROM source_state WHERE source_id = ?", (source,)).fetchone()
        return dict(row) if row else {}
    finally:
        connection.close()


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    parser.add_argument("--radar", default=DEFAULT_RADAR)
    parser.add_argument("--source", action="append", required=True)
    parser.add_argument("--json", action="store_true")
    args = parser.parse_args(argv)

    data = {}
    for source in args.source:
        data[source] = {"state": state(args.radar, source), "scopes": scopes(args.radar, source)}
    if args.json:
        print(json.dumps(data, ensure_ascii=False, indent=2, default=str))
        return 0
    for source, payload in data.items():
        slot = payload["state"]
        print(f"{source} · cadence {slot.get('cadence_hours')}h · "
              f"last_checked {str(slot.get('last_checked_at'))[:19]} · "
              f"watermark {slot.get('watermark')} · observations {slot.get('observations_total')}")
        for scope in payload["scopes"]:
            print(f"    {scope['scope']:<16} 最后 {scope['last_saved']}（{scope['age_hours']}h 前）"
                  f" · 该次 {scope['records_seen']} 条")
        ingest = [scope for scope in payload["scopes"]
                  if scope["scope"] == "window" and scope["records_seen"] > 0]
        if ingest:
            newest = max(scope["age_hours"] or 0 for scope in ingest)
            print(f"    → 真正取数的 window scope 最后一次是 {newest}h 前")
        else:
            print("    → 没有成功的 window 取数记录")
    return 0


if __name__ == "__main__":
    sys.exit(main())
