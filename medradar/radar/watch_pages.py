"""`/watch` 与 `/watch/<key>`：把研发方向的简报做成页面（R12）。

**为什么先做页面、不先做 watchlist 行。** `human.db.watchlist` 的过滤器只认 `scope/source/topic/company/q/...`
这些**供给端字段**，而「这个方向的东西」是一个**对读者的判断**，不是一条供给过滤。把 specialty 塞进现有
过滤器而不让 feed 真的按它过滤，会得到一个「保存了但不起作用」的订阅——比没有更糟。
所以这一轮先把**判断和它的证据**做成可读页面，watchlist 的接入留到 feed 能真的按方向过滤时再做。

**每一节都带三个东西**：方向自己的问题、命中条数、以及**判定用的词表**。没有这三样，读者无从判断
「系统认为这与我有关」到底是什么意思。

**空态是产品的一部分。** 「本周期没有匹配到」与「这个方向没有变化」是两句话，页面必须说前一句。
"""

from __future__ import annotations

from typing import Any

from .specialties import BY_KEY, SPECIALTIES, digests


def _esc(value: Any) -> str:
    import html

    return html.escape("" if value is None else str(value), quote=True)


def index_body(ledger_path: str, *, days: int = 7, limit: int = 12) -> str:
    """All directions, one screen: what matched, and how much of it there was."""
    results = digests(ledger_path, days=days, limit=limit)
    parts = [f"<h1>研发方向简报</h1>",
             f"<p class=\"small muted\">近 {days} 天。每条按事件标题与<b>该方向的词表</b>匹配，"
             f"词表在每块下面原文列出——相关性是判断，判断必须可复核。"
             f"空块的意思是「这个窗口没有匹配到」，不是「这个方向没有变化」。</p>"]
    for result in results:
        parts.append(f'<h2><a href="/watch/{_esc(result.specialty.key)}">{_esc(result.specialty.label)}</a> '
                     f'<span class="tag">{result.count} 条</span></h2>')
        parts.append(f'<p class="small muted">{_esc(result.specialty.question)}</p>')
        if not result.items:
            parts.append('<p class="small muted">这个窗口里没有匹配到。</p>')
        else:
            parts.append("<ul>" + "".join(
                f'<li>{_esc(item["date"] or str(item["detected_at"])[:10])} '
                f'· {_esc(item["title"][:110])} '
                f'<span class="small muted">({_esc("/".join(item["matched_words"]))})</span></li>'
                for item in result.items) + "</ul>")
        parts.append(f'<p class="small muted">判定词：{_esc(" · ".join(result.specialty.words))}</p>')
    return "".join(parts)


def detail_body(ledger_path: str, key: str, *, days: int = 7, limit: int = 40) -> str | None:
    """One direction, with every match's source and the words that put it there."""
    specialty = BY_KEY.get(key)
    if specialty is None:
        return None
    result = digests(ledger_path, days=days, limit=limit, keys=[key])[0]
    parts = [f"<h1>{_esc(specialty.label)} · 近 {days} 天</h1>",
             f'<p class="small muted">{_esc(specialty.question)}</p>',
             f'<p class="small muted">扫描 {result.scanned} 条事件 · 命中 {result.count} 条 · '
             f'<a href="/watch">全部方向</a></p>']
    if not result.items:
        parts.append('<p class="small muted">这个窗口里没有匹配到。'
                     '注意这与「这个方向没有变化」不是同一句话——是我们没有在标题里匹配到。</p>')
    else:
        parts.append("<table class=\"grid\"><thead><tr><th>日期</th><th>事件</th><th>命中词</th>"
                     "<th>来源</th></tr></thead><tbody>")
        for item in result.items:
            source = item["evidence"][0] if item["evidence"] else ""
            link = f'<a href="{_esc(source)}">原始来源</a>' if source else f'{_esc(item["source_id"])}'
            parts.append(f'<tr><td class="small muted">{_esc(item["date"] or "")}</td>'
                         f'<td>{_esc(item["title"][:160])}</td>'
                         f'<td class="small muted">{_esc("/".join(item["matched_words"]))}</td>'
                         f'<td class="small muted">{link}</td></tr>')
        parts.append("</tbody></table>")
        parts.append(f"<p class=\"small muted\">分布：{_esc(result.by_type())}</p>")
    parts.append(f'<p class="small muted"><b>判定词表</b>：{_esc(" · ".join(specialty.words))}</p>')
    parts.append(f'<p class="small muted">口径：{_esc(specialty.rationale)}</p>')
    parts.append('<p class="small muted">这份简报不评分、不把「匹配到」当作「重要」。'
                 '重要与否要看原文与你的产品，页面只负责把原文摆出来。</p>')
    return "".join(parts)
