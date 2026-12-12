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


def _linkify(value: Any) -> str:
    """Make an URL already present in a fact clickable without turning the fact into generated prose."""
    text = "" if value is None else str(value)
    parts: list[str] = []
    cursor = 0
    for match in _URL.finditer(text):
        raw = match.group(0)
        # Sentence punctuation is not part of the evidence address.
        url = raw.rstrip(".,;，。；")
        trailing = raw[len(url):]
        if not _safe_url(url):
            continue
        parts.append(_esc(text[cursor:match.start()]))
        escaped = _esc(url)
        parts.append(f'<a class="research-inline-source" href="{escaped}" rel="noopener">{escaped}</a>')
        parts.append(_esc(trailing))
        cursor = match.end()
    parts.append(_esc(text[cursor:]))
    linked = "".join(parts)
    # A small subset of legacy facts used Markdown emphasis. Escape first, then format only that explicit pair.
    return re.sub(r"\*\*([^*]+)\*\*", r"<strong>\1</strong>", linked)


def _internal_trace(item: dict[str, Any]) -> str:
    table = item.get("table")
    key = item.get("key")
    rows = item.get("rows")
    if not table and not key and rows is None:
        return ""
    detail = [f"<code>{_esc(table)}</code>" if table else ""]
    if key is not None:
        detail.append(f"key <code>{_esc(key)}</code>")
    if isinstance(rows, int):
        detail.append(f"{rows:,} 行")
    body = " · ".join(part for part in detail if part)
    return ('<details class="research-trace"><summary>内部追溯信息</summary>'
            f'<p>{body}</p><p>表名与键用于复核本库记录，不等于原始外部证据。</p></details>')


def _evidence_item(item: Any) -> str:
    if not isinstance(item, dict):
        return f'<li class="research-evidence"><p>{_esc(item)}</p></li>'
    url = _safe_url(item.get("source_url") or item.get("url") or item.get("link"))
    host = urlparse(url).netloc if url else ""
    title = item.get("title") or item.get("document_id") or (f"原始来源 · {host}" if host else "记录依据")
    metadata = []
    for key, label in (("source", "来源"), ("submission_kind", "文件"),
                       ("section_name", "章节"), ("page", "页码"), ("document_id", "文档")):
        if item.get(key) not in (None, ""):
            metadata.append(f"<span>{label} {_esc(item[key])}</span>")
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
    trace = _internal_trace(item)
    if not url and not quotation and not measurement and not trace:
        # Unknown future shapes stay visible rather than disappearing because this renderer did not recognise them.
        trace = f'<pre class="research-unknown-fields">{_esc(item)}</pre>'
    metadata_html = ""
    if metadata:
        metadata_html = '<div class="research-evidence-meta">' + "".join(metadata) + "</div>"
    return (f'<li class="research-evidence"><div class="research-evidence-head"><strong>{_esc(title)}</strong>'
            f'{link}</div>{metadata_html}{measurement}{quote}{trace}</li>')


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
  <p class="research-record-links"><a href="/research">研究目录</a> · <a href="/device?query={url_quote(subject)}">在器械档案中打开</a></p>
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
        gap_html = (f'<div class="research-gap"><strong>尚未回答 / 阅读边界</strong><p>{_esc(gap)}</p></div>'
                    if gap else "")
        if not facts_html and not gap_html and not section.get("evidence"):
            facts_html = '<p class="research-empty">本节没有可展示的记录；记录也没有提供原因。</p>'
        body.append(f'''<section class="research-section" id="{_esc(anchor)}">
<div class="research-section-head"><h2>{_esc(section.get("title") or "未命名章节")}</h2>
<span class="research-status research-status-{_esc(status)}">{_esc(status_label)}</span></div>
{facts_html}{gap_html}{_evidence(section.get("evidence"))}</section>''')
    if not prepared:
        body.append('<p class="research-empty">这份记录没有分节内容。空分节不能被读成研究已经完成。</p>')
    body.append('''</div><aside class="research-record-foot">事实、缺口与证据来自同一份现有研究记录。
    原始文件与内部追溯分层展示；没有证据的地方不作补写。</aside></article>''')
    return "".join(body) + RESEARCH_CSS


def detail_body(ledger_path: str | Path, subject: str) -> str | None:
    """Read through the existing repository function; a missing subject remains a real 404."""
    from .research_pages import report

    payload = report(ledger_path, subject)
    return None if payload is None else render_report(payload, subject=subject)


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
