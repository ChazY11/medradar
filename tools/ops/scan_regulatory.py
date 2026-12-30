#!/usr/bin/env python3
"""监管增量 → 事件库。

用法：
    python tools/ops/scan_regulatory.py --dry
    python tools/ops/scan_regulatory.py --store /srv/medradar/data/radar/radar.db

会打印每张表的**实际窗口**与**数据前沿**：openFDA 的数据比系统时钟落后几天，"最近 7 天"经常是空的，
把窗口放宽到有数据为止，并如实报出前沿——不假装新鲜。
"""
from __future__ import annotations

import argparse
from datetime import date, datetime, timezone
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[2]))

from medradar.intelligence.events import regulatory  # noqa: E402
from medradar.intelligence.events.schema import dedupe, link_deal_states  # noqa: E402


def _observed_update(counts: dict[str, int]) -> bool:
    """True only when a run produced new/updated events, not merely re-verified the same rows."""
    return bool(int(counts.get("inserted") or 0) + int(counts.get("updated") or 0))


def _persist_maude_observations(store: str, windows) -> dict[str, int]:
    """Persist the broad scanner's MAUDE reports as observations before any events are upserted.

    The regular MAUDE collector is deliberately scoped to taxonomy product codes.
    This regulatory scanner deliberately reads a wider safety window.  Writing its
    events directly through EventStore without their raw reports created 199
    evidence-less events (audited 2026-12-30).  Keep both write paths aligned:
    every raw report in the broad window goes through the normal MaudeAdapter and
    ObservationLedger first, at the real current observation time.  If any report
    cannot be persisted, the caller stops before EventStore can publish events.
    """
    from medradar.radar.adapter import CollectContext
    from medradar.radar.adapters.maude import MaudeAdapter
    from medradar.radar.ledger import ObservationLedger
    from medradar.radar.records import RUN_OK, RUN_PARTIAL
    from medradar.radar.taxonomy import load_taxonomy

    raw_rows = []
    seen: set[str] = set()
    for window in windows:
        if str(window.endpoint) != "event":
            continue
        for raw in window.rows:
            key = str(raw.get("mdr_report_key") or "").strip()
            if key and key in seen:
                continue
            if key:
                seen.add(key)
            raw_rows.append(raw)
    counters = {"records_seen": len(raw_rows), "records_new": 0, "records_updated": 0,
                "records_unchanged": 0, "records_failed": 0}
    if not raw_rows:
        return counters

    adapter = MaudeAdapter(load_taxonomy())
    ledger = ObservationLedger(store)
    try:
        run_id = ledger.start_run(adapter.source_id, trigger="regulatory_scan",
                                  adapter_version=adapter.adapter_version)
        ctx = CollectContext(fetcher=None, ledger=ledger, run_id=run_id, trigger="regulatory_scan",
                             adapter_version=adapter.adapter_version)
        errors: list[dict[str, str]] = []
        for raw in raw_rows:
            key = str(raw.get("mdr_report_key") or "").strip()
            try:
                record = adapter._record(raw)
                if record is None:
                    raise ValueError("MAUDE report has no mdr_report_key")
                mapping = adapter.map_record(record, ctx)
                outcome = ledger.record_observation(record, mapping, run_id=run_id,
                                                    adapter_version=adapter.adapter_version)
                state = str(getattr(outcome, "state", ""))
                if state == "NEW":
                    counters["records_new"] += 1
                elif state == "UPDATED":
                    counters["records_updated"] += 1
                else:
                    counters["records_unchanged"] += 1
            except Exception as error:  # noqa: BLE001 - one bad report must block event publication
                counters["records_failed"] += 1
                errors.append({"mdr_report_key": key, "error": f"{type(error).__name__}: {error}"[:300]})
        if errors:
            ledger.finish_run(run_id, status=RUN_PARTIAL, counters=counters, errors=errors[:50])
            raise RuntimeError(f"persisting MAUDE observations failed for {len(errors)} report(s); no events were written")
        ledger.finish_run(run_id, status=RUN_OK, counters=counters, errors=[])
        return counters
    finally:
        ledger.close()


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(prog="scan_regulatory")
    parser.add_argument("--store", default="", help="写入 radar.db（幂等）")
    parser.add_argument("--days", type=int, default=7, help="首选窗口；无数据自动放宽")
    parser.add_argument("--limit", type=int, default=999, help="每页条数上限（窗口内自动翻页；默认999）")
    parser.add_argument("--since", help="显式历史回填起点 YYYY-MM-DD（含）；不回退到更大的滚动窗口")
    parser.add_argument("--until", help="显式历史回填终点 YYYY-MM-DD（含）；须与 --since 同用")
    parser.add_argument("--dry", action="store_true", help="只打印")
    args = parser.parse_args(argv)

    try:
        since = date.fromisoformat(args.since) if args.since else None
        until = date.fromisoformat(args.until) if args.until else None
    except ValueError:
        parser.error("--since/--until must be YYYY-MM-DD")
    if until is not None and since is None:
        parser.error("--until requires --since")
    if since is not None and until is not None and since > until:
        parser.error("--since must be on or before --until")

    events, windows = regulatory.collect(days=args.days, limit=args.limit, since=since, until=until)
    print("  各表的窗口与数据前沿:")
    for window in windows:
        frontier = window.frontier or "（无记录）"
        print(f"    {window.endpoint:<8} 窗口 {window.window_days:>3} 天 · 取到 {len(window.rows):>3} 条 · 最新 {frontier}")

    merged = link_deal_states(dedupe(events))
    print(f"  事件 {len(events)} 条 → 去重后 {len(merged)} 条")
    for event in merged[:8]:
        who = event.entities[0].name if event.entities else ""
        print(f"    {event.event_date or '无日期'} [{event.event_type:<19}] {event.confidence} · {who[:34]} · {event.title[:58]}")

    if args.store and not args.dry:
        from medradar.intelligence.events.store import EventStore

        # Evidence first.  In particular, the broad MAUDE event scan is wider
        # than the regular product-code-scoped observation collector; persist
        # those raw reports through the unified ledger before publishing any
        # event that will cite them.  A persistence failure raises here, so
        # EventStore.upsert is never reached with unbacked events.
        maude_observations = _persist_maude_observations(args.store, windows)
        print(f"  MAUDE 证据先行: seen {maude_observations['records_seen']} · "
              f"new {maude_observations['records_new']} · updated {maude_observations['records_updated']} · "
              f"unchanged {maude_observations['records_unchanged']} · failed {maude_observations['records_failed']}")

        with EventStore(args.store) as store:
            buckets: dict[str, dict[str, int]] = {}
            for event in merged:
                source_id = str(event.evidence[0].source_type or "openfda") if event.evidence else "openfda"
                counts = store.upsert(event, source_id=source_id)
                # R45: a re-scan that finds the same content is a **verification**, not an update - the third
                # counter is what makes that visible instead of letting it masquerade as a change.
                bucket = buckets.setdefault(source_id, {"inserted": 0, "updated": 0, "verified": 0})
                bucket[counts] += 1
            print(f"  事件库 {args.store}:")
            for source_id, counts in sorted(buckets.items()):
                print(f"    {source_id:<22} 新增 {counts['inserted']} · 更新 {counts['updated']}"
                      f" · 已核对未变 {counts.get('verified', 0)}")
            # Round 179：**成功的信号必须记到产出它的那个源上。**
            # 实测：`openfda_maude` 连续失败 3 次后恢复正常（16 条更新），台账却仍是 DEGRADED、
            # 失败计数仍是 3、最近成功停在 66.7 小时前——因为成功只记在 `openfda` 这一行，
            # 子源只写进 jsonl 账本，从不更新 `source_state`。恢复了的源永远显示坏了，比坏掉更误导人。
            from medradar.radar.ledger import ObservationLedger

            run_id = f"openfda:{datetime.now(timezone.utc).isoformat(timespec='seconds')}"
            with ObservationLedger(args.store) as ledger:
                for source_id in sorted(buckets):
                    ledger.ensure_source(
                        source_id, label=f"openFDA {source_id.split('_')[-1]}（C 网络·监管）",
                        adapter_version="tools/ops/scan_regulatory.py@179",
                        cadence_hours=2, access_state="ENABLED",
                        access_reason="openFDA API, no key required")
                    ledger.note_source_success(source_id, run_id=run_id, observed_update=_observed_update(counts))
                print(f"  台账: 已记 {len(buckets)} 个子源成功（{', '.join(sorted(buckets))}）")

            live = store.latency_hours(phase="live")
            if live:
                print(f"    live 延迟中位 {live[len(live)//2]:.1f} 小时 · 样本 {len(live)}")
            else:
                print("    说明：本轮没有 live 样本（源的数据前沿落后于系统时钟）")
    return 0


if __name__ == "__main__":
    sys.exit(main())
