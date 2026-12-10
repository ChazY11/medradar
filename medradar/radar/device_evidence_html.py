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


def _pdf_href(product_id: Any) -> str:
    """The original document URL for a 510(k) identifier, or "" when the identifier cannot be used."""
    value = str(product_id or "").strip().upper()
    if not value.startswith("K"):
        return ""
    try:
        from .documents import derive_510k_pdf_url

        return derive_510k_pdf_url(value) or ""
    except Exception:  # noqa: BLE001 - a missing URL must not cost the block
        return ""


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
            # Round 717. **The span was stated and the file was not linked.** `char_start`/`char_end`
            # only mean something if the reader can open the document and look; without the URL the
            # citation was a claim about a document we happen to hold.
            source = _pdf_href(product_id)
            where = (f'<a href="{_escape(source)}" rel="noreferrer noopener" target="_blank">'
                     f'原件 PDF</a>' if source else "")
            parts.append(
                f'<li><span class="evidence-level" title="{_escape(basis)}">[{_escape(level)}]</span> '
                f"<strong>{_escape(row.get('section_name'))}</strong> "
                f'<code>{_escape(product_id)} · {_escape(span)}</code>'
                + (f" · {where}" if where else "")
                + f'<br><span class="snippet">{_escape(snippet)}</span></li>')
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
    # Round 748. **These rows have a provenance the block never stated: twenty hand-written queries.**
    #
    # Measured 2026-12-10: all 105 rows in `paper_device_link` carry `match_level='title'` and a `query` value of
    # the form `"PRODUCT" AND "Company"`. A reader seeing 「5 篇」 read it as a running search; it is one query,
    # typed once. The sentence below names the query and says the coverage is a sample — because the credibility
    # of a sample depends on the reader knowing it is one.
    queries = []
    for row in rows:
        value = str(row.get("query") or "").strip()
        if value and value not in queries:
            queries.append(value)
    if queries:
        shown = "、".join(f"<code>{_escape(one)}</code>" for one in queries[:3])
        more = f" 等 {len(queries)} 条" if len(queries) > 3 else ""
        parts.append(
            f'<p class="muted small">这 {len(rows)} 条来自当初手写的一次检索{more}：{shown}。'
            '它证明这些论文的<b>标题</b>里出现了这个产品名与厂商名，'
            '<b>不证明我们把这个产品的论文搜全了</b>——这是一次抽样，不是一次全量检索。</p>')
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
    # Round 702. **Two `<h3>` appeared on the page with no parent `<h2>`.**
    #
    # Measured 2026-12-10 with `tools/read_page.py --blocks` on `/device?query=K263827`: the outline read
    #
    #     <h2>1 · 批文与规格            ← first h2 on the page
    #     …
    #     <h3>官方文件段落（Level A）    ← but these two came BEFORE it
    #     <h3>标题级直接研究（Level B）
    #
    # An h3 without an h2 above it is a heading that belongs to nothing — a reader scanning the outline sees two
    # level-3 sections that appear to be children of the 17-question card, and the level A/B distinction (which
    # is the evidence grading the founder asked to be visible) reads as a stray sub-list rather than as a
    # section. The two blocks are one thing: what official documents and title-level papers say, at levels A and
    # B. So they get one heading and keep their own as h3.
    blocks = [render_official_sections(official), render_direct_papers(papers)]
    inner = "\n".join(block for block in blocks if block)
    if not inner:
        return ""
    return ('<h2>官方证据：文件原文与直接研究</h2>'
            '<p class="muted small">这一节把<b>A 级</b>（FDA 文件里的原句）与<b>B 级</b>（论文标题里出现这台器械）'
            '分开列。两块都不是「这台器械的完整技术资料」——A 级只到文件段落，B 级只到标题。</p>'
            + inner)
