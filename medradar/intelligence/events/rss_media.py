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
from pathlib import Path

import urllib.error
import urllib.request
from datetime import datetime, timezone
from email.utils import parsedate_to_datetime
from typing import Any, Iterable

from .schema import Event, Entity, Evidence

#: feed 清单。`source_id` 决定台账里的一行；`name` 是给人看的媒体名。
#: `device_only` 表示"这个媒体本身就只报道器械"。对这类 feed **不再按标题器械词过滤**——
#: 第 177 轮实测：MedCity News 的 30 条标题里**没有一条**是器械新闻（健康 IT/支付/药物），
#: 而它唯一"通过"筛的是 `Project Operational` 里的 `ct ` 造成的假阳性。
#: 一个不覆盖器械的媒体留在名单里，只会稀释 B 网络；换掉它，并把过滤规则交给 feed 的性质决定。
FEEDS: tuple[dict[str, str], ...] = (
    {"source_id": "news_devicetalks", "name": "DeviceTalks", "url": "https://www.devicetalks.com/feed/",
     "device_only": "1"},
    {"source_id": "news_mpo", "name": "MPO Magazine",
     "url": "https://www.mpo-mag.com/feed/", "device_only": "1"},
    {"source_id": "news_odt", "name": "Orthopedic Design & Technology",
     "url": "https://www.odtmag.com/feed/", "device_only": "1"},
)

#: 器械词：与 `cninfo.py` 同一套判据思路，宁可窄一点——B 网络的噪声主要是"不是器械"。
DEVICE_TOKENS = (
    "device", "devices", "implant", "catheter", "stent", "surgical", "robot", "robotic",
    "diagnostic", "imaging", "monitor", "pacemaker", "insulin pump", "prosthe", "endoscop",
    # `"ct "` 会把 `Project Operational` 判成器械（实测假阳性），必须写成完整的 `ct scan` / `ct scanner`。
    "wearable", "sensor", "ivd", "assay", "ultrasound", "mri", "ct scanner", "ct scan",
    "ventilator", "dialys",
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
    import html as _html

    match = _TAG[tag].search(item)
    if not match:
        return ""
    # RSS 里 `&#8217;` 是弯引号、`&#038;` 是 &：不还原，事件标题里就留着实体（实测第 177 轮）。
    value = _html.unescape(match.group(1))
    value = re.sub(r"</?[A-Za-z][^>]*>", " ", value)
    value = re.sub(r"[\u200b\u200c\u200d\ufeff]", "", value)
    return re.sub(r"\s+", " ", value).strip()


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
        if not title or not link:
            continue
        if not feed.get("device_only") and not is_device_headline(title):
            continue
        out.append(Event(
            event_type=classify(title),
            title=f"{feed['name']}：{title}"[:300],
            summary=(f"行业媒体 {feed['name']} · {title}")[:1200],
            # 标识必须是**这一条**的，不是这个 feed 的：用 feed 名会让同一 feed 的所有条目拿到同一个
            # `event_id` 并互相覆盖（实测第 177 轮：10 条观测只剩 1 条事件）。这与 MHRA/Health Canada 是同一个坑。
            entities=[Entity(name=link.rstrip("/").rsplit("/", 1)[-1][:120] or title[:120],
                             role="notice", raw=link)],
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


#: 第 193 轮：三份 feed 都实测支持条件请求（304 · 0 字节）。
#: ETag 存在 `cache_dir/<slug>.etag`，正文存在 `cache_dir/<slug>.xml`；
#: 304 时复用本地副本。`cache_dir=None`（默认）就退回老行为，不缓存、不协商。
_ETAG_MEMORY: dict[str, str] = {}


def _slug(url: str) -> str:
    """按完整 URL 取稳定短名。

    **踩过的坑**：第一版用 `url.rsplit("/", 2)[-2]`，而三份 feed 的路径都以 `/feed/` 结尾，
    于是三个源算出来都是 `feed` —— etag 与本地副本会互相覆盖，等于把一个源的缓存发给另一个源。
    现在取主机名 + URL 的短哈希，三份必然不同。
    """
    import hashlib

    digest = hashlib.sha256(url.encode("utf-8")).hexdigest()[:10]
    host = url.split("//", 1)[-1].split("/", 1)[0].replace("www.", "")
    return "".join(ch if ch.isalnum() or ch == "-" else "-" for ch in host)[:40] + "-" + digest


def fetch(url: str, *, getter: Any = None, cache_dir: str | Path | None = None) -> str:
    if getter is not None:
        return getter(url)
    headers = {"User-Agent": "MedRadar/1.0 (media monitoring)"}
    etag = _ETAG_MEMORY.get(url, "")
    body_path = etag_path = None
    if cache_dir is not None:
        base = Path(cache_dir) / _slug(url)
        body_path = base.with_suffix(".xml")
        etag_path = base.with_suffix(".etag")
        if not etag and etag_path.is_file():
            try:
                etag = etag_path.read_text(encoding="utf-8").strip()
            except OSError:
                etag = ""
        if etag:
            headers["If-None-Match"] = etag

    request = urllib.request.Request(url, headers=headers)
    try:
        with urllib.request.urlopen(request, timeout=45) as response:  # noqa: S310 - fixed hosts, https
            payload = response.read().decode("utf-8", errors="replace")
            fresh = response.headers.get("ETag") or ""
    except urllib.error.HTTPError as error:
        if error.code == 304 and body_path is not None and body_path.is_file():
            try:
                return body_path.read_text(encoding="utf-8", errors="replace")
            except OSError:
                pass
        raise

    if fresh:
        _ETAG_MEMORY[url] = fresh
        if etag_path is not None:
            try:
                etag_path.parent.mkdir(parents=True, exist_ok=True)
                etag_path.write_text(fresh, encoding="utf-8")
            except OSError:
                pass
    if body_path is not None:
        try:
            body_path.parent.mkdir(parents=True, exist_ok=True)
            body_path.write_text(payload, encoding="utf-8")
        except OSError:
            pass
    return payload


def collect(*, limit: int = 30, getter: Any = None,
            feeds: Iterable[dict[str, str]] | None = None,
            cache_dir: str | Path | None = None) -> dict[str, list[Event]]:
    """按 feed 返回事件，便于逐个登记台账（一个 feed 一行）。"""
    result: dict[str, list[Event]] = {}
    for feed in (feeds or FEEDS):
        try:
            xml = fetch(feed["url"], getter=getter, cache_dir=cache_dir)
        except Exception:  # noqa: BLE001 - 单个 feed 失败不该让整轮失败
            result[feed["source_id"]] = []
            continue
        result[feed["source_id"]] = parse(xml, feed=feed, limit=limit)
    return result
