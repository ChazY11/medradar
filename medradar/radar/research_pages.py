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
import re
import sqlite3
from pathlib import Path
from typing import Any
from urllib.parse import quote, urlparse

# The three states are defined once, in `research.py`. Re-typing the literals here would make this module a second
# place that decides what "we could not measure this" is called - and the gap audit correctly flags a bare string
# that looks like a reason code but is not in the catalogue.
from .research import ABSENT, PRESENT, TEXT_STATE_ZH, UNKNOWN
from .source_health import is_fda_source_url as _is_fda_source_url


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
    """#926：事件编号不是 URL。无 scheme、无主机名（不含点号）的纯编号一律视为事件号。

    与 `research._is_fda_source_url` 的拒绝理由对齐：那里拒绝它是因为「不是 URL」，
    这里据此把页面上的原因写成「事件编号」而不是「主机未通过核验」。
    """
    from urllib.parse import urlparse

    text = str(value or "").strip()
    if not text:
        return False
    try:
        parsed = urlparse(text)
    except ValueError:
        return False
    if parsed.scheme in ("http", "https"):
        return False
    host = (parsed.hostname or "")
    if "." in host:
        return False
    # 纯编号（如 2024-1234）没有主机名；带路径的编号（2024-1234/foo）同样不是 URL。
    return bool(text)


def _source_url_reason(value: Any) -> str:
    """#926：把 source_url 的拒绝原因说清——事件编号不是「主机未通过核验」。

    页面此前对任何非 FDA 主机都写「主机未通过核验」，但 TREO 召回的事件号
    （如 2024-1234）根本不是 URL，读者会以为链接被篡改。
    """
    text = str(value or "").strip()
    if not text:
        return "没有原件链接"
    if _looks_like_event_id(text):
        return f"事件编号 {text}（不是 URL，无原件链接）"
    if not _is_fda_source_url(text):
        return "非 FDA 域名（未作为原件链接）"
    return ""


def is_new_disclosure(event_kind: Any, source_url: Any) -> bool:
    """#926：召回事件不是「新披露」。

    日报此前把 TREO 召回（safety_event）也归进「新披露」，读者会以为这是新获批产品。
    只有监管批准/产品上市才算新披露；召回、安全事件一律不算。
    """
    kind = str(event_kind or "").strip().lower()
    if kind in ("safety_event", "recall", "adverse_event"):
        return False
    return kind in ("regulatory_approval", "product_launch")


def _has_table(connection: sqlite3.Connection) -> bool:
    return connection.execute(
        "SELECT 1 FROM sqlite_master WHERE type='table' AND name='research_report'").fetchone() is not None


STATUS_LABEL = {PRESENT: "有证据", ABSENT: "查过没有", UNKNOWN: "查不了"}
STATUS_CLASS = {PRESENT: "ok", ABSENT: "gap", UNKNOWN: "gap"}


EVENT_TYPE_LABELS = {
    "safety_event": "安全事件", "regulatory_approval": "监管审批",
    "procurement_award": "采购合同", "product_launch": "产品发布",
    "acquisition": "收购", "investment": "投资", "licensing": "许可",
    "corporate_change": "公司变动", "patent": "专利授权",
}


def event_type_for(ledger_path: str | Path, subject: str) -> str:
    """Underlying intel_event.event_type for one research subject; empty when unavailable."""
    connection = _connect(ledger_path)
    if connection is None:
        return ""
    try:
        if _missing_intel_event(connection, subject):
            return ""
        row = connection.execute("SELECT event_type FROM intel_event WHERE event_id = ?", (subject,)).fetchone()
        return str(row[0] or "") if row else ""
    except sqlite3.OperationalError:
        return ""
    finally:
        connection.close()


def _missing_intel_event(connection: sqlite3.Connection, event_type: str) -> bool:
    if not event_type:
        return False
    row = connection.execute(
        "SELECT 1 FROM sqlite_master WHERE type='table' AND name='intel_event'").fetchone()
    return row is None


def event_type_counts(ledger_path: str | Path, *, needle: str = "") -> dict[str, int]:
    """Latest event research subjects grouped by underlying intel_event.event_type (for filter tabs)."""
    connection = _connect(ledger_path)
    if connection is None:
        return {}
    try:
        if not _has_table(connection) or _missing_intel_event(connection, "event_type"):
            return {}
        wanted = " ".join(str(needle or "").split())
        where = ""
        args: list[Any] = []
        if wanted:
            where = " AND (r.subject LIKE ? OR r.title LIKE ?)"
            args = ["%" + wanted + "%", "%" + wanted + "%"]
        rows = connection.execute(
            "SELECT COALESCE(e.event_type, 'unknown') AS event_type, COUNT(DISTINCT r.subject) AS n"
            " FROM research_report r JOIN intel_event e ON e.event_id = r.subject"
            " WHERE r.kind = 'event' AND r.generated_at = ("
            "   SELECT max(generated_at) FROM research_report s WHERE s.subject = r.subject)"
            + where + " GROUP BY COALESCE(e.event_type, 'unknown') ORDER BY n DESC, event_type", args).fetchall()
        return {str(row["event_type"]): int(row["n"]) for row in rows}
    except sqlite3.OperationalError:
        return {}
    finally:
        connection.close()


def reports(ledger_path: str | Path, *, limit: int = 50, needle: str = "",
            offset: int = 0, kind: str = "", event_type: str = "") -> list[dict[str, Any]]:
    """Latest report per subject, newest first. One row per subject, not per run.

    2026-12-14 — `needle` filters by subject or title. With 402 records the list was a wall you could only
    scroll: 「我想看 P010015 那份」 meant finding it in 50 rows. `LIKE` on the two fields a reader would type
    (the submission number, or a word from the device name) is enough; no full-text index needed.

    2026-12-14（第 41 轮）— `offset` for paging. Production `research_report` held 1,720 rows over 402 subjects
    while the list only ever rendered the newest 50 — a reader could not tell that 352 records existed.
    """
    connection = _connect(ledger_path)
    if connection is None:
        return []
    try:
        if not _has_table(connection):
            return []
        event_type = str(event_type or "").strip()
        if _missing_intel_event(connection, event_type):
            return []
        wanted = " ".join(str(needle or "").split())
        where = ""
        args: list[Any] = []
        conditions: list[str] = []
        if wanted:
            conditions.append("(r.subject LIKE ? OR r.title LIKE ?)")
            args = ["%" + wanted + "%", "%" + wanted + "%"]
        if kind in ("device", "event"):
            conditions.append("r.kind = ?")
            args.append(kind)
        if event_type:
            conditions.append("EXISTS (SELECT 1 FROM intel_event e WHERE e.event_id = r.subject AND e.event_type = ?)")
            args.append(event_type)
        if conditions:
            where = " AND " + " AND ".join(conditions)
        rows = connection.execute(
            "SELECT subject, title, facts_count, gaps_count, evidence_count, generated_at, report_id"
            " FROM research_report r WHERE generated_at = ("
            "   SELECT max(generated_at) FROM research_report s WHERE s.subject = r.subject)"
            + where +
            " ORDER BY (SELECT MIN(generated_at) FROM research_report s WHERE s.subject = r.subject) DESC,"
            " r.subject ASC LIMIT ? OFFSET ?",
            (*args, int(limit), int(offset))).fetchall()
        result = [dict(row) for row in rows]
        event_subjects = [str(item.get("subject") or "") for item in result
                          if str(item.get("subject") or "").startswith("ev_")]
        if event_subjects:
            try:
                if connection.execute(
                        "SELECT 1 FROM sqlite_master WHERE type='table' AND name='intel_event'").fetchone():
                    placeholders = ",".join("?" * len(event_subjects))
                    mapping = dict(connection.execute(
                        f"SELECT event_id, event_type FROM intel_event WHERE event_id IN ({placeholders})",
                        tuple(event_subjects)).fetchall())
                    for item in result:
                        if str(item.get("subject") or "").startswith("ev_"):
                            item["event_type"] = str(mapping.get(item.get("subject")) or "")
            except sqlite3.OperationalError:
                pass
        return result
    finally:
        connection.close()


def count(ledger_path: str | Path, *, needle: str = "", kind: str = "", event_type: str = "") -> int:
    """How many records the list has in total (latest per subject) — the number the list never said (第 41 轮)."""
    connection = _connect(ledger_path)
    if connection is None:
        return 0
    try:
        if not _has_table(connection):
            return 0
        event_type = str(event_type or "").strip()
        if _missing_intel_event(connection, event_type):
            return 0
        wanted = " ".join(str(needle or "").split())
        where = ""
        args: list[Any] = []
        conditions: list[str] = []
        if wanted:
            conditions.append("(r.subject LIKE ? OR r.title LIKE ?)")
            args = ["%" + wanted + "%", "%" + wanted + "%"]
        if kind in ("device", "event"):
            conditions.append("r.kind = ?")
            args.append(kind)
        if event_type:
            conditions.append("EXISTS (SELECT 1 FROM intel_event e WHERE e.event_id = r.subject AND e.event_type = ?)")
            args.append(event_type)
        if conditions:
            where = " AND " + " AND ".join(conditions)
        row = connection.execute(
            "SELECT COUNT(*) FROM research_report r WHERE generated_at = ("
            "   SELECT max(generated_at) FROM research_report s WHERE s.subject = r.subject)"
            + where, tuple(args)).fetchone()
        return int(row[0] if row else 0)
    finally:
        connection.close()


def quality_summary(ledger_path: str | Path, *, kind: str = "") -> dict[str, Any]:
    """Section coverage across the latest research records (optionally only one kind).

    Reads the stored sections JSON: per section id/title how many records are present/absent/unknown,
    plus facts/gaps/evidence totals. The derived `open_questions` section is excluded: it restates
    gaps from the evidence sections and by construction carries no evidence of its own, so counting
    its `present` status as evidence coverage would turn missing answers into apparent coverage.
    The list page shows this summary so a reader can see what the records cover and what they do not."""
    kind = kind if kind in ("device", "event") else ""
    empty = {"records": 0, "sections": [], "facts_total": 0, "gaps_total": 0, "evidence_total": 0}
    connection = _connect(ledger_path)
    if connection is None:
        return empty
    try:
        if not _has_table(connection):
            return empty
        columns = {str(row[1]) for row in connection.execute("PRAGMA table_info(research_report)")}
        if "sections" not in columns or (kind and "kind" not in columns):
            return empty
        where = " AND r.kind = ?" if kind else ""
        args = (kind,) if kind else ()
        rows = connection.execute(
            "SELECT r.sections, r.facts_count, r.gaps_count, r.evidence_count FROM research_report r"
            " WHERE r.generated_at = (SELECT max(generated_at) FROM research_report s WHERE s.subject = r.subject)"
            + where, args).fetchall()
    finally:
        connection.close()
    records = len(rows)
    if not records:
        return empty
    order: list[str] = []
    stats: dict[str, dict[str, Any]] = {}
    facts = gaps = evidence = 0
    for row in rows:
        facts += int(row["facts_count"] or 0)
        gaps += int(row["gaps_count"] or 0)
        evidence += int(row["evidence_count"] or 0)
        try:
            sections = json.loads(row["sections"] or "[]")
        except (TypeError, ValueError):
            sections = []
        for section in sections if isinstance(sections, list) else []:
            if not isinstance(section, dict):
                continue
            sid = str(section.get("id") or "")
            if not sid or sid == "open_questions":
                continue
            if sid not in stats:
                order.append(sid)
                stats[sid] = {"id": sid, "title": str(section.get("title") or sid),
                              "present": 0, "absent": 0, "unknown": 0}
            status = str(section.get("status") or "unknown")
            if status in ("present", "absent", "unknown"):
                stats[sid][status] += 1
            else:
                stats[sid]["unknown"] += 1
    return {"records": records,
            "sections": [{"id": sid, "title": stats[sid]["title"], "present": stats[sid]["present"],
                           "absent": stats[sid]["absent"], "unknown": stats[sid]["unknown"],
                           "ratio": round(stats[sid]["present"] / records, 3)} for sid in order],
            "facts_total": facts, "gaps_total": gaps, "evidence_total": evidence}


def report(ledger_path: str | Path, subject: str) -> dict[str, Any] | None:
    connection = _connect(ledger_path)
    if connection is None:
        return None
    try:
        if not _has_table(connection):
            return None
        row = connection.execute(
            "SELECT * FROM research_report WHERE subject = ? ORDER BY generated_at DESC LIMIT 1",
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


def index_body(ledger_path: str | Path, *, limit: int = 50, needle: str = "",
               offset: int = 0, kind: str = "", event_type: str = "") -> str:
    """The list page. An empty store says so, and says which table it looked in."""
    kind = kind if kind in ("device", "event") else ""
    event_type = str(event_type or "").strip() if kind == "event" else ""
    rows = reports(ledger_path, limit=limit, needle=needle, offset=offset, kind=kind, event_type=event_type)
    total = count(ledger_path, needle=needle, kind=kind, event_type=event_type)
    try:
        kind_counts = {"": count(ledger_path, needle=needle),
                       "device": count(ledger_path, needle=needle, kind="device"),
                       "event": count(ledger_path, needle=needle, kind="event", event_type=event_type)}
    except sqlite3.OperationalError:
        # Legacy/simplified test ledgers may predate the kind column; counts stay unknown rather than failing the list.
        kind_counts = {"": total, "device": 0, "event": 0}
    wanted = " ".join(str(needle or "").split())
    def _href(target_kind: str = "", target_page: int = 0, target_event_type: str = "") -> str:
        parts: list[str] = []
        if wanted:
            parts.append(f"q={quote(wanted)}")
        if target_kind:
            parts.append(f"kind={target_kind}")
        if target_kind == "event" and target_event_type:
            parts.append(f"type={quote(target_event_type)}")
        if target_page:
            parts.append(f"page={target_page}")
        return "/research" + ("?" + "&".join(parts) if parts else "")

    def _quality_line(summary: dict[str, Any], label: str) -> str:
        if not summary["records"] or not summary["sections"]:
            return ""
        coverage = " · ".join(
            f'{item["title"]} {round(100 * item["present"] / summary["records"])}%'
            for item in summary["sections"][:9])
        return (f'<p class="small muted">{label}各节有证据比例（{summary["records"]} 份）：{_esc(coverage)} · '
                f'平均每份事实 {summary["facts_total"] / summary["records"]:.1f} / '
                f'证据 {summary["evidence_total"] / summary["records"]:.1f}</p>')

    if kind:
        quality_lines = _quality_line(quality_summary(ledger_path, kind=kind), "")
    else:
        quality_lines = (_quality_line(quality_summary(ledger_path, kind="device"), "设备研究 ")
                         + _quality_line(quality_summary(ledger_path, kind="event"), "事件研究 "))

    from .research_experience import render_index

    tabs = '<p class="small">类型：' + ' · '.join(
        ((f'<b>{label}</b>' if target == kind else f'<a href="{_href(target)}">{label}</a>')
         + f'（{kind_counts[target]}）')
        for target, label in (("", "全部"), ("device", "设备研究"), ("event", "事件研究"))) + '</p>'
    if kind == "event":
        labels = EVENT_TYPE_LABELS
        options = event_type_counts(ledger_path, needle=needle)
        all_count = count(ledger_path, needle=needle, kind="event")
        if event_type and event_type not in options:
            options[event_type] = total
        chips = []
        chips.append(f'<b>全部事件（{all_count}）</b>' if not event_type else f'<a href="{_href("event")}">全部事件（{all_count}）</a>')
        for name, n in options.items():
            label = labels.get(name, name)
            chips.append(f'<b>{_esc(label)}（{n}）</b>' if name == event_type else f'<a href="{_href("event", target_event_type=name)}">{_esc(label)}（{n}）</a>')
        tabs += '<p class="small">事件类型：' + ' · '.join(chips) + '</p>'
    return render_index(rows, total=total, needle=needle, offset=offset, limit=limit,
                        kind=kind, event_type=event_type, context_html=tabs + quality_lines)


def _source_link(url: str) -> str:
    """#926：source_url 是事件编号时不能渲染成链接。

    `_is_fda_source_url` 已拒绝纯编号，但旧记录里已经存了事件号；渲染层必须
    把它写成「事件编号」而不是一个可点的「原文链接」。
    """
    raw = str(url or "").strip()
    if not raw:
        return ""
    if _looks_like_event_id(raw):
        return f'<span class="small muted">事件编号 {_esc(raw)}（非原文链接）</span>'
    if not _is_fda_source_url(raw):
        return f'<span class="small muted">来源未通过核验：{_esc(raw)}</span>'
    return f'<a href="{_esc(raw)}" rel="noopener">原文链接</a>'
#: 证据来源里的库表名 → 中文一句话说明。2026-12-14 实测生产（research_report.sections）的分布：
#: k510_lineage 908 · intel_event 902 · spec_counts 697 · pma_approval 421 · fda_document_section 350 ·
#: fda_letter_fact 53 · product_name 48 · bulk_patent_assignee 35 · fda_document 21 · paper_device_link 5。
#: 表名**保留英文**（审计要能对上库里的表），旁边加一句中文说明它是干什么的。
EVIDENCE_TABLE_ZH = {
    "k510_lineage": "510(k) 血缘：前代与后来者",
    "intel_event": "雷达事件流",
    "spec_counts": "规格条目计数",
    "pma_approval": "PMA 批文",
    "fda_document_section": "FDA 文档段落",
    "fda_letter_fact": "FDA 决定函事实",
    "product_name": "产品名",
    "bulk_patent_assignee": "专利受让人（批量）",
    "fda_document": "FDA 归档文档",
    "paper_device_link": "论文与器械的关联",
    "maude_failure_index": "MAUDE 失效/不良事件索引（产品代码级）",
    "corpus510k": "归档 510(k) 摘要语料",
    "pdf_link_check": "FDA 原件链接核验记录",
}


def _table_gloss(table: str) -> str:
    return EVIDENCE_TABLE_ZH.get(str(table or "").strip(), "")


def _gloss_tables(text: str) -> str:
    """把正文里的裸库表名换成「中文说明（表名）」。

    2026-12-14（第 44 轮）。研究记录的 gap 句子是**生成时存下的文本**，里面大量出现
    pma_approval / product_name / spec_counts 这类表名：
      「K263333 在 pma_approval 与 product_name 中都没有行——…」
    证据来源那一块上一轮已经加了中文释义，但正文句子里的表名还是裸的。和 `_localise_state`
    同一办法：在渲染层替换，照顾已有的旧记录；表名保留（审计要对得上库），中文写在前面。
    只替换上表中的表名，且整词匹配（不碰 `product_codes` 这种前缀相同的词）。
    """
    import re

    out = str(text or "")
    for table, zh in EVIDENCE_TABLE_ZH.items():
        if not table or not zh or table not in out:
            continue
        if f"（{table}）" in out:  # 已经带过释义，不重复
            continue
        out = re.sub(r"(?<![A-Za-z0-9_])" + re.escape(table) + r"(?![A-Za-z0-9_])",
                     f"{zh}（{table}）", out)
    return out


def _localise_state(text: str) -> str:
    """把「状态 needs_ocr」这类裸枚举换成「状态 需 OCR 识别（needs_ocr）」。

    2026-12-14：研究记录是**生成时存下的文本**（research_report.sections 是 JSON），改了生成器
    只影响新记录 —— 生产的 402 条里已有这一句的旧文本不会变。所以在渲染这一层也做一次替换，
    既照顾旧记录、也不改变生成的语义。只替换「状态 <已知值>」这一种写法，不做全局词替换。
    """
    out = str(text or "")
    for raw, label in TEXT_STATE_ZH.items():
        if raw and label and label != raw:
            out = out.replace(f"状态 {raw}", f"状态 {label}（{raw}）")
    return out


_EVENT_REF_RE = re.compile(r"\bev_[0-9a-f]{24}\b")


def _safe_source_url(url: Any) -> str:
    """Only explicit HTTP(S) addresses without credentials can be rendered as source links."""
    candidate = str(url or "").strip()
    try:
        parsed = urlparse(candidate)
    except ValueError:
        return ""
    if (parsed.scheme in ("http", "https") and parsed.hostname
            and not parsed.username and not parsed.password):
        return candidate
    return ""


def _link_event_refs(text: str) -> str:
    """Escape fact text and turn production event ids (ev_ + 24 hex) into links to /intel/<id>."""
    out: list[str] = []
    last = 0
    for match in _EVENT_REF_RE.finditer(str(text or "")):
        out.append(_esc(text[last:match.start()]))
        event_id = match.group(0)
        out.append(f'<a href="/intel/{_esc(event_id)}" title="查看相关事件">相关事件 ↗</a>')
        last = match.end()
    out.append(_esc(text[last:]))
    return "".join(out)


def _emphasize(text: str) -> str:
    """Render simple **bold** spans after escaping/linkifying; other markup stays literal."""
    return re.sub(r"\*\*([^*]+)\*\*", r"<strong>\1</strong>", text)


_EVENT_TAG_RE = re.compile(r"\[([a-z_]+)\]")


def _public_research_text(text: Any) -> str:
    s = str(text or "")
    s = _EVENT_TAG_RE.sub(lambda m: "[" + EVENT_TYPE_LABELS.get(m.group(1), m.group(1)) + "]", s)
    s = (s.replace("news_id=", "新闻编号 ").replace("announcement_id=", "公告编号 ")
          .replace("document_id=", "文件编号 ").replace("(subject)", "（主体）")
          .replace("(target)", "（对象）").replace("(company)", "（公司）")
          .replace("（subject）", "（主体）").replace("（target）", "（对象）").replace("（company）", "（公司）"))
    s = s.replace("本节证据指得到行，见下方来源。", "本节证据见下方来源，可点开原文核对。")
    return s


def detail_title(ledger_path: str | Path, subject: str) -> str:
    payload = report(ledger_path, subject)
    if payload is None:
        return ""
    title = " ".join(str(payload.get("title") or "").split())
    if not title:
        return "研究记录 · MedRadar"
    return (title + " · MedRadar") if "研究记录" in title else (title + " · 研究记录 · MedRadar")


def detail_body(ledger_path: str | Path, subject: str) -> str | None:
    """One record, section by section. Every section prints its status before its facts."""
    payload = report(ledger_path, subject)
    if payload is None:
        return None
    if not str(subject).startswith("ev_"):
        from .research_experience import render_report
        return render_report(payload, subject=subject)

    facts = int(payload.get("facts_count") or 0)
    gaps = int(payload.get("gaps_count") or 0)
    evidence = int(payload.get("evidence_count") or 0)
    kind_note = ""
    if str(subject).startswith("ev_"):
        subject_label = "事件研究"
        subject_link = f'<a href="/intel/{_esc(subject)}">查看事件页 →</a>'
        event_kind = event_type_for(ledger_path, subject)
        back_links = '<a href="/research">全部研究记录</a> · <a href="/research?kind=event">事件研究</a>'
        if event_kind:
            kind_label = EVENT_TYPE_LABELS.get(event_kind, event_kind)
            kind_note = f" · 事件类型 {_esc(kind_label)}"
            back_links += f' · <a href="/research?kind=event&type={quote(event_kind)}">{_esc(kind_label)}</a>'
    else:
        subject_label = f"提交号 {_esc(subject)}"
        subject_link = f'<a href="/device?q={_esc(quote(str(subject)))}">在设备页看这台器械 →</a>'
        back_links = '<a href="/research">全部研究记录</a>'
    parts = [f'<h1>{_esc(payload.get("title") or subject)}</h1>',
             f'<p class="small muted">{subject_label}{kind_note} · 生成于 {_esc(payload.get("generated_at"))} · '
             f'事实 {facts} · 缺口 {gaps} · 证据 {evidence} · '
             f'{back_links} · {subject_link}</p>']
    for section in payload.get("sections") or []:
        status = str(section.get("status") or UNKNOWN)
        status_label = "仍需回答" if section.get("id") == "open_questions" else STATUS_LABEL.get(status, status)
        parts.append(f'<h2>{_esc(section.get("title"))} '
                     f'<span class="tag">{_esc(status_label)}</span></h2>')
        if section.get("facts"):
            parts.append("<ul>" + "".join(
                f"<li>{_emphasize(_link_event_refs(_public_research_text(_gloss_tables(_localise_state(fact)))))}</li>"
                for fact in section["facts"]) + "</ul>")
        if section.get("gap"):
            parts.append(f'<p class="small muted">{_esc(_public_research_text(_gloss_tables(_localise_state(section["gap"]))))}</p>')
        if status == PRESENT and section.get("evidence"):
            parts.append('<p class="small muted">本节证据见下方来源，可点开原文核对。</p>')
        if section.get("evidence"):
            items = []
            for item in section["evidence"]:
                table = _esc(item.get("table") or "（未记录表名）")
                key = _esc(item.get("key") or "（未记录键）")
                key_text = "雷达事件记录" if str(item.get("table") or "") == "intel_event" else f"key {key}"
                rows = item.get("rows")
                suffix = f" · {int(rows):,} 行" if isinstance(rows, int) else ""
                # #790：pdf_link_check 的 url 只在通过 FDA 主机白名单时才当原件链接渲染；
                # 历史行里落进非 FDA 主机时，页面写明「未通过核验」，不把它当链接。
                if str(item.get("table") or "") == "pdf_link_check":
                    url = str(item.get("url") or "")
                    if url and not _is_fda_source_url(url):
                        gloss = _table_gloss(table)
                        items.append(f"<li><code>{table}</code>"
                                     + (f' <span class="muted small">{_esc(gloss)}</span>' if gloss else "")
                                     + f" · {key_text}{suffix} · "
                                     "原件地址未通过 FDA 主机核验，不渲染为链接</li>")
                        continue
                gloss = _table_gloss(table)
                source_note = ""
                if item.get("source_url"):
                    safe_source = _safe_source_url(item.get("source_url"))
                    if safe_source:
                        source_note = f' · <a href="{_esc(safe_source)}" rel="noopener">原文链接</a>'
                    else:
                        source_note = " · 来源地址未通过核验"
                items.append(f"<li><code>{table}</code>"
                             + (f' <span class="muted small">{_esc(gloss)}</span>' if gloss else "")
                             + f" · {key_text}{suffix}{source_note}</li>")
            parts.append('<p class="small muted">证据来源：</p><ul class="small muted">'
                         + "".join(items) + "</ul>")
        elif section.get("id") == "regulatory":
            # #827：新品获准卡有事件、却没有可核验的原件链接时，读者需要知道「为什么没有」，
            # 而不是只看到一节标题。gap 可能为空（有文件但未抽出段落），所以页面自己写明原因，
            # 不把「为什么」全押在 gap 上。
            if section.get("gap"):
                parts.append('<p class="small muted">本节没有可核验的原件链接：'
                             '原因见上方缺口说明，不是页面漏渲染。</p>')
            elif any(str(item.get("table") or "") == "pdf_link_check"
                     and not str(item.get("url") or "").strip()
                     for item in section.get("evidence") or []):
                parts.append('<p class="small muted">本节没有可核验的原件链接：'
                             'pdf_link_check 已核验但未记录原件地址，不是页面漏渲染。</p>')
            elif any(str(item.get("table") or "") == "pdf_link_check"
                     for item in section.get("evidence") or []):
                # #827：有 pdf_link_check 核验行、但 url 为空——这是「查过、没找到原件」，
                # 不是页面漏渲染。gap 为空时上面那条分支不会触发，这里补上原因。
                # #827：url 非空但未通过 FDA 主机核验时，上方证据来源已写明「不渲染为链接」，
                # 这里同样要给出原因，否则读者只看到一节没有链接的标题。
                urls = [str(item.get("url") or "") for item in section.get("evidence") or []
                        if str(item.get("table") or "") == "pdf_link_check"]
                if any(url and not _is_fda_source_url(url) for url in urls):
                    parts.append('<p class="small muted">本节没有可核验的原件链接：'
                                 '已记录的地址未通过 FDA 主机核验，不渲染为链接（见上方证据来源）。</p>')
                else:
                    parts.append('<p class="small muted">本节没有可核验的原件链接：'
                                 '已核验 FDA 原件地址，但未记录到可用的 URL（见上方证据来源）。</p>')
            elif section.get("evidence"):
                # 有函件事实（fda_letter_fact）时 evidence 非空、status 为 present，
                # 但原件链接仍可能缺——写明「有官方陈述、无摘要」，别让读者以为漏了链接。
                # 证据来源里只有 fda_letter_fact 一条，没有 pdf_link_check 的 URL，
                # 所以不能写「原件链接见上方证据来源」——那是在指一个不存在的链接。
                has_link = any(
                    str(item.get("table") or "") in ("pdf_link_check", "fda_document")
                    for item in section["evidence"])
                if not has_link:
                    parts.append('<p class="small muted">本节没有可核验的原件链接：'
                                 '只有官方函件陈述（fda_letter_fact），未记录到原件 URL。</p>')
                    parts.append('<p class="small muted">本节没有可核验的原件链接：'
                                 '只有官方函件事实，未记录到原件 URL（见上方证据来源）。</p>')
                    parts.append('<p class="small muted">本节没有可核验的原件链接：'
                                 '本节证据只有官方陈述（如函件事实），未记录到 FDA 原件地址。</p>')
                if has_link:
                    parts.append('<p class="small muted">本节依据 FDA 函件原文，本库无摘要；'
                                 '原件链接见上方证据来源。</p>')
                else:
                    # #827：没有 pdf_link_check 时，至少把函件事实里的 submission_no 写出来——
                    # 那是读者能拿去 FDA 站内检索的可核验编号，比「本库未记录」有用。
                    submission = next(
                        (str(item.get("key") or "") for item in section["evidence"]
                         if str(item.get("table") or "") == "fda_letter_fact"), "")
                    # #926：事件编号（如 TREO 召回的事件号）不是提交号，也不是 URL。
                    # 只有形如 K/PMA/DEN 的提交号才写出来，否则读者会把它当原件链接。
                    if not _looks_like_submission(submission):
                        submission = ""
                    if submission:
                        parts.append('<p class="small muted">本节依据 FDA 函件原文，本库无摘要；'
                                     f'可核验编号 {_esc(submission)}（可在 FDA 站内检索）。</p>')
                    else:
                        parts.append('<p class="small muted">本节依据 FDA 函件原文，本库无摘要；'
                                     '未记录可核验的提交号。</p>')
                    if submission:
                        parts.append('<p class="small muted">本节依据 FDA 函件原文，本库无摘要；'
                                     f'可核验编号 {_esc(submission)}，可在 FDA 站内检索原件。</p>')
                    else:
                        parts.append('<p class="small muted">本节依据 FDA 函件原文，本库无摘要；'
                                     '未记录可核验的提交编号。</p>')
                    # #926：submission_no 是编号，不是 URL——写明「不是链接」，
                    # 否则读者会把它当可点的原文地址（日报曾把事件编号当链接）。
                    if submission:
                        parts.append('<p class="small muted">本节依据 FDA 函件原文，本库无摘要；'
                                     f'可核验编号 {_esc(submission)}（不是链接，请在 FDA 站内检索）。</p>')
                    if submission:
                        parts.append('<p class="small muted">本节依据 FDA 函件原文，本库无摘要；'
                                     f'可核验编号 {_esc(submission)}（可在 FDA 站内检索）。</p>')
                    else:
                        parts.append('<p class="small muted">本节依据 FDA 函件原文，本库无摘要；'
                                     '函件事实未记录可核验编号。</p>')
                    if submission:
                        parts.append('<p class="small muted">本节依据 FDA 函件原文，本库无摘要；'
                                     f'可核验编号 {_esc(submission)}（可在 FDA 站内检索）。</p>')
                    if submission:
                        parts.append('<p class="small muted">本节没有可核验的原件链接：'
                                     f'依据 FDA 函件原文（提交号 {_esc(submission)}），'
                                     '可在 FDA 站内按该编号检索原件；本库未记录摘要。</p>')
                    else:
                        parts.append('<p class="small muted">本节没有可核验的原件链接：'
                                     '依据 FDA 函件原文，本库未记录摘要，也未记录提交号。</p>')
                    if submission:
                        parts.append('<p class="small muted">本节依据 FDA 函件原文，本库无摘要；'
                                     f'函件编号 {_esc(submission)}，可在 FDA 站内检索原件；'
                                     '本库未记录原件 URL。</p>')
                    else:
                        parts.append('<p class="small muted">本节依据 FDA 函件原文，本库无摘要；'
                                     '函件事实见上方证据来源，原件链接本库未记录。</p>')
            else:
                parts.append('<p class="small muted">本节没有可核验的原件链接：'
                             '本库持有该提交号的文件，但尚未抽出可核验的正文段落或函件事实。</p>')
    parts.append('<p class="small muted">这份记录不含推断性结论：它列出能指到行的事实，'
                 '以及查不到的原因。技术原理、结构与工艺需要读原件，见「监管依据」一节。</p>')
    return "".join(parts)
