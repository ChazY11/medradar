#!/usr/bin/env python3
"""把 MAUDE 事件引用过、但观测表里没有的 MDR 号补进账本（事件-观测对账缺口）。

2026-12-14 实测：`/ops` 证据对账 342 条安全事件里 213 条能对上、129 条对不上；其中 **128 条是 MAUDE**。
`tools/ops/maude_backfill_probe.py` 探过 10/10 个号在 openFDA 上游仍可取 → 可补的**采集缺口**。

本工具走 ledger 的写入口 `record_observation()`（不直接 INSERT），`origin=BACKFILLED` 并写明
`backfill_reason`，因此 `first_observed_at` 不会被伪造、来源可追溯。可重复运行：已存在的记录会
按同一路径比对，结果记 `records_unchanged`。

    python tools/ops/maude_backfill.py --radar-dir /srv/medradar/data/radar --limit 5 --dry-run
    python tools/ops/maude_backfill.py --radar-dir /srv/medradar/data/radar
"""
from __future__ import annotations

import argparse
import json
import re
import sqlite3
import sys
import time
import urllib.error
import urllib.parse
import urllib.request
from pathlib import Path

API = "https://api.fda.gov/device/event.json"
_KEY = re.compile(r"mdr_report_key[:=]\s*(\d{6,10})")
REASON = "event_observation_gap: a safety_event references this MDR but no observation row existed"


def unpaired_maude_keys(ledger_path: Path) -> list[str]:
    connection = sqlite3.connect(f"file:{ledger_path}?mode=ro", uri=True)
    try:
        events = connection.execute(
            "SELECT evidence_json, title FROM intel_event"
            " WHERE event_type = 'safety_event' AND source_id = 'openfda_maude'").fetchall()
        missing: list[str] = []
        for evidence, title in events:
            match = _KEY.search(str(evidence or "")) or _KEY.search(str(title or ""))
            if not match:
                continue
            key = match.group(1)
            if connection.execute("SELECT 1 FROM observation WHERE source_record_id = ? LIMIT 1",
                                  ("mdr:" + key,)).fetchone() is None:
                missing.append(key)
        return missing
    finally:
        connection.close()


def fetch_raw(key: str, *, timeout: int = 25) -> dict | None:
    url = API + "?search=mdr_report_key:" + urllib.parse.quote(key) + "&limit=1"
    try:
        with urllib.request.urlopen(url, timeout=timeout) as response:
            payload = json.loads(response.read().decode("utf-8", "replace"))
    except (urllib.error.URLError, TimeoutError, ValueError):
        return None
    results = payload.get("results") or []
    return results[0] if results else None


def main() -> int:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--radar-dir", default="/srv/medradar/data/radar")
    parser.add_argument("--limit", type=int, default=0, help="最多补几条（0 = 全部）")
    parser.add_argument("--dry-run", action="store_true", help="只取数并报计划，不写账本")
    parser.add_argument("--sleep", type=float, default=0.35)
    args = parser.parse_args()

    ledger_path = Path(args.radar_dir) / "radar.db"
    if not ledger_path.is_file():
        print(f"说不了：找不到账本 {ledger_path}")
        return 2
    keys = unpaired_maude_keys(ledger_path)
    plan = keys[: args.limit] if args.limit else keys
    print(f"待补 MAUDE 号：{len(keys)} 个；本次处理 {len(plan)} 个")
    if args.dry_run:
        print("dry-run：未写账本。")
        return 0

    repo = Path(__file__).resolve().parents[2]
    if str(repo) not in sys.path:
        sys.path.insert(0, str(repo))
    from medradar.radar.adapter import CollectContext
    from medradar.radar.adapters.maude import MaudeAdapter
    from medradar.radar.ledger import ObservationLedger
    from medradar.radar.records import ORIGIN_BACKFILLED, PHASE_BACKFILL, RUN_OK, RUN_PARTIAL

    taxonomy = None
    try:
        from medradar.radar.taxonomy import load_taxonomy

        taxonomy = load_taxonomy()
    except Exception as error:  # noqa: BLE001 - the adapter only needs a taxonomy for classification
        print(f"说不了：taxonomy 载不进来（{error}）。在部署树里跑：cd /srv/medradar/radar/app")
        return 2
    adapter = MaudeAdapter(taxonomy)
    ledger = ObservationLedger(ledger_path, create=False)
    counters = {"records_seen": 0, "records_new": 0, "records_updated": 0,
                "records_unchanged": 0, "records_failed": 0}
    errors: list[dict] = []
    try:
        run_id = ledger.start_run(adapter.source_id, trigger="backfill",
                                  adapter_version=adapter.adapter_version)
        ctx = CollectContext(fetcher=None, ledger=ledger, run_id=run_id, trigger="backfill",
                             adapter_version=adapter.adapter_version, origin=ORIGIN_BACKFILLED,
                             backfill_reason=REASON, phase=PHASE_BACKFILL)
        for index, key in enumerate(plan, start=1):
            raw = fetch_raw(key)
            if raw is None:
                counters["records_failed"] += 1
                errors.append({"phase": "fetch", "id": "mdr:" + key, "message": "upstream returned nothing"})
                continue
            record = adapter._record(raw)
            if record is None:
                counters["records_failed"] += 1
                errors.append({"phase": "record", "id": "mdr:" + key, "message": "adapter produced no record"})
                continue
            try:
                mapping = adapter.map_record(record, ctx)
                outcome = ledger.record_observation(
                    record, mapping, run_id=run_id, adapter_version=adapter.adapter_version,
                    origin=ORIGIN_BACKFILLED, backfill_reason=REASON, phase=PHASE_BACKFILL)
            except Exception as error:  # noqa: BLE001 - one bad record must not lose the band
                counters["records_failed"] += 1
                errors.append({"phase": "record", "id": "mdr:" + key,
                               "message": f"{type(error).__name__}: {error}"[:300]})
                continue
            counters["records_seen"] += 1
            state = getattr(outcome, "state", "")
            if state == "NEW":
                counters["records_new"] += 1
            elif state == "UPDATED":
                counters["records_updated"] += 1
            else:
                counters["records_unchanged"] += 1
            if index % 20 == 0:
                print(f"  … {index}/{len(plan)}  {counters}")
            time.sleep(args.sleep)
        status = RUN_OK if not errors else RUN_PARTIAL
        ledger.finish_run(run_id, status=status, counters=counters, errors=errors[:50])
        print(f"run {run_id} · {status} · {counters}")
        if errors:
            print(f"失败 {len(errors)} 条，前 3 例：")
            for item in errors[:3]:
                print("  ", item)
    finally:
        ledger.close()
    remaining = unpaired_maude_keys(ledger_path)
    print(f"补完后仍未配对的 MAUDE 号：{len(remaining)} 个")
    return 0


if __name__ == "__main__":
    sys.exit(main())
