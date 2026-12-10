"""设备页的「官方证据」两块 HTML：Level A（官方文件段落）与 Level B（标题级直接研究）。

为什么单独一个模块
------------------
`pages.py` 是 12,090 行、265 个函数，本仓库的记录里它让每次直接编辑都出过事故
（唯一的锚点落在别的函数里、`NameError` 在渲染时才炸）。所以先把这个页面的 HTML 做成
**能单测的纯函数**，再由 `pages.py` 调一行——顺序反过来就是在一个 12k 行的文件上做实验。

两条产品约束（都来自实测，不是偏好）
----------------------------------
1. **两级分开显示，不合并计数**。同一台器械可能有 37 篇「全文中提到」和 2 篇「标题里出现」，
   合成「39 篇」会让读者以为 39 篇都在研究它。
2. **0 必须写出来**。省略整块等于让读者无法区分「没查」和「查了是 0」。
"""

from __future__ import annotations

import html
from typing import Any, Iterable, Mapping

#: 太长会挤爆页面；超长的段落给「另见原文」而不是继续堆。
MAX_SECTIONS = 8
MAX_SNIPPET = 600
MAX_PAPERS = 10

LEVEL_A_HEADING = "官方文件段落（Level A）"
LEVEL_B_HEADING = "标题级直接研究（Level B）"


def _escape(text: Any) -> str:
    return html.escape(str(text if text is not None else ""), quote=True)


def render_official_sections(official: Mapping[str, list[dict[str, Any]]] | None) -> str:
    """Level A：产品 → 文件 → 段落 → 原文片段，每段带字符区间与证据等级。

    `official` 为空时返回空串（整块不出现）——**这一块的「没有」由调用方决定怎么写**，
    因为「这台器械没有公开文件」和「我们还没抓」是不同的说法，模块不替调用方猜。
    """
    if not official:
        return ""
    parts: list[str] = [f"<h3>{LEVEL_A_HEADING}</h3>", '<ul class="official">']
    shown = 0
    for product_id, rows in sorted(official.items()):
        for row in rows:
            if shown >= MAX_SECTIONS:
                break
            snippet = " ".join(str(row.get("snippet") or "").split())[:MAX_SNIPPET]
            span = f"{row.get('char_start')}-{row.get('char_end')}"
            level = row.get("evidence_level") or "unclassified"
            basis = row.get("evidence_basis") or ""
            parts.append(
                f'<li><span class="evidence-level" title="{_escape(basis)}">[{_escape(level)}]</span> '
                f"<strong>{_escape(row.get('section_name'))}</strong> "
                f'<code>{_escape(product_id)} · {_escape(span)}</code><br>'
                f'<span class="snippet">{_escape(snippet)}</span></li>')
            shown += 1
        if shown >= MAX_SECTIONS:
            break
    parts.append("</ul>")
    return "\n".join(parts)


def render_direct_papers(papers: Iterable[Mapping[str, Any]] | None, *,
                         empty_note: str = "") -> str:
    """Level B：论文标题里出现这台器械名（检索时带厂商名共现）。

    `papers` 为空时**仍然输出标题与一个诚实的 0**，因为「这一档为 0」本身是信息。
    """
    rows = list(papers or [])
    parts: list[str] = [f"<h3>{LEVEL_B_HEADING}</h3>"]
    if not rows:
        note = empty_note or "0 篇（这一档目前为空，不等于没有相关研究）"
        parts.append(f'<p class="muted">{_escape(note)}</p>')
        return "\n".join(parts)
    parts.append('<ul class="direct-papers">')
    for row in rows[:MAX_PAPERS]:
        paper_id = row.get("pmid") or row.get("paper_id")
        title = " ".join(str(row.get("title") or "").split())
        year = row.get("year") or "?"
        link = (f'<a href="https://pubmed.ncbi.nlm.nih.gov/{_escape(paper_id)}/" '
                f'rel="noopener">{_escape(paper_id)}</a>') if paper_id else ""
        parts.append(f"<li>{_escape(year)} · {link} · {_escape(title)}</li>")
    parts.append("</ul>")
    if len(rows) > MAX_PAPERS:
        parts.append(f'<p class="muted">另 {len(rows) - MAX_PAPERS} 篇未列出</p>')
    return "\n".join(parts)


def render_evidence_blocks(timeline: Any) -> str:
    """把上面两块拼成一段 HTML，供 `pages.py` 一次调用。

    `timeline` 只需要有 `official` 与 `papers` 两个属性（`DeviceTimeline` 就是）；
    缺任何一个都当作空处理，不抛错——页面不能因为证据缺失而 500。
    """
    official = getattr(timeline, "official", None) or {}
    papers: list[dict[str, Any]] = []
    for history in (getattr(timeline, "papers", None) or {}).values():
        papers.extend(getattr(history, "direct", None) or [])
    blocks = [render_official_sections(official), render_direct_papers(papers)]
    return "\n".join(block for block in blocks if block)
