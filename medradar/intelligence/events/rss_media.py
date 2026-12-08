"""行业媒体 RSS → B 网络（媒体与长尾）。

为什么要有这条通用车道
--------------------
B 网络此前只有三个各自写死的抓取器，产出的量很小（实测 2026-12-09：`news_medtechdive` 5 条、`news_mdo` 2 条、
`news_prnews_health` 6 条）。而行业媒体的 RSS 里带着**真实的 `pubDate`**——这是能算发现延迟的时间戳，
不像政府采购那样只能给下界。

探测结果（2026-12-09，`tc`）：

    MedTech Dive   https://www.medtechdive.com/feeds/news/   200 · 10 条 · pubDate 齐全（已在用其网页，重复不入）
    MedCity News   https://medcitynews.com/feed/             200 · 30 条
    DeviceTalks    https://www.devicetalks.com/feed/         200 ·  3 条
    MassDevice / Fierce*                                     403 / 522（拒绝自动访问，不用）

两条必须守住的规矩
------------------
1. **`pubDate` 是发布时间，不是我们取数的时间**：它进 `source_published_at`，相位由它导出。
2. **标题里必须出现器械词**（与巨潮同一条规矩）：健康科技媒体大量报道药物与支付，不筛就是噪声。
"""

from __future__ import annotations

import re
import urllib.request
from datetime import datetime, timezone
from email.utils import parsedate_to_datetime
from typing import Any, Iterable

from .schema import Event, Entity, Evidence

#: feed 清单。`source_id` 决定台账里的一行；`name` 是给人看的媒体名。
FEEDS: tuple[dict[str, str], ...] = (
    {"source_id": "news_medcity", "name": "MedCity News", "url": "https://medcitynews.com/feed/"},
    {"source_id": "news_devicetalks", "name": "DeviceTalks", "url": "https://www.devicetalks.com/feed/"},
)

#: 器械词：与 `cninfo.py` 同一套判据思路，宁可窄一点——B 网络的噪声主要是"不是器械"。
DEVICE_TOKENS = (
    "device", "devices", "implant", "catheter", "stent", "surgical", "robot", "robotic",
    "diagnostic", "imaging", "monitor", "pacemaker", "insulin pump", "prosthe", "endoscop",
    "wearable", "sensor", "ivd", "assay", "ultrasound", "mri", "ct ", "ventilator", "dialys",
)

#: 产品类词 → product_launch；其余 → corporate_change。
LAUNCH_TOKENS = ("launch", "approv", "clearance", "ce mark", "510(k)", "pma", "first-in-human", "trial")

_ITEM = re.compile(r"<item>(.*?)</item>", re.S)
_TAG = {
    "title": re.compile(r"<title>(?:<!\[CDATA\[)?(.*?)(?:\]\]>)?</title>", re.S),
    "link": re.compile(r"<link>(.*?)</link>", re.S),
    "pubDate": re.compile(r"<pubDate>(.*?)</pubDate>", re.S),
    "description": re.compile(r"<description>(?:<!\[CDATA\[)?(.*?)(?:\]\]>)?</description>", re.S),
}


def _text(item: str, tag: str) -> str:
    match = _TAG[tag].search(item)
    if not match:
        return ""
    return re.sub(r"<[^>]+>", "", match.group(1)).strip()


def _published(raw: str) -> datetime | None:
    # RSS 里 `-05`（缺分钟）是合法写法，但 `parsedate_to_datetime` 会把它读成 `-00:05`。
    # 实测第 176 轮：`Tue, 08 Dec 2026 15:27:07 -05` 被解析成 `2026-12-08T15:27:07-00:05`——时间因此偏了 5 小时。
    import re as _re

    cleaned = _re.sub(r"([+-]\d{2})$", r"\g<1>00", str(raw or "").strip())
    try:
        moment = parsedate_to_datetime(cleaned)
    except (TypeError, ValueError):
        return None
    if moment is None:
        return None
    return moment if moment.tzinfo else moment.replace(tzinfo=timezone.utc)


def is_device_headline(title: str) -> bool:
    text = str(title or "").casefold()
    return any(token in text for token in DEVICE_TOKENS)


def classify(title: str) -> str:
    text = str(title or "").casefold()
    return "product_launch" if any(token in text for token in LAUNCH_TOKENS) else "corporate_change"


def parse(xml: str, *, feed: dict[str, str], limit: int = 30) -> list[Event]:
    out: list[Event] = []
    for chunk in _ITEM.findall(xml)[:limit]:
        title = _text(chunk, "title")
        link = _text(chunk, "link")
        moment = _published(_text(chunk, "pubDate"))
        if not title or not link or not is_device_headline(title):
            continue
        out.append(Event(
            event_type=classify(title),
            title=f"{feed['name']}：{title}"[:300],
            summary=(f"行业媒体 {feed['name']} · {title}")[:1200],
            entities=[Entity(name=feed["name"], role="notice", raw=link)],
            evidence=[Evidence(
                url=link,
                source_type=feed["source_id"],
                published_at=moment.isoformat(timespec="seconds") if moment else None,
                quote=title[:200],
                location=f"RSS {feed['url']}",
            )],
            event_date=moment.date().isoformat() if moment else None,
            event_date_precision="day" if moment else "unknown",
            source_published_at=moment.isoformat(timespec="seconds") if moment else None,
            status="completed",
            confidence=0.8,
            importance=0.45,
            discovery_phase=("live" if moment and
                             (datetime.now(timezone.utc) - moment).total_seconds() <= 48 * 3600
                             else "backfill"),
            extra={"feed": feed["source_id"], "media": feed["name"]},
        ))
    return out


def fetch(url: str, *, getter: Any = None) -> str:
    if getter is not None:
        return getter(url)
    request = urllib.request.Request(url, headers={"User-Agent": "MedRadar/1.0 (media monitoring)"})
    with urllib.request.urlopen(request, timeout=45) as response:  # noqa: S310 - fixed hosts, https
        return response.read().decode("utf-8", errors="replace")


def collect(*, limit: int = 30, getter: Any = None,
            feeds: Iterable[dict[str, str]] | None = None) -> dict[str, list[Event]]:
    """按 feed 返回事件，便于逐个登记台账（一个 feed 一行）。"""
    result: dict[str, list[Event]] = {}
    for feed in (feeds or FEEDS):
        try:
            xml = fetch(feed["url"], getter=getter)
        except Exception:  # noqa: BLE001 - 单个 feed 失败不该让整轮失败
            result[feed["source_id"]] = []
            continue
        result[feed["source_id"]] = parse(xml, feed=feed, limit=limit)
    return result
