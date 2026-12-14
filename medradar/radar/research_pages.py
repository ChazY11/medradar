"""研究记录的页面：`/research` 与 `/research/<subject>`（R8）。

**为什么单独一个模块。** `pages.py` 是 12,090 行、265 个函数的单文件，任何一次插入都要先证明锚点唯一且
位置正确（`AGENTS.md` 的两条失败形状都发生在这个文件里）。研究记录是两个新页面，不修改任何既有页面，
所以它写在独立模块里，只在 `pages.py` 注册两条路由——**新函数不碰旧函数，读路径也不碰写路径**。

**读的是什么。** `radar.db` 的 `research_report`（R7 落库）。页面只读，`open_read_only()` 保证连写都打不开。

**为什么页面上要写缺口数。** 一份研究记录的诚实程度等于它敢写多少「不知道」。列表页把
`facts / gaps / evidence` 三个数并排给出，就是为了让读者一眼看出哪份记录只是身份信息、哪份真的读到了东西。
"""

from __future__ import annotations

import html
import json
import sqlite3
from pathlib import Path
from typing import Any
from urllib.parse import quote

from .research import ABSENT, PRESENT, TEXT_STATE_ZH, UNKNOWN, _is_fda_source_url


def _esc(value: Any) -> str:
    return html.escape("" if value is None else str(value), quote=True)


def _connect(ledger_path: str | Path) -> sqlite3.Connection | None:
    path = Path(ledger_path)
    if not path.is_file():
        return None
    try:
        connection = sqlite3.connect(f"file:{path}?mode=ro", uri=True, timeout=10)
        connection.row_factory = sqlite3.Row
        return connection
    except sqlite3.Error:
        return None


def _looks_like_event_id(value: str) -> bool:
    from urllib.parse import urlparse
    try:
        parsed = urlparse(str(value))
    except ValueError:
        return False
    if parsed.scheme in ("http", "https"):
        return False
    return "." not in (parsed.hostname or "")


def _source_url_reason(value: Any) -> str:
    text = str(value or "").strip()
    if not text:
        return "没有原件链接"
    if _looks_like_event_id(text):
        return f"事件编号 {text}（不是 URL，无原件链接）"
    if not _is_fda_source_url(text):
        return "主机未通过核验（非 FDA 域名）"
    return ""


def _has_table(connection: sqlite3.Connection) -> bool:
    return connection.execute(
        "SELECT 1 FROM sqlite_master WHERE type='table' AND name='research_report'").fetchone() is not None


STATUS_LABEL = {PRESENT: "有证据", ABSENT: "查过没有", UNKNOWN: "查不了"}
STATUS_CLASS = {PRESENT: "ok", ABSENT: "gap", UNKNOWN: "gap"}


def reports(ledger_path: str | Path, *, limit: int = 50, needle: str = "", offset: int = 0) -> list[dict[str, Any]]:
    connection = _connect(ledger_path)
    if connection is None:
        return []
    try:
        if not _has_table(connection):
            return []
        wanted = " ".join(str(needle or "").split())
        where, args = "", []
        if wanted:
            where = " AND (r.subject LIKE ? OR r.title LIKE ?)"
            args = ["%" + wanted + "%", "%" + wanted + "%"]
        rows = connection.execute(
            "SELECT subject, title, facts_count, gaps_count, evidence_count, generated_at, report_id"
            " FROM research_report r WHERE generated_at = ("
            " SELECT max(generated_at) FROM research_report s WHERE s.subject = r.subject)" + where +
            " ORDER BY generated_at DESC LIMIT ? OFFSET ?", (*args, int(limit), int(offset))).fetchall()
        return [dict(row) for row in rows]
    finally:
        connection.close()


def count(ledger_path: str | Path, *, needle: str = "") -> int:
    connection = _connect(ledger_path)
    if connection is None:
        return 0
    try:
        if not _has_table(connection):
            return 0
        wanted = " ".join(str(needle or "").split())
        where, args = "", []
        if wanted:
            where = " AND (r.subject LIKE ? OR r.title LIKE ?)"
            args = ["%" + wanted + "%", "%" + wanted + "%"]
        row = connection.execute(
            "SELECT COUNT(*) FROM research_report r WHERE generated_at = ("
            " SELECT max(generated_at) FROM research_report s WHERE s.subject = r.subject)" + where,
            tuple(args)).fetchone()
        return int(row[0] if row else 0)
    finally:
        connection.close()


def report(ledger_path: str | Path, subject: str) -> dict[str, Any] | None:
    connection = _connect(ledger_path)
    if connection is None:
        return None
    try:
        if not _has_table(connection):
            return None
        row = connection.execute("SELECT * FROM research_report WHERE subject = ? ORDER BY generated_at DESC LIMIT 1",
                                 (subject,)).fetchone()
        if row is None:
            return None
        payload = dict(row)
        try:
            payload["sections"] = json.loads(payload.get("sections") or "[]")
        except (TypeError, ValueError):
            payload["sections"] = []
        return payload
    finally:
        connection.close()


def index_body(ledger_path: str | Path, *, limit: int = 50, needle: str = "", offset: int = 0) -> str:
    rows = reports(ledger_path, limit=limit, needle=needle, offset=offset)
    total = count(ledger_path, needle=needle)
    wanted = " ".join(str(needle or "").split())
    page = (max(0, int(offset)) // max(1, int(limit))) + 1
    shown_from = max(0, int(offset)) + 1 if rows else 0
    shown_to = max(0, int(offset)) + len(rows)
    def _page_href(target: int) -> str:
        query = f"q={quote(wanted)}&" if wanted else ""
        return f"/research?{query}page={target}"
    pager = ""
    if total > len(rows):
        links = []
        if page > 1:
            links.append(f'<a href="{_page_href(page - 1)}">上一页</a>')
        if shown_to < total:
            links.append(f'<a href="{_page_href(page + 1)}">下一页</a>')
        links.append(f"<span>第 {shown_from}–{shown_to} 条，共 {total} 份（第 {page} / {max(1, (total + limit - 1) // limit)} 页）</span>")
        pager = '<p class="small muted">' + " · ".join(links) + "</p>"
    head = ('<h1>研究记录</h1><p class="small muted">系统主动生成的产品研究记录：每条由一条发现的监管事件触发，'
            '九节各自标明「有证据 / 查过没有 / 查不了」，并附证据所在表与行数。不是模型写的综述。</p>'
            '<form class="search" method="get" action="/research" style="margin:8px 0"><input type="search" name="q" '
            + (f'value="{_esc(wanted)}" ' if wanted else '')
            + 'placeholder="按提交号或器械名筛，例如 P010015" aria-label="筛选研究记录"><button type="submit">筛选</button></form>'
            + (f'<p class="small">筛「{_esc(wanted)}」：{total} 条。' + (f' <a href="/research">看全部</a>' if wanted else '') + '</p>' if wanted else '')
            + (f'<p class="small muted">共有 <b>{total}</b> 份研究记录（按提交号去重，每份取最新一版）。</p>' if not wanted and total else ''))
    if not rows:
        if wanted:
            return head + '<p class="small muted">没有匹配的研究记录。换一个提交号（例如 P010015）或器械名里的英文词试试。</p>'
        return head + '<p class="small muted">目前没有研究记录。research_report 表为空——研究任务是「发现 → 研究」闭环的下游，先要有一条带提交号的事件入库。</p>'
    table = ['<table class="grid"><thead><tr><th>提交号</th><th>标题</th><th title="这条记录给出的事实条数">事实</th><th title="查过、但没有记录的那些节">缺口</th><th title="证据所在表的行数">证据</th><th>生成于</th></tr></thead><tbody>']
    for row in rows:
        table.append("<tr>" + f'<td><a href="/research/{_esc(row["subject"])}">{_esc(row["subject"])}</a></td>'
                     f'<td>{_esc((row["title"] or "")[:90])}</td><td>{int(row["facts_count"])}</td>'
                     f'<td>{int(row["gaps_count"])}</td><td>{int(row["evidence_count"])}</td>'
                     f'<td class="small muted">{_esc(row["generated_at"])}</td></tr>')
    return head + pager + "".join(table) + "</tbody></table>"


def _source_link(url: str) -> str:
    raw = str(url or "").strip()
    if not raw:
        return ""
    if _looks_like_event_id(raw):
        return f'<span class="small muted">事件编号 {_esc(raw)}（非原文链接）</span>'
    if not _is_fda_source_url(raw):
        return f'<span class="small muted">来源未通过核验：{_esc(raw)}</span>'
    return f'<a href="{_esc(raw)}" rel="noopener">打开 FDA 原件</a>'


EVIDENCE_TABLE_ZH = {
    "k510_lineage": "510(k) 血缘：前代与后来者", "intel_event": "雷达事件流",
    "spec_counts": "规格条目计数", "pma_approval": "PMA 批文",
    "fda_document_section": "FDA 文档段落", "fda_letter_fact": "FDA 决定函事实",
    "product_name": "产品名", "bulk_patent_assignee": "专利受让人（批量）",
    "fda_document": "FDA 归档文档", "paper_device_link": "论文与器械的关联",
}


def _table_gloss(table: str) -> str:
    return EVIDENCE_TABLE_ZH.get(str(table or "").strip(), "")


def _gloss_tables(text: str) -> str:
    import re
    out = str(text or "")
    for table, zh in EVIDENCE_TABLE_ZH.items():
        if not table or not zh or table not in out or f"（{table}）" in out:
            continue
        out = re.sub(r"(?<![A-Za-z0-9_])" + re.escape(table) + r"(?![A-Za-z0-9_])", f"{zh}（{table}）", out)
    return out


def _localise_state(text: str) -> str:
    out = str(text or "")
    for raw, label in TEXT_STATE_ZH.items():
        if raw and label and label != raw:
            out = out.replace(f"状态 {raw}", f"状态 {label}（{raw}）")
    return out


DOCUMENT_KIND_ZH = {"510k_summary": "510(k) Summary", "pma_ssed": "基础 PMA · SSED",
                    "pma_supplement": "PMA 补充批准", "label": "IFU / 标签", "denovo": "De Novo 文件"}


def _looks_like_submission(value: Any) -> bool:
    import re
    return bool(re.fullmatch(r"(?:K\d{6}|P\d{6}(?:S\d{3})?|DEN\d{6})", str(value or "").strip().upper()))


def _item_source_url(item: dict[str, Any]) -> str:
    return str(item.get("source_url") or item.get("url") or "").strip()


def _has_valid_source(items: Any) -> bool:
    return any(isinstance(item, dict) and _is_fda_source_url(_item_source_url(item)) for item in items or [])


def _internal_trace(item: dict[str, Any]) -> str:
    table, key, rows = str(item.get("table") or ""), str(item.get("key") or ""), item.get("rows")
    if not table and not key and rows is None:
        return ""
    fields = []
    if table:
        gloss = _table_gloss(table)
        fields.append(f"<code>{_esc(table)}</code>" + (f"（{_esc(gloss)}）" if gloss else ""))
    if key:
        fields.append(f"key <code>{_esc(key)}</code>")
    if isinstance(rows, int):
        fields.append(f"{rows:,} 行")
    return '<details class="small muted"><summary>内部追溯信息</summary><p>' + " · ".join(fields) + "；表名与键不等于原始外部证据。</p></details>"


def _evidence_item(item: Any) -> str:
    if not isinstance(item, dict):
        return f'<li class="small muted">{_esc(item)}</li>'
    raw_url = _item_source_url(item)
    kind = str(item.get("submission_kind") or "")
    title = str(item.get("title") or DOCUMENT_KIND_ZH.get(kind) or "FDA 归档文件")
    metadata = []
    if kind:
        metadata.append(DOCUMENT_KIND_ZH.get(kind, kind))
    if item.get("product_id"):
        metadata.append(f"适用提交号 {_esc(item['product_id'])}")
    heading = item.get("heading_text") or item.get("section_name")
    if heading:
        metadata.append(f"章节 {_esc(heading)}")
    if item.get("offset") is not None:
        metadata.append(f"章节字符位置 {_esc(item['offset'])}")
    if item.get("catalog_hint"):
        metadata.append(f"原句紧邻型号 {_esc(item['catalog_hint'])}（未确认适用范围）")
    measurement = ""
    if item.get("value") not in (None, ""):
        value_unit = f"{item.get('value')} {item.get('unit') or ''}".strip()
        label = item.get("parameter") or item.get("quantity") or "文档陈述值"
        measurement = f'<p><strong>{_esc(value_unit)}</strong> <span class="small muted">{_esc(label)}</span></p>'
    quotation = item.get("sentence") or item.get("snippet") or item.get("quote")
    quote_html = f'<blockquote class="small">{_esc(quotation)}</blockquote>' if quotation else ""
    scope = f'<p class="small muted">适用范围：{_esc(item["scope"])}</p>' if item.get("scope") else ""
    evidence_type = f'<p class="small muted">证据类型：{_esc(item["evidence_type"])}</p>' if item.get("evidence_type") else ""
    source = _source_link(raw_url) if raw_url else ""
    head = f'<strong>{_esc(title)}</strong>' + (f" · {source}" if source else "")
    meta_html = '<p class="small muted">' + " · ".join(metadata) + "</p>" if metadata else ""
    return "<li>" + head + meta_html + measurement + quote_html + scope + evidence_type + _internal_trace(item) + "</li>"


def _evidence_list(items: Any) -> str:
    if not isinstance(items, list) or not items:
        return ""
    rendered = [_evidence_item(item) for item in items]
    first, rest = rendered[:3], rendered[3:]
    extra = ""
    if rest:
        extra = f'<details><summary class="small">展开其余 {len(rest)} 条证据</summary><ul>{"".join(rest)}</ul></details>'
    return '<h3>证据与原始出处</h3><ul>' + "".join(first) + "</ul>" + extra


def _regulatory_missing_link(section: dict[str, Any]) -> str:
    evidence = section.get("evidence") or []
    if _has_valid_source(evidence):
        return ""
    raw_urls = [_item_source_url(item) for item in evidence if isinstance(item, dict) and _item_source_url(item)]
    if raw_urls:
        return '<p class="small muted">本节没有可核验的原件链接：' + _esc(_source_url_reason(raw_urls[0])) + "。</p>"
    letter = next((item for item in evidence if isinstance(item, dict) and str(item.get("table") or "") == "fda_letter_fact"), None)
    if letter is not None:
        submission = str(letter.get("key") or "")
        if _looks_like_submission(submission):
            return '<p class="small muted">本节没有可核验的原件链接：本库持有 FDA 函件事实；' + f'可核验编号 {_esc(submission)}，可在 FDA 站内检索。</p>'
        return '<p class="small muted">本节没有可核验的原件链接：函件事实未记录可核验提交号。</p>'
    if section.get("gap"):
        return '<p class="small muted">本节没有可核验的原件链接：原因见上方缺口说明。</p>'
    if evidence:
        return '<p class="small muted">本节没有可核验的原件链接：现有证据未记录 FDA 原件地址。</p>'
    return '<p class="small muted">本节没有可核验的原件链接：本库尚未记录可打开的 FDA 原件。</p>'


def detail_body(ledger_path: str | Path, subject: str) -> str | None:
    payload = report(ledger_path, subject)
    if payload is None:
        return None
    facts, gaps, evidence = int(payload.get("facts_count") or 0), int(payload.get("gaps_count") or 0), int(payload.get("evidence_count") or 0)
    parts = [f'<h1>{_esc(payload.get("title") or subject)}</h1>',
             f'<p class="small muted">提交号 {_esc(subject)} · 生成于 {_esc(payload.get("generated_at"))} · 事实 {facts} · 缺口 {gaps} · 证据 {evidence} · <a href="/research">全部研究记录</a> · <a href="/device?q={_esc(quote(str(subject)))}">在设备页看这台器械 →</a></p>']
    for section in payload.get("sections") or []:
        status = str(section.get("status") or UNKNOWN)
        parts.append(f'<h2>{_esc(section.get("title"))} <span class="tag">{_esc(STATUS_LABEL.get(status, status))}</span></h2>')
        if section.get("facts"):
            parts.append("<ul>" + "".join(f"<li>{_esc(_gloss_tables(_localise_state(fact)))}</li>" for fact in section["facts"]) + "</ul>")
        if section.get("gap"):
            parts.append(f'<p class="small muted">{_esc(_gloss_tables(_localise_state(section["gap"])))}</p>')
        if section.get("evidence"):
            parts.append(_evidence_list(section["evidence"]))
        if section.get("id") in ("regulatory", "regulatory_basis"):
            missing_link = _regulatory_missing_link(section)
            if missing_link:
                parts.append(missing_link)
    parts.append('<p class="small muted">这份记录不含推断性结论：它列出能指到行的事实，以及查不到的原因。技术原理、结构与工艺需要读原件，见「监管依据」一节。</p>')
    return "".join(parts)
