"""Re-key `openfda_recall` events written with the pre-#926 date logic.

Before round 347 the recall event builder set BOTH `event_date` and `source_published_at` to
`event_date_posted` (the day FDA published the record), so every recall event in the ledger said it
"happened" on its publication day, and its event_id was hashed from that wrong date. Event ids are
derived from type + date + parties, so correcting the date means the row has to be re-keyed:
upsert the corrected event, then delete the old row.

Measured on production 2026-12-14: 133 `openfda_recall` events, ALL with
`event_date == source_published_at`. Example — TREO (Z-0611-2027):

    event_date_initiated = 2026-11-03   (firm started the recall — event_date)
    event_date_posted    = 2026-12-04   (FDA published — source_published_at)

Usage:
    python tools/ops/rekey_recall_events.py --store /srv/medradar/data/radar/radar.db --dry
    python tools/ops/rekey_recall_events.py --store /srv/medradar/data/radar/radar.db
"""
from __future__ import annotations

import argparse
import json
import sys
import time
import urllib.parse
import urllib.request
from pathlib import Path
from typing import Any, Callable

_ROOT = Path(__file__).resolve().parents[2]
if str(_ROOT) not in sys.path:
    sys.path.insert(0, str(_ROOT))

from medradar.intelligence.events import regulatory  # noqa: E402
from medradar.intelligence.events.store import EventStore  # noqa: E402

OPENFDA_URL = "https://api.fda.gov/device/recall.json"


def fetch_recall(number: str, *, timeout: int = 30) -> dict[str, Any] | None:
    """One openFDA recall record by product_res_number (its product-record number)."""
    query = OPENFDA_URL + "?" + urllib.parse.urlencode(
        {"search": f'product_res_number:"{number}"', "limit": 1})
    with urllib.request.urlopen(query, timeout=timeout) as response:
        payload = json.load(response)
    results = payload.get("results") or []
    return results[0] if results else None


def rekey(store_path: str, *, fetch: Callable[[str], dict[str, Any] | None] = fetch_recall,
          limit: int | None = None, dry: bool = False, window: int = 3650) -> dict[str, int]:
    """Return counts: examined / rekeyed / skipped / failed."""
    counts = {"examined": 0, "rekeyed": 0, "unchanged": 0, "failed": 0, "collided": 0}
    with EventStore(store_path) as store:
        rows = store.connection.execute(
            "SELECT event_id, event_date, source_published_at, extra_json, first_detected_at "
            "FROM intel_event WHERE source_id='openfda_recall' ORDER BY event_date DESC").fetchall()
        for old_id, old_date, old_published, extra_json, old_first_detected in rows:
            if limit is not None and counts["examined"] >= limit:
                break
            counts["examined"] += 1
            try:
                extra = json.loads(extra_json or "{}")
            except ValueError:
                extra = {}
            number = str(extra.get("recall_number") or "").strip()
            if not number:
                counts["failed"] += 1
                continue
            try:
                raw = fetch(number)
            except Exception:  # noqa: BLE001 - one failed lookup must not stop the run
                counts["failed"] += 1
                continue
            if not raw:
                counts["failed"] += 1
                continue
            events = regulatory._events_from_recall([raw], window=window)
            if not events:
                counts["failed"] += 1
                continue
            new = events[0]
            if new.event_id == old_id:
                counts["unchanged"] += 1
                continue
            # 第 347 轮实测（133 条生产数据）：**新 event_id 会与库里另一行相撞**。
            # event_id = 类型 + 日期 + 参与方——同一家厂商同一天发起的两条召回算出同一个 id。
            # 第一次跑没检查，upsert 把那一行覆盖成另一条召回，随后 delete 旧行，**5 条召回从库里消失**
            # （Z-0331/0332/0358/0361/0568-2027，已用备份补回）。撞了就不动：记为 collided，
            # 两条都留着，等合并语义定下来（「一次召回行动」与「一条产品记录」怎么在事件 id 上区分）。
            clash = store.connection.execute(
                "SELECT 1 FROM intel_event WHERE event_id=? AND event_id<>?", (new.event_id, old_id)
            ).fetchone()
            if clash:
                counts["collided"] += 1
                continue
            if not dry:
                store.upsert(new, source_id="openfda_recall")
                if old_first_detected:
                    # 新行是 insert，first_detected_at 会被写成现在——那是**迁移时刻**，不是发现时刻。
                    # 实测 128 行被重置成今天，延迟统计随之失真。保留旧值。
                    store.connection.execute(
                        "UPDATE intel_event SET first_detected_at=? WHERE event_id=?",
                        (old_first_detected, new.event_id))
                store.connection.execute(
                    "DELETE FROM intel_event WHERE event_id=?", (old_id,))
                store.connection.commit()
            counts["rekeyed"] += 1
            time.sleep(0.25)  # openFDA without a key allows 240 requests/min
    return counts


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--store", required=True, help="radar.db path")
    parser.add_argument("--limit", type=int, default=None)
    parser.add_argument("--dry", action="store_true")
    args = parser.parse_args(argv)
    counts = rekey(args.store, limit=args.limit, dry=args.dry)
    print("  rekey_recall_events:", " ".join(f"{k}={v}" for k, v in counts.items()))
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
