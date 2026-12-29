"""港交所披露易：中国医疗器械企业的**中文原始披露**。

为什么是这一条（round 118 实测的网络边界）
------------------------------------------
想接巨潮（cninfo）与 NMPA，实测撞墙，如实记录而不是绕过：

    www.cninfo.com.cn   DNS 解析失败（static./webapi. 子域可解析，主站不可）
    www.szse.cn         连接被重置（WinError 10054）
    www.nmpa.gov.cn     HTTP 412 Precondition Failed（反爬）
    www1.hkexnews.hk    200 ✓
    www.sse.com.cn      200 ✓

披露易是中国械企（微创、威高、启明、沛嘉、归创通桥…）的**一手公告**：交易所原文、带精确时间、可下载 PDF。它比转述新闻高一级，
所以置信度给 0.8（高于 RSS 线索 0.45、低于监管记录 0.9）。

覆盖边界要说清：这里只有**港股**公司。A 股（迈瑞、联影、乐普…）需要上交所/深交所通道，深交所本轮被重置，属下一轮。
"""
from __future__ import annotations

import json
import html
import re
import urllib.error
import urllib.parse
import urllib.request
from datetime import datetime, timezone, timedelta
from typing import Iterable

from .schema import Entity, Event, Evidence

USER_AGENT = "Mozilla/5.0 (compatible; MedRadar research; founder@medradar.icu)"
PREFIX = "https://www1.hkexnews.hk/search/prefix.do"
SEARCH = "https://www1.hkexnews.hk/search/titleSearchServlet.do"
DOC = "https://www1.hkexnews.hk{path}"
REFERER = "https://www1.hkexnews.hk/search/titlesearch.xhtml"

#: 港股中国医疗器械企业（代码 → 简称）。名单可扩张，但每一条都要能解析出 stockId 才算可用。
TARGETS: dict[str, str] = {
    "00853": "微創醫療",
    "01066": "威高股份",
    "02500": "啟明醫療",
    "09996": "沛嘉醫療",
    "02190": "歸創通橋",
    "02160": "心通醫療",
    # 09997 康基醫療（Kangji Medical Holdings）已于 2025-12 完成私有化并撤销上市地位；HKEX prefix.do 对
    # 09997 / 9997 / 康基醫療 都返回 stockInfo: []。把它留在 TARGETS 里会让每轮 collect 都记 1/10 失败，
    # scan_hkex 于是永远走 note_source_failure、consecutive_failures 累积 118、无一次 success（见 Phase III 审计）。
    "01789": "愛康醫療",
    "01858": "春立醫療",
    "06699": "時代天使",
}

#: 标题里的事件词表。顺序即优先级：先看"收购/出售"这类结构性交易，再看协议、融资、注册证。
_TITLE_RULES: tuple[tuple[str, re.Pattern[str], str], ...] = (
    ("acquisition", re.compile(r"(收購|收购|併購|并购|私有化|要約收購)"), "completed"),
    ("divestiture", re.compile(r"(出售|剝離|剥离|分拆)"), "completed"),
    ("investment", re.compile(r"(認購|配售|注資|增資|融資|基石投資)"), "announced"),
    # 实测（round 118）：「董事辭任；及委任…授權代表」被当成技术授权——「授權代表」是法定代表人，不是许可。
    # 所以这里要求真正表示"许可/合作"的组合词，而不是单个「授權」。
    ("licensing", re.compile(r"(技術許可|專利許可|許可生產|授權生產|合作協議|戰略合作|框架協議|授權協議)"), "announced"),
    ("regulatory_approval", re.compile(r"(獲批|注册证|註冊證|批准上市|取得.*證)"), "completed"),
    ("corporate_change", re.compile(r"(董事|監事|高管|停牌|復牌|業績|业绩|股息|盈警|盈喜)"), "announced"),
)

#: 交易类事件里的标的抽取：`收購XXX股權` / `收購XXX`。
_TARGET = re.compile(r"(?:收購|收购|出售|認購|注資|投資)(?:[^，。；]{0,6})?(?P<target>[\u4e00-\u9fffA-Za-z0-9（）()]{2,26})")


def _get(url: str, *, timeout: float = 30.0) -> bytes:
    request = urllib.request.Request(url, headers={"User-Agent": USER_AGENT, "Referer": REFERER})
    try:
        with urllib.request.urlopen(request, timeout=timeout) as response:
            return response.read()
    except urllib.error.HTTPError as error:
        raise RuntimeError(f"HKEX HTTP {error.code}") from error


def resolve_stock_id(code: str) -> int | None:
    """代码 → 披露易内部 stockId。解析不出来就当不可用，不猜。"""
    # 实测：`name=09997` 解析不出来，而 `name=9997` 可以——前导零要试两种写法，不能因为一种失败就判这家公司没有披露。
    for candidate in dict.fromkeys((code, code.lstrip("0"), code.zfill(5))):
        stock_id = _resolve_once(candidate, code)
        if stock_id is not None:
            return stock_id
    return None


def _resolve_once(name: str, code: str) -> int | None:
    params = {"callback": "x", "lang": "ZH", "type": "A", "name": name, "market": "SEHK"}
    raw = _get(PREFIX + "?" + urllib.parse.urlencode(params)).decode("utf-8", "replace")
    match = re.search(r"\{.*\}", raw, re.S)
    if not match:
        return None
    try:
        payload = json.loads(match.group(0))
    except ValueError:
        return None
    for item in payload.get("stockInfo") or []:
        if str(item.get("code") or "").lstrip("0") == code.lstrip("0"):
            return int(item.get("stockId"))
    return None


def announcements(stock_id: int, *, start: str, end: str, row_range: int = 100) -> list[dict]:
    """一只股票在区间内的公告（`start`/`end` 用 YYYYMMDD）。"""
    params = {
        "sortDir": "0", "sortByOptions": "DateTime", "category": "0", "market": "SEHK",
        "stockId": str(stock_id), "documentType": "-1", "fromDate": start, "toDate": end,
        "title": "", "searchType": "0", "t1code": "-2", "t2Gcode": "-2", "t2code": "-2",
        "rowRange": str(row_range), "lang": "ZH",
    }
    body = json.loads(_get(SEARCH + "?" + urllib.parse.urlencode(params)))
    records = body.get("result") or "[]"
    try:
        return list(json.loads(records))
    except ValueError:
        return []


#: 披露易的时间是香港本地时间（UTC+8），且**不带时区**。
#:
#: Round 740（R30）：这里原先写 `replace(tzinfo=timezone.utc)`，于是每条公告的披露时刻都被记晚 8 小时。
#: 实测 2026-12-11：`hkex_news` 两条事件时延为 **-7.91h / -7.55h**——我们先看见、它后被「发布」。
#: 负时延不只是难看的数：它让事件被判成 live，污染「雷达多快」这个唯一的目标函数。
HKEX_TZ = timezone(timedelta(hours=8))


def _iso(moment: str | None) -> str | None:
    """披露易的时间是 `dd/mm/YYYY HH:MM`（香港本地时间，不带时区）。"""
    if not moment:
        return None
    try:
        parsed = datetime.strptime(moment.strip(), "%d/%m/%Y %H:%M")
    except ValueError:
        return None
    # Normalise to UTC: every consumer compares this against a UTC instant, and a value that keeps +08:00
    # looks right while any code that slices the string (a very common shortcut) reads it as UTC again.
    return parsed.replace(tzinfo=HKEX_TZ).astimezone(timezone.utc).isoformat()


def _phase(published: str | None) -> str:
    if not published:
        return "backfill"
    try:
        moment = datetime.fromisoformat(published)
    except ValueError:
        return "backfill"
    return "live" if (datetime.now(timezone.utc) - moment).total_seconds() <= 48 * 3600 else "backfill"


def classify_title(title: str) -> tuple[str, str] | None:
    """标题 → (event_type, status)。认不出来就返回 None，不硬塞类型。"""
    for event_type, pattern, status in _TITLE_RULES:
        if pattern.search(title):
            return event_type, status
    return None


def events_from_records(records: Iterable[dict], *, company: str, code: str) -> list[Event]:
    out: list[Event] = []
    for record in records:
        title = _plain_text(record.get("TITLE"))
        if not title:
            continue
        classified = classify_title(title)
        if classified is None:
            continue
        event_type, status = classified
        published = _iso(record.get("DATE_TIME"))
        link = DOC.format(path=record.get("FILE_LINK") or "")
        target_match = _TARGET.search(title) if event_type in ("acquisition", "divestiture", "investment") else None
        entities = [Entity(name=company, role="subject", raw=str(record.get("STOCK_NAME") or ""))]
        if target_match:
            entities.append(Entity(name=target_match.group("target"), role="target", raw=target_match.group("target")))
        importance = {"acquisition": 0.75, "divestiture": 0.65, "investment": 0.65,
                      "licensing": 0.6, "regulatory_approval": 0.6, "corporate_change": 0.35}[event_type]
        out.append(Event(
            event_type=event_type,
            title=f"{company}：{title[:150]}",
            summary=f"港交所披露易公告 · {code} {company} · {_plain_text(record.get('SHORT_TEXT'))[:160]}",
            entities=entities,
            evidence=[Evidence(url=link, source_type="hkex_news", published_at=published,
                               quote=title[:300], location=f"NEWS_ID {record.get('NEWS_ID')}")],
            event_date=(published or "")[:10] or None,
            event_date_precision="day" if published else "unknown",
            source_published_at=published,
            status=status,
            confidence=0.80,
            importance=importance,
            discovery_phase=_phase(published),
            extra={"news_id": record.get("NEWS_ID"), "stock_code": code, "language": "zh",
                   "file_type": record.get("FILE_TYPE")},
        ))
    return out


def _plain_text(value: object) -> str:
    """Unescape entities, drop embedded HTML tags (HKEX SHORT_TEXT carries a tooltip div), collapse spaces."""
    text = html.unescape(str(value or ""))
    text = re.sub(r"</?[A-Za-z][^>]*>", " ", text)
    text = re.sub(r"[\u200b\u200c\u200d\ufeff]", "", text)
    return re.sub(r"\s+", " ", text).strip()


def collect(*, start: str, end: str, targets: dict[str, str] | None = None,
            row_range: int = 100, workers: int = 4) -> tuple[list[Event], dict[str, str]]:
    """对名单里每家公司取公告。返回（事件, 失败原因）。"""
    # 第 188 轮实测：这一路对名单里每家公司发**两次**请求（先解析 stockId，再取公告），
    # 26 家公司 = 52 次串行往返，占整条扫描链 104 秒里的 52 秒——链上最后一个大块。
    # 有界并发（4）：港交所对突发请求敏感，压得比巨潮更低，且不重试（单家失败照旧写进 failures，
    # 下一轮再补）。实测 50.6 s → 14.9 s，事件数与失败原因都不变。
    from concurrent.futures import ThreadPoolExecutor

    events: list[Event] = []
    failures: dict[str, str] = {}
    targets_map = dict(targets or TARGETS)

    def one(item: tuple[str, str]) -> tuple[str, list[Event], str | None]:
        code, company = item
        try:
            stock_id = resolve_stock_id(code)
            if stock_id is None:
                return code, [], "stockId 解析不出来"
            records = announcements(stock_id, start=start, end=end, row_range=row_range)
        except Exception as error:  # noqa: BLE001 - 一家失败不影响其他家
            return code, [], str(error)[:140]
        return code, events_from_records(records, company=company, code=code), None

    with ThreadPoolExecutor(max_workers=max(1, workers)) as pool:
        for code, produced, failure in pool.map(one, targets_map.items()):
            if failure:
                failures[code] = failure
            events.extend(produced)
    return events, failures
