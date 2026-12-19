#!/usr/bin/env python3
"""事件扫描的"上一次是什么时候"。

为什么需要它（round 125）
------------------------
定时器装上了，但**没有任何东西报告它是否真的在扫**。一次停摆（库锁住、脚本被改坏、unit 被停）在这之前只表现为"事件不再增加"——
而事件本来就稀疏，稀疏的零和停摆的零长得一样。这个命令把账本 `events_scan.jsonl` 变成三个可核对的数：

* 每个源**最后一次成功**距今多少小时；
* 过去 24 小时**成功/失败**各几次；
* 哪些源已经**超过三个周期**没成功（默认 6 小时）。

判据：`--max-age-hours`（默认 6）内必须有过一次 ok。取"三个周期"而不是"一个周期"，是因为单个周期被一次库锁撞掉是正常的；
连续三个周期无声，才是真的不转了。

用法：
    python tools/ops/events_status.py                  # 人读
    python tools/ops/events_status.py --json           # 机器读
    python tools/ops/events_status.py --max-age-hours 8 # 放宽
"""
from __future__ import annotations

import argparse
import json
import os
import sys
from datetime import datetime, timedelta, timezone
from pathlib import Path

DEFAULT_LEDGER = Path("/srv/medradar/data/radar/events_scan.jsonl")

#: Older sweeps wrote sub-source names; current scan_events.sh records their parent step (`news`, `patents`).
#: Merge legacy rows into the parent ledger so a healthy sweep is not reported as a stalled retired source.
LEGACY_SOURCE_ALIASES = {"news_mdo": "news", "uspto_patents": "patents"}


def _load(path: Path) -> list[dict]:
    rows: list[dict] = []
    if not path.exists():
        return rows
    # `utf-8-sig`，不是 `utf-8`：Windows 上 `Set-Content -Encoding utf8` 会写 BOM，用 utf-8 读时**第一行的 JSON 解析失败并被丢弃**，
    # 于是账本看起来少一行、最新那个源凭空消失。实测 round 125：4 行账本报 3 行。
    for line in path.read_text(encoding="utf-8-sig", errors="replace").splitlines():
        line = line.strip()
        if not line:
            continue
        try:
            rows.append(json.loads(line))
        except ValueError:
            continue
    return rows


def _moment(value: str | None) -> datetime | None:
    if not value:
        return None
    try:
        stamp = datetime.fromisoformat(str(value).replace("Z", "+00:00"))
    except ValueError:
        return None
    if stamp.tzinfo is None:
        stamp = stamp.replace(tzinfo=timezone.utc)
    return stamp


def cadences_from_registry() -> dict[str, float]:
    """注册表里声明的节奏。库里有行的源以库为准，库**没有行**的源（如 `news_mdo`）
    只能靠这里——否则它永远被当成本地 6 小时一跑，永远"停摆"。

    第 301 轮实测：`news_mdo` 在 `source_state` 里根本没有行，被报「停摆 16.4 小时」；
    而它的真实节奏由 `news` 这一步决定（`feeds.py` 记录过 8 天的观测节奏）。
    """
    registry = None
    for module_name in ("tools.ops.source_registry", "source_registry"):
        try:
            module = __import__(module_name, fromlist=["EVENT_SOURCES"])
            registry = getattr(module, "EVENT_SOURCES", None)
            if registry:
                break
        except Exception:  # noqa: BLE001 - 读不到注册表就退回统一阈值
            continue
    if not registry:
        return {}
    out: dict[str, float] = {}
    for name, entry in registry.items():
        try:
            value = float((entry or {}).get("cadence_hours") or 0)
        except (TypeError, ValueError):
            continue
        if value > 0:
            out[str(name)] = value
    return out


def cadences_from_store(db: Path | None = None) -> dict[str, float]:
    """每个源自己声明的节奏（小时）。读不到就说读不到，返回空字典——那时退回统一阈值。"""
    path = db or Path(os.environ.get("MEDRADAR_RADAR_DB", "/srv/medradar/data/radar/radar.db"))
    try:
        import sqlite3

        conn = sqlite3.connect(f"file:{path}?mode=ro", uri=True)
        try:
            rows = conn.execute("SELECT source_id, cadence_hours FROM source_state").fetchall()
        finally:
            conn.close()
    except Exception:  # noqa: BLE001 - 读不到库不是这个工具该崩的理由
        return {}
    out: dict[str, float] = {}
    for source_id, cadence in rows:
        try:
            value = float(cadence)
        except (TypeError, ValueError):
            continue
        if value > 0:
            out[str(source_id)] = value
    return out


def summarise(rows: list[dict], *, now: datetime, max_age_hours: float,
              cadences: dict[str, float] | None = None) -> dict:
    per: dict[str, dict] = {}
    for row in rows:
        source = str(row.get("source") or "?")
        source = LEGACY_SOURCE_ALIASES.get(source, source)
        bucket = per.setdefault(source, {"runs": 0, "ok": 0, "fail": 0, "stored": 0, "updated": 0,
                                         "last_at": None, "last_ok_at": None,
                                         "ok_24h": 0, "fail_24h": 0})
        bucket["runs"] += 1
        bucket["stored"] += int(row.get("stored") or 0)
        bucket["updated"] += int(row.get("updated") or 0)
        at = _moment(row.get("at"))
        ok = bool(row.get("ok"))
        if ok:
            bucket["ok"] += 1
        else:
            bucket["fail"] += 1
        if at:
            if bucket["last_at"] is None or at > bucket["last_at"]:
                bucket["last_at"] = at
            if ok and (bucket["last_ok_at"] is None or at > bucket["last_ok_at"]):
                bucket["last_ok_at"] = at
            if now - at <= timedelta(hours=24):
                bucket["ok_24h" if ok else "fail_24h"] += 1

    # 第 301 轮实测：`news_mdo` 与 `uspto_patents` 被报「停摆 16.2 小时」，而它们在
    # `source_state.cadence_hours` 里的节奏是 **24 小时**——16.2 小时根本还没到期。
    # 「一律按 6 小时判」等于拿同一把尺子量所有源，量出来的是节奏差，不是故障。
    # 现在按各自节奏：阈值 = max(--max-age-hours, 2 × cadence)，两倍周期与页面口径一致
    # （`data_inventory` 也是「两倍自己的周期才算停」）。
    cadences = cadences or {}
    stale: list[str] = []
    thresholds: dict[str, float] = {}
    for source, bucket in per.items():
        last_ok = bucket["last_ok_at"]
        bucket["age_hours"] = None if last_ok is None else round((now - last_ok).total_seconds() / 3600.0, 2)
        cadence = cadences.get(source)
        threshold = max_age_hours
        if cadence and cadence > 0:
            threshold = max(max_age_hours, 2.0 * float(cadence))
        thresholds[source] = round(threshold, 1)
        bucket["threshold_hours"] = thresholds[source]
        if bucket["age_hours"] is None or bucket["age_hours"] > threshold:
            stale.append(source)
    # `ages` 让调用方能把「从没成功」（None，源没接上）与「成功过但已停摆」（有小时数）分开说。
    ages = {source: bucket["age_hours"] for source, bucket in per.items()
            if bucket["age_hours"] is not None}
    return {"sources": per, "stale": sorted(stale), "ages": ages, "thresholds": thresholds,
            "max_age_hours": max_age_hours,
            "rows": len(rows), "checked_at": now.isoformat(timespec="seconds")}


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(prog="events_status")
    parser.add_argument("--ledger", default=str(DEFAULT_LEDGER))
    parser.add_argument("--max-age-hours", type=float, default=6.0)
    parser.add_argument("--json", action="store_true")
    args = parser.parse_args(argv)

    path = Path(args.ledger)
    now = datetime.now(timezone.utc)
    report = summarise(_load(path), now=now, max_age_hours=args.max_age_hours,
                       cadences={**cadences_from_registry(), **cadences_from_store()})

    if args.json:
        print(json.dumps(report, ensure_ascii=False, indent=2))
        return 1 if report["stale"] else 0

    if report["rows"] == 0:
        print(f"  说不了：{path} 不存在或没有记录——扫描从没跑过，或者账本被删了")
        return 1

    print(f"  账本 {path} · {report['rows']} 行 · 判据 {args.max_age_hours:g} 小时内有成功")
    print(f"    {'来源':<12} {'最后成功(小时前)':>16} {'24h 成功/失败':>14} {'累计 新增/更新':>16}")
    for source, bucket in sorted(report["sources"].items()):
        age = "从未" if bucket["age_hours"] is None else f"{bucket['age_hours']:.1f}"
        print(f"    {source:<12} {age:>16} {str(bucket['ok_24h']) + '/' + str(bucket['fail_24h']):>14}"
              f" {str(bucket['stored']) + '/' + str(bucket['updated']):>16}")
    if report["stale"]:
        # 第 272 轮实测：旧文案把两种状态混成一个标签——`news`/`nih_grants`/`patents`
        # 其实成功过很多次（账本 98/85/62 条 ok），只是按 cadence 计划很久才跑一次。
        # 「从没成功」要修源，「已停摆 N 小时」要查定时器——两句话指向两种动作。
        ages = report.get("ages") or {}
        never = [name for name in report["stale"] if name not in ages]
        halted = [name for name in report["stale"] if name in ages]
        if never:
            print(f"  从没成功过（源可能根本没接上）: {'、'.join(never)}")
        if halted:
            detail = "、".join(f"{name}（最后成功 {ages[name]:.1f} 小时前）" for name in halted)
            print(f"  已停摆（成功过，但超过阈值没再成功）: {detail}")
    # 其实**成功过很多次**（账本里 98/85/62 条 ok），只是按 cadence 计划很久才跑一次。
        return 1
    print("  全部来源在判据内都有成功记录")
    return 0


if __name__ == "__main__":
    sys.exit(main())
