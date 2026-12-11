"""The research queue as a **readout**, not a legend.

**为什么这算一轮产品工作。** L3（自主研究）在这份台账上空了三十轮，而页面上没有任何一个数字说得出「队列有多深、
每小时产出多少、上一次研究跑在什么时候」。于是它既像坏了、又像没坏——**没有读数的流水线无法被判断**。

实测 2026-12-11（修完窗口与翻页之后）：

    DONE 34 / PENDING 13 / 报告 34 份 · 一次 pass 消化 4 条（worker `--limit 4`，每 30 分钟一次）
    → 13 条待办约 4 个 pass 排空，小时产出约 8 份

这里只做读数：四个数字 + 一句排空估计。不猜、不美化：`PENDING` 为 0 时说「队列已空」而不是「没有待办所以健康」，
因为这两种状态在**产品**上不是一回事。
"""
from __future__ import annotations

import sqlite3
from datetime import datetime, timezone
from pathlib import Path


def _ro(path: str | Path) -> sqlite3.Connection:
    handle = sqlite3.connect(f"file:{path}?mode=ro", uri=True, timeout=30)
    handle.row_factory = sqlite3.Row
    return handle


def summary(db: str | Path, *, hours: float = 6.0) -> dict:
    """Queue depth by state, reports total, and how many reports were produced in the last `hours`."""
    now = datetime.now(timezone.utc)
    connection = _ro(db)
    try:
        states = {str(row["state"]): int(row["n"]) for row in
                  connection.execute("SELECT state, COUNT(*) AS n FROM research_task GROUP BY 1")}
        reports = 0
        recent = 0
        last_at = None
        try:
            reports = int(connection.execute("SELECT COUNT(*) FROM research_report").fetchone()[0])
            for row in connection.execute("SELECT generated_at FROM research_report ORDER BY generated_at DESC LIMIT 400"):
                stamp = str(row["generated_at"] or "")
                if not stamp:
                    continue
                if last_at is None:
                    last_at = stamp
                try:
                    moment = datetime.fromisoformat(stamp.replace("Z", "+00:00"))
                except ValueError:
                    continue
                if moment.tzinfo is None:
                    moment = moment.replace(tzinfo=timezone.utc)
                if (now - moment).total_seconds() / 3600 <= hours:
                    recent += 1
        except sqlite3.Error:
            # 表不在或列名变了：报告 `—`，不要假装 0 份
            reports = -1
    finally:
        connection.close()
    pending = states.get("PENDING", 0) + states.get("LEASED", 0)
    per_hour = round(recent / hours, 2) if reports >= 0 and hours > 0 else None
    return {"states": states, "pending": pending, "reports": reports, "recent": recent,
            "reports_per_hour": per_hour, "window_hours": hours, "last_report_at": last_at,
            "checked_at": now.isoformat(timespec="seconds")}


def block(db: str | Path) -> str:
    """One paragraph for `/ops`. Failure renders the reason, never a zero that looks healthy."""
    try:
        data = summary(db)
    except Exception as error:  # noqa: BLE001 - a readout is not worth a 500
        return (f'<p class="small muted">研究队列读数失败：{type(error).__name__}——'
                f'这不等于队列为空。</p>')
    states = ", ".join(f"{name} {count}" for name, count in sorted(data["states"].items())) or "无任务"
    if data["reports"] < 0:
        reports_line = "报告表读不出来（不是 0 份）"
    else:
        rate = "—" if data["reports_per_hour"] is None else f"{data['reports_per_hour']:.2f} 份/小时"
        reports_line = f"{data['reports']} 份 · 近 {data['window_hours']:.0f} 小时 {data['recent']} 份（{rate}）"
    if data["pending"] == 0:
        drain = "队列已空：没有待研究主体。"
    else:
        # 一次 pass 的产出量是编排参数（worker --limit），这里不猜它，只给「按当前产出速率约几小时」。
        if data["reports_per_hour"]:
            drain = f"按近 {data['window_hours']:.0f} 小时的产出速率，排空约 {data['pending'] / data['reports_per_hour']:.1f} 小时。"
        else:
            drain = f"{data['pending']} 条待研究，但近期没有产出——队列在涨，研究没有在跑。"
    return (f'<p class="small muted"><b>L3 研究队列</b> · {states} · {reports_line}<br>{drain}</p>')
