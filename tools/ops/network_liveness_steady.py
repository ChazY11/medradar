"""Steady-state detection latency, with the wiring batch removed.

第 309 轮实测（`mhra_alerts`）：12 条事件里 11 条在同一秒入库——那是**接入当天的回填**；
唯一一条实时抓到的是发布后 **10 分钟**。同一个源于是有两个数，说的是两件事：

    含回填的中位 966 小时   = 历史有多深（欠账）
    不含回填的稳态         = 雷达现在有多快（0.16 小时）

判据：同一源里 `first_detected_at` 等于该源**最早一次**检测时刻的行属于接入批次。
这样既不用维护"批次白名单"，也不会因为多抓一轮就把历史算成速度。
"""

from __future__ import annotations

import sqlite3
from datetime import datetime, timezone


def _hours(published: str | None, detected: str | None) -> float | None:
    if not published or not detected:
        return None
    try:
        start = datetime.fromisoformat(str(published).replace("Z", "+00:00"))
        end = datetime.fromisoformat(str(detected).replace("Z", "+00:00"))
    except ValueError:
        return None
    if start.tzinfo is None:
        start = start.replace(tzinfo=timezone.utc)
    if end.tzinfo is None:
        end = end.replace(tzinfo=timezone.utc)
    return (end - start).total_seconds() / 3600.0


def _median(values: list[float]) -> float | None:
    if not values:
        return None
    ordered = sorted(values)
    middle = len(ordered) // 2
    return ordered[middle] if len(ordered) % 2 else (ordered[middle - 1] + ordered[middle]) / 2


def steady_state(db_path: str) -> list[dict]:
    """每个源：接入批次的行数、稳态行数、稳态延迟中位（小时）。"""
    conn = sqlite3.connect(f"file:{db_path}?mode=ro", uri=True)
    try:
        rows = conn.execute(
            "SELECT source_id, source_published_at, event_date, first_detected_at FROM intel_event").fetchall()
    finally:
        conn.close()

    per: dict[str, list[tuple[str, str | None]]] = {}
    for source_id, published, event_date, detected in rows:
        per.setdefault(str(source_id), []).append((str(published or event_date or ""), detected))

    out: list[dict] = []
    for source, items in sorted(per.items()):
        stamps = [d for _p, d in items if d]
        earliest = min(stamps) if stamps else None
        batch = [h for p, d in items if d == earliest and (h := _hours(p, d)) is not None]
        steady = [h for p, d in items if d != earliest and (h := _hours(p, d)) is not None]
        out.append({
            "source": source,
            "batch_rows": len(batch),
            "steady_rows": len(steady),
            "steady_lag_hours": round(_median(steady), 2) if steady else None,
        })
    return out
