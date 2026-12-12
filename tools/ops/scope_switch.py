#!/usr/bin/env python3
"""The scope switch: off by default, and both states measured before anyone flips it.

R120 put the scope decision in a table (adding imaging + radiotherapy = 41 more recalls a month, 5× the current lane). This
turns it into a switch that exists in code rather than in a discussion — **and changes nothing until it is set**:

    MEDRADAR_RECALL_SCOPE_CLASSES=影像,放疗     # 默认空：生产行为与今天完全一致

默认空值不是「保守」，是纪律：范围是产品判断，代码只负责让它可执行、可回退、可测量。

开关只影响**读路径**（哪些事件进日报/预警视图），不改写已入库的事件——**已发布的事实不该因为视图偏好被删除**。

用法：
    python tools/ops/scope_switch.py                       # 现状（默认关）
    MEDRADAR_RECALL_SCOPE_CLASSES=影像,放疗 python tools/ops/scope_switch.py
    python tools/ops/scope_switch.py --days 30 --json
"""
from __future__ import annotations

import argparse
import json
import os
import sqlite3
import sys
from collections import Counter
from datetime import date, timedelta

DEFAULT_RADAR = "/srv/medradar/data/radar/radar.db"
ENV = "MEDRADAR_RECALL_SCOPE_CLASSES"

#: Only these may be added by the switch. A class not in this tuple cannot be enabled by an environment variable.
ADDABLE = ("影像", "放疗")


def parse_classes(value: str | None) -> tuple[str, ...]:
    """Classes from the environment. Unknown names are **dropped and reported**, never silently enabled."""
    if not value:
        return ()
    requested = [item.strip() for item in value.replace("，", ",").split(",") if item.strip()]
    return tuple(name for name in requested if name in ADDABLE)


def unknown_classes(value: str | None) -> tuple[str, ...]:
    if not value:
        return ()
    requested = [item.strip() for item in value.replace("，", ",").split(",") if item.strip()]
    return tuple(name for name in requested if name not in ADDABLE)


def keep(verdict: str, device_class: str, enabled: tuple[str, ...]) -> bool:
    """One rule, no exceptions: in-scope stays, an enabled class stays, everything else is filtered out of the view."""
    if verdict != "out-of-scope product code":
        return True
    return device_class in enabled


def measure(radar: str = DEFAULT_RADAR, *, days: int = 30, enabled: tuple[str, ...] = ()) -> dict:
    since = (date.today() - timedelta(days=days)).isoformat()
    connection = sqlite3.connect(f"file:{radar}?mode=ro", uri=True, timeout=30)
    connection.row_factory = sqlite3.Row
    try:
        rows = connection.execute(
            "SELECT o.title, a.decision, a.reasons FROM observation o"
            " JOIN admission_current a ON a.observation_id = o.observation_id"
            " WHERE o.source = 'openfda_recall' AND o.published_at >= ?", (since,)).fetchall()
    finally:
        connection.close()

    sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.dirname(os.path.abspath(__file__)))))
    from tools.ops.excluded_by_class import classify

    shown = Counter()
    hidden = 0
    for row in rows:
        verdict = ("out-of-scope product code"
                   if row["decision"] == "EXCLUDED" and "not a monitoring device" in str(row["reasons"] or "")
                   else str(row["decision"] or ""))
        device_class = classify(str(row["title"] or ""))
        if keep(verdict, device_class, enabled):
            shown[device_class] += 1
        else:
            hidden += 1
    return {"days": days, "since": since, "enabled": list(enabled),
            "shown": dict(shown.most_common()), "shown_total": sum(shown.values()),
            "hidden": hidden, "total": len(rows)}


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    parser.add_argument("--radar", default=DEFAULT_RADAR)
    parser.add_argument("--days", type=int, default=30)
    parser.add_argument("--json", action="store_true")
    args = parser.parse_args(argv)

    raw = os.environ.get(ENV)
    enabled = parse_classes(raw)
    ignored = unknown_classes(raw)
    off = measure(args.radar, days=args.days, enabled=())
    on = measure(args.radar, days=args.days, enabled=enabled)
    data = {"env": ENV, "raw": raw, "enabled": list(enabled), "ignored": list(ignored),
            "switch_off": off, "switch_as_set": on}
    if args.json:
        print(json.dumps(data, ensure_ascii=False, indent=2))
        return 0
    print(f"范围开关 · {ENV}={raw if raw is not None else '（未设置）'} · 生效类别 {list(enabled) or '无'}")
    if ignored:
        print(f"  **忽略的类别名（不在可加白名单 {list(ADDABLE)} 内）: {list(ignored)}**")
    print(f"  开关关（生成本轮之前的行为）: 视图内 {off['shown_total']} 条 · 过滤掉 {off['hidden']} 条")
    print(f"  开关按当前设置: 视图内 {on['shown_total']} 条 · 过滤掉 {on['hidden']} 条 · 类别 {on['shown']}")
    print(f"  差值: +{on['shown_total'] - off['shown_total']} 条进视图")
    print("  注：开关只影响读路径视图，不改写已入库事件；默认空值等价于今天的行为。")
    return 0


if __name__ == "__main__":
    sys.exit(main())
