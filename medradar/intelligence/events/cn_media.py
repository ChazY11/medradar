"""中文医疗器械媒体：补上「中国行业动态」的中文半边。

Round 119 的可达性实测（都是真的打过去的结果）：

    器械之家 qixieke.com      200 ✓
    健康界 cn-healthcare.com  200 ✓
    梅斯医学 medsci.cn        200 ✓
    医械汇 yixiehui.com       200 ✓
    动脉网 vcbeat.net         连接失败
    NMPA                      412（反爬）
    SSE 公告接口              各变体 total=0（接口已变/需会话）

所以这一层先接**器械之家**：中国器械行业的垂直媒体，列表页给出中文标题与详情链接。它是**线索层**，置信度与 RSS 同级（0.45）——
中文行业媒体的标题同样是二手转述，必须能回溯到交易所公告或监管记录才算确认。

时间处理的一条硬规矩：列表页没有时间。只有当标题命中交易词、才去抓那一篇正文取日期；取不到就把 `event_date` 留空
（精度 `unknown`），**绝不拿今天顶上**——那会让"发现延迟"变成谎言。

标题在页面的哪儿（2026-12-18 实测，这条车道曾经**看不见当天**的文章）
--------------------------------------------------------------------
`_ANCHOR` 只认「链接标签里直接就是文字」的写法：

    <a target="_blank" class="mask" href="/Font/index/detailPage.html?id=3778-145">从单一消融设备到…</a>

而首页最新的十条是另一种写法，标题不在 `<a>` 里，在同一个 `<li>` 的 `<h5>` 里：

    <li class="flex-row">
      <a href="/Font/index/detailPage.html?id=3786-142" target="_blank"></a>
      <div class="right-content flex-column"><h5>美敦力CEO：加大并购</h5>…

实测（2026-12-18 取首页 33,902 字节）：`list_articles` 只返回 **3** 条——全都是上面的「精选」旧闻
（id 3778 / 3763 / 3773），而当天列表里的 id 3786「美敦力CEO：加大并购」（相对时间「5小时前」、
命中 `acquisition` 词表）**一条都没进来**。列表被读成三条旧闻，等于这条中文车道没有发现能力。
现在两种写法都读，列表条目排在前面（首页列表按新旧倒序），并对标题做实体解码与零宽字符清理。

修完当场实测（2026-12-18，真打过去，不是构造样本）：

    修前（只有卡片）  3 条 → 1 个事件，日期 2026-11-11，phase=backfill
    修后             10 条 → 5 个事件，当天头条「美敦力CEO：加大并购」日期 **2026-12-18**、phase=live

日期仍然取自文章正文，取不到就留空（`unknown`）；上面那个 12-18 是正文里读到的，不是拿今天顶的。
"""
from __future__ import annotations

import html
import re
import urllib.error
import urllib.request
from datetime import datetime, timezone
from typing import Iterable

from .schema import Entity, Event, Evidence

USER_AGENT = ("Mozilla/5.0 (Windows NT 10.0; Win64; x64) AppleWebKit/537.36 (KHTML, like Gecko) "
              "Chrome/120.0 Safari/537.36")

SITES: dict[str, dict[str, str]] = {
    "cn_qixieke": {
        "url": "https://www.qixieke.com/",
        "base": "https://www.qixieke.com",
        "label": "器械之家",
    },
}

#: 与 hkex 同一套中文词表（按词义而不是单字）。
_RULES: tuple[tuple[str, re.Pattern[str], str], ...] = (
    ("acquisition", re.compile(r"(收购|并购|私有化|要约收购|控股|入股)"), "completed"),
    ("divestiture", re.compile(r"(出售|剥离|分拆|转让股权)"), "completed"),
    ("investment", re.compile(r"(融资|投资|认购|增资|基石|领投|亿元)"), "announced"),
    ("licensing", re.compile(r"(技术许可|专利许可|授权生产|合作协议|战略合作|框架协议|联合实验室|牵手)"), "announced"),
    ("regulatory_approval", re.compile(r"(获批|注册证|批准上市|取得.*证|NMPA批准|创新通道)"), "completed"),
    ("product_launch", re.compile(r"(发布|上市|推出|首发|亮相)"), "completed"),
    ("corporate_change", re.compile(r"(裁员|高管|董事|CEO|总裁|离任|任命|停牌)"), "announced"),
)

_DATE_PATTERNS = (
    re.compile(r"(20\d{2})[-/年](\d{1,2})[-/月](\d{1,2})"),
    re.compile(r"(20\d{2})(\d{2})(\d{2})"),
)

_ANCHOR = re.compile(r'<a[^>]+href="(?P<href>[^"]+)"[^>]*>(?P<text>[^<]{8,80})</a>')

#: 首页新闻列表：链接是空的 `<a>`，标题在同一个 `<li>` 的 `<h5>` 里。见模块开头的实测。
_ITEM_TITLE = re.compile(r"<h5\b[^>]*>(?P<text>.*?)</h5>", re.S | re.I)
_ITEM_HREF = re.compile(r'href="(?P<href>[^"]+)"')
#: 往回找 `<li` 的最大距离。超过它说明这个 `<h5>` 不在列表条目里，宁可不取也不乱配链接。
_ITEM_WINDOW = 2000


def _plain(value: object) -> str:
    """Unescape entities, strip real HTML tags, remove zero-width characters, collapse whitespace."""
    text = html.unescape(str(value or ""))
    text = re.sub(r"</?[A-Za-z][^>]*>", " ", text)
    text = re.sub(r"[\u200b\u200c\u200d\ufeff]", "", text)
    return re.sub(r"\s+", " ", text).strip()


def fetch_html(url: str, *, timeout: float = 25.0) -> str:
    request = urllib.request.Request(url, headers={"User-Agent": USER_AGENT, "Accept-Language": "zh-CN,zh;q=0.9"})
    try:
        with urllib.request.urlopen(request, timeout=timeout) as response:
            raw = response.read()
            charset = response.headers.get_content_charset() or "utf-8"
    except urllib.error.HTTPError as error:
        raise RuntimeError(f"{url}: HTTP {error.code}") from error
    return raw.decode(charset, "replace")


def classify(title: str) -> tuple[str, str] | None:
    for event_type, pattern, status in _RULES:
        if pattern.search(title):
            return event_type, status
    return None


def _article_date(url: str) -> str | None:
    """只对命中交易词的少数文章抓正文取日期。取不到就返回 None。"""
    try:
        html = fetch_html(url)
    except Exception:  # noqa: BLE001 - 一篇文章取不到不该影响整轮
        return None
    text = re.sub(r"<[^>]+>", " ", html)[:8000]
    for pattern in _DATE_PATTERNS:
        match = pattern.search(text)
        if not match:
            continue
        year, month, day = (int(part) for part in match.groups())
        try:
            return datetime(year, month, day).date().isoformat()
        except ValueError:
            continue
    return None


def _phase(published: str | None) -> str:
    if not published:
        return "backfill"
    try:
        moment = datetime.fromisoformat(published if "T" in published else published + "T00:00:00+00:00")
    except ValueError:
        return "backfill"
    if moment.tzinfo is None:
        moment = moment.replace(tzinfo=timezone.utc)
    return "live" if (datetime.now(timezone.utc) - moment).total_seconds() <= 48 * 3600 else "backfill"


#: 判断一个链接是不是文章详情的三个子串，两种写法共用（保持 round 119 起的判据）。
_HREF_KEYS = ("detailPage", "/news/", "/article")


def _article_url(href: str, base: str) -> str:
    return href if href.startswith("http") else base + href


def _list_items(page: str, site: dict[str, str]) -> list[tuple[str, str]]:
    """首页新闻列表：标题在 `<h5>` 里，链接是同一条 `<li>` 里的空 `<a>`。见模块开头的实测。"""
    out: list[tuple[str, str]] = []
    for match in _ITEM_TITLE.finditer(page):
        window = page[max(0, match.start() - _ITEM_WINDOW):match.start()]
        li = window.rfind("<li")
        if li < 0:  # 不在列表条目里，宁可不取也不乱配链接
            continue
        window = window[li:]
        href = next((found.group("href") for found in _ITEM_HREF.finditer(window)
                     if any(key in found.group("href") for key in _HREF_KEYS)), None)
        if href is None:
            continue
        title = _plain(match.group("text"))
        if len(title) < 8:
            continue
        out.append((title, _article_url(href, site["base"])))
    return out


def _anchors(page: str, site: dict[str, str]) -> list[tuple[str, str]]:
    """「精选」卡片：标题直接写在 `<a>` 里。"""
    out: list[tuple[str, str]] = []
    for match in _ANCHOR.finditer(page):
        href = match.group("href")
        if not any(key in href for key in _HREF_KEYS):
            continue
        title = _plain(match.group("text"))
        if len(title) < 8:
            continue
        out.append((title, _article_url(href, site["base"])))
    return out


def list_articles(site_id: str, *, limit: int = 40) -> list[dict]:
    site = SITES[site_id]
    page = fetch_html(site["url"])
    seen: set[str] = set()
    out: list[dict] = []
    # 列表条目排在「精选」卡片前面：首页列表按新旧倒序，那才是当天的线索。
    for title, url in _list_items(page, site) + _anchors(page, site):
        if title in seen:
            continue
        seen.add(title)
        out.append({"site_id": site_id, "title": title, "url": url, "label": site["label"]})
        if len(out) >= limit:
            break
    return out


def lead_events(articles: Iterable[dict], *, fetch_dates: bool = True) -> list[Event]:
    out: list[Event] = []
    for article in articles:
        title = article.get("title") or ""
        classified = classify(title)
        if classified is None:
            continue
        event_type, status = classified
        published = _article_date(article["url"]) if fetch_dates else None
        out.append(Event(
            event_type=event_type,
            title=title[:180],
            summary=f"{article.get('label', '')} · {article.get('url', '')}",
            entities=[Entity(name="（标题未给出主体）", role="subject", raw="")],
            evidence=[Evidence(url=article.get("url") or "", source_type="cn_media", published_at=published,
                               quote=title[:300], location=f"{article.get('site_id')} · 列表页标题")],
            event_date=published,
            event_date_precision="day" if published else "unknown",
            source_published_at=published,
            status=status,
            confidence=0.45,
            importance=0.5 if event_type in ("acquisition", "divestiture") else 0.4,
            discovery_phase=_phase(published),
            extra={"event_date_basis": "文章正文日期；取不到就留空", "language": "zh",
                   "site": article.get("site_id")},
        ))
    return out


def collect(*, limit: int = 40, fetch_dates: bool = True) -> tuple[list[Event], dict[str, str]]:
    events: list[Event] = []
    failures: dict[str, str] = {}
    for site_id in SITES:
        try:
            articles = list_articles(site_id, limit=limit)
        except Exception as error:  # noqa: BLE001
            failures[site_id] = str(error)[:140]
            continue
        events.extend(lead_events(articles, fetch_dates=fetch_dates))
    return events, failures
