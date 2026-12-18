"""Progressive, evidence-first reading for active research records.

This is a presentation adapter over `research_pages.report()`. It neither builds nor infers research content. Existing
records contain facts plus internal table references; newer records may additionally carry official URLs, quotations,
sections, pages and extracted values. Both shapes remain readable, and internal provenance is never mislabelled as an
original source.
"""
from __future__ import annotations

import html
import re
from pathlib import Path
from typing import Any
from urllib.parse import quote as url_quote, urlparse

from .research import ABSENT, PRESENT, UNKNOWN

STATUS_LABEL = {PRESENT: "有证据", ABSENT: "查过没有", UNKNOWN: "查不了"}
_URL = re.compile(r"https?://[^\s<>\"]+", re.I)


def _esc(value: Any) -> str:
    return html.escape("" if value is None else str(value), quote=True)


def _safe_url(value: Any) -> str:
    if not isinstance(value, str):
        return ""
    candidate = value.strip()
    parsed = urlparse(candidate)
    return candidate if parsed.scheme in {"https", "http"} and parsed.netloc else ""


_EVENT_ID_RE = re.compile(r"\bev_[0-9a-f]{24}\b")


def _link_event_ids(text: str) -> str:
    """Escape a plain-text segment and link production event ids to their /intel page."""
    out: list[str] = []
    last = 0
    for match in _EVENT_ID_RE.finditer(text):
        out.append(_esc(text[last:match.start()]))
        event_id = match.group(0)
        out.append(f'<a class="research-inline-source" href="/intel/{_esc(event_id)}">{_esc(event_id)}</a>')
        last = match.end()
    out.append(_esc(text[last:]))
    return "".join(out)


def _linkify(value: Any) -> str:
    """Localise stored legacy text, then link only explicit HTTP(S) evidence addresses."""
    # Stored reports predate the current Chinese glosses. Reuse the canonical helpers rather than
    # forking their table/state vocabulary into this presentation component.
    from .research_pages import _gloss_tables, _localise_state

    text = _gloss_tables(_localise_state("" if value is None else str(value)))
    parts: list[str] = []
    cursor = 0
    for match in _URL.finditer(text):
        raw = match.group(0)
        # Sentence punctuation is not part of the evidence address.
        url = raw.rstrip(".,;，。；")
        trailing = raw[len(url):]
        if not _safe_url(url):
            continue
        parts.append(_link_event_ids(text[cursor:match.start()]))
        escaped = _esc(url)
        parts.append(f'<a class="research-inline-source" href="{escaped}" rel="noopener">{escaped}</a>')
        parts.append(_link_event_ids(trailing))
        cursor = match.end()
    parts.append(_link_event_ids(text[cursor:]))
    linked = "".join(parts)
    # A small subset of legacy facts used Markdown emphasis. Escape first, then format only that explicit pair.
    return re.sub(r"\*\*([^*]+)\*\*", r"<strong>\1</strong>", linked)


def _internal_trace(item: dict[str, Any]) -> str:
    from .research_pages import _table_gloss

    table = item.get("table")
    key = item.get("key")
    rows = item.get("rows")
    if not table and not key and rows is None:
        return ""
    detail = [f"<code>{_esc(table or '（未记录表名）')}</code>"]
    gloss = _table_gloss(str(table or ""))
    if gloss:
        detail.append(f"<span>{_esc(gloss)}</span>")
    detail.append(f"key <code>{_esc(key if key not in (None, '') else '（未记录键）')}</code>")
    if isinstance(rows, int):
        detail.append(f"{rows:,} 行")
    body = " · ".join(part for part in detail if part)
    return ('<details class="research-trace"><summary>内部追溯信息</summary>'
            f'<p>{body}</p><p>表名与键用于复核本库记录，不等于原始外部证据。</p></details>')


def _evidence_item(item: Any) -> str:
    if not isinstance(item, dict):
        return f'<li class="research-evidence"><p>{_esc(item)}</p></li>'
    raw_url = item.get("source_url") or item.get("url") or item.get("link")
    url = _safe_url(raw_url)
    rejected_reason = ""
    if str(item.get("table") or "") in {"pdf_link_check", "fda_document", "fda_document_section"} and url:
        # Preserve the later FDA-host gate: an archived URL is not evidence merely because it is HTTP(S).
        # This is an FDA document PDF, not an intelligence-event `source_url` parameter. Use the
        # document predicate in research.py; source_health.is_fda_source_url serves the latter contract.
        from .research import _is_fda_source_url

        if not _is_fda_source_url(url):
            rejected_reason = "原件地址未通过 FDA 主机核验，不渲染为链接"
            url = ""
    elif raw_url and not url:
        from .research_pages import _source_url_reason

        rejected_reason = _source_url_reason(raw_url)
    host = urlparse(url).netloc if url else ""
    title = item.get("title") or item.get("document_id") or (f"原始来源 · {host}" if host else "记录依据")
    metadata = []
    if item.get("char_start") is not None and item.get("char_end") is not None:
        metadata.append(f"<span>字符位置 {_esc(item['char_start'])}–{_esc(item['char_end'])}</span>")
    for key, label in (("source", "来源"), ("submission_kind", "文件"),
                       ("section_name", "章节"), ("page", "页码"), ("document_id", "文档"),
                       ("year", "年份"), ("match_level", "关联判据"), ("http_status", "HTTP"),
                       ("content_bytes", "字节"), ("checked_at", "核于")):
        if item.get(key) not in (None, ""):
            shown = f"{int(item[key]):,}" if key == "content_bytes" else str(item[key])
            metadata.append(f"<span>{label} {_esc(shown)}</span>")
    value = item.get("value")
    unit = item.get("unit")
    parameter = item.get("parameter") or item.get("name")
    measurement = ""
    if value not in (None, ""):
        measurement = (f'<p class="research-measurement"><span>{_esc(parameter or "文档陈述值")}</span>'
                       f'<strong>{_esc(value)}{(" " + _esc(unit)) if unit else ""}</strong></p>')
    quotation = item.get("snippet") or item.get("sentence") or item.get("quote")
    quote = f'<blockquote class="research-quote">{_esc(quotation)}</blockquote>' if quotation else ""
    link = (f'<a class="research-source-link" href="{_esc(url)}" rel="noopener">打开原始证据 ↗</a>'
            if url else "")
    rejected = f'<p class="research-source-rejected">{_esc(rejected_reason)}</p>' if rejected_reason else ""
    trace = _internal_trace(item)
    if not url and not quotation and not measurement and not trace:
        # Unknown future shapes stay visible rather than disappearing because this renderer did not recognise them.
        trace = f'<pre class="research-unknown-fields">{_esc(item)}</pre>'
    metadata_html = ""
    if metadata:
        metadata_html = '<div class="research-evidence-meta">' + "".join(metadata) + "</div>"
    return (f'<li class="research-evidence"><div class="research-evidence-head"><strong>{_esc(title)}</strong>'
            f'{link}</div>{metadata_html}{rejected}{measurement}{quote}{trace}</li>')


def _evidence(items: Any) -> str:
    if not isinstance(items, list) or not items:
        return ""
    rendered = [_evidence_item(item) for item in items]
    first, rest = rendered[:3], rendered[3:]
    extra = ""
    if rest:
        extra = (f'<details class="research-more"><summary>展开其余 {len(rest)} 条证据</summary>'
                 f'<ul class="research-evidence-list">{"".join(rest)}</ul></details>')
    return ('<div class="research-proof"><h3>证据与出处</h3>'
            f'<ul class="research-evidence-list">{"".join(first)}</ul>{extra}</div>')


_SUBMISSION = re.compile(r"^(?:K\d{6}|P\d{6}(?:S\d{3})?|DEN\d{6}|H\d{6})$", re.I)


def _regulatory_note(section: dict[str, Any]) -> str:
    """Keep the later #827/#926 explanation and submission-number safeguards visible."""
    if str(section.get("id") or "") != "regulatory":
        return ""
    items = [item for item in (section.get("evidence") or []) if isinstance(item, dict)]
    has_link = any(_safe_url(item.get("source_url") or item.get("url")) for item in items
                   if str(item.get("table") or "") in {"pdf_link_check", "fda_document"})
    if has_link:
        return ""
    submission = next((str(item.get("key") or "").strip() for item in items
                       if str(item.get("table") or "") == "fda_letter_fact"
                       and _SUBMISSION.fullmatch(str(item.get("key") or "").strip())), "")
    if submission:
        text = (f"本节没有可核验的原件链接：依据 FDA 函件原文（提交号 {submission}），"
                "可在 FDA 站内按该编号检索原件；本库未记录摘要。")
    elif items:
        text = "本节没有可核验的原件链接：现有证据未提供通过核验的 FDA 原件地址。"
    elif section.get("gap"):
        text = "本节没有可核验的原件链接：原因见上方缺口说明，不是页面漏渲染。"
    else:
        text = "本节没有可核验的原件链接：本库持有该提交号的文件，但尚未抽出可核验的正文段落或函件事实。"
    return f'<p class="research-source-missing">{_esc(text)}</p>'


def render_report(payload: dict[str, Any], *, subject: str = "") -> str:
    """Render the existing report payload as summary → facts → evidence → unknowns."""
    subject = str(payload.get("subject") or subject)
    sections = payload.get("sections") if isinstance(payload.get("sections"), list) else []
    prepared: list[tuple[str, dict[str, Any]]] = []
    used: set[str] = set()
    for index, section in enumerate(sections):
        if not isinstance(section, dict):
            continue
        base = re.sub(r"[^a-zA-Z0-9_-]+", "-", str(section.get("id") or "section")).strip("-") or "section"
        anchor = f"research-{base}"
        suffix = 2
        while anchor in used:
            anchor = f"research-{base}-{suffix}"
            suffix += 1
        used.add(anchor)
        prepared.append((anchor, section))

    facts = int(payload.get("facts_count") or 0)
    gaps = int(payload.get("gaps_count") or 0)
    evidence_count = int(payload.get("evidence_count") or 0)
    toc_items = []
    for anchor, section in prepared:
        chapter = str(section.get("title") or "未命名章节")
        status = str(section.get("status") or UNKNOWN)
        state = "仍需回答" if section.get("id") == "open_questions" else STATUS_LABEL.get(status, status)
        toc_items.append(f'<a href="#{_esc(anchor)}" title="{_esc(chapter)}：{_esc(state)}">{_esc(chapter)}</a>')
    toc = "".join(toc_items)
    body = [f'''<article class="research-dossier">
<header class="research-record-head">
  <p class="research-record-kicker">Active research / {_esc(subject)}</p>
  <h1>{_esc(payload.get("title") or subject)}</h1>
  <p class="research-record-meta">提交号 <code>{_esc(subject)}</code> · 生成于 {_esc(payload.get("generated_at") or "未标明")}</p>
  <div class="research-record-ledger" aria-label="档案覆盖概况">
    <span><strong>{facts}</strong> 条已记录事实</span><span><strong>{gaps}</strong> 个分节仍有缺口</span>
    <span><strong>{evidence_count}</strong> 条证据索引</span>
  </div>
  <p class="research-record-links"><a href="/research">研究目录</a> · <a href="/research?kind=device">设备研究</a> · <a href="/device?q={url_quote(subject)}">在设备页看这台器械 →</a></p>
</header>
<nav class="research-toc" aria-label="档案章节"><strong>本页结构</strong><div>{toc}</div></nav>
<div class="research-sections">''']
    for anchor, section in prepared:
        status = str(section.get("status") or UNKNOWN)
        status_label = "仍需回答" if section.get("id") == "open_questions" else STATUS_LABEL.get(status, status)
        facts_html = ""
        if isinstance(section.get("facts"), list) and section["facts"]:
            facts_html = '<ul class="research-facts">' + "".join(
                f"<li>{_linkify(fact)}</li>" for fact in section["facts"]) + "</ul>"
        gap = section.get("gap")
        gap_html = (f'<div class="research-gap"><strong>尚未回答 / 阅读边界</strong><p>{_linkify(gap)}</p></div>'
                    if gap else "")
        if not facts_html and not gap_html and not section.get("evidence"):
            facts_html = '<p class="research-empty">本节没有可展示的记录；记录也没有提供原因。</p>'
        body.append(f'''<section class="research-section" id="{_esc(anchor)}">
<div class="research-section-head"><h2>{_esc(section.get("title") or "未命名章节")}</h2>
<span class="research-status research-status-{_esc(status)}">{_esc(status_label)}</span></div>
{facts_html}{gap_html}{_evidence(section.get("evidence"))}{_regulatory_note(section)}</section>''')
    if not prepared:
        body.append('<p class="research-empty">这份记录没有分节内容。空分节不能被读成研究已经完成。</p>')
    body.append('''</div><aside class="research-record-foot">事实、缺口与证据来自同一份现有研究记录。
    原始文件与内部追溯分层展示；没有证据的地方不作补写。这份记录不含推断性结论：技术原理、结构与工艺需要读原件。</aside></article>''')
    return "".join(body) + RESEARCH_CSS


def detail_body(ledger_path: str | Path, subject: str) -> str | None:
    """Read through the existing repository function; a missing subject remains a real 404."""
    from .research_pages import report

    payload = report(ledger_path, subject)
    return None if payload is None else render_report(payload, subject=subject)


def render_index(rows: list[dict[str, Any]], *, total: int | None = None, needle: str = "",
                 offset: int = 0, limit: int = 50, kind: str = "", event_type: str = "",
                 context_html: str = "") -> str:
    """Combine whole-store server search/pagination with instant filters on the current page."""
    limit = max(1, int(limit))
    offset = max(0, int(offset))
    wanted = " ".join(str(needle or "").split())
    total = len(rows) if total is None else int(total)
    page = offset // limit + 1
    shown_from = offset + 1 if rows else 0
    shown_to = offset + len(rows)

    kind = kind if kind in ("event", "device") else ""
    event_type = str(event_type or "").strip() if kind == "event" else ""
    hidden = f'<input type="hidden" name="kind" value="{kind}">' if kind else ""
    if event_type:
        hidden += f'<input type="hidden" name="type" value="{_esc(event_type)}">'
    label = {"event": "（事件研究）", "device": "（设备研究）"}.get(kind, "")

    def page_href(target: int) -> str:
        query = f"q={url_quote(wanted)}&" if wanted else ""
        if kind:
            query += f"kind={kind}&"
        if event_type:
            query += f"type={url_quote(event_type)}&"
        return f"/research?{query}page={target}"

    summary = (f'<p class="small">筛「{_esc(wanted)}」：{total} 条。 '
               '<a href="/research">看全部</a></p>' if wanted else
               (f'<p class="research-index-total">共有 <b>{total}</b> 份研究记录{label}'
                '（按对象去重，每份取最新一版）。</p>' if total else ""))
    head = f'''<header class="research-index-head"><p class="research-record-kicker">Active research / archive</p>
<h1>主动研究档案</h1><p>每条档案由一条已发现的监管或行业事件触发。这里列出每个产品或事件的最新记录；
事实、证据索引与缺口分列，缺口多不代表产品差，而是下一步研究范围更明确。</p>{summary}{context_html}</header>
<form class="research-index-tools" method="get" action="/research">{hidden}
<label for="research-index-query">按提交号、产品或企业筛选</label>
<input id="research-index-query" aria-label="筛选研究记录" name="q" type="search" value="{_esc(wanted)}"
 placeholder="例如 P200029、TheraSphere、Boston Scientific" autocomplete="off">
<button class="research-index-submit" type="submit">筛选</button>
<div class="research-index-modes" role="group" aria-label="当前页档案筛选">
<button type="button" data-mode="all" aria-pressed="true">全部</button>
<button type="button" data-mode="evidence" aria-pressed="false">有证据索引</button>
<button type="button" data-mode="gaps" aria-pressed="false">仍有缺口</button></div>
<span class="research-index-count" aria-live="polite">当前页 {len(rows)} 份</span></form>'''
    if not rows:
        if total > 0:
            message = (f'这一页没有记录（共 {total} 份）。'
                       f'<a href="{_esc(page_href(1))}">回到第一页</a>')
        elif wanted:
            message = '没有匹配的研究记录。换一个提交号（例如 P010015）或器械名里的英文词试试。'
        elif kind or event_type:
            message = '当前筛选条件下没有研究记录。<a href="/research">查看全部</a>'
        else:
            message = ('目前没有研究记录。research_report 表为空——研究任务是「发现 → 研究」闭环的下游，'
                       '先要有一条带提交号的事件入库。')
        return f'<section class="research-index">{head}<p class="research-index-empty">{message}</p></section>{INDEX_CSS}'

    items = []
    for row in rows:
        subject = str(row.get("subject") or "")
        title = str(row.get("title") or subject)
        facts = int(row.get("facts_count") or 0)
        gaps = int(row.get("gaps_count") or 0)
        evidence = int(row.get("evidence_count") or 0)
        event_label = ""
        row_event_type = str(row.get("event_type") or "")
        if row_event_type:
            try:
                from .research_pages import EVENT_TYPE_LABELS
                event_label = EVENT_TYPE_LABELS.get(row_event_type, row_event_type)
            except Exception:  # noqa: BLE001 - the list must render without the filter labels
                event_label = row_event_type
        badge = (f'<a class="tag" href="/research?kind=event&type={url_quote(row_event_type)}">'
                 f'{_esc(event_label)}</a>') if event_label else ""
        search = _esc(f"{subject} {title}".lower())
        items.append(f'''<article class="research-index-row" data-search="{search}" data-evidence="{evidence}" data-gaps="{gaps}">
<a class="research-index-title" href="/research/{_esc(subject)}"><code>{_esc(subject)}</code>
<h2>{_esc(title)}</h2></a>
<div class="research-index-row-meta">{badge}<span>生成于 {_esc(row.get("generated_at") or "未标明")}</span>
<span>{facts} 条事实</span><span>{evidence} 条证据索引</span><span class="research-index-gap">{gaps} 个分节有缺口</span></div>
<a class="research-index-open" href="/research/{_esc(subject)}" aria-label="阅读 {_esc(subject)}">读档案 →</a>
</article>''')
    links = []
    if page > 1:
        links.append(f'<a href="{page_href(page - 1)}">上一页</a>')
    if shown_to < total:
        links.append(f'<a href="{page_href(page + 1)}">下一页</a>')
    if total > len(rows):
        links.append(f'<span>第 {shown_from}–{shown_to} 条，共 {total} 份（第 {page} / {max(1, (total + limit - 1) // limit)} 页）</span>')
    pager = '<p class="research-index-pager">' + " · ".join(links) + "</p>" if links else ""
    return f'''<section class="research-index">{head}{pager}
<p class="research-index-no-result" hidden>没有符合当前筛选的档案。换一个关键词，或回到「全部」。</p>
<div class="research-index-list">{"".join(items)}</div>
<p class="research-index-note">提交框筛选全部档案；上方三个按钮只筛选当前页。每个主体只保留最新一次生成结果。
「有证据索引」只表示存在可追溯记录，不等于证据已经独立核验。</p></section>
{INDEX_CSS}<script type="module">{INDEX_SCRIPT}</script>'''


RESEARCH_CSS = """
<style>
.research-dossier{display:grid;grid-template-columns:210px minmax(0,1fr);column-gap:48px;max-width:1180px;margin:0 auto}
.research-record-head{grid-column:1 / -1;padding:28px 0 24px;border-bottom:2px solid var(--fg)}
.research-record-kicker{margin:0 0 12px;font:650 11px/1.4 var(--mono);letter-spacing:.1em;color:var(--accent-ink);
  text-transform:uppercase;max-width:none}
.research-record-head h1{font-size:clamp(27px,3vw,40px);line-height:1.25;max-width:30ch;letter-spacing:-.025em}
.research-record-meta{font-size:13px;color:var(--muted);max-width:none}
.research-record-meta code{overflow-wrap:anywhere}
.research-record-ledger{display:flex;flex-wrap:wrap;gap:8px 24px;margin:20px 0 12px;font-size:13px;color:var(--fg-soft)}
.research-record-ledger strong{font-size:18px;font-variant-numeric:tabular-nums;margin-right:3px}
.research-record-links{margin:0;font-size:13px;max-width:none}
.research-toc{grid-column:1;align-self:start;position:sticky;top:88px;padding:24px 0}
.research-toc>strong{display:block;font-size:12px;margin-bottom:10px;color:var(--muted)}
.research-toc div{display:flex;flex-direction:column}
.research-toc a{display:block;padding:7px 0;min-height:36px;color:var(--fg-soft);font-size:13px;border-bottom:1px solid var(--line)}
.research-toc a:hover{color:var(--accent);text-decoration:none}
.research-sections{grid-column:2;min-width:0}
.research-section{padding:26px 0 30px;border-top:1px solid var(--line-strong);scroll-margin-top:100px}
.research-section:first-child{border-top:0;padding-top:24px}
.research-section-head{display:flex;align-items:baseline;justify-content:space-between;gap:16px;margin-bottom:16px}
.research-section-head h2{font-size:22px;margin:0;padding:0;border:0;letter-spacing:-.015em}
.research-status{flex:0 0 auto;font-size:12px;font-weight:650;padding:2px 0;border-bottom:1px solid currentColor}
.research-status-present{color:var(--ok)}
.research-status-absent,.research-status-unknown{color:var(--warn)}
.research-facts{margin:0 0 18px;padding:0;list-style:none}
.research-facts li{position:relative;padding:7px 0 7px 18px;border-bottom:1px solid var(--line);line-height:1.7;
  overflow-wrap:anywhere}
.research-facts li::before{content:"";position:absolute;left:1px;top:17px;width:4px;height:4px;background:var(--accent)}
.research-inline-source{overflow-wrap:anywhere;text-decoration:underline}
.research-gap{margin:16px 0;padding:12px 0 12px 16px;border-left:2px solid var(--warn);max-width:72ch}
.research-gap strong{font-size:12px;color:var(--warn)}
.research-gap p{margin:4px 0 0;font-size:14px;line-height:1.65;color:var(--fg-soft);max-width:none}
.research-proof{margin-top:20px}
.research-proof h3{font-size:11px;margin:0 0 8px;color:var(--muted);letter-spacing:.1em}
.research-evidence-list{list-style:none;margin:0;padding:0}
.research-evidence{padding:12px 0 12px 16px;border-left:1px solid var(--line-strong);margin:0 0 8px}
.research-evidence-head{display:flex;justify-content:space-between;align-items:baseline;gap:16px;flex-wrap:wrap}
.research-evidence-head strong{font-size:13px;overflow-wrap:anywhere}
.research-source-link{font-size:12px;font-weight:650;white-space:nowrap}
.research-source-rejected,.research-source-missing{font-size:12px;color:var(--warn);line-height:1.65;max-width:72ch}
.research-evidence-meta{display:flex;flex-wrap:wrap;gap:4px 12px;margin-top:5px;font-size:12px;color:var(--muted)}
.research-measurement{display:flex;justify-content:space-between;gap:16px;margin:10px 0 0;max-width:65ch;
  font-size:13px;padding-top:8px;border-top:1px dashed var(--line)}
.research-measurement strong{font-variant-numeric:tabular-nums}
.research-quote{margin:10px 0 0;padding:10px 14px;background:var(--card-soft);font-size:13px;line-height:1.7;
  overflow-wrap:anywhere;max-width:72ch}
.research-trace{margin:8px 0 0;padding:0;border:0;background:transparent}
.research-trace summary{font-size:11px;min-height:30px;color:var(--muted)}
.research-trace p{font-size:11px;color:var(--muted);margin:4px 0;max-width:none;overflow-wrap:anywhere}
.research-more{border:0;padding:0;background:transparent}
.research-more summary{min-height:36px;font-size:12px;color:var(--accent)}
.research-unknown-fields{white-space:pre-wrap;overflow-wrap:anywhere;font-size:11px;color:var(--muted)}
.research-empty{padding:12px 0;color:var(--muted);font-size:13px}
.research-record-foot{grid-column:2;padding:16px 0 32px;border-top:1px solid var(--line);font-size:12px;
  color:var(--muted);max-width:70ch;line-height:1.7}
@media(max-width:800px){
  .research-dossier{display:block}
  .research-record-head{padding-top:18px}
  .research-record-head h1{font-size:28px}
  .research-toc{position:static;padding:14px 0;border-bottom:1px solid var(--line-strong)}
  .research-toc div{flex-direction:row;flex-wrap:wrap;gap:0 16px}
  .research-toc a{min-height:44px;display:inline-flex;align-items:center}
  .research-section{scroll-margin-top:80px}
  .research-section-head{align-items:flex-start}
  .research-section-head h2{font-size:20px}
  .research-record-foot{font-size:12px}
}
@media print{.research-toc{display:none}.research-dossier{display:block}.research-record-foot{display:none}
  .research-section{break-inside:avoid}.research-trace{display:none}}
</style>
"""


INDEX_CSS = """
<style>
.research-index{max-width:1180px;margin:0 auto;padding-top:26px}
.research-index-head{padding-bottom:22px;border-bottom:2px solid var(--fg)}
.research-index-head h1{margin-bottom:12px}
.research-index-head p:last-child{max-width:74ch;color:var(--fg-soft);line-height:1.7;margin:0}
.research-index-tools{display:grid;grid-template-columns:minmax(240px,1fr) auto;gap:8px 20px;align-items:end;
  padding:18px 0;border-bottom:1px solid var(--line-strong)}
.research-index-tools label{grid-column:1;font-size:12px;color:var(--muted)}
.research-index-tools input{grid-column:1;min-height:44px;padding:10px 0;border:0;border-bottom:1px solid var(--line-strong);
  border-radius:0;background:transparent;color:var(--fg);font-size:16px}
.research-index-tools input:focus{outline:0;border-bottom-color:var(--accent);box-shadow:0 2px 0 var(--accent)}
.research-index-submit{grid-column:1;justify-self:start;min-height:38px;padding:6px 16px}
.research-index-modes{grid-column:2;grid-row:1 / span 3;display:flex;gap:4px;flex-wrap:wrap;align-content:start}
.research-index-modes button{min-height:44px;padding:8px 12px;border:1px solid var(--line);border-radius:4px;
  background:transparent;color:var(--fg-soft);font-size:13px}
.research-index-modes button[aria-pressed="true"]{background:var(--accent-soft);color:var(--accent-ink);border-color:var(--accent)}
.research-index-count{grid-column:2;font-size:12px;color:var(--muted);text-align:right;font-variant-numeric:tabular-nums}
.research-index-row{display:grid;grid-template-columns:minmax(0,1fr) auto;gap:6px 24px;padding:20px 0;
  border-bottom:1px solid var(--line)}
.research-index-row[hidden]{display:none!important}
.research-index-title{display:block;color:var(--fg)}
.research-index-title:hover{text-decoration:none}
.research-index-title code{display:inline-block;font-size:12px;color:var(--accent-ink);margin-bottom:5px}
.research-index-title h2{font-size:18px;line-height:1.45;margin:0;padding:0;border:0;letter-spacing:-.008em}
.research-index-title:hover h2{color:var(--accent);text-decoration:underline;text-underline-offset:3px}
.research-index-row-meta{grid-column:1;display:flex;flex-wrap:wrap;gap:4px 14px;font-size:12px;color:var(--muted)}
.research-index-gap{color:var(--warn)}
.research-index-open{grid-column:2;grid-row:1 / span 2;align-self:center;font-size:13px;white-space:nowrap}
.research-index-note,.research-index-no-result,.research-index-total,.research-index-pager{font-size:12px;color:var(--muted);line-height:1.65;margin:18px 0}
.research-index-pager{display:flex;gap:12px;flex-wrap:wrap}
.research-index-empty{margin-top:24px;color:var(--muted)}
@media(max-width:720px){
  .research-index{padding-top:18px}
  .research-index-tools{grid-template-columns:1fr;gap:10px}
  .research-index-tools label,.research-index-tools input,.research-index-submit,.research-index-modes,.research-index-count{grid-column:1}
  .research-index-modes{grid-row:auto}
  .research-index-count{text-align:left}
  .research-index-row{grid-template-columns:1fr;gap:8px}
  .research-index-row-meta{grid-column:1}
  .research-index-open{grid-column:1;grid-row:auto;justify-self:start;min-height:36px}
}
@media print{.research-index-tools,.research-index-open{display:none}}
</style>
"""

INDEX_SCRIPT = """
(() => {
  const input = document.getElementById("research-index-query");
  const rows = [...document.querySelectorAll(".research-index-row")];
  const modes = [...document.querySelectorAll("[data-mode]")];
  const count = document.querySelector(".research-index-count");
  const empty = document.querySelector(".research-index-no-result");
  if (!input || !rows.length) return;
  let mode = "all";
  const apply = () => {
    const query = input.value.trim().toLowerCase();
    let visible = 0;
    for (const row of rows) {
      const matchesText = !query || (row.dataset.search || "").includes(query);
      const matchesMode = mode === "all" || (mode === "evidence" && Number(row.dataset.evidence) > 0)
        || (mode === "gaps" && Number(row.dataset.gaps) > 0);
      row.hidden = !(matchesText && matchesMode);
      if (!row.hidden) visible += 1;
    }
    count.textContent = `显示 ${visible} / ${rows.length} 份`;
    empty.hidden = visible !== 0;
  };
  input.addEventListener("input", apply);
  for (const button of modes) button.addEventListener("click", () => {
    mode = button.dataset.mode;
    for (const other of modes) other.setAttribute("aria-pressed", String(other === button));
    apply();
  });
})();
"""
