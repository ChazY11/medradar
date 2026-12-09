"""相位的判据：`live` 与 `backfill` 的分界线，以及由小时数导出相位。

为什么单独一个模块（第 185 轮）
------------------------------
`tools/ops/latency_report.py` 只为了拿 `LIVE_WINDOW_HOURS` 与 `phase_of_hours` 而
`import medradar.intelligence.events.store`——那一次导入要 92 ms，而报告真正干活只有 8 ms。
工具 145 ms 的墙钟时间里，九成以上是导入。

**本模块约束**：不 import 任何仓库内部模块，否则依赖图会连回去。
"""

from __future__ import annotations

LIVE_WINDOW_HOURS = 48


def phase_of_hours(hours: float) -> str:
    """按发布到发现的小时数判相位。判据只有一条线，写在一处。"""
    return "live" if hours <= LIVE_WINDOW_HOURS else "backfill"
