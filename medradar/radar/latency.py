"""R31: the objective function belongs on the page, not in a log line.

`docs/DATA_STRATEGY.md` says the thing this product is judged on is *how fast we find a material change that was
publicly disclosed*. As of R29 that number was reproducible but invisible: it existed in one log line printed by
the events scan and in a CLI tool nobody runs. An operator asking "are we fast?" had to remember a command.

This module answers that question from the ledger, in the shape the strategy file defines:

* **live** - discovered within the live window of the disclosure; this is the radar's speed.
* **backfill** - older than that; this is the size of the catch-up, not a speed, and the two are never averaged.
* **clock disagreements** - negative latencies, listed separately. Letting one into the median turns a timezone
  bug into a score (R30 fixed the writer; the rows already written stay).
* **per source** - a median with no source is not actionable: "we are fast" is meaningless when the fast part is
  one press-release feed.

Standard library only, read-only, and it never raises for a missing table: an ops page that 500s because a metric
is absent is worse than one that prints a dash.
"""
from __future__ import annotations

import sqlite3
from datetime import datetime, timezone
from statistics import median
from typing import Any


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


def _p90(values: list[float]) -> float | None:
    if not values:
        return None
    ordered = sorted(values)
    return ordered[max(0, min(len(ordered) - 1, int(len(ordered) * 0.9) - 1))]


def summary(db: str | Any, *, top_sources: int = 4) -> dict[str, Any]:
    """The latency picture for one ledger. Never raises for a missing file or table."""
    try:
        connection = sqlite3.connect(f"file:{db}?mode=ro", uri=True, timeout=15)
    except sqlite3.Error:
        return {"available": False, "reason": "ledger not readable"}
    connection.row_factory = sqlite3.Row
    try:
        rows = connection.execute(
            "SELECT source_id, source_published_at, event_date, first_detected_at, discovery_phase"
            " FROM intel_event").fetchall()
    except sqlite3.Error:
        return {"available": False, "reason": "intel_event not readable"}
    finally:
        connection.close()

    live: list[float] = []
    backfill: list[float] = []
    negatives = 0
    per_source: dict[str, list[float]] = {}
    for row in rows:
        # The disclosure clock: for a procurement award `event_date` is the contract start, which can be years
        # before the award was published (measured R29: three such rows produced a 35,250 h "latency").
        hours = _hours(row["source_published_at"] or row["event_date"], row["first_detected_at"])
        if hours is None:
            continue
        if hours < 0:
            negatives += 1
            continue
        per_source.setdefault(str(row["source_id"]), []).append(hours)
        bucket = live if row["discovery_phase"] == "live" else backfill
        bucket.append(hours)

    ranked = sorted(((source, sorted(values)) for source, values in per_source.items()),
                    key=lambda item: median(item[1]))[:top_sources]
    fastest = [(source, round(median(values), 2)) for source, values in ranked]
    return {
        "available": True,
        "events": len(rows),
        "live": len(live),
        "live_median_hours": round(median(live), 2) if live else None,
        "live_p90_hours": round(_p90(live), 2) if live else None,
        "backfill": len(backfill),
        "backfill_median_hours": round(median(backfill), 2) if backfill else None,
        "clock_disagreements": negatives,
        "fastest_sources": fastest,
    }


def block(db: str | Any) -> str:
    """One line for `/ops`. Prints a dash rather than a number when the metric cannot be computed."""
    data = summary(db)
    if not data.get("available"):
        return ('<div class="card" style="margin:16px 0;padding:10px 12px">'
                '<b>发现时延</b>：<span class="muted">台账读不到，这一格留空而不是印 0</span></div>')
    live_median = data.get("live_median_hours")
    live_text = f"{live_median:.2f} 小时" if live_median is not None else "—"
    p90 = data.get("live_p90_hours")
    p90_text = f"{p90:.1f}h" if p90 is not None else "—"
    backfill_median = data.get("backfill_median_hours")
    backfill_text = f"{backfill_median:,.0f} 小时" if backfill_median is not None else "—"
    fastest = " · ".join(f"{source} {hours:.2f}h" for source, hours in data.get("fastest_sources") or [])
    negatives = int(data.get("clock_disagreements") or 0)
    negative_note = (f' · <span class="muted">{negatives} 条时钟不一致（负时延，不计入中位）</span>'
                     if negatives else "")
    return (
        '<div class="card" style="margin:16px 0;padding:10px 12px">'
        f'<b>发现时延</b>：实时发现（live）中位 <b>{live_text}</b>（p90 {p90_text}，'
        f'{data.get("live")} 条）· 补课（backfill）中位 {backfill_text}（{data.get("backfill")} 条）'
        f'{negative_note}'
        f'<div class="small muted">最快的来源：{fastest or "—"}。'
        '时延按<b>披露时刻</b>（source_published_at）算，不是事件发生日；两条不能相加，'
        'live 是雷达的速度，backfill 是补课窗口的大小。见 docs/radar/DISCOVERY_LATENCY.md。</div></div>'
    )
