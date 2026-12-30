"""R31: the objective function belongs on the page, not in a log line.

`docs/DATA_STRATEGY.md` says the thing this product is judged on is *how fast we find a material change that was
publicly disclosed*. As of R29 that number was reproducible but invisible: it existed in one log line printed by
the events scan and in a CLI tool nobody runs. An operator asking "are we fast?" had to remember a command.

This module answers that question from the ledger, in the shape the strategy file defines:

* **live** - discovered within the live window of the disclosure; this is the radar's speed.
* **backfill** - older than that; this is the size of the catch-up, not a speed, and the two are never averaged.
* **clock disagreements** - negative latencies, listed separately. Letting one into the median turns a timezone
  bug into a score (R30 fixed the writer; the rows already written stay). A negative that a source's *declared*
  offset explains (rows written before the parser learned `SOURCE_TZ`) is corrected on read - with the same
  declaration table and the same rule as `tools/ops/discovery_latency.py` - and reported as corrected; the ledger
  is never rewritten.
* **per source** - a median with no source is not actionable: "we are fast" is meaningless when the fast part is
  one press-release feed.

Standard library only, read-only, and it never raises for a missing table: an ops page that 500s because a metric
is absent is worse than one that prints a dash.
"""
from __future__ import annotations

import json
import sqlite3
from datetime import datetime, timedelta, timezone
from statistics import median
from typing import Any

from ..intelligence.events.window import phase_for_event

LIVE_24H_TARGET_PCT = 95.0


def _moment(value: str | None) -> datetime | None:
    """An aware timestamp, or None. A naive value is read as UTC, which is how the ledger stores it."""
    if not value:
        return None
    try:
        moment = datetime.fromisoformat(str(value).replace("Z", "+00:00"))
    except ValueError:
        return None
    return moment if moment.tzinfo else moment.replace(tzinfo=timezone.utc)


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


def _declared_offsets() -> dict[str, int]:
    """源声明的时区偏移（小时），来自 `news_rss.SOURCE_TZ` —— **同一张声明表**，不是第二份。

    2026-12-17 实测：同一本台账上，`/ops` 这一格与 `tools/ops/discovery_latency.py` 给出两个不同的
    「实时发现」数字。原因不是口径，是这一格没有做读取时纠正——解析器修好之前写入的 4 条旧行
    （`hkex_news` / `news_prnews_health` 的无时区时间被当成 UTC）在这里被计成「时钟不一致」并**整个丢掉**，
    在工具里则按源声明的偏移纠正后计入 live。两个数字都被叫做「目标函数」，这就是数据真实性问题。

    读不到声明表就不纠正（不猜偏移），也不因为一个指标让页面 500。
    """
    try:
        from ..intelligence.events.news_rss import SOURCE_TZ  # type: ignore
    except Exception:  # noqa: BLE001 - 读不到就不纠正，而不是猜
        return {}
    return dict(SOURCE_TZ)


def _fpds_last_modified_lower_bound(extra_json: object) -> bool:
    """A negative against this explicit, timezone-aware source timestamp is not a clock bug."""
    try:
        extra = json.loads(str(extra_json or "{}"))
    except (TypeError, ValueError):
        return False
    return (isinstance(extra, dict)
            and extra.get("latency_basis") == "lower_bound_from_fpds_last_modified")


def summary(db: str | Any, *, top_sources: int = 4) -> dict[str, Any]:
    """The latency picture for one ledger. Never raises for a missing file or table."""
    try:
        connection = sqlite3.connect(f"file:{db}?mode=ro", uri=True, timeout=15)
    except sqlite3.Error:
        return {"available": False, "reason": "ledger not readable"}
    connection.row_factory = sqlite3.Row
    try:
        columns = {str(col[1]) for col in connection.execute("PRAGMA table_info(intel_event)")}
        extra_select = ", extra_json" if "extra_json" in columns else ""
        rows = connection.execute(
            "SELECT source_id, source_published_at, event_date, first_detected_at, discovery_phase"
            f"{extra_select} FROM intel_event").fetchall()
    except sqlite3.Error:
        return {"available": False, "reason": "intel_event not readable"}
    finally:
        connection.close()

    live: list[float] = []
    backfill: list[float] = []
    negatives = 0
    corrected: list[dict[str, Any]] = []
    after_detection: list[dict[str, Any]] = []
    offsets = _declared_offsets()
    per_source: dict[str, list[float]] = {}
    live_exact: list[float] = []
    live_date_only: list[float] = []
    live_over_by_source: dict[str, list[float]] = {}
    for row in rows:
        # The disclosure clock: for a procurement award `event_date` is the contract start, which can be years
        # before the award was published (measured R29: three such rows produced a 35,250 h "latency").
        hours = _hours(row["source_published_at"] or row["event_date"], row["first_detected_at"])
        if hours is None:
            continue
        if hours < 0:
            # Rows written before the parser learned `SOURCE_TZ` carry a local time stamped as UTC. Correct on
            # read, with the *same* declaration table and the *same* rule as the instrument
            # (`tools/ops/discovery_latency.py`): only when the declared offset makes the value non-negative.
            # The database is never rewritten and the raw value stays in the report.
            offset = offsets.get(str(row["source_id"]))
            if offset and hours + float(offset) >= 0:
                corrected.append({"source": str(row["source_id"]), "raw_hours": round(hours, 2),
                                  "corrected_hours": round(hours + float(offset), 2),
                                  "offset_hours": offset})
                hours = hours + float(offset)
            elif (str(row["source_id"]) == "usaspending_procurement"
                  and "extra_json" in row.keys()
                  and _fpds_last_modified_lower_bound(row["extra_json"])):
                # FPDS last_modified is a record timestamp, not an immutable disclosure time. A later source
                # revision can legitimately be after our first capture; it is not a clock disagreement and it
                # still cannot be used to claim a negative (sub-zero) discovery latency.
                after_detection.append({"source": str(row["source_id"]), "raw_hours": round(hours, 2),
                                        "basis": "lower_bound_from_fpds_last_modified"})
                continue
            else:
                negatives += 1
                continue
        per_source.setdefault(str(row["source_id"]), []).append(hours)
        # Stored discovery_phase is not authoritative for speed: a current
        # snapshot (procurement/patents) can have a recent source timestamp
        # yet was backfilled, never discovered live. Apply the same lane policy
        # as phase recomputation so `/ops` stays truthful even before the next
        # phases run rewrites the stored column.
        bucket = live if phase_for_event(row["source_id"], hours) == "live" else backfill
        # Same rounding rule as the instrument: `measure()` stores each sample at 2 decimals and takes the median
        # of those. Measured: without this, 12% of two-row samples print a median 0.01 h apart from the CLI on
        # the *same* ledger - two numbers with one name, which is the bug this file is being fixed for.
        rounded_hours = round(hours, 2)
        bucket.append(rounded_hours)
        if bucket is live:
            raw_source_time = row["source_published_at"] or row["event_date"]
            has_time_of_day = isinstance(raw_source_time, str) and ("T" in raw_source_time or ":" in raw_source_time)
            (live_exact if has_time_of_day else live_date_only).append(rounded_hours)
            if rounded_hours > 24.0:
                # Attribute the misses, not only count them. The 95% target has a numerator and a
                # denominator but no names; "15 rows over 24h" cannot be acted on, the same reason
                # `fastest_sources` exists one line above. Taken from the same live bucket that fails the
                # gate - date-only rows are included, never dropped to make the list look shorter.
                live_over_by_source.setdefault(str(row["source_id"]), []).append(rounded_hours)

    ranked = sorted(((source, sorted(values)) for source, values in per_source.items()),
                    key=lambda item: median(item[1]))[:top_sources]
    fastest = [(source, round(median(values), 2)) for source, values in ranked]
    within_24h = sum(1 for hours in live if hours <= 24.0)
    within_24h_raw = (100.0 * within_24h / len(live)) if live else None
    exact_within = sum(1 for hours in live_exact if hours <= 24.0)
    date_only_over = sum(1 for hours in live_date_only if hours > 24.0)
    best_within = within_24h + date_only_over
    best_pct = (100.0 * best_within / len(live)) if live else None
    over_by_source = sorted(
        ({"source": source, "rows": len(values), "worst_hours": round(max(values), 2)}
         for source, values in live_over_by_source.items()),
        key=lambda item: (-item["rows"], -item["worst_hours"], item["source"]),
    )
    return {
        "available": True,
        "events": len(rows),
        "live": len(live),
        "live_median_hours": round(median(live), 2) if live else None,
        "live_p90_hours": round(_p90(live), 2) if live else None,
        "live_within_24h": within_24h,
        "live_over_24h": len(live) - within_24h,
        "live_within_24h_pct": round(within_24h_raw, 2) if within_24h_raw is not None else None,
        "live_24h_target_pct": LIVE_24H_TARGET_PCT,
        "live_24h_target_met": (within_24h_raw >= LIVE_24H_TARGET_PCT) if within_24h_raw is not None else None,
        "live_exact_time_rows": len(live_exact),
        "live_exact_time_within_24h": exact_within,
        "live_exact_time_pct": round(100.0 * exact_within / len(live_exact), 2) if live_exact else None,
        "live_date_only_rows": len(live_date_only),
        "live_date_only_over_24h_conservative": date_only_over,
        "live_within_24h_best_case": best_within,
        "live_within_24h_pct_bounds": [round(within_24h_raw, 2), round(best_pct, 2)] if live else None,
        # Which sources the misses belong to, worst first. Empty when nothing missed (or no live rows).
        "live_over_24h_by_source": over_by_source,
        "live_over_24h_source_count": len(over_by_source),
        "backfill": len(backfill),
        "backfill_median_hours": round(median(backfill), 2) if backfill else None,
        "clock_disagreements": negatives,
        # 纠正过的旧行必须报出来（回了多少条、原始值是多少），否则「页面上的中位变了」无法解释。
        "corrected": corrected,
        "corrected_rows": len(corrected),
        "source_timestamps_after_detection": after_detection,
        "source_timestamps_after_detection_rows": len(after_detection),
        "fastest_sources": fastest,
    }


def ingestion(db: str | Any, *, limit: int = 200000, live_days: int = 7) -> dict[str, Any]:
    """How fast a record reaches the observation ledger - a different question from the radar's speed.

    Round 750 (EVOLUTION-002 R41). `summary()` above measures the events table (disclosure -> an event exists).
    This measures observations (disclosure -> the raw record is in the ledger), and it uses the exact-precision
    sample only: measured 2026-12-11, the recent-window default contained 4,998 day-precision rows and 2 exact
    ones, so its "median" was a two-row figure presented as a distribution.

    The two numbers are printed side by side and never combined: one is what a reader experiences, the other is
    how well the plumbing works. Averaging them would hide both.
    """
    try:
        from .health import _latency_from_rows
    except Exception:  # noqa: BLE001 - a metric must not take the page down
        return {"available": False, "reason": "health module unavailable"}
    # Deliberately not `ObservationLedger`: that constructor ensures the whole schema (`meta`, versions, changes…),
    # which a read-only metric does not need and which fails on a partial or exported ledger. One query is enough.
    try:
        connection = sqlite3.connect(f"file:{db}?mode=ro", uri=True, timeout=15)
        connection.row_factory = sqlite3.Row
        # `_latency_from_rows` calls `row.get(...)`, which a `sqlite3.Row` does not provide, so convert to dicts.
        rows = [dict(row) for row in connection.execute(
            "SELECT first_observed_at, published_at, published_at_precision, discovery_phase"
            " FROM observation WHERE published_at IS NOT NULL AND published_at LIKE '%:%'"
            " ORDER BY first_observed_at DESC LIMIT ?", (int(limit),)).fetchall()]
        connection.close()
    except sqlite3.Error as error:
        return {"available": False, "reason": type(error).__name__}
    data = _latency_from_rows(None, rows)
    data["available"] = data.get("exact_samples", 0) > 0
    # Round 751 (R42). Split by how recent the publication was, because one median blends two different things:
    # measured 2026-12-11, publications from the last 7 days had a median of 29.16 h (n=18) while older ones were
    # catch-up at 941 h (n=93) - and the blended 611 h answered neither question.
    now = datetime.now(timezone.utc)
    live_cut = now - timedelta(days=max(1, int(live_days)))
    live: list[float] = []
    catch_up: list[float] = []
    for row in rows:
        delta = _hours(row["published_at"], row["first_observed_at"])
        if delta is None or delta < 0:
            continue
        published = _moment(row["published_at"])
        if published is None:
            continue
        (live if published >= live_cut else catch_up).append(delta)

    def _half(values: list[float]) -> dict[str, Any]:
        if not values:
            return {"samples": 0, "median_hours": None, "p90_hours": None, "min_hours": None}
        ordered = sorted(values)
        return {"samples": len(ordered),
                "median_hours": round(median(ordered), 2),
                "p90_hours": round(ordered[max(0, min(len(ordered) - 1, int(len(ordered) * 0.9) - 1))], 2),
                "min_hours": round(ordered[0], 2)}

    data["live_days"] = int(live_days)
    data["live"] = _half(live)
    data["catch_up"] = _half(catch_up)
    return data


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
    within_24h = data.get("live_within_24h")
    within_pct = data.get("live_within_24h_pct")
    target_met = data.get("live_24h_target_met")
    if within_pct is not None:
        target_text = "达到95%目标" if target_met else "未达95%目标"
        attainment = (f" · 24h内 {within_24h}/{data.get('live')}（{within_pct:.2f}%，{target_text}）")
    else:
        attainment = " · 24h内 —（无live样本）"
    precision_note = ""
    if data.get("live_exact_time_rows"):
        precision_note += (f" · 精确时间戳 {data.get('live_exact_time_within_24h')}/{data.get('live_exact_time_rows')}"
                           f"（{data.get('live_exact_time_pct'):.2f}%）")
    if data.get("live_date_only_rows"):
        precision_note += (f" · 仅日期 {data.get('live_date_only_rows')} 条（按UTC零点保守计"
                           f"{data.get('live_date_only_over_24h_conservative')}条>24h，日内时刻未知）")
    over_sources = data.get("live_over_24h_by_source") or []
    if over_sources:
        named = " · ".join(
            f'{item["source"]} {item["rows"]}条（最差{item["worst_hours"]:.1f}h）' for item in over_sources[:4])
        rest_rows = sum(int(item["rows"]) for item in over_sources[4:])
        rest_sources = len(over_sources) - 4
        if rest_rows:
            named += f" · 其他 {rest_sources} 个来源共 {rest_rows} 条"
        over_line = (f'<div style="margin-top:6px">超24h的 live 记录来自：{named}'
                     '（与上面同一保守口径，仅日期行按UTC零点计入，未丢弃）</div>')
    else:
        over_line = ""
    backfill_median = data.get("backfill_median_hours")
    backfill_text = f"{backfill_median:,.0f} 小时" if backfill_median is not None else "—"
    fastest = " · ".join(f"{source} {hours:.2f}h" for source, hours in data.get("fastest_sources") or [])
    negatives = int(data.get("clock_disagreements") or 0)
    negative_note = (f' · <span class="muted">{negatives} 条时钟不一致（负时延，不计入中位）</span>'
                     if negatives else "")
    after_detection = int(data.get("source_timestamps_after_detection_rows") or 0)
    if after_detection:
        negative_note += (f' · <span class="muted">{after_detection} 条来源记录修改时间晚于首次观测'
                          '（FPDS last_modified 下界，不是时钟故障；不计入中位）</span>')
    # 纠正过的旧行也要说出口：中位里进了几条、按哪个偏移纠正的。不报出来，读者无法解释这一格与上次的差别。
    corrected = int(data.get("corrected_rows") or 0)
    if corrected:
        offsets = sorted({int(row["offset_hours"]) for row in data.get("corrected") or []})
        negative_note += (f' · <span class="muted">{corrected} 条旧行按源声明时区（+{"+".join(str(o) for o in offsets)}h）'
                          '纠正后计入，库未改写</span>')
    ingest = ingestion(db)
    if ingest.get("available"):
        recent = ingest.get("live") or {}
        old_half = ingest.get("catch_up") or {}
        if recent.get("samples"):
            recent_text = f'<b>{recent["median_hours"]:.2f} 小时</b>（{recent["samples"]} 条）'
        else:
            recent_text = '<span class="muted">最近没有新记录，不印 0</span>'
        old_text = (f'{old_half["median_hours"]:,.0f} 小时（{old_half["samples"]} 条）'
                    if old_half.get("samples") else '—')
        ingest_line = (f'<div style="margin-top:6px">摄取滞后（台账侧，仅精确时间戳）：'
                       f'{ingest.get("live_days", 7)} 天内发布的记录中位 {recent_text}'
                       f' · 更早的旧记录（补课）中位 {old_text}</div>')
    else:
        ingest_line = ('<div style="margin-top:6px">摄取滞后（台账侧）：'
                       '<span class="muted">没有精确时间戳样本，这一格留空而不是印 0</span></div>')
    return (
        '<div class="card" style="margin:16px 0;padding:10px 12px">'
        f'<b>发现时延</b>：实时发现（live）中位 <b>{live_text}</b>（p90 {p90_text}，'
        f'{data.get("live")} 条{attainment}{precision_note}）· 补课（backfill）中位 {backfill_text}（{data.get("backfill")} 条）'
        f'{negative_note}'
        f'{over_line}'
        f'{ingest_line}'
        f'<div class="small muted">最快的来源：{fastest or "—"}。'
        '第一行按<b>披露时刻</b>（source_published_at）算事件侧，衡量「读者多快看到一条变化」；'
        '第二行衡量「原始记录多快进台账」。<b>两个数不相加、不互相替代</b>：'
        'live 是雷达的速度，backfill 是补课窗口的大小，摄取滞后是管线的效率。'
        '见 docs/radar/DISCOVERY_LATENCY.md。</div></div>'
    )
