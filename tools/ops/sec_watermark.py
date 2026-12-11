"""A fixed `--since` window silently drops filings when a run is skipped.

第 312 轮实测（生产）：`scan_commercial_events.py --watchlist --since $(date -d '3 days ago')`
在 40 家监测名单上，最近 3 天只有 **1 家**有申报，而扫描账本连着 6 轮写 `found=0`。
两个事实并不矛盾（有申报 ≠ 构成事件），但暴露了一个真风险：

    窗口是**滑动**的，一旦某轮没跑（定时器停、部署重启、上游 429），
    那几天里发布的 8-K 就永远落在窗口之外——**永久丢失，且不留任何痕迹**。

修法：按公司记**水位**（该公司最后一次被成功扫描到的申报日期）。
下一轮的 `since` 取「水位 - 回看天数」；第一次扫某家公司时用默认回看（30 天）。
水位只在**该轮成功**时前进，失败不动——这样失败会让窗口自动变宽，而不是把空档让过去。
"""

from __future__ import annotations

import json
from datetime import date, timedelta
from pathlib import Path

#: 第一次见到某家公司时回看多久（天）。够覆盖一年里最稀疏的申报节奏之外的近期窗口。
DEFAULT_LOOKBACK_DAYS = 30

#: 水位倒退时的安全边界：即使水位很旧，也不一次性拉超过这么多天（避免某天全量重扫）。
MAX_LOOKBACK_DAYS = 365


def load_watermarks(path: str | Path) -> dict[str, str]:
    """{cik: 'YYYY-MM-DD'}。读不到就空表——宁可从默认回看开始，也不猜。"""
    target = Path(path)
    if not target.is_file():
        return {}
    try:
        raw = json.loads(target.read_text(encoding="utf-8"))
    except (OSError, ValueError):
        return {}
    if not isinstance(raw, dict):
        return {}
    return {str(k): str(v) for k, v in raw.items() if isinstance(v, str) and v}


def save_watermarks(path: str | Path, marks: dict[str, str]) -> None:
    Path(path).write_text(json.dumps(marks, ensure_ascii=False, indent=2, sort_keys=True), encoding="utf-8")


def since_for(cik: int | str, marks: dict[str, str], *, today: date | None = None,
              lookback_days: int = DEFAULT_LOOKBACK_DAYS) -> str:
    """这家公司这一轮该从哪天开始看。

    * 没有水位 → `today - lookback_days`（第一次扫描）
    * 有水位   → 水位本身（**不回退**一点：上一轮已看过那一天，重复不会丢东西，扫描器自己幂等）
    """
    day = today or date.today()
    stored = marks.get(str(cik))
    floor = day - timedelta(days=MAX_LOOKBACK_DAYS)
    if not stored:
        return (day - timedelta(days=lookback_days)).isoformat()
    try:
        start = date.fromisoformat(stored)
    except ValueError:
        return (day - timedelta(days=lookback_days)).isoformat()
    if start < floor:
        start = floor
    return start.isoformat()


def newest_filed_date(filings) -> str | None:
    """申报列表里最新的**工作日**（`Filing.filed`，形如 `2026-11-20`）。

    第 312 轮实测踩到的坑：字段名是 `filed`，不是 `filed_at`。写错之后
    生成器抛 AttributeError，被调用处的 `except Exception` 静默吞掉，
    于是水位永远是空文件、扫描器每轮都在重扫同一段——**而日志里一切正常**。
    所以这里用 `getattr` 只认 `filed`，并把解析做成纯函数以便测试。
    """
    dates: list[str] = []
    for item in filings or ():
        value = str(getattr(item, "filed", "") or "")[:10]
        if len(value) == 10 and value[4] == "-" and value[7] == "-":
            dates.append(value)
    return max(dates) if dates else None


def advance(marks: dict[str, str], cik: int | str, newest: str | None) -> dict[str, str]:
    """成功后把水位推到**见过的最新申报日**；没有申报就不动（窗口自然变宽）。"""
    if not newest:
        return marks
    key = str(cik)
    current = marks.get(key)
    if current is None or newest > current:
        marks[key] = newest
    return marks
