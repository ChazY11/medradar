"""行业媒体的 RSS 线索层：比 GDELT 更高信号、更低噪音。

为什么不是 GDELT（round 116 实测）
----------------------------------
GDELT 的 DOC API 对连续查询直接 **429**（等待 70 秒后单发仍然 429），而 15 分钟 GKG 切片实测只有 **319 行**，且主题词表里没有
`TAX_ACQUISITION` 一类的交易标签（全文统计：`TAX_FNCACT_INVESTOR` 11、`ECON_FOREIGNINVEST` 2）。用它做并购线索，信噪比不划算。

行业媒体的 RSS 本来就是给人订阅的：无速率限制、带 pubDate、可回溯。实测可达：

    MedTech Dive                    200 · 10 item
    Medical Design & Outsourcing    200 · 25 item
    PR Newswire Health              200 · 20 item
    MassDevice                      403（拒绝自动访问，记录、不绕过）

**RSS 是线索，不是事实**（指令 §3 网络 B）：这里的每条事件置信度上限 0.5，证据是标题与链接，必须能回溯到企业公告或监管披露才算确认。
事件类型与状态从动词判断，判断不出来的写 `unknown`，不猜。
"""
from __future__ import annotations

import re
import html
import urllib.error
import urllib.request
import xml.etree.ElementTree as ET
from datetime import datetime, timezone, timedelta
from email.utils import parsedate_to_datetime
from typing import Iterable

from .schema import Entity, Event, Evidence

USER_AGENT = "MedRadar research (founder@medradar.icu)"

FEEDS: dict[str, str] = {
    "news_medtechdive": "https://www.medtechdive.com/feeds/news/",
    "news_mdo": "https://www.medicaldesignandoutsourcing.com/feed/",
    "news_prnews_health": "https://www.prnewswire.com/rss/health-latest-news/health-latest-news-list.rss",
}

#: 英文标题里的交易动词。动词决定状态：to acquire = 宣布，acquires/completes = 完成，signs/agrees = 签约。
_EN = re.compile(
    r"(?P<acquirer>[A-Z][\w&.\- ]{2,48}?)\s+"
    r"(?P<verb>to acquire|agrees? to acquire|signs? (?:a )?(?:definitive )?agreement to acquire|"
    r"acquires?|acquired|completes? (?:the )?acquisition of|closes? (?:the )?acquisition of|"
    r"buys?|to buy|merges? with)\s+"
    r"(?P<target>[A-Z0-9][^,;:()|]{2,70})",
)

#: 中文标题：收购/并购/完成收购/签署协议收购。
_ZH = re.compile(
    r"(?P<acquirer>[\u4e00-\u9fffA-Za-z0-9（）()]{2,24}?)"
    r"(?P<verb>完成收购|签署协议收购|拟收购|宣布收购|收购|并购|入股|控股)"
    r"(?P<target>[\u4e00-\u9fffA-Za-z0-9（）()·]{2,30})",
)

_LICENSING = re.compile(r"\b(licen[cs]e|licensing|partnership|collaborat|joint venture|distribution agreement)\b", re.I)
_LAUNCH = re.compile(r"\b(launch(es|ed)?|clearance|approval|approved|510\(k\)|CE mark|FDA clears?)\b", re.I)
_REGULATORY_MILESTONE = re.compile(
    r"\b(?:clearance|approval|510\(k\)|CE mark)\b"
    r"|\b(?:FDA|MHRA|EMA|Health Canada|CDSCO|TGA|PMDA)\s+(?:approves?|approved|clears?|cleared)\b"
    r"|\b(?:approved|cleared)\s+by\s+(?:the\s+)?(?:FDA|MHRA|EMA|Health Canada|CDSCO|TGA|PMDA)\b",
    re.I,
)

_COMPLETED = re.compile(r"completes?|closes?|completed|完成|交割", re.I)
_SIGNED = re.compile(r"signs?|agrees?|signed|签署|协议", re.I)


#: 无时区的 `pubDate` 属于哪个时区，按源声明。**默认 None = 不认识，按 UTC 处理并保持原样**，
#: 只有实测过偏移的源才写进来。
#:
#: Round 740（R30）：`news_prnews_health` 实测时延 -7.67h / -3.00h，偏移 ~8 小时，与 `hkex_news` 同源同病。
#: 声明在这里而不是写死在解析器里：下一次测量要改，只改一处。
#: 第 303 轮实测：`hkex_news` 的时延是 **-7.55 小时**——同样是「香港本地时间被当成 UTC」。
#: 负时延不是"我们比发布还快"，是时钟标错了；香港是 +8，与 `hkex.py` 里的 `HKEX_TZ` 一致。
SOURCE_TZ: dict[str, int] = {"news_prnews_health": 8, "hkex_news": 8}


def _iso(value: str | None, *, source_id: str | None = None) -> str | None:
    if not value:
        return None
    try:
        moment = parsedate_to_datetime(value)
    except (TypeError, ValueError):
        return None
    if moment.tzinfo is None:
        # A naive timestamp is not a UTC instant. The measured offsets live in `SOURCE_TZ`.
        offset = SOURCE_TZ.get(str(source_id or ""))
        moment = moment.replace(tzinfo=timezone(timedelta(hours=offset)) if offset
                                else timezone.utc)
    return moment.astimezone(timezone.utc).replace(microsecond=0).isoformat()


def _plain(value: object) -> str:
    """Unescape entities, strip real HTML tags and collapse whitespace."""
    text = html.unescape(str(value or ""))
    text = re.sub(r"</?[A-Za-z][^>]*>", " ", text)
    text = re.sub(r"[\u200b\u200c\u200d\ufeff]", "", text)
    return re.sub(r"\s+", " ", text).strip()


def fetch_feed(source_id: str, url: str, *, timeout: float = 45.0) -> list[dict]:
    """RSS/Atom 条目（标题、链接、发布时间、摘要）。取不到就抛，由调用方记录失败原因。"""
    request = urllib.request.Request(url, headers={"User-Agent": USER_AGENT})
    try:
        with urllib.request.urlopen(request, timeout=timeout) as response:
            raw = response.read()
    except urllib.error.HTTPError as error:
        raise RuntimeError(f"{source_id}: HTTP {error.code}") from error
    try:
        root = ET.fromstring(raw)
    except ET.ParseError as error:
        raise RuntimeError(f"{source_id}: RSS 解析失败（{error}）") from error

    items: list[dict] = []
    for node in root.iter():
        if not node.tag.endswith("item") and not node.tag.endswith("entry"):
            continue
        fields = {child.tag.split("}")[-1]: (child.text or "").strip() for child in node}
        link = fields.get("link") or ""
        if not link:
            for child in node:
                if child.tag.endswith("link") and child.attrib.get("href"):
                    link = child.attrib["href"]
                    break
        items.append({
            "source_id": source_id,
            "title": _plain(fields.get("title") or ""),
            "link": link,
            "published": _iso(fields.get("pubDate") or fields.get("updated") or fields.get("published"), source_id=source_id),
            "summary": _plain(fields.get("description") or fields.get("summary") or "")[:600],
        })
    return items


#: 动词 → 状态。`acquires` 是"已经买了"（完成），`to acquire` 是"打算买"（宣布），差一个 to 就是两件事。
_VERB_STATUS = {
    "acquires": "completed", "acquired": "completed", "buys": "completed",
    "completes the acquisition of": "completed", "completes acquisition of": "completed",
    "closes the acquisition of": "completed", "closes acquisition of": "completed",
    "merges with": "completed",
    "to acquire": "announced", "agrees to acquire": "announced", "to buy": "announced",
    "signs agreement to acquire": "signed", "signs a definitive agreement to acquire": "signed",
}


def _phase(published: str | None) -> str:
    """披露时间距现在 ≤48 小时才算 live，否则是 backfill。

    Round 116 自己踩过：RSS 一律标 live，于是「live 延迟中位 2,062 小时（86 天）」——那不是雷达慢，是我们在读两个月前的旧闻
    却把它算进了实时能力。指令 §10 禁止这种混淆。
    """
    if not published:
        return "backfill"
    try:
        moment = datetime.fromisoformat(str(published).replace("Z", "+00:00"))
    except ValueError:
        return "backfill"
    if moment.tzinfo is None:
        moment = moment.replace(tzinfo=timezone.utc)
    age = (datetime.now(timezone.utc) - moment).total_seconds() / 3600.0
    return "live" if age <= 48 else "backfill"


def _status(verb: str) -> str:
    key = re.sub(r"\s+", " ", verb.strip().lower())
    if key in _VERB_STATUS:
        return _VERB_STATUS[key]
    if _COMPLETED.search(verb):
        return "completed"
    if _SIGNED.search(verb):
        return "signed"
    return "announced"


_SUBJECT_TOKEN = re.compile(r"[A-Za-z][\w&.\-'’™®©℠]*")
# Headline predicates are not part of the subject.  The old regex took the first
# one to four capitalised words, so production leads such as
# "Kelun-Biotech Announces NMPA Approval" and "Viatris Receives FDA Approval"
# became subjects containing Announces/Receives and the following words.
_SUBJECT_PREDICATES = frozenset({
    "addresses", "adds", "advises", "announces", "appoints", "acquires", "begins", "brings",
    "builds", "celebrates", "celebrated", "closes", "collaborates", "completes", "expects", "expands", "files", "gets",
    "introduces", "joins", "launched", "launches", "names", "obtains", "offers", "opens",
    "partners", "plans", "presents", "publishes", "raises", "receives", "reports", "reveals",
    "secures", "seeks", "selects", "signs", "starts", "submits", "unveils", "wins",
})

#: Short adverbs between a company and its headline verb are not part of the
#: name: "Asymchem Successfully Completes ..." names Asymchem.  This is a
#: deliberately short list rather than a blanket "-ly" rule (Rally, Reply etc.
#: can be real brand tokens).
_SUBJECT_INTERVENING_MODIFIERS = frozenset({"successfully"})

#: "Partners" can be a verb ("Acme Partners with Beta") or a noun inside the
#: company name ("Provident Healthcare Partners Advises ...").  Keep it only
#: when the next capitalized token is itself a headline predicate; otherwise
#: stop as before.  This uses two adjacent tokens from the same title and
#: does not infer ownership or resolve the company.
_NOUN_VERB_SUBJECT_TOKENS = frozenset({"partners"})

#: Press-release titles sometimes begin with a descriptor rather than a name:
#: "Powered by MRP Introduces ...".  The lowercase connector proves the first
#: token is not a complete subject; returning that fragment would create a
#: person/company-like lead out of an adjective.
_DESCRIPTIVE_OPENERS = frozenset({
    "backed", "brought", "built", "designed", "developed", "distributed", "featured",
    "leading", "manufactured", "powered", "presented", "sponsored", "trusted",
})
_DESCRIPTIVE_CONNECTORS = frozenset({"by", "for", "from", "to", "with"})

#: A comma-terminated calendar introduction can precede the actual name:
#: "This Fall, Summit Care Management Celebrates ...".  The comma is required
#: so a company literally named e.g. "Next Winter Labs" is not stripped.
#: Only the introduction is skipped; the remaining prefix rules still apply.
_TEMPORAL_HEADLINE_INTRO = re.compile(
    r"^(?:(?:this|next|earlier this)\s+(?:spring|summer|fall|autumn|winter|year|month|week|quarter))\s*,\s*",
    re.IGNORECASE,
)


def _headline_subject(title: str) -> str:
    """Conservative headline prefix: stop before the action, keep ``&`` in names.

    Straight/curly possessives are stripped from name tokens so a headline such
    as ``Johnson & Johnson’s ... launches`` keeps the company name instead of
    ending on a dangling ``&``. Internal apostrophes (O'Reilly) stay intact.

    This is deliberately only a lexical clue, not entity resolution.  Single
    product/brand names and people can still look alike; the stored role stays
    a media-lead subject with confidence0.30 and no identifier.
    """
    def clean_token(raw: str) -> tuple[str, bool]:
        token = raw.strip("™®©℠").rstrip(",;:!?™®©℠")
        possessive = re.search(r"(?:['’][sS]|['’])$", token)
        return (token[:possessive.start()], True) if possessive else (token, False)

    title = _TEMPORAL_HEADLINE_INTRO.sub("", title.strip())
    words = title.split()
    if not words:
        return ""
    first_word = words[0]
    first = _SUBJECT_TOKEN.match(words[0])
    if not first:
        return ""
    first_token, first_possessive = clean_token(first.group(0))
    if first_possessive or first_word.endswith(":"):
        return first_token
    if (len(words) > 1 and first_token.lower() in _DESCRIPTIVE_OPENERS
            and words[1].rstrip(",;:!?").lower() in _DESCRIPTIVE_CONNECTORS):
        return ""
    parts = [first_token]
    for position, raw in enumerate(words[1:4], start=1):
        token, possessive = clean_token(raw)
        colon_boundary = raw.endswith(":")
        if token == "&":
            parts.append("&")
            continue
        lower = token.lower()
        if not re.fullmatch(r"[A-Z][\w&.\-'’]*", token) or lower in _SUBJECT_INTERVENING_MODIFIERS:
            break
        if lower in _SUBJECT_PREDICATES:
            if lower in _NOUN_VERB_SUBJECT_TOKENS and not possessive and not colon_boundary:
                following = words[position + 1:position + 2]
                next_token, _ = clean_token(following[0]) if following else ("", False)
                if next_token.lower() in _SUBJECT_PREDICATES:
                    parts.append(token)
                    continue
            break
        parts.append(token)
        if possessive or colon_boundary:
            break
    while parts and parts[-1] == "&":
        parts.pop()
    return " ".join(parts).strip()

#: 目标名后面的目的状语不属于公司名：「Lucid to expand medtech engineering」的 Lucid 才是标的。
_TARGET_TAIL = re.compile(r"\s+(?:to|for|in|from|with|and|as|that|which)\s+.*$", re.IGNORECASE)


def lead_events(items: Iterable[dict], *, min_confidence: float = 0.0) -> list[Event]:
    """把标题里能读出来的交易变成**线索事件**。

    置信度上限 0.5：媒体标题不是原始证据。`event_date` 用报道日期并标注精度为 `day`——报道日是"被公开"的时间，
    不是"交易发生"的时间，这一区别写在 `extra.event_date_basis` 里。
    """
    out: list[Event] = []
    for item in items:
        title = item.get("title") or ""
        if not title:
            continue
        matched = False
        for pattern, lang in ((_EN, "en"), (_ZH, "zh")):
            for match in pattern.finditer(title):
                acquirer = re.sub(r"\s+", " ", match.group("acquirer")).strip(" ,.;:")
                target = re.sub(r"\s+", " ", match.group("target")).strip(" ,.;:")
                target = _TARGET_TAIL.sub("", target).strip(" ,.;:")
                if len(target) < 3 or len(acquirer) < 2:
                    continue
                verb = match.group("verb")
                status = _status(verb)
                event = Event(
                    event_type="acquisition",
                    title=title[:180],
                    summary=(item.get("summary") or "")[:400],
                    entities=[Entity(name=acquirer, role="acquirer", raw=acquirer),
                              Entity(name=target, role="target", raw=target)],
                    evidence=[Evidence(url=item.get("link") or "", source_type="media_rss",
                                       published_at=item.get("published"), quote=title[:300],
                                       location=f"{item.get('source_id')} · headline")],
                    event_date=(item.get("published") or "")[:10] or None,
                    event_date_precision="day" if item.get("published") else "unknown",
                    source_published_at=item.get("published"),
                    status=status,
                    confidence=0.45,
                    importance=0.5,
                    discovery_phase=_phase(item.get("published")),
                    extra={"event_date_basis": "报道日期，不是交易发生日期", "language": lang,
                           "matched_verb": verb, "feed": item.get("source_id")},
                )
                if event.confidence >= min_confidence:
                    out.append(event)
                matched = True
                break
            if matched:
                break
        if matched:
            continue

        # 不是收购，但可能是授权/合作/上市——同样只有标题，置信度更低。
        # 标题同时提到 Joint Venture/partnership 和明确的监管获批/许可里程碑时，事件本身是
        # product_launch；例如真实标题 "Co-Diagnostics' Joint Venture ... Receives CDSCO
        # Clearance ... Launching ..." 不是授权交易。只让明确的监管里程碑优先于交易词；
        # "Launch Exclusive Commercial Partnership" 仍是交易，不能被 generic 的 launch 抢走。
        kind = None
        if _REGULATORY_MILESTONE.search(title):
            kind = "product_launch"
        elif _LICENSING.search(title):
            kind = "licensing"
        elif _LAUNCH.search(title):
            kind = "product_launch"
        if kind is None:
            continue
        subject_name = _headline_subject(title)
        out.append(Event(
            event_type=kind,
            title=title[:180],
            summary=(item.get("summary") or "")[:400],
            entities=[Entity(name=subject_name or "（标题未给出主体）", role="subject", raw=subject_name)],
            evidence=[Evidence(url=item.get("link") or "", source_type="media_rss",
                               published_at=item.get("published"), quote=title[:300],
                               location=f"{item.get('source_id')} · headline")],
            event_date=(item.get("published") or "")[:10] or None,
            event_date_precision="day" if item.get("published") else "unknown",
            source_published_at=item.get("published"),
            status="unknown",
            confidence=0.30,
            importance=0.35,
            discovery_phase=_phase(item.get("published")),
            extra={"event_date_basis": "报道日期", "feed": item.get("source_id")},
        ))
    return out


def collect(feeds: dict[str, str] | None = None) -> tuple[list[Event], dict[str, str]]:
    """取所有可达的源，返回（线索事件, 失败原因）。失败的源要写清楚为什么，不算覆盖。"""
    events: list[Event] = []
    failures: dict[str, str] = {}
    for source_id, url in (feeds or FEEDS).items():
        try:
            items = fetch_feed(source_id, url)
        except Exception as error:  # noqa: BLE001 - 一个源坏了不影响其他源
            failures[source_id] = str(error)[:160]
            continue
        events.extend(lead_events(items))
    return events, failures


def _now() -> str:
    return datetime.now(timezone.utc).replace(microsecond=0).isoformat()
