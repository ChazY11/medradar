#!/usr/bin/env python3
"""MedRadar Voices — collect original thinking from people who build medical devices.

Founder directive 004 (2026-12-07): MedRadar 不仅需要知道世界发生了什么，还需要知道那些正在改变医疗器械行业的人正在
研究什么、思考什么、解决什么问题。 The monitored object widens from companies, regulators, papers and patents to
the **person** — and `Follow Builders, Not Influencers` supplies the principle: track people who build products and
hold original opinions, not accounts that republish.

**What this file will not do.** `follow-builders` fetches YouTube transcripts through Supadata, a paid service, and
X/Twitter through the official API. Both need credentials we do not have and must not buy without authorisation, so
this collector is **RSS / Atom only** — every source below is a feed the author publishes themselves. Measured
2026-12-07, one request each:

    thedevicefiles.substack.com/feed       200  application/xml   20 items · newest 2026-12-02
    theotherconsultants.substack.com/feed  200  application/xml   20 items · newest 2026-12-01
    medtech.blog/rss.xml                   200  application/xml   30 items · newest 2026-11-20
    devicetalks.com/feed/                  200  application/rss  3 items  · newest 2026-11-20
    medicaldeviceacademy.com/feed/         200  application/rss 10 items  · newest 2026-08-03
    medicaldesignandoutsourcing.com/feed/  200  text/xml
    medcitynews.com/feed/                  200  application/rss

    medsider.com/feed                      404  (site serves 200 HTML; no feed declared in <link rel=alternate>)
    venturevalkyrie.com/feed               403  (blocked at the edge)
    greenlight.guru/feed                   404

**One source is already stale.** `medicaldeviceacademy.com` last published 2026-08-03 — four months. The founder's
instruction is to evaluate and retire long-idle sources rather than pad the count, so the registry records
`last_seen` and the report prints a frequency verdict instead of assuming every feed is alive.

**The five-way classification is the point, not a decoration.** Every extracted line is tagged as one of:

    fact         已经验证的事实 — stated in the source or checkable at the source
    opinion      作者本人公开表达的观点
    prediction   作者的预测与推测
    analysis     MedRadar 根据现有证据生成的分析
    lead         尚待验证的行业线索

Converting an opinion into a fact is the failure this product most needs to avoid, and a company's own marketing
described as independent research is the second. The prompt asks for the tag with every line, and the page shows the
tag beside the sentence.
"""

from __future__ import annotations

import argparse
import hashlib
import html
import json
import os
import re
import sys
import urllib.error
import urllib.parse
import urllib.request
from dataclasses import dataclass, field
from datetime import date, datetime, timedelta, timezone
from pathlib import Path
from typing import Any, Iterable, Mapping

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT))

UA = "MedRadar-Voices/1.0 (industry voices research; contact@medradar.icu)"

#: The five tags a sentence can carry. Order matters: it is the display order of a card.
#: How far back the first collection reaches. A morning digest looks at the recent past, not at today alone.
DEFAULT_LOOKBACK_DAYS = 7

TAGS = ("fact", "opinion", "prediction", "analysis", "lead")
TAG_LABEL = {
    "fact": "已验证的事实",
    "opinion": "作者观点",
    "prediction": "作者预测",
    "analysis": "MedRadar 分析",
    "lead": "待验证线索",
}

#: Technology fields the founder named, in the order they should be reported.
FIELDS = (
    "医疗影像", "生命监护", "麻醉", "呼吸", "内窥镜",
    "介入器械", "医疗机器人", "IVD", "医疗AI",
)


@dataclass
class Voice:
    """One monitored person or professional outlet, with what is needed to verify them."""

    key: str
    name: str
    role: str                      # 公开职业身份
    organisation: str              # 所属机构
    fields: tuple[str, ...]        # 研究/关注领域
    feed: str                      # 公开内容渠道
    channel: str                   # 渠道类型: substack / blog / podcast / media
    about: str = ""
    interests: str = ""            # 利益关联（咨询、投资、受雇）— stated only when the source states it
    access: str = "RSS 公开"        # 来源访问条件
    site: str = ""
    #: Filled by the collector.
    last_seen: str = ""
    items_30d: int = 0
    note: str = ""


#: Seed list from the directive plus what the probes confirmed. **Every entry here answered 200 with a feed.**
#: Nothing is added on reputation alone.
VOICES: tuple[Voice, ...] = (
    Voice(
        key="thedevicefiles",
        name="The Device Files",
        role="医疗器械产品开发与商业化独立作者",
        organisation="独立",
        fields=("介入器械", "医疗AI", "医疗机器人"),
        feed="https://thedevicefiles.substack.com/feed",
        channel="substack",
        site="https://thedevicefiles.substack.com/",
        about="从概念到商业化的产品开发笔记；写 FDA 审批风险、可穿戴神经刺激、硬件护城河。",
    ),
    Voice(
        key="theotherconsultants",
        name="The Other Consultants",
        role="医疗器械质量与法规顾问",
        organisation="The Other Consultants",
        fields=("医疗AI", "IVD"),
        feed="https://theotherconsultants.substack.com/feed",
        channel="substack",
        site="https://theotherconsultants.substack.com/",
        about="质量体系与法规视角；写机器学习医疗器械的独特风险要素。",
    ),
    Voice(
        key="medtechblog",
        name="MedTech Blog",
        role="医疗器械法规与临床评价作者",
        organisation="独立",
        fields=("IVD", "医疗AI"),
        feed="https://medtech.blog/rss.xml",
        channel="blog",
        site="https://medtech.blog/",
        about="以问句形式拆解法规判断：临床医生何时能推翻 AI 建议、标准变更时项目是否必须改。",
    ),
    Voice(
        key="devicetalks",
        name="DeviceTalks",
        role="医疗器械行业访谈播客",
        organisation="DeviceTalks / WTWH Media",
        fields=("内窥镜", "医疗机器人", "介入器械"),
        feed="https://www.devicetalks.com/feed/",
        channel="podcast",
        site="https://www.devicetalks.com/podcast/",
        about="企业高管长访谈；每期由受访者本人讲述研发与战略，是少见的原创访谈来源。",
    ),
    Voice(
        key="medicaldeviceacademy",
        name="Medical Device Academy",
        role="510(k) 与质量体系顾问",
        organisation="Medical Device Academy",
        fields=("IVD",),
        feed="https://medicaldeviceacademy.com/feed/",
        channel="blog",
        site="https://medicaldeviceacademy.com/blog/",
        about="510(k) 提交、审核报告写作、FDA 收费表的操作型内容。",
    ),
    Voice(
        key="medicaldesign",
        name="Medical Design & Outsourcing",
        role="器械设计与制造工程媒体",
        organisation="WTWH Media",
        fields=("介入器械", "医疗机器人"),
        feed="https://www.medicaldesignandoutsourcing.com/feed/",
        channel="media",
        site="https://www.medicaldesignandoutsourcing.com/",
        about="设计工程与代工制造视角，常有一手工艺细节。",
        access="RSS 公开（媒体，非个人）",
    ),
    Voice(
        key="medcitynews",
        name="MedCity News",
        role="医疗科技商业媒体",
        organisation="MedCity News",
        fields=("医疗AI", "IVD"),
        feed="https://medcitynews.com/feed/",
        channel="media",
        site="https://medcitynews.com/",
        about="医疗科技投融资与产品落地报道。",
        access="RSS 公开（媒体，非个人）",
    ),
)


# --------------------------------------------------------------------------------------------------------------- fetch


def fetch(url: str, *, timeout: int = 30) -> bytes:
    request = urllib.request.Request(url, headers={"User-Agent": UA, "Accept": "application/rss+xml, application/xml, text/xml, */*"})
    with urllib.request.urlopen(request, timeout=timeout) as response:
        return response.read()


_TAG_RE = re.compile(r"<[^>]+>")
_CDATA_RE = re.compile(r"<!\[CDATA\[(.*?)\]\]>", re.S)


def _text(raw: str) -> str:
    """Plain text from a feed field, **unwrapping CDATA first**.

    Round 383. _TAG_RE treats <![CDATA[title]]> as a tag and deletes it, so every Substack item came back with an
    empty title and was filtered out - measured on thedevicefiles: **20 items parsed, 0 survived**. The CDATA wrapper
    has to come off before tag stripping, in that order, or the wrapper eats the content.
    """
    value = _CDATA_RE.sub(lambda match: match.group(1), raw or "")
    value = html.unescape(_TAG_RE.sub(" ", value))
    return re.sub(r"\s+", " ", value).strip()


def _first(patterns: Iterable[str], raw: str) -> str:
    for pattern in patterns:
        match = re.search(pattern, raw, re.S | re.I)
        if match:
            return match.group(1)
    return ""


def _items(raw: str) -> list[dict[str, str]]:
    """Split a feed into items, tolerating both RSS (`<item>`) and Atom (`<entry>`)."""
    blocks = re.findall(r"<item[\s>].*?</item>", raw, re.S | re.I)
    if not blocks:
        blocks = re.findall(r"<entry[\s>].*?</entry>", raw, re.S | re.I)
    out: list[dict[str, str]] = []
    for block in blocks:
        title = _first((r"<title[^>]*>(.*?)</title>",), block)
        link = _first((r'<link[^>]*href="([^"]+)"', r"<link[^>]*>(.*?)</link>"), block)
        published = _first((r"<pubDate[^>]*>(.*?)</pubDate>",
                            r"<published[^>]*>(.*?)</published>",
                            r"<updated[^>]*>(.*?)</updated>",
                            r"<dc:date[^>]*>(.*?)</dc:date>"), block)
        body = _first((r"<content:encoded[^>]*>(.*?)</content:encoded>",
                       r"<content[^>]*>(.*?)</content>",
                       r"<description[^>]*>(.*?)</description>",
                       r"<summary[^>]*>(.*?)</summary>"), block)
        out.append({
            "title": _text(title),
            "url": html.unescape(link.strip()),
            "published": _text(published),
            "body": _text(body),
        })
    return [item for item in out if item["title"]]


def _iso(raw: str) -> str:
    value = (raw or "").strip()
    if not value:
        return ""
    head = value[:10]
    try:
        date.fromisoformat(head)
        return head
    except ValueError:
        pass
    for shape in ("%a, %d %b %Y %H:%M:%S %z", "%a, %d %b %Y %H:%M:%S",
                  "%a, %d %b %Y %H:%M:%S GMT", "%Y-%m-%dT%H:%M:%S%z", "%Y-%m-%dT%H:%M:%SZ"):
        try:
            return datetime.strptime(value, shape).date().isoformat()
        except ValueError:
            continue
    return ""


# ---------------------------------------------------------------------------------------------------------- extraction

SYSTEM = "You return strict JSON only. Never invent facts. Never turn an opinion into a fact."

INSTRUCTION = (
    "你是医疗器械行业的情报编辑，正在整理行业人物的原创内容。下面是一篇由「{name}」（{role}）发布的文章或节目摘要。\n"
    "请抽取 1-4 句有价值的原文要点。每一句必须带一个标签，标签只能取：\n"
    "  fact        —— 源文里明确陈述、可在源文核对的事实\n"
    "  opinion     —— 作者本人公开表达的观点或判断\n"
    "  prediction  —— 作者的预测与推测\n"
    "  lead        —— 值得继续追踪但尚未证实的线索\n"
    "不许使用 analysis 标签——MedRadar 自己的分析由我们另外生成，不交给模型。\n"
    "规则：\n"
    "1. 只能使用标题和正文里出现的信息，不得引入任何公司、数字、监管程序或研究结论。\n"
    "2. 如果正文只是一段节目导语，没有可抽取的观点，就返回空数组。宁可空，不要凑。\n"
    "3. 作者引用自己公司产品时标 opinion，不标 fact。\n"
    "4. 每句 40 个汉字以内，中文。\n"
    "只输出 JSON：{{\"points\":[{{\"text\":\"…\",\"tag\":\"fact|opinion|prediction|lead\"}}]}}"
)


def load_key() -> str:
    path = Path("/srv/medradar/.env")
    if not path.exists():
        return os.environ.get("DEEPSEEK_API_KEY", "")
    for line in path.read_text(encoding="utf-8", errors="replace").splitlines():
        if line.strip().startswith("DEEPSEEK_API_KEY"):
            return line.split("=", 1)[1].strip().strip('"').strip("'")
    return os.environ.get("DEEPSEEK_API_KEY", "")


def extract(item: Mapping[str, str], voice: Voice, *, key: str, model: str = "deepseek-flash",
            timeout: int = 90) -> tuple[list[dict[str, str]], dict[str, Any]]:
    """Ask the model for tagged points. Returns (points, usage). Never raises."""
    digest = (str(item.get("body") or ""))[:1500]
    payload = json.dumps({"title": item.get("title", ""), "body": digest}, ensure_ascii=False)
    body = json.dumps({
        "model": model,
        "messages": [
            {"role": "system", "content": SYSTEM},
            {"role": "user", "content": INSTRUCTION.format(name=voice.name, role=voice.role) + "\n\n" + payload},
        ],
        "temperature": 0,
        "max_tokens": 700,
        "response_format": {"type": "json_object"},
    }).encode()
    request = urllib.request.Request(
        "https://api.deepseek.com/chat/completions", data=body,
        headers={"Authorization": f"Bearer {key}", "Content-Type": "application/json", "User-Agent": UA})
    try:
        with urllib.request.urlopen(request, timeout=timeout) as response:
            reply = json.loads(response.read().decode("utf-8", "replace"))
    except Exception as error:  # noqa: BLE001
        return [], {"used": False, "reason": f"{type(error).__name__}: {error}"[:110]}
    usage = reply.get("usage") or {}
    try:
        content = json.loads(reply["choices"][0]["message"]["content"])
    except Exception:  # noqa: BLE001
        return [], {"used": False, "reason": "答复不是 JSON", **usage}
    points = []
    for row in content.get("points") or []:
        text = str(row.get("text") or "").strip()
        tag = str(row.get("tag") or "").strip()
        if text and tag in ("fact", "opinion", "prediction", "lead"):
            points.append({"text": text[:90], "tag": tag})
    return points, {"used": True, **usage}


# -------------------------------------------------------------------------------------------------------------- build


def collect(*, since: str = "", key: str = "", limit_per_source: int = 6,
            model: str = "deepseek-flash") -> dict[str, Any]:
    """Fetch every registered feed, keep what is recent, and tag what came back."""
    today = date.today().isoformat()
    # Round 383. cutoff = since or today asked for items published **today**, and on 2026-12-07 no feed had any -
    # the collection came back 7/7 sources ok and 0 items, which reads as a dead pipeline. A digest looks back:
    # DEFAULT_LOOKBACK_DAYS covers a week, and the seen-index is what stops the same item printing twice.
    cutoff = since or (date.fromisoformat(today) - timedelta(days=DEFAULT_LOOKBACK_DAYS)).isoformat()
    report: dict[str, Any] = {"date": today, "voices": [], "sources": [], "model": {"used": False}}
    totals = {"prompt_tokens": 0, "completion_tokens": 0, "calls": 0}

    for voice in VOICES:
        entry: dict[str, Any] = {
            "key": voice.key, "name": voice.name, "role": voice.role,
            "organisation": voice.organisation, "fields": list(voice.fields),
            "channel": voice.channel, "feed": voice.feed, "site": voice.site,
            "about": voice.about, "interests": voice.interests, "access": voice.access,
            "items": [], "error": "",
        }
        try:
            raw = fetch(voice.feed).decode("utf-8", "replace")
        except urllib.error.HTTPError as error:
            entry["error"] = f"HTTP {error.code}"
            report["sources"].append({"key": voice.key, "ok": False, "items": 0, "error": entry["error"]})
            report["voices"].append(entry)
            continue
        except Exception as error:  # noqa: BLE001
            entry["error"] = f"{type(error).__name__}: {error}"[:90]
            report["sources"].append({"key": voice.key, "ok": False, "items": 0, "error": entry["error"]})
            report["voices"].append(entry)
            continue

        parsed = _items(raw)
        entry["items_30d"] = sum(1 for one in parsed if _iso(one["published"]) >= _thirty_days_ago(today))
        entry["last_seen"] = max((_iso(one["published"]) for one in parsed), default="")

        fresh = [one for one in parsed if not _iso(one["published"]) or _iso(one["published"]) >= cutoff]
        fresh.sort(key=lambda one: _iso(one["published"]), reverse=True)
        for one in fresh[:limit_per_source]:
            item = {
                "title": one["title"], "url": one["url"], "published": _iso(one["published"]),
                "voice": voice.key, "voice_name": voice.name, "channel": voice.channel,
                "fields": list(voice.fields),
            }
            if key:
                points, usage = extract(one, voice, key=key, model=model)
                for name in ("prompt_tokens", "completion_tokens", "calls"):
                    totals[name] += int(usage.get(name) or 0)
                if usage.get("used"):
                    report["model"]["used"] = True
                item["points"] = points
            entry["items"].append(item)

        report["sources"].append({"key": voice.key, "ok": True, "items": len(entry["items"]),
                                  "last_seen": entry["last_seen"], "items_30d": entry["items_30d"]})
        report["voices"].append(entry)

    report["model"].update(totals)
    if key and not totals["calls"]:
        report["model"]["reason"] = "没有可抽取的条目"
    return report


def _thirty_days_ago(today: str) -> str:
    from datetime import timedelta
    return (date.fromisoformat(today) - timedelta(days=30)).isoformat()


# --------------------------------------------------------------------------------------------------------------- main


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(description="Collect original thinking from medical device builders.")
    parser.add_argument("--out", type=Path, default=None, help="where to write the JSON")
    parser.add_argument("--since", default="", help="only items published on or after this date")
    parser.add_argument("--llm", action="store_true", help="ask DeepSeek to extract tagged points")
    parser.add_argument("--model", default="deepseek-flash")
    parser.add_argument("--limit", type=int, default=6, help="items per source")
    parser.add_argument("--stdout", action="store_true")
    args = parser.parse_args(argv)

    key = load_key() if args.llm else ""
    report = collect(since=args.since, key=key, limit_per_source=args.limit, model=args.model)

    out = args.out or (ROOT / "data" / "radar" / "voices" / f"{report['date']}.json")
    if args.stdout:
        sys.stdout.write(json.dumps(report, ensure_ascii=False, indent=2))
        return 0

    out.parent.mkdir(parents=True, exist_ok=True)
    out.write_text(json.dumps(report, ensure_ascii=False, indent=1), encoding="utf-8")

    ok = sum(1 for one in report["sources"] if one["ok"])
    items = sum(len(voice["items"]) for voice in report["voices"])
    points = sum(len(item.get("points") or []) for voice in report["voices"] for item in voice["items"])
    print(f"wrote {out} · {ok}/{len(report['sources'])} sources ok · {items} items · {points} tagged points")
    for one in report["sources"]:
        mark = "✓" if one["ok"] else "✗"
        print(f"  {mark} {one['key']:<24} {one.get('items', 0):>2} 条 · 最近 {one.get('last_seen') or '—'} "
              f"· 30天 {one.get('items_30d', 0)} 条 {one.get('error','')}")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
