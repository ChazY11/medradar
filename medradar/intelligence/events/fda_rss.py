"""FDA 自己的 RSS：唯一能让 C 网络产生 live 事件的通道。

为什么需要它（第 305 轮实测）
----------------------------
`network_liveness` 把 C 网络 live≈0 的原因量出来了：`openfda_510k` 的**自身滞后 831 小时**
（上游最新 decision_date = 2026-11-29，而当天是 2026-12-12）。批量接口永远晚两周，
所以「披露后 48 小时内看见」在那条路径上**结构上不可能**。

FDA 的 RSS 是另一回事：条目一发布就在里面，`pubDate` 是真实发布时间。实测（2026-12-12）：

    press-releases/rss.xml   200 · 20 条 · 最新 Thu, 03 Dec 2026 11:11:03 EST
    recalls/rss.xml          200 · 20 条 · 最新 Tue, 08 Dec 2026 00:00:00 EST
    medical-devices/rss.xml  404（已下线，不要用）

所以这里是两条源，都属 C 监管：

    fda_press    新闻稿 → 标题命中批准/清关/授权才写成 `regulatory_approval`
    fda_recalls  召回   → 一律 `safety_event`

两条规矩（与其它适配器一致）
----------------------------
1. `pubDate` 进 `source_published_at`，相位由它导出——这条车道因此**可以算发现延迟**。
2. 不命中就跳过，不许为了凑数把"FDA 发布了一份指南"写成批准。宁可少写一条。

`pubDate` 带 EST/EDT 字样，`parsedate_to_datetime` 能直接解析成带时区的时刻，
所以不需要 `SOURCE_TZ` 那种按源声明偏移的补丁。
"""

from __future__ import annotations

import re
from typing import Any, Iterable

from .news_rss import fetch_feed
from .schema import Entity, Event, Evidence

#: 两条源的地址。`medical-devices` 那条实测 404，不要再加。
FEEDS: dict[str, str] = {
    "fda_press": "https://www.fda.gov/about-fda/contact-fda/stay-informed/rss-feeds/press-releases/rss.xml",
    "fda_recalls": "https://www.fda.gov/about-fda/contact-fda/stay-informed/rss-feeds/recalls/rss.xml",
}

#: 只有真的说了"批准/清关/授权"的新闻稿才算监管批准。实测 FDA 新闻稿里大量是
#: 政策、任命、警告信——把它们算成批准，就是拿条目数冒充情报。
_APPROVAL = re.compile(
    r"\b(approv\w*|clearance|clears?|authoriz\w*|granted)\b", re.I)

#: 与器械无关的新闻稿（食品、烟草、兽药、COVID 检测政策）不写事件。
_DEVICE = re.compile(
    r"\b(device|devices|implant|stent|catheter|pacemaker|prosthe\w*|diagnostic|"
    r"assay|scanner|ultrasound|mri|ventilator|insulin pump|surgical|orthopedic)\b", re.I)


def events_from_items(source_id: str, items: Iterable[dict[str, Any]]) -> list[Event]:
    """把一条 FDA RSS 的条目转成事件。不命中就丢掉，不猜。"""
    out: list[Event] = []
    for item in items:
        title = str(item.get("title") or "").strip()
        link = str(item.get("url") or item.get("link") or "").strip()
        published = str(item.get("published") or "").strip()
        if not title or not link:
            continue
        # 第 306 轮实测：recalls 源里混着**食品**召回（麦片、兔粮、宠物食品）。
        # 这台雷达只看器械，所以召回也必须过器械词这道筛——否则 C 网络会被食品噪声填满。
        if not _DEVICE.search(title):
            continue
        if source_id == "fda_recalls":
            event_type = "safety_event"
            summary = f"美国 FDA 召回公告 · {title}. 这是已发生的召回，不是批准。"
            status = "completed"
            confidence = 0.9
        else:
            # 新闻稿：只有批准类、且提到器械的，才立成事件。
            if not _APPROVAL.search(title) or not _DEVICE.search(title):
                continue
            event_type = "regulatory_approval"
            summary = f"美国 FDA 新闻稿 · {title}. 取自 FDA 自己的发布，不是批量数据的回填。"
            status = "completed"
            confidence = 0.9
        day = published[:10] or None
        out.append(Event(
            event_type=event_type,
            title=f"FDA：{title}"[:300],
            summary=summary[:1200],
            entities=[
                Entity(name="U.S. Food and Drug Administration", role="regulator", raw="FDA"),
                # 同一天可能有多条；身份取链接 slug，不从标题猜。
                Entity(name=(link.rstrip("/").rsplit("/", 1)[-1] or title)[:120], role="notice", raw=link),
            ],
            evidence=[Evidence(url=link, source_type=source_id, published_at=published or None,
                               quote=title[:200], location="FDA RSS")],
            event_date=day,
            event_date_precision="day" if day else "unknown",
            source_published_at=published or None,
            status=status,
            confidence=confidence,
        ))
    return out


def collect(source_id: str, *, timeout: float = 45.0) -> list[Event]:
    url = FEEDS.get(source_id)
    if not url:
        return []
    return events_from_items(source_id, fetch_feed(source_id, url, timeout=timeout))
