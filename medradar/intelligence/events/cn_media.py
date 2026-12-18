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

#: 列表页的标题有两种写法：纯文本，或包在 `<p>` / `<span>` 里。旧正则 `(?P<text>[^<]{8,80})` 只认纯文本那种。
#: 实测（2026-12-18，器械之家首页）：34 个指向文章详情的链接里 **9 条**真的有标题，旧正则只取到 **3 条**——
#: 漏掉的是 `<p>佗道医疗牵手南京大学…校企联合实验室</p>`（licensing）与 `<p>美敦力CEO：加大并购</p>`（acquisition）。
#: 现在先取锚点内文，去掉标签、还原实体，再判长度。
_ANCHOR = re.compile(r'<a\b[^>]*href="(?P<href>[^"]+)"[^>]*>(?P<inner>.{0,600}?)</a>', re.S)
_TAG = re.compile(r"<[^>]+>")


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
        page = fetch_html(url)
    except Exception:  # noqa: BLE001 - 一篇文章取不到不该影响整轮
        return None
    # 局部变量不能叫 html：模块顶层新导入了 html（还原实体），同名会把它盖住。
    text = re.sub(r"<[^>]+>", " ", page)[:8000]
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


def _anchor_title(inner: str) -> str:
    """锚点内文 → 标题：还原实体、去掉标签与零宽字符、压空白。"""
    text = html.unescape(_TAG.sub(" ", str(inner or "")))
    text = re.sub(r"[\u200b\u200c\u200d\ufeff]", "", text)
    return re.sub(r"\s+", " ", text).strip()


def list_articles(site_id: str, *, limit: int = 40) -> list[dict]:
    site = SITES[site_id]
    page = fetch_html(site["url"])
    seen: set[str] = set()
    out: list[dict] = []
    for match in _ANCHOR.finditer(page):
        title = _anchor_title(match.group("inner"))
        if len(title) < 8 or len(title) > 80 or title in seen:
            continue
        href = match.group("href")
        if "detailPage" not in href and "/news/" not in href and "/article" not in href:
            continue
        seen.add(title)
        url = href if href.startswith("http") else site["base"] + href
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
