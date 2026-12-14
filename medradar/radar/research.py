"""研究任务 → 研究档案：把一条事件变成一份带证据的产品研究记录（L3 的最小闭环）。

**为什么不是「再写一个报告生成器」。** 队列（`research_queue.py`）已经有租约、幂等与失败上限，
缺的是**取到一条任务之后做什么**。本模块只做一件事：对一个提交号（K 号 / PMA 号），
把台账与参考库里**已经存在的**证据按固定九节整理成一份记录，每节必须自带三态之一：

```
present  有证据，且证据指得到行（表 + 键 + 数量）
absent   查过，确定没有（例如「这份批文没有声称前代」）
unknown  查不了，并写明为什么（例如「该器械没有 product_code，MAUDE 无法定位」）
```

**它不做什么：** 不推断 BOM、工艺、算法；不把公司级专利说成产品级；不把「没查到」写成「没有」。
九节的顺序就是工程师阅读的顺序：身份 → 这是什么 → 凭什么批准 → 规格 → 前代与后来者 → 失效 →
专利 → 论文 → 待答问题。

**一节都没有证据时，整份记录仍然是结果**：它的价值是「这台产品我们知道什么、不知道什么」，
而不是「我们又生成了一段文字」。`facts_count` / `gaps_count` 落库，供后续统计「研究完成率」。
"""

from __future__ import annotations

import json
import os
import sqlite3
from dataclasses import dataclass, field
from datetime import datetime, timezone
from pathlib import Path
from typing import Any, Iterable, Sequence

RESEARCH_SCHEMA = """
CREATE TABLE IF NOT EXISTS research_report (
    report_id     TEXT PRIMARY KEY,
    task_id       TEXT,
    kind          TEXT NOT NULL,
    subject       TEXT NOT NULL,
    title         TEXT,
    generated_at  TEXT NOT NULL,
    sections      TEXT NOT NULL,
    facts_count   INTEGER NOT NULL,
    gaps_count    INTEGER NOT NULL,
    evidence_count INTEGER NOT NULL
);
CREATE INDEX IF NOT EXISTS research_report_subject ON research_report(subject, generated_at);
"""

PRESENT, ABSENT, UNKNOWN = "present", "absent", "unknown"

TEXT_STATE_ZH = {
    "extracted": "已抽取正文",
    "letter": "决定函（无摘要）",
    "garbled_encoding": "编码损坏",
    "needs_ocr": "需 OCR 识别",
    "no_summary": "无摘要",
    "empty": "空文本",
    "failed": "抽取失败",
    "unknown": "未知",
}


def text_state_label(value: Any) -> str:
    text = str(value or "").strip()
    zh = TEXT_STATE_ZH.get(text, "")
    return f"{zh}（{text}）" if zh and zh != text else text

EVENT_KIND_PRIORITY = {
    "regulatory_approval": 10, "product_launch": 20, "safety_event": 30,
    "acquisition": 40, "licensing": 50, "corporate_change": 60,
    "investment": 70, "patent": 80, "procurement_award": 90,
}


def _now() -> str:
    return datetime.now(timezone.utc).isoformat(timespec="seconds")


def _ro(path: str | Path) -> sqlite3.Connection:
    handle = sqlite3.connect(f"file:{path}?mode=ro", uri=True, timeout=30)
    handle.row_factory = sqlite3.Row
    return handle


def ensure_research_tables(db: str | Path) -> None:
    connection = sqlite3.connect(str(db), timeout=30)
    try:
        connection.executescript(RESEARCH_SCHEMA)
        connection.commit()
    finally:
        connection.close()


@dataclass
class Section:
    section_id: str
    title: str
    status: str
    facts: list[str] = field(default_factory=list)
    evidence: list[dict[str, Any]] = field(default_factory=list)
    gap: str = ""

    def as_dict(self) -> dict[str, Any]:
        return {"id": self.section_id, "title": self.title, "status": self.status,
                "facts": self.facts, "evidence": self.evidence, "gap": self.gap}


def _section(section_id: str, title: str, status: str, *, facts: Iterable[str] = (),
             evidence: Iterable[dict[str, Any]] = (), gap: str = "") -> Section:
    return Section(section_id, title, status, list(facts), list(evidence), gap)


def _count_rows(store: sqlite3.Connection, sql: str, args: Sequence[Any]) -> int:
    return int(store.execute(sql, tuple(args)).fetchone()[0])


def _identity_section(store: sqlite3.Connection, subject: str) -> Section:
    evidence: list[dict[str, Any]] = []
    facts: list[str] = []
    pma = store.execute(
        "SELECT pma_number, applicant, trade_name, generic_name, product_code, decision_date,"
        " device_class FROM pma_approval WHERE pma_number = ? LIMIT 1", (subject,)).fetchone()
    if pma:
        facts.append(f"{pma['pma_number']} · {pma['applicant'] or '申请人不明'} · "
                     f"{pma['trade_name'] or pma['generic_name'] or '商品名不明'} · {pma['decision_date'] or '日期不明'}")
        evidence.append({"table": "pma_approval", "key": pma["pma_number"],
                         "fields": ["applicant", "trade_name", "product_code", "decision_date"]})
    name = store.execute("SELECT k_number, name, section FROM product_name WHERE k_number = ?", (subject,)).fetchone() \
        if _has_table(store, "product_name") else None
    if name:
        facts.append(f"产品名（批文 §{name['section']}）：{name['name']}")
        evidence.append({"table": "product_name", "key": name["k_number"]})
    applicant = pma["applicant"] if pma else None
    if not applicant:
        k510 = store.execute("SELECT applicant FROM fda_510k WHERE k_number = ? LIMIT 1", (subject,)).fetchone() \
            if _has_table(store, "fda_510k") else None
        if k510:
            applicant = k510["applicant"]
    if applicant:
        company = store.execute("SELECT company_id, name FROM company WHERE name = ? LIMIT 1", (applicant,)).fetchone() \
            if _has_table(store, "company") else None
        if company:
            facts.append(f"企业：{company['name']}（company_id {company['company_id']}，按 FDA 申请人匹配）")
            evidence.append({"table": "company", "key": company["company_id"]})
        else:
            facts.append(f"企业：{applicant}（FDA 申请人，company 表未收录，暂无可跳转企业页）")
    if not facts:
        return _section("identity", "身份", UNKNOWN,
                        gap=f"{subject} 在 pma_approval 与 product_name 中都没有行——这个提交号可能不是器械提交号，或参考库尚未收录它")
    return _section("identity", "身份", PRESENT, facts=facts, evidence=evidence)


def _is_fda_source_url(url: str) -> bool:
    from urllib.parse import urlparse
    try:
        parsed = urlparse(str(url))
    except ValueError:
        return False
    if parsed.scheme not in ("http", "https") or parsed.username or parsed.password:
        return False
    raw = str(url)
    if any(ch in raw for ch in ("\t", "\n", "\r", " ", "\\")):
        return False
    try:
        if parsed.port is not None:
            return False
    except ValueError:
        return False
    host = (parsed.hostname or "").lower()
    if "." not in host or "%" in host:
        return False
    if any(ch in host for ch in "\u200b\u200c\u200d\ufeff"):
        return False
    return host == "fda.gov" or host.endswith(".fda.gov")


def _document_evidence(document: sqlite3.Row) -> dict[str, Any]:
    return {
        "table": "fda_document", "key": str(document["document_id"]),
        "document_id": document["document_id"], "product_id": document["product_id"],
        "submission_kind": document["submission_kind"], "source_url": document["source_url"],
        "title": document["title"] or f"{document['product_id']} FDA 文件",
        "text_state": document["text_state"], "text_chars": document["text_chars"],
    }


def _regulatory_section(store: sqlite3.Connection, radar: sqlite3.Connection, subject: str) -> Section:
    link = store.execute("SELECT url, http_status, content_bytes, checked_at, note FROM pdf_link_check WHERE k_number = ?",
                         (subject,)).fetchone() if _has_table(store, "pdf_link_check") else None
    sections = _count_rows(store, "SELECT count(*) FROM fda_document_section s JOIN fda_document d"
                                  " ON d.document_id = s.document_id WHERE d.product_id = ?", (subject,)) \
        if _has_table(store, "fda_document_section") and _has_table(store, "fda_document") else 0
    documents = store.execute(
        "SELECT document_id, product_id, submission_kind, source_url, title, text_state, text_chars"
        " FROM fda_document WHERE product_id = ? ORDER BY document_id", (subject,)).fetchall() \
        if _has_table(store, "fda_document") else []
    facts: list[str] = []
    evidence: list[dict[str, Any]] = [_document_evidence(document) for document in documents]
    if link and link["url"]:
        facts.append(f"原件 {link['url']} · HTTP {link['http_status']} · {link['content_bytes'] or 0:,} 字节 · 核于 {link['checked_at']}")
        evidence.append({"table": "pdf_link_check", "key": subject, "url": link["url"],
                         "http_status": link["http_status"], "checked_at": link["checked_at"]})
        if link["http_status"] != 200:
            facts.append("本次原件核验未成功；不能仅凭一次 HTTP 状态判断 FDA 是否公开")
    elif link:
        facts.append(f"未记录原件 URL（HTTP {link['http_status']}，核于 {link['checked_at']}）")
        evidence.append({"table": "pdf_link_check", "key": subject, "url": link["url"],
                         "http_status": link["http_status"], "checked_at": link["checked_at"]})
    if sections:
        facts.append(f"已归档正文段落 {sections} 段（fda_document_section）")
        evidence.append({"table": "fda_document_section", "key": subject, "rows": sections})
    letter = store.execute("SELECT product_id, decision_date, trade_name, submission_no, chars FROM fda_letter_fact WHERE product_id = ?",
                           (subject,)).fetchone() if _has_table(store, "fda_letter_fact") else None
    if letter and letter["product_id"] == subject:
        pieces = []
        if letter["decision_date"]:
            pieces.append(f"{letter['decision_date']} 作出决定")
        if letter["trade_name"]:
            pieces.append(f"器械「{letter['trade_name']}」")
        if letter["submission_no"]:
            pieces.append(f"编号 {letter['submission_no']}")
        facts.append("FDA 函件原文：" + "；".join(pieces) + f"（函件 {letter['chars']:,} 字，本库无摘要）")
        evidence.append({"table": "fda_letter_fact", "key": subject})
        return _section("regulatory", "监管依据", PRESENT, facts=facts, evidence=evidence)
    held = documents[0] if documents else None
    if held and not sections and not letter:
        facts.append(f"已归档 FDA 文件（状态 {text_state_label(held['text_state'])}，正文 {int(held['text_chars'] or 0):,} 字），没有可解析段落")
    if not link and not sections and not letter and not held:
        return _section("regulatory_basis", "监管依据", UNKNOWN,
                        gap="既没有 pdf_link_check 行，也没有已归档正文；无法判断这是「未核」还是「未公开」")
    readable = (link and link["http_status"] == 200) or sections
    status = PRESENT if readable or letter or held else ABSENT
    if readable:
        gap = ""
    elif letter:
        gap = "持有的是 FDA 决定函原文，不是摘要：可确认批准与商品名，无法技术阅读"
    elif held:
        gap = f"持有官方文件但不能读出段落（状态 {text_state_label(held['text_state'])}）：可确认该编号有官方文件，技术内容不可读"
    else:
        gap = "原件不可达且无正文段落：可用于确认批准事实，无法用于技术阅读"
    return _section("regulatory_basis", "监管依据", status, facts=facts, evidence=evidence, gap=gap)


def _has_table(connection: sqlite3.Connection, name: str) -> bool:
    return connection.execute("SELECT 1 FROM sqlite_master WHERE type='table' AND name=?", (name,)).fetchone() is not None


def _spec_values(subject: str) -> tuple[list[str], str, str, int, list[dict[str, Any]]]:
    root = Path(os.environ.get("MEDRADAR_CORPUS_DIR") or "/srv/medradar/intel/corpus510k")
    side = root / f"510k_summary_{subject}.json"
    if not side.is_file():
        return [], "", "no_sidecar", 0, []
    try:
        data = json.loads(side.read_text(encoding="utf-8"))
        from .specs import specs_from_sections
        result = specs_from_sections(subject, data.get("sections") or {})
        shown = [f"{p.value} {p.unit}（{p.section}）" for p in result.parameters[:12]]
        first_sentence = result.parameters[0].sentence if result.parameters else ""
        return (shown, first_sentence, ("values" if shown else "empty_extract"),
                int(getattr(result, "excluded", 0) or 0), list(getattr(result, "excluded_examples", None) or []))
    except Exception:
        return [], "", "unreadable", 0, []


def _pma_archive_section(store: sqlite3.Connection, subject: str) -> Section | None:
    if not _has_table(store, "fda_document"):
        return None
    documents = store.execute(
        "SELECT document_id, product_id, submission_kind, source_url, title, text_state, text_chars"
        " FROM fda_document WHERE product_id = ? AND submission_kind = 'pma_ssed' ORDER BY document_id",
        (subject,)).fetchall()
    if not documents:
        return None
    from .specs import specs_from_sections
    evidence: list[dict[str, Any]] = [_document_evidence(document) for document in documents]
    parameters: list[dict[str, Any]] = []
    section_count = truncated_count = excluded = rejected = 0
    for document in documents:
        rows = store.execute("SELECT section_name, heading_text, char_start, snippet, body FROM fda_document_section"
                             " WHERE document_id = ? ORDER BY char_start", (document["document_id"],)).fetchall() \
            if _has_table(store, "fda_document_section") else []
        sections: dict[str, str] = {}
        section_meta: dict[str, sqlite3.Row] = {}
        for row in rows:
            body = row["body"] if row["body"] is not None else row["snippet"]
            if not body:
                continue
            if row["body"] is None:
                truncated_count += 1
            name = str(row["section_name"])
            sections[name] = str(body)
            section_meta[name] = row
        section_count += len(sections)
        result = specs_from_sections(subject, sections)
        excluded += result.excluded
        rejected += result.rejected
        for parameter in result.parameters:
            parameter.assertion = "manufacturer_statement_in_pma_ssed"
            row = section_meta.get(parameter.section)
            item = parameter.to_dict()
            item.update({
                "table": "fda_document_section",
                "key": f"{document['document_id']}:{parameter.section}:{row['char_start'] if row else 0}",
                "document_id": document["document_id"], "product_id": subject, "submission_kind": "pma_ssed",
                "title": document["title"] or f"{subject} SSED", "source_url": document["source_url"],
                "section_name": parameter.section, "heading_text": row["heading_text"] if row else parameter.section,
                "char_start": row["char_start"] if row else None, "evidence_type": parameter.assertion,
                "parameter": parameter.quantity,
                "scope": "仅适用于此基础 PMA 的这份 SSED；未并入补充批准或其他产品",
            })
            parameters.append(item)
    if not section_count:
        return _section("specs", "技术参数", UNKNOWN,
                        facts=[f"已归档 {len(documents)} 份基础 PMA SSED，但没有可解析的技术章节"], evidence=evidence,
                        gap="原件已归档；当前正文分段没有产生可提取章节，不能据此判断原文没有参数")
    evidence.extend(parameters[:60])
    facts = [f"直接读取 {len(documents)} 份基础 PMA SSED 的 {section_count} 个完整章节，提取 {len(parameters)} 条带单位陈述；每条保留原句、章节与原件链接"]
    if truncated_count:
        facts.append(f"其中 {truncated_count} 个旧章节只有 1,200 字片段；这些章节的结果仍是下界")
    if rejected or excluded:
        facts.append(f"另排除临床统计/样板文 {excluded} 条、不合理或缺少限定语 {rejected} 条")
    if not parameters:
        return _section("specs", "技术参数", ABSENT, facts=facts, evidence=evidence,
                        gap="已读取当前归档章节，但提取器没有找到可展示的带单位技术陈述；不等于产品没有参数")
    return _section("specs", "技术参数", PRESENT, facts=facts, evidence=evidence)


def _sidecar_structured_evidence(subject: str, store: sqlite3.Connection | None) -> list[dict[str, Any]]:
    root = Path(os.environ.get("MEDRADAR_CORPUS_DIR") or "/srv/medradar/intel/corpus510k")
    side = root / f"510k_summary_{subject}.json"
    if not side.is_file():
        return []
    try:
        data = json.loads(side.read_text(encoding="utf-8"))
        from .specs import specs_from_sections
        result = specs_from_sections(subject, data.get("sections") or {})
    except Exception:
        return []
    source_url = ""
    if store is not None and _has_table(store, "pdf_link_check"):
        link = store.execute("SELECT url FROM pdf_link_check WHERE k_number = ?", (subject,)).fetchone()
        if link and _is_fda_source_url(str(link["url"] or "")):
            source_url = str(link["url"])
    evidence: list[dict[str, Any]] = []
    for parameter in result.parameters[:60]:
        item = parameter.to_dict()
        item.update({
            "table": "spec_counts", "key": f"{subject}:{parameter.section}:{parameter.offset}",
            "product_id": subject, "submission_kind": "510k_summary",
            "title": f"{subject} 510(k) Summary", "source_url": source_url,
            "section_name": parameter.section, "heading_text": parameter.section,
            "evidence_type": parameter.assertion, "parameter": parameter.quantity,
            "scope": "仅适用于此提交号；型号紧邻线索不等于已确认适用范围",
        })
        evidence.append(item)
    return evidence


def _specs_section(radar: sqlite3.Connection, subject: str, store: sqlite3.Connection | None = None) -> Section:
    if store is not None and subject.startswith("P"):
        archived = _pma_archive_section(store, subject)
        if archived is not None:
            return archived
    if not _has_table(radar, "spec_counts"):
        return _section("specs", "技术参数", UNKNOWN, gap="radar.db 没有 spec_counts 表，未测量提取覆盖率")
    row = radar.execute("SELECT sections, specs, rejected, computed_at FROM spec_counts WHERE identifier = ?", (subject,)).fetchone()
    if row is None and subject.startswith("P"):
        return _section("specs", "技术参数", UNKNOWN,
                        gap="本库没有这份 PMA 的 SSED 正文。是「FDA 未公开」还是「尚未采集」，这一页不作判断——判断需要 pdf_link_check 的探测记录")
    if row is not None and subject.startswith("P"):
        _pma_facts = [f"从 {row['sections']} 段已归档段落抽到 {row['specs']} 条规格（丢弃 {row['rejected']} 条，算于 {row['computed_at']}）"
                      + ("" if int(row["specs"]) else "——段落被截断到 1,200 字，全文在主节点"),
                      "段落截断在 1,200 字：这个数是**下界**，不是这台器械的参数总量"]
        if int(row["specs"]):
            _pma_facts.append("本机没有这份 PMA 的 SSED 全文（spec_counts 来自被截断到 1,200 字的片段）；只能报计数（不是没有参数）")
        return _section("specs", "技术参数", PRESENT if int(row["specs"]) else ABSENT, facts=_pma_facts,
                        evidence=[{"table": "spec_counts", "key": subject, "rows": int(row["specs"])}],
                        gap="" if int(row["specs"]) else "截断后的段落里没有带单位的数值")
    if row is None:
        return _section("specs", "技术参数", UNKNOWN,
                        gap="spec_counts 里没有这个 K 号的行——本语料没有覆盖这份摘要，不是「这台器械没有参数」")
    if not int(row["specs"]):
        return _section("specs", "技术参数", ABSENT,
                        facts=[f"分段 {row['sections']} 段 · 提取到 0 条 · 丢弃 {row['rejected']} 条（算于 {row['computed_at']}）"],
                        gap="有正文但没找到带单位的数值：不是没有参数，是提取器没在正文里找到",
                        evidence=[{"table": "spec_counts", "key": subject}])
    shown, sentence, state, excluded_n, excluded_examples = _spec_values(subject)
    facts = [f"分段 {row['sections']} 段 · 提取到 {row['specs']} 条规格 · 丢弃 {row['rejected']} 条（算于 {row['computed_at']}）"]
    if excluded_n:
        _sample = "；".join(f"{e.get('value')} {e.get('unit')}（{e.get('why')}）" for e in excluded_examples[:3] if isinstance(e, dict))
        facts.append(f"另排除 {excluded_n} 条（临床统计 / 样板文，未计入上面的丢弃数）" + (f"；样例：{_sample}" if _sample else ""))
    if shown:
        facts.append("示例值：" + "；".join(shown))
    if sentence:
        facts.append("第一条原句：「" + sentence[:240] + "」")
    if not shown:
        if state == "no_sidecar":
            facts.append("本机没有这份 510(k) 的归档正文，只能报计数（不是没有参数）")
        elif state == "empty_extract":
            facts.append("归档正文在盘上，但当前提取器取到 0 条（spec_counts 是更早一次提取的计数）；只能报计数（不是没有参数）")
        else:
            facts.append("归档正文读不出来（文件损坏或格式变了），只能报计数（不是没有参数）")
    evidence = [{"table": "spec_counts", "key": subject, "rows": int(row["specs"])}]
    evidence.extend(_sidecar_structured_evidence(subject, store))
    return _section("specs", "技术参数", PRESENT, facts=facts, evidence=evidence)


def _lineage_section(store: sqlite3.Connection, subject: str) -> Section:
    if not _has_table(store, "k510_lineage"):
        return _section("lineage", "前代与后来者", UNKNOWN, gap="参考库没有 k510_lineage 表")
    predicates = store.execute("SELECT predicate_k, section_name FROM k510_lineage WHERE subject_k = ? ORDER BY predicate_k", (subject,)).fetchall()
    successors = store.execute("SELECT subject_k FROM k510_lineage WHERE predicate_k = ? ORDER BY subject_k", (subject,)).fetchall()
    facts = [f"本批文声称前代 {len(predicates)} 台：" + ", ".join(r["predicate_k"] for r in predicates[:8]) if predicates else "本批文没有声称前代（台账里无行，不等于事实没有）",
             f"后来者：{len(successors)} 份批文把本器械当先前代"]
    if successors:
        facts.append("反查：" + ", ".join(r["subject_k"] for r in successors[:8]))
    status = PRESENT if predicates or successors else ABSENT
    gap = "" if status is PRESENT else "前代链缺失的常见原因是前代本身没有决定页（实测 73%）"
    return _section("lineage", "前代与后来者", status, facts=facts,
                    evidence=[{"table": "k510_lineage", "key": subject, "predicates": len(predicates), "successors": len(successors)}], gap=gap)


def _failures_section(store: sqlite3.Connection, product_code: str | None) -> Section:
    if not _has_table(store, "maude_failure_index"):
        return _section("failures", "失效与召回", UNKNOWN, gap="参考库没有 maude_failure_index 表")
    if not product_code:
        return _section("failures", "失效与召回", UNKNOWN, gap="没有 product_code，无法在 MAUDE 索引里定位该器械的失效记录")
    total = _count_rows(store, "SELECT count(*) FROM maude_failure_index WHERE product_code = ?", (product_code,))
    latest = store.execute("SELECT max(date_received) FROM maude_failure_index WHERE product_code = ?", (product_code,)).fetchone()[0]
    if not total:
        return _section("failures", "失效与召回", ABSENT, gap=f"product_code {product_code} 在 MAUDE 索引里 0 行")
    return _section("failures", "失效与召回", PRESENT,
                    facts=[f"product_code {product_code} 的失效记录 {total:,} 条，最新 {latest or '日期不明'}", "这是产品代码级（同类别所有厂商），不是该器械单独的事故率"],
                    evidence=[{"table": "maude_failure_index", "key": product_code, "rows": total}])


def _papers_section(store: sqlite3.Connection, brand: str | None, company: str | None) -> Section:
    if not _has_table(store, "paper_device_link"):
        return _section("papers", "论文", UNKNOWN, gap="参考库没有 paper_device_link 表")
    if not brand and not company:
        return _section("papers", "论文", UNKNOWN, gap="没有品牌名或企业名，无法检索产品级论文")
    rows = store.execute("SELECT brand, company, pmid, title, year, match_level FROM paper_device_link"
                         " WHERE (? IS NOT NULL AND brand = ?) OR (? IS NOT NULL AND company = ?) ORDER BY year DESC LIMIT 10",
                         (brand, brand, company, company)).fetchall()
    total = _count_rows(store, "SELECT count(*) FROM paper_device_link WHERE (? IS NOT NULL AND brand = ?) OR (? IS NOT NULL AND company = ?)",
                        (brand, brand, company, company))
    if not total:
        return _section("papers", "论文", ABSENT,
                        gap="人工关联表里没有该品牌/企业；自动关联已证明不可行（语料不重叠），这是已知边界不是本轮失败")
    facts = [f"论文关联 {total} 条（人工判据，title 级）"] + [f"{row['year'] or '年份不明'} · {row['brand']} · {row['title'][:80]}" for row in rows[:5]]
    return _section("papers", "论文", PRESENT, facts=facts,
                    evidence=[{"table": "paper_device_link", "key": brand or company, "rows": total}])


def _patents_section(store: sqlite3.Connection, company: str | None) -> Section:
    if not company:
        return _section("patents", "专利", UNKNOWN, gap="没有企业名，无法做受让人级检索")
    if not _has_table(store, "bulk_patent_assignee"):
        return _section("patents", "专利", UNKNOWN, gap="参考库没有 bulk_patent_assignee 表：只能做公司级受让人匹配，不能做产品级")
    total = _count_rows(store, "SELECT count(DISTINCT patent_id) FROM bulk_patent_assignee WHERE upper(organization) = ? OR upper(organization_norm) = ?",
                        (company.upper(), company.upper()))
    if not total:
        return _section("patents", "专利", ABSENT,
                        gap=f"我们的专利语料不覆盖 {company}（语料集中在脊柱/骨科）——不是这家公司没有专利")
    return _section("patents", "专利", PRESENT,
                    facts=[f"公司级受让人匹配 {total} 件（C1 级：说明这家公司有这些专利，不说明覆盖这台器械）"],
                    evidence=[{"table": "bulk_patent_assignee", "key": company, "rows": total}])


def _events_section(radar: sqlite3.Connection, subject: str) -> Section:
    if not _has_table(radar, "intel_event"):
        return _section("events", "情报事件", UNKNOWN, gap="radar.db 没有 intel_event 表")
    rows = radar.execute("SELECT event_type, event_date, title, source_id FROM intel_event WHERE title LIKE ? OR title LIKE ? ORDER BY event_date DESC LIMIT 10",
                         (f"%{subject}%", f"%{subject.replace('-', '')}%")).fetchall()
    if not rows:
        return _section("events", "情报事件", ABSENT, gap="事件台账里没有提到这个提交号的行")
    facts = [f"{row['event_date'] or '日期不明'} [{row['event_type']}] {row['title'][:90]}" for row in rows[:6]]
    return _section("events", "情报事件", PRESENT, facts=facts,
                    evidence=[{"table": "intel_event", "key": subject, "rows": len(rows)}])


def _open_questions(sections: Sequence[Section]) -> Section:
    gaps = [f"{section.title}：{section.gap}" for section in sections if section.status != PRESENT and section.gap]
    if not gaps:
        return _section("open_questions", "待答问题", ABSENT, gap="本轮九节都有证据；深度问题（结构变化、工艺、算法）不在本记录范围")
    return _section("open_questions", "待答问题", PRESENT,
                    facts=[f"{index + 1}. {gap}" for index, gap in enumerate(gaps)], evidence=[])


@dataclass
class ResearchRecord:
    subject: str
    title: str
    sections: list[Section]

    @property
    def facts_count(self) -> int:
        return sum(len(section.facts) for section in self.sections if section.section_id != "open_questions")

    @property
    def gaps_count(self) -> int:
        return sum(1 for section in self.sections if section.status != PRESENT)

    @property
    def evidence_count(self) -> int:
        return sum(len(section.evidence) for section in self.sections)

    def as_dict(self) -> dict[str, Any]:
        return {"subject": self.subject, "title": self.title, "sections": [section.as_dict() for section in self.sections],
                "facts_count": self.facts_count, "gaps_count": self.gaps_count, "evidence_count": self.evidence_count}


def research_subject(radar_db: str | Path, reference_db: str | Path, subject: str, *, title: str = "") -> ResearchRecord:
    store = _ro(reference_db)
    radar = _ro(radar_db)
    try:
        identity = _identity_section(store, subject)
        product_code = None
        pma = store.execute("SELECT product_code, applicant, trade_name FROM pma_approval WHERE pma_number = ? LIMIT 1", (subject,)).fetchone()
        if pma:
            product_code, company, brand = pma["product_code"], pma["applicant"], pma["trade_name"]
        else:
            company = brand = None
            row = store.execute("SELECT name FROM product_name WHERE k_number = ?", (subject,)).fetchone()
            brand = row["name"] if row else None
        sections = [identity, _regulatory_section(store, radar, subject), _specs_section(radar, subject, store=store),
                    _lineage_section(store, subject), _failures_section(store, product_code), _patents_section(store, company),
                    _papers_section(store, brand, company), _events_section(radar, subject)]
        sections.append(_open_questions(sections))
        return ResearchRecord(subject=subject, title=title or f"{subject} 研究记录", sections=sections)
    finally:
        store.close()
        radar.close()


def refresh_reports(radar_db: str | Path, reference_db: str | Path, *, limit: int = 50, subject: str = "") -> dict[str, Any]:
    ensure_research_tables(radar_db)
    connection = sqlite3.connect(str(radar_db), timeout=30)
    connection.row_factory = sqlite3.Row
    try:
        if subject:
            rows = connection.execute("SELECT subject, title FROM research_report WHERE subject = ? ORDER BY generated_at DESC LIMIT 1", (subject,)).fetchall()
        else:
            rows = connection.execute("SELECT subject, title FROM research_report r WHERE generated_at = (SELECT max(generated_at) FROM research_report s WHERE s.subject = r.subject) ORDER BY generated_at DESC LIMIT ?", (int(limit),)).fetchall()
    finally:
        connection.close()
    stats: dict[str, Any] = {"candidates": len(rows), "regenerated": 0, "failed": 0, "items": []}
    for row in rows:
        try:
            record = research_subject(radar_db, reference_db, row["subject"], title=row["title"] or "")
            report_id = save_report(radar_db, record, kind="device")
            stats["regenerated"] += 1
            stats["items"].append({"subject": row["subject"], "report_id": report_id})
        except Exception as error:
            stats["failed"] += 1
            stats["items"].append({"subject": row["subject"], "error": f"{type(error).__name__}: {error}"[:200]})
    return stats


def save_report(db: str | Path, record: ResearchRecord, *, task_id: str = "", kind: str = "device", generated_at: str | None = None) -> str:
    connection = sqlite3.connect(str(db), timeout=30)
    try:
        connection.executescript(RESEARCH_SCHEMA)
        report_id = f"{kind}:{record.subject}:{(generated_at or _now())}"
        payload = record.as_dict()
        with connection:
            connection.execute("INSERT OR REPLACE INTO research_report(report_id, task_id, kind, subject, title, generated_at, sections, facts_count, gaps_count, evidence_count) VALUES(?,?,?,?,?,?,?,?,?,?)",
                               (report_id, task_id or None, kind, record.subject, record.title, generated_at or _now(),
                                json.dumps(payload["sections"], ensure_ascii=False), record.facts_count, record.gaps_count, record.evidence_count))
        return report_id
    finally:
        connection.close()
