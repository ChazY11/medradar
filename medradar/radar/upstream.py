"""R33: a source that falls behind must say so by itself.

R32 built `tools/ops/upstream_lag.py` and it immediately found something a human had not: `openfda_maude` was 18
days behind its own upstream because the query asked for an arbitrary page of a wide window. The tool works - and
it only works when someone remembers to run it, which is the same failure it just found.

So the check becomes a timer (writes one JSON file), and `/ops` reads the file. That split matters: the page must
not make four outbound HTTP calls while rendering, and a network probe must not be able to slow a page down or
turn a 500 into a metrics outage.

Three things this reader must get right, each a way of lying:

* **stale data** - a file from two days ago shown as if it were today's. Age is printed, and past a threshold the
  block says the probe is not running instead of showing last week's verdicts as current.
* **a missing file** - prints that the probe has not run, not "0 behind".
* **BEHIND must be loud** - the whole point is that a lagging source is visible without being asked about, so it
  is named in the first line, not buried in a table.
"""
from __future__ import annotations

import json
from datetime import datetime, timezone
from pathlib import Path
from typing import Any

#: Past this many hours the file stops being evidence about today.
STALE_AFTER_HOURS = 30.0


def read(path: str | Path) -> dict[str, Any]:
    """The last probe result, with its age. Never raises."""
    target = Path(str(path))
    if not target.is_file():
        return {"available": False, "reason": "还没跑过（文件不存在）"}
    try:
        payload = json.loads(target.read_text(encoding="utf-8"))
    except (OSError, ValueError) as error:
        return {"available": False, "reason": f"文件读不出来：{type(error).__name__}"}
    checked = payload.get("checked_at")
    age_hours = None
    if checked:
        try:
            # **Both sides must be aware, or the arithmetic raises.** `datetime.now()` is naive; the file now
            # carries `+00:00` (R34 fixed the writer), and subtracting the two raises TypeError - which the ops
            # guard swallowed, so the card silently disappeared for one deploy. A fixed clock is a clock, not a
            # one-line edit.
            stamp = datetime.fromisoformat(str(checked).replace("Z", "+00:00"))
            if stamp.tzinfo is None:
                stamp = stamp.replace(tzinfo=timezone.utc)  # an older file, written in local time
            age_hours = (datetime.now(timezone.utc) - stamp).total_seconds() / 3600
            # A negative age means the stamp was written in local time by an older build; clamp rather than
            # print "-7.9 hours" - the number must not look like a finding when it is a clock mismatch.
            age_hours = max(0.0, age_hours)
        except ValueError:
            age_hours = None
    rows = payload.get("rows") or []
    return {
        "available": True,
        "checked_at": checked,
        "age_hours": round(age_hours, 1) if age_hours is not None else None,
        "stale": bool(age_hours is not None and age_hours > STALE_AFTER_HOURS),
        "rows": rows,
        "behind": [row.get("source") for row in rows if row.get("verdict") == "BEHIND"],
        "unknown": [row.get("source") for row in rows if row.get("verdict") == "UNKNOWN"],
    }


def block(path: str | Path) -> str:
    """One card for `/ops`. A dash beats a confident zero when the probe has not run."""
    data = read(path)
    if not data.get("available"):
        return ('<div class="card" style="margin:16px 0;padding:10px 12px">'
                f'<b>上游滞后</b>：<span class="muted">{data.get("reason")}——'
                '没查过不等于没落后</span></div>')

    behind = data["behind"]
    if behind:
        headline = ('<b>上游滞后</b>：<b style="color:#b45309">'
                    + "、".join(behind) + ' 落后于上游</b>')
    else:
        headline = '<b>上游滞后</b>：没有落后的源（上游最新一条我们都有）'

    age = data.get("age_hours")
    if data.get("stale"):
        age_text = f'<b style="color:#b45309">探测已过期 {age:.1f} 小时前的数据</b>'
    elif age is not None:
        age_text = f'{age:.1f} 小时前探测'
    else:
        age_text = '探测时间未知'

    cells = []
    for row in data["rows"]:
        gap = row.get("upstream_ahead_days")
        verdict = row.get("verdict") or "UNKNOWN"
        style = ' style="color:#b45309"' if verdict == "BEHIND" else ""
        cells.append(
            f'<span{style}>{row.get("source")} {row.get("upstream_newest") or "—"}'
            f'（{"差 " + str(gap) + " 天" if gap is not None else "无法比较"} · {verdict}）</span>')
    detail = " · ".join(cells)
    unknown = data.get("unknown") or []
    unknown_note = (f'<div class="small muted">{len(unknown)} 个源这次没问出来：{"、".join(unknown)}</div>'
                    if unknown else "")
    return ('<div class="card" style="margin:16px 0;padding:10px 12px">'
            f'{headline} <span class="muted">· {age_text}</span>'
            f'<div class="small muted">{detail}</div>{unknown_note}'
            '<div class="small muted">由 medradar-upstream-lag.timer 每 6 小时探测一次，写 radar 目录下的 '
            'upstream_lag.json；页面只读文件，不在渲染时发外网请求。</div></div>')
