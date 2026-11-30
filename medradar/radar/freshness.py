"""How old is what the page is showing?

Why this is a module and not three sentences
--------------------------------------------
Round 68 gave one table (`maude_code_scope`) an age line, round 73 asked whether that wording is enough, and there are more
than one of these: the MAUDE sweep carries `swept_at`, the product-code classification and the specialty stats carry **no
timestamp at all**. Written separately, three call sites would drift into three thresholds and three phrasings - the same
mistake this project has removed four times.

So: one table of precomputed things, one age vocabulary, one place that decides what a reader is told.
"""

from __future__ import annotations

from datetime import datetime, timezone
from typing import Any

#: Measured cadence of the nightly that rebuilds these: one run a night. Anything older than a night and a half did not run.
FRESH_HOURS = 36.0
#: Past a week, the number is not current by any reading.
OLD_HOURS = 24.0 * 7

#: name, table, timestamp column (None = the table records no time), what the number is used for.
TABLES: tuple[tuple[str, str, str | None, str], ...] = (
    ("maude_code_scope", "maude_code_scope", "computed_at",
     "公司页「产品码口径」那个总数"),
    ("failure_sweep", "failure_sweep", "swept_at",
     "哪些产品码的失效窗口扫过、扫过是不是空的"),
    ("product_code_class", "product_code_class", None,
     "产品码归到哪个技术领域"),
    ("specialty_stats", "specialty_stats", None,
     "领域页的分布表"),
)


def parse(stamp: Any) -> datetime | None:
    text = str(stamp or "").strip()
    if not text:
        return None
    try:
        when = datetime.fromisoformat(text.replace("Z", "+00:00"))
    except ValueError:
        return None
    return when if when.tzinfo else when.replace(tzinfo=timezone.utc)


def hours_since(stamp: Any, *, now: datetime | None = None) -> float | None:
    when = parse(stamp)
    if when is None:
        return None
    return ((now or datetime.now(timezone.utc)) - when).total_seconds() / 3600.0


def level(hours: float | None) -> str:
    """fresh / stale / old / unknown. `unknown` is not a verdict about the data, only about our knowledge of it."""
    if hours is None:
        return "unknown"
    if hours < FRESH_HOURS:
        return "fresh"
    if hours < OLD_HOURS:
        return "stale"
    return "old"


def phrase(hours: float | None) -> str:
    """One vocabulary for every age on the site."""
    if hours is None:
        return "没有记时间——新旧无法判断，所以我们不猜"
    if hours < 1:
        return "刚刚"
    if hours < FRESH_HOURS:
        return f"{hours:.0f} 小时前"
    if hours < OLD_HOURS:
        return (f"{hours / 24:.0f} 天前——比夜间任务的一次运行还旧，"
                "可能是那一晚没跑成功")
    return f"{hours / 24:.0f} 天前——太旧了，别把这个数当现在的"


def tables(store: Any, *, now: datetime | None = None) -> list[dict[str, Any]]:
    """Every precomputed thing the pages read, with its age and what breaks if it is wrong."""
    out: list[dict[str, Any]] = []
    for name, table, column, purpose in TABLES:
        row: dict[str, Any] = {"name": name, "table": table, "purpose": purpose,
                               "rows": None, "newest": None, "oldest": None,
                               "hours": None, "level": "unknown", "phrase": phrase(None)}
        try:
            if column:
                count, newest, oldest = store.conn.execute(
                    f"SELECT COUNT(*), MAX({column}), MIN({column}) FROM {table}").fetchone()
                row["newest"], row["oldest"] = newest, oldest
                hours = hours_since(newest, now=now)
            else:
                count = store.conn.execute(f"SELECT COUNT(*) FROM {table}").fetchone()[0]
                hours = None
            row["rows"] = int(count or 0)
            row["hours"] = round(hours, 2) if hours is not None else None
            row["level"] = level(hours)
            row["phrase"] = phrase(hours)
        except Exception as error:  # noqa: BLE001 - a missing table is reported, not raised
            row["level"] = "unknown"
            row["phrase"] = f"读不出来（{type(error).__name__}）"
        out.append(row)
    return out


def worst(rows: list[dict[str, Any]]) -> str:
    """The single verdict for the page: the worst of the parts, because a reader acts on the weakest link."""
    order = ["old", "stale", "unknown", "fresh"]
    for want in order:
        if any(row["level"] == want for row in rows):
            return want
    return "unknown"


__all__ = ["FRESH_HOURS", "OLD_HOURS", "TABLES", "hours_since", "level", "parse", "phrase", "tables", "worst"]
