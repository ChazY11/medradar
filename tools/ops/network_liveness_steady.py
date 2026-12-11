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


#: 接入批次的时间窗（小时）。**必须按小时算，不能按分钟**：
#: 第 311 轮实测 `sec_edgar` 的回填横跨 `2026-12-06T04:05` → `06:58`（近 3 小时，多轮运行），
#: 30 分钟的窗口只把第一组算进批次，其余落进"稳态"，把稳态延迟测成 4,014 小时。
#: 取 24 小时 = 「接入首日」：回填发生在接入那天，之后才是雷达的稳态。
BATCH_WINDOW_HOURS = 24.0


def _within(a: str, b: str, minutes: float) -> bool:
    """a 是否在 b 之后 minutes 分钟以内（都按 UTC 理解）。认不出就返回 False（宁可算稳态）。"""
    try:
        left = datetime.fromisoformat(str(a).replace("Z", "+00:00"))
        right = datetime.fromisoformat(str(b).replace("Z", "+00:00"))
    except ValueError:
        return False
    if left.tzinfo is None:
        left = left.replace(tzinfo=timezone.utc)
    if right.tzinfo is None:
        right = right.replace(tzinfo=timezone.utc)
    delta = (left - right).total_seconds() / 60.0
    return 0 <= delta <= minutes


def steady_state(db_path: str) -> list[dict]:
    """每个源：接入批次的行数、稳态行数、稳态延迟中位（小时）。"""
    conn = sqlite3.connect(f"file:{db_path}?mode=ro", uri=True)
    try:
        rows = conn.execute(
            "SELECT source_id, source_published_at, event_date, first_detected_at FROM intel_event").fetchall()
    finally:
        conn.close()

    # 第 310 轮实测：接入批次的行落在 05:13:31 / 05:13:37 / 05:13:40 / 05:13:49 / 05:13:54——
    # **不同秒**。用「精确等于最早时刻」判定只排掉一条，其余全被算进"稳态"，
    # 于是 `hkex_news` 的稳态延迟被测成 269 小时，而它实际是 0.58 / 0.71 / 0.09 小时。
    # 判据改成**时间窗**：距该源最早一次检测 N 分钟内的行都属于接入批次。
    per: dict[str, list[tuple[str, str | None]]] = {}
    for source_id, published, event_date, detected in rows:
        per.setdefault(str(source_id), []).append((str(published or event_date or ""), detected))

    out: list[dict] = []
    for source, items in sorted(per.items()):
        stamps = sorted(d for _p, d in items if d)
        earliest = stamps[0] if stamps else None
        batch, steady = [], []
        for published, detected in items:
            hours = _hours(published, detected)
            if hours is None:
                continue
            if earliest and detected and _within(detected, earliest, BATCH_WINDOW_HOURS * 60):
                batch.append(hours)
            else:
                steady.append(hours)
        out.append({
            "source": source,
            "batch_rows": len(batch),
            "steady_rows": len(steady),
            "steady_lag_hours": round(_median(steady), 2) if steady else None,
        })
    return out
