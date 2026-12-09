"""MedRadar Voices — the page that shows what the industry's builders are thinking.

Founder directive 004. Two things this page must not do:

**Never let a reader mistake one kind of sentence for another.** Every extracted line carries its tag beside it -
已验证的事实 / 作者观点 / 作者预测 / 待验证线索 / MedRadar 分析 - because the whole point of the five-way split is that a
reader can tell what the source said from what we concluded. `analysis` is ours; the other four are theirs.

**Never let a source look healthier than it is.** A feed that has published nothing in four months is printed with its
own count and its own last-seen date, so 「7 个源」 is visible as one live source and several idle ones rather than a
number that flatters the network.
"""

from __future__ import annotations

import json
from pathlib import Path
from typing import Any, Mapping, Sequence

from .daily import esc, n, safe_href

#: Tag order is display order: what was stated, what was claimed, what was guessed, what is unverified, then ours.
TAG_ORDER = ("fact", "opinion", "prediction", "lead", "analysis")
TAG_LABEL = {
    "fact": "已验证的事实",
    "opinion": "作者观点",
    "prediction": "作者预测",
    "lead": "待验证线索",
    "analysis": "MedRadar 分析",
}
TAG_NOTE = {
    "fact": "源文里明确陈述，可在原文核对",
    "opinion": "作者本人公开表达，不是事实陈述",
    "prediction": "作者的推测，尚未发生",
    "lead": "值得追踪，但还没有证据落地",
    "analysis": "MedRadar 的判断，不是作者说的",
}

VOICES_DIR = Path("data/radar/voices")


def _root(root: Path | str | None) -> Path:
    if root:
        return Path(root)
    import os
    return Path(os.environ.get("MEDRADAR_RADAR_DIR", "data/radar"))


def available_dates(root: Path | None = None) -> list[str]:
    base = _root(root) / "voices"
    if not base.is_dir():
        return []
    return sorted((path.stem for path in base.glob("*.json")), reverse=True)


def load(date: str, root: Path | None = None) -> Mapping[str, Any] | None:
    path = _root(root) / "voices" / f"{date}.json"
    if not path.exists():
        return None
    try:
        return json.loads(path.read_text(encoding="utf-8"))
    except (ValueError, OSError):
        return None


def _points(item: Mapping[str, Any]) -> list[str]:
    """The tagged points of one item, grouped by tag in display order."""
    buckets: dict[str, list[str]] = {}
    for point in item.get("points") or []:
        tag = str(point.get("tag") or "")
        text = str(point.get("text") or "").strip()
        if tag in TAG_LABEL and text:
            buckets.setdefault(tag, []).append(text)
    out = []
    for tag in TAG_ORDER:
        for text in buckets.get(tag, []):
            out.append(f'<li class="voice-point"><span class="voice-tag voice-tag-{esc(tag)}">'
                       f'{esc(TAG_LABEL[tag])}</span> {esc(text)}</li>')
    return out


def _voice_card(voice: Mapping[str, Any]) -> str:
    fields = "、".join(str(one) for one in (voice.get("fields") or [])) or "未标注"
    items = list(voice.get("items") or [])
    listed = []
    for item in items:
        points = _points(item)
        if not points:
            continue
        listed.append(
            f'<div class="voice-item"><h4><a href="{safe_href(item.get("url"))}" rel="noopener noreferrer nofollow" '
            f'target="_blank">{esc(item.get("title"))}</a></h4>'
            f'<p class="small muted">{esc(item.get("published") or "来源未给日期")}</p>'
            f'<ul class="voice-points">{"".join(points)}</ul></div>')
    body = "".join(listed) or (
        '<p class="small muted">本次窗口里没有可抽取的原创要点——'
        '要么这几天没发，要么发的是通知类内容。没有要点不等于没有更新。</p>')
    return (
        '<section class="card voice-card">'
        f'<h3>{esc(voice.get("name"))}</h3>'
        f'<p class="small"><b>{esc(voice.get("role"))}</b> · {esc(voice.get("organisation"))}</p>'
        f'<p class="small muted">领域：{esc(fields)} · 渠道：{esc(voice.get("channel"))} · '
        f'访问条件：{esc(voice.get("access"))}</p>'
        + (f'<p class="small muted">{esc(voice.get("about"))}</p>' if voice.get("about") else "")
        + (f'<p class="small muted">利益关联（源自己披露）：{esc(voice.get("interests"))}</p>'
           if voice.get("interests") else "")
        + body
        + '</section>'
    )


def _source_table(payload: Mapping[str, Any]) -> str:
    rows = []
    for one in payload.get("sources") or []:
        ok = bool(one.get("ok"))
        mark = "✓" if ok else "✗"
        last = str(one.get("last_seen") or "—")
        rows.append(f'<tr><td>{esc(one.get("key"))}</td><td>{mark}</td>'
                    f'<td class="small">{n(one.get("items"))}</td>'
                    f'<td class="small">{esc(last)}</td>'
                    f'<td class="small">{n(one.get("items_30d"))}</td></tr>')
    idle = [one for one in (payload.get("sources") or [])
            if one.get("ok") and int(one.get("items_30d") or 0) == 0]
    note = ""
    if idle:
        names = "、".join(str(one.get("key")) for one in idle)
        note = (f'<p class="small"><b>{len(idle)} 个源最近 30 天没有新内容</b>（{esc(names)}）。'
                '它们仍被监测，但不计入「有产出的来源」——按指令，长期无价值的来源要主动淘汰，'
                '而不是留在名单里充数。</p>')
    return ('<section class="card"><h2>监测来源</h2>'
            '<table class="grid"><thead><tr><th>源</th><th>状态</th><th>本次条目</th>'
            '<th>最近一条</th><th>30 天</th></tr></thead>'
            f'<tbody>{"".join(rows)}</tbody></table>{note}</section>')


def page(date: str, payload: Mapping[str, Any] | None, *, dates: Sequence[str] = (),
         layout: Any = None, crumbs: Any = None) -> str:
    """One collection of MedRadar Voices."""
    if layout is None or crumbs is None:
        from . import pages as _pages
        layout = layout or _pages.layout
        crumbs = crumbs or _pages._crumbs

    if payload is None:
        body = (crumbs([("首页", "/"), ("行业之声", "/voices"), (date, "")])
                + f'<h1>行业之声 · {esc(date)}</h1>'
                + '<div class="gap"><b>这一天没有采集过。</b>'
                '文件不在盘上，所以这不是「那天没有人说话」，而是「我们没有在那一天跑过」。</div>')
        return layout(title=f"行业之声 {date} · MedRadar", body=body, active="voices")

    voices = payload.get("voices") or []
    sources = payload.get("sources") or []
    ok = sum(1 for one in sources if one.get("ok"))
    listed = sum(len(voice.get("items") or []) for voice in voices)
    points = sum(len(item.get("points") or []) for voice in voices for item in voice.get("items") or [])

    tag_note = "".join(
        f'<li class="small"><b>{esc(TAG_LABEL[tag])}</b> — {esc(TAG_NOTE[tag])}</li>'
        for tag in TAG_ORDER)

    body = (
        crumbs([("首页", "/"), ("行业之声", "/voices"), (date, "")])
        + f'<h1>行业之声 · {esc(date)}</h1>'
        + f'<p class="verdict">监测 <b>{n(len(voices))}</b> 个来源，其中 <b>{n(ok)}</b> 个这次取到了内容；'
        + f'共 <b>{n(listed)}</b> 条，抽出 <b>{n(points)}</b> 条带标签的原创要点。</p>'
        + '<p class="small muted">这里关心的不是「世界发生了什么」，而是'
          '<b>那些正在改变医疗器械行业的人在想什么、在解决什么问题</b>。'
          '每一句都标了它是哪一种：</p>'
        + f'<ul class="voice-legend">{tag_note}</ul>'
        + _source_table(payload)
        + "".join(_voice_card(voice) for voice in voices)
        + '<p class="small muted">采集只用 RSS / Atom 公开 Feed——每个源都是作者自己发布的。'
          '不购买字幕或社交平台服务，也不绕过任何访问限制。</p>'
    )
    return layout(title=f"行业之声 {date} · MedRadar", body=body, active="voices")


def index(*, root: Path | None = None, layout: Any = None, crumbs: Any = None) -> str:
    """`/voices`: the newest collection."""
    dates = available_dates(root)
    if layout is None or crumbs is None:
        from . import pages as _pages
        layout = layout or _pages.layout
        crumbs = crumbs or _pages._crumbs
    if not dates:
        body = (crumbs([("首页", "/"), ("行业之声", "")])
                + '<h1>行业之声</h1>'
                + '<div class="gap"><b>还没有采集过。</b>'
                '跑一次 <code>tools/voices_collect.py --llm</code> 就会出现第一天。</div>')
        return layout(title="行业之声 · MedRadar", body=body, active="voices")
    return page(dates[0], load(dates[0], root), dates=dates, layout=layout, crumbs=crumbs)
