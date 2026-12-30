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

import html
import json
import os
import re
import sqlite3
import time
import unicodedata
from dataclasses import dataclass, field
from datetime import datetime, timezone
from pathlib import Path
from typing import Any, Iterable, Sequence

# A research pass runs while other radar writers may rotate WAL files, checkpoint or briefly hold a
# schema lock. Retry only these known transient SQLite failures in-process; schema errors and
# persistent failures still reach the caller.
RESEARCH_TRANSIENT_SQLITE_MARKERS = (
    "unable to open database file",
    "database is locked",
    "database table is locked",
    "database schema is locked",
    "disk i/o error",
)
# Production natural refresh 2026-12-31 02:10 CST: 24 subjects regenerated, but one exhausted the
# old 2.1 s budget (0.1 + 0.5 + 1.5) on "unable to open database file"; read-only replay immediately
# afterwards succeeded in 29 ms with no descriptor growth. Keep retries bounded, but span 11.5 s so
# a short WAL/checkpoint or process-start overlap has time to clear. Worst case 25 refresh subjects
# waiting the full schedule is 287.5 s, still below the service's 600 s TimeoutStartSec.
RESEARCH_RETRY_DELAYS = (0.25, 0.75, 1.5, 3.0, 6.0)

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

#: `fda_document.text_state` → 中文标签。2026-12-14 实测生产取值：extracted 319 · letter 53 ·
#: garbled_encoding 5 · needs_ocr 1 · no_summary 1。研究记录页此前把裸值印在中文句子里
#: （「状态 needs_ocr」），读者第一眼读不懂那是什么。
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
    """中文标签 + 英文原文（搜 needs_ocr 要能搜到）。未知值原样返回，不编一个中文名。"""
    text = str(value or "").strip()
    zh = TEXT_STATE_ZH.get(text, "")
    return f"{zh}（{text}）" if zh and zh != text else text

#: 事件类型 → 研究优先级。数字越小越先研究：审批与上市说明「有新产品」，
#: 失效说明「已有产品可能改设计」，并购说明「技术路线可能换手」。
EVENT_KIND_PRIORITY = {
    "regulatory_approval": 10,
    "product_launch": 20,
    "safety_event": 30,
    "acquisition": 40,
    "licensing": 50,
    "corporate_change": 60,
    "investment": 70,
    "patent": 80,
    "procurement_award": 90,
}

#: Strategic and safety event kinds that can become an event-keyed research record without a K/P submission number.
#: 1617/2308 production events were non-approval events with zero research tasks before 2026-12-17.
STRATEGIC_EVENT_KINDS = ("acquisition", "licensing", "product_launch", "safety_event",
                         "investment", "corporate_change", "procurement_award",
                         "regulatory_approval", "patent")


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


# --------------------------------------------------------------------------- sections
def _clean_control(value: Any) -> str:
    """Restore cp1252 punctuation and drop control/unassigned/format Unicode from generated text."""
    out: list[str] = []
    for ch in str(value or ""):
        code = ord(ch)
        if 0x80 <= code <= 0x9F:
            try:
                out.append(bytes([code]).decode("cp1252"))
            except UnicodeDecodeError:
                continue
            continue
        if ch in "\n\r\t":
            out.append(ch)
            continue
        if unicodedata.category(ch) in ("Cc", "Cf", "Cn", "Cs", "Co"):
            continue
        out.append(ch)
    return "".join(out)


def _clean_title(value: Any) -> str:
    """Report titles are one display line; keep source wording but collapse layout whitespace.

    Production 2026-12-31: 3,216 stored report titles contained raw LF/CR characters copied from
    multiline FDA recall product names; 8 of the latest 25 were affected. Facts keep their structured
    text; the report list title should not inherit source layout controls.
    """
    return " ".join(_clean_control(html.unescape(str(value or ""))).split())


@dataclass
class Section:
    """One section of a research record. `status` is the whole point: present/absent/unknown."""

    section_id: str
    title: str
    status: str
    facts: list[str] = field(default_factory=list)
    evidence: list[dict[str, Any]] = field(default_factory=list)
    gap: str = ""

    def as_dict(self) -> dict[str, Any]:
        return {"id": self.section_id, "title": self.title, "status": self.status,
                "facts": self.facts, "evidence": self.evidence, "gap": self.gap}


def _clean_evidence_value(value: Any) -> Any:
    if isinstance(value, str):
        return _clean_control(value)
    if isinstance(value, dict):
        return {k: _clean_evidence_value(v) for k, v in value.items()}
    if isinstance(value, list):
        return [_clean_evidence_value(v) for v in value]
    return value


def _section(section_id: str, title: str, status: str, *, facts: Iterable[str] = (),
             evidence: Iterable[dict[str, Any]] = (), gap: str = "") -> Section:
    return Section(section_id, title, status, [_clean_control(f) for f in facts],
                   [_clean_evidence_value(item) for item in evidence], _clean_control(gap))


def _count_rows(store: sqlite3.Connection, sql: str, args: Sequence[Any]) -> int:
    return int(store.execute(sql, tuple(args)).fetchone()[0])


def _identity_section(store: sqlite3.Connection, subject: str) -> Section:
    """Submitter, device name, product code - the minimum that makes the rest of the record addressable."""
    evidence: list[dict[str, Any]] = []
    facts: list[str] = []

    pma = store.execute(
        "SELECT pma_number, applicant, trade_name, generic_name, product_code, decision_date,"
        " device_class FROM pma_approval WHERE pma_number = ? LIMIT 1", (subject,)).fetchone()
    if pma:
        facts.append(f"{pma['pma_number']} · {pma['applicant'] or '申请人不明'} · "
                     f"{pma['trade_name'] or pma['generic_name'] or '商品名不明'} · "
                     f"{pma['decision_date'] or '日期不明'}")
        evidence.append({"table": "pma_approval", "key": pma["pma_number"],
                         "fields": ["applicant", "trade_name", "product_code", "decision_date"]})

    name = store.execute("SELECT k_number, name, section FROM product_name WHERE k_number = ?",
                         (subject,)).fetchone() \
        if _has_table(store, "product_name") else None
    if name:
        facts.append(f"产品名（批文 §{name['section']}）：{name['name']}")
        evidence.append({"table": "product_name", "key": name["k_number"]})

    # #577：企业跳转不能只靠名称归一化。FDA 申请人字段是权威的匹配键——
    # 同一申请人在 pma_approval.applicant 与 510k 申请人里写法可能不同，
    # 但按申请人精确匹配企业 ID 才能让 K213799（迈瑞）、K263046（雅培）跳到正确的企业页。
    applicant = None
    if pma:
        applicant = pma["applicant"]
    if not applicant:
        k510 = store.execute(
            "SELECT applicant FROM fda_510k WHERE k_number = ? LIMIT 1", (subject,)).fetchone() \
            if _has_table(store, "fda_510k") else None
        if k510:
            applicant = k510["applicant"]
    if applicant:
        company = store.execute(
            "SELECT company_id, name FROM company WHERE name = ? LIMIT 1", (applicant,)).fetchone() \
            if _has_table(store, "company") else None
        if company:
            facts.append(f"企业：{company['name']}（company_id {company['company_id']}，按 FDA 申请人匹配）")
            evidence.append({"table": "company", "key": company["company_id"]})
        else:
            facts.append(f"企业：{applicant}（FDA 申请人，company 表未收录，暂无可跳转企业页）")

    if not facts:
        return _section("identity", "身份", UNKNOWN,
                        gap=f"{subject} 在 pma_approval 与 product_name 中都没有行——"
                            f"这个提交号可能不是器械提交号，或参考库尚未收录它")
    return _section("identity", "身份", PRESENT, facts=facts, evidence=evidence)


def _ledger_identity(radar: sqlite3.Connection, subject: str) -> dict[str, Any] | None:
    """Identity from the event ledger when the reference store has no row for this submission.

    Production 2026-12-17: reference_slim.db has no ``fda_510k`` table, and a newly cleared
    510(k) (e.g. K260821) exists in ``intel_event`` (extra_json.device_name, entities_json
    manufacturer, title) but not in pma_approval/product_name. 271 of 466 records therefore
    showed identity=unknown even though the event that triggered research named the applicant
    and device. Only fields the event literally carries are returned; the caller labels the
    provenance as the event ledger instead of presenting it as a reference-store lookup."""
    if not _has_table(radar, "intel_event"):
        return None
    try:
        row = radar.execute(
            "SELECT event_id, title, extra_json, entities_json, source_id, event_date,"
            " first_detected_at FROM intel_event WHERE title LIKE ?"
            " AND event_type = 'regulatory_approval'"
            " ORDER BY COALESCE(event_date, first_detected_at) DESC LIMIT 1",
            (f"%{subject}%",)).fetchone()
    except sqlite3.Error:
        return None
    if not row:
        return None
    try:
        extra = json.loads(row["extra_json"] or "{}")
    except (TypeError, ValueError):
        extra = {}
    try:
        entities = json.loads(row["entities_json"] or "[]")
    except (TypeError, ValueError):
        entities = []
    device_name = str(extra.get("device_name") or extra.get("trade_name") or "").strip()
    product_code = str(extra.get("product_code") or "").strip().upper() or None
    company = ""
    for entity in entities if isinstance(entities, list) else []:
        if isinstance(entity, dict) and entity.get("name"):
            name = str(entity["name"]).strip()
            if name and (not company or str(entity.get("role") or "") in ("manufacturer", "applicant")):
                company = name
    if not device_name and not company:
        return None
    return {"event_id": row["event_id"], "source_id": row["source_id"], "title": row["title"],
            "device_name": device_name, "company": company,
            "product_code": product_code,
            "event_date": row["event_date"] or row["first_detected_at"] or ""}


def _identity_from_ledger(ledger: dict[str, Any], subject: str) -> Section:
    """Build an honest identity section from the event-ledger fallback."""
    name = ledger.get("device_name") or "器械名不明"
    company = ledger.get("company") or "申请人不明"
    facts = [f"{subject}（事件台账）：{company} · {name} · {ledger.get('event_date') or '日期不明'}"]
    facts.append("身份取自事件台账的 FDA 记录（来源 " + str(ledger.get('source_id') or '不明')
                 + "，事件 " + str(ledger.get('event_id') or '不明') + "）；参考库 pma_approval/product_name"
                 + "未收录该提交号（不是参考库回填）")
    if ledger.get("company"):
        facts.append(f"企业：{ledger['company']}（事件台账记录的企业名，尚未与 company 表核对）")
    if ledger.get("product_code"):
        facts.append(f"产品码：{ledger['product_code']}（事件台账）")
    return _section("identity", "身份", PRESENT, facts=facts,
                    evidence=[{"table": "intel_event", "key": ledger.get("event_id") or subject,
                               "fields": ["title", "extra_json", "entities_json"],
                               "source_id": ledger.get("source_id")}])


def _is_fda_source_url(url: str) -> bool:
    """#790：原件链接必须是 http(s) 且主机在 FDA 白名单内。

    写入侧（research.py 取 source_url）与页面侧（research_pages.py 渲染）都依赖这个判断；
    这里再守一道，避免历史行里落进任意 URL 被当成原件。

    #926：事件编号（如 TREO 召回的事件号）不是 URL。历史上有人把事件号塞进 source_url，
    页面就把它渲染成「原文链接」。这里要求 URL 至少带一个点号的主机名，
    纯编号（无 scheme、无主机）一律拒绝。
    """
    from urllib.parse import urlparse

    try:
        parsed = urlparse(str(url))
    except ValueError:
        return False
    if parsed.scheme not in ("http", "https"):
        return False
    if parsed.username or parsed.password:
        return False
    host = (parsed.hostname or "").lower()
    if "." not in host:
        return False
    # #790：零宽字符（U+200B/200C/200D/FEFF）不在控制字符范围内，urlparse 会把它留在 hostname 里，
    # 使 'fda.gov\u200b.evil.com' 这类主机名绕过白名单判断。原件链接的主机名里不该出现它们。
    if any(ch in host for ch in "\u200b\u200c\u200d\ufeff"):
        return False
    return host == "fda.gov" or host.endswith(".fda.gov")


def _archived_section_evidence(store: sqlite3.Connection, subject: str) -> list[dict[str, Any]]:
    """Read bounded review snippets from archived sections; never query the full `body` column.

    The section table already stores the actual heading, offsets and a 1,200-character review snippet.
    A fixed engineering order chooses at most three; this is presentation priority, not inferred importance.
    """
    if not (_has_table(store, "fda_document_section") and _has_table(store, "fda_document")):
        return []
    rows = store.execute(
        "SELECT d.document_id, d.submission_kind, d.source_url, d.title AS document_title,"
        " s.section_name, s.heading_text, s.char_start, s.char_end, s.snippet"
        " FROM fda_document_section s JOIN fda_document d ON d.document_id = s.document_id"
        " WHERE d.product_id = ? ORDER BY CASE s.section_name"
        " WHEN 'device_description' THEN 1 WHEN 'principles_of_operation' THEN 2"
        " WHEN 'technological_characteristics' THEN 3 WHEN 'performance_testing' THEN 4"
        " WHEN 'indications_for_use' THEN 5 ELSE 20 END, s.char_start LIMIT 3",
        (subject,)).fetchall()
    evidence = []
    for row in rows:
        item = {"table": "fda_document_section",
                "key": f"{row['document_id']}:{row['char_start']}",
                "document_id": row["document_id"], "submission_kind": row["submission_kind"],
                "title": row["heading_text"] or row["document_title"] or row["section_name"],
                "section_name": row["section_name"], "heading_text": row["heading_text"],
                "char_start": row["char_start"], "char_end": row["char_end"],
                "snippet": str(row["snippet"] or "")}
        if row["source_url"]:
            item["source_url"] = str(row["source_url"])
        evidence.append(item)
    return evidence


def _regulatory_section(store: sqlite3.Connection, radar: sqlite3.Connection, subject: str) -> Section:
    """Is the clearance document reachable, and has its text been read?

    Both answers live in the reference store, not in the ledger: `pdf_link_check`, `fda_document` and
    `fda_document_section` were measured on production 2026-12-11 as reference-store tables, and `spec_counts` as a
    ledger table. Getting that split wrong is how a section reports `unknown` about a document that was read.
    """
    link = store.execute("SELECT url, http_status, content_bytes, checked_at, note"
                         " FROM pdf_link_check WHERE k_number = ?", (subject,)).fetchone() \
        if _has_table(store, "pdf_link_check") else None
    sections = _count_rows(
        store, "SELECT count(*) FROM fda_document_section s JOIN fda_document d"
               " ON d.document_id = s.document_id WHERE d.product_id = ?", (subject,)) \
        if _has_table(store, "fda_document_section") and _has_table(store, "fda_document") else 0
    facts: list[str] = []
    evidence: list[dict[str, Any]] = []
    if link and link["url"]:
        facts.append(f"原件 {link['url']} · HTTP {link['http_status']} · "
                     f"{link['content_bytes'] or 0:,} 字节 · 核于 {link['checked_at']}")
        evidence.append({"table": "pdf_link_check", "key": subject,
                         "title": "FDA 原件核验", "source_url": str(link["url"]),
                         "http_status": link["http_status"], "content_bytes": link["content_bytes"],
                         "checked_at": link["checked_at"]})
        if link["http_status"] != 200:
            facts.append("原件不可取——这是 FDA 未公开，不是我们的链接规则错")
    elif link:
        # 有核验行但没有 URL：这是「没找到原件」，不是「原件是 None」。
        facts.append(f"未记录原件 URL（HTTP {link['http_status']}，核于 {link['checked_at']}）")
        evidence.append({"table": "pdf_link_check", "key": subject,
                         "title": "FDA 原件核验", "http_status": link["http_status"],
                         "content_bytes": link["content_bytes"], "checked_at": link["checked_at"]})
    if sections:
        facts.append(f"已归档正文段落 {sections} 段（fda_document_section）")
        evidence.append({"table": "fda_document_section", "key": subject, "rows": sections})
        evidence.extend(_archived_section_evidence(store, subject))
    # Round 890 (EVOLUTION-002 R105). **一封信也是原始文件。** 实测 2026-12-12：53 份文档的 `text_state` 是
    # `letter`——局里公开的是决定函、不是摘要。函件正文里写着「何时、对哪台器械做了什么决定」，
    # 那是可核对的官方陈述（A 类），此前这一节却因为没有段落而报 `unknown`。`fda_letter_fact` 把三个字段抽了出来。
    letter = store.execute("SELECT product_id, decision_date, trade_name, submission_no, chars"
                           " FROM fda_letter_fact WHERE product_id = ?", (subject,)).fetchone() \
        if _has_table(store, "fda_letter_fact") else None
    # 只有 product_id 与 subject 精确相等才算这份批文的函件；空 product_id 的行不能冒充。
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
        # 有函件事实就是有官方陈述：这一节必须报 present，不能因为「没有段落」而报 unknown。
        return _section("regulatory_basis", "监管依据", PRESENT, facts=facts, evidence=evidence)
    # Round 891 (EVOLUTION-002 R106). **有文件但读不出段落，不等于「一无所知」。** 实测 2026-12-12：174 份
    # 监管依据 unknown 里有 **149 份其实持有已归档的 FDA 文件**（letter / garbled_encoding / needs_ocr），
    # 只是没有段落、也还没抽成函件事实。此前这一节对它们报 unknown——**把「我们有官方文件」说成了「不知道」**。
    held = store.execute("SELECT text_state, text_chars FROM fda_document WHERE product_id = ?"
                         " ORDER BY document_id LIMIT 1", (subject,)).fetchone() \
        if _has_table(store, "fda_document") else None
    if held and not sections and not letter:
        facts.append(f"已归档 FDA 文件（状态 {text_state_label(held['text_state'])}，正文 {int(held['text_chars'] or 0):,} 字），"
                     f"没有可解析段落")
        evidence.append({"table": "fda_document", "key": subject, "state": held['text_state']})
    # PROMETHEUS Round 10: the 510(k) summary corpus on disk is also an archived FDA document even when the
    # reference store has no pdf_link_check/fda_document row. Measured 2026-12-17 on 157 unknown subjects:
    # 66 sidecars held extracted text (55 with sections, 11 text only) and 3 said FDA published nothing (HTTP 404).
    corpus_path = Path(os.environ.get("MEDRADAR_CORPUS_DIR") or "/srv/medradar/intel/corpus510k") / f"510k_summary_{subject}.json"
    corpus: dict[str, Any] | None = None
    corpus_sections = 0
    corpus_text = 0
    corpus_status = ""
    corpus_http: Any = None
    if corpus_path.is_file():
        try:
            raw_corpus = json.loads(corpus_path.read_text(encoding="utf-8"))
        except (OSError, TypeError, ValueError):
            raw_corpus = None
        if isinstance(raw_corpus, dict):
            corpus = raw_corpus
            raw_sections = raw_corpus.get("sections") or {}
            corpus_sections = len(raw_sections) if isinstance(raw_sections, dict) else 0
            try:
                corpus_text = int(raw_corpus.get("text_chars") or raw_corpus.get("char_count") or 0)
            except (TypeError, ValueError):
                corpus_text = 0
            corpus_status = str(raw_corpus.get("status") or "")
            corpus_http = raw_corpus.get("http_status")
    corpus_published = (corpus is not None and corpus_status != "not_published"
                         and not (corpus_http == 404 and not corpus_text and not corpus_sections))
    corpus_readable = corpus_published and (corpus_text > 0 or corpus_sections > 0)
    if corpus_readable and not (link or sections or letter or held):
        facts.append(f"已归档 510(k) 摘要语料：{corpus_sections} 段 / 文本 {corpus_text:,} 字（corpus510k）")
        evidence.append({"table": "corpus510k", "key": subject, "rows": corpus_sections or corpus_text})
    if corpus is not None and not corpus_published and not (link or sections or letter or held):
        facts.append(f"语料 corpus510k 记录：FDA 未公开该文件（HTTP {corpus_http if corpus_http is not None else '未知'}，状态 {corpus_status or '未记'}）")
        evidence.append({"table": "corpus510k", "key": subject})
    if not link and not sections and not letter and not held and corpus is None:
        return _section("regulatory_basis", "监管依据", UNKNOWN,
                        gap="既没有 pdf_link_check 行，也没有已归档正文；"
                            "无法判断这是「未核」还是「未公开」")
    readable = (link and link["http_status"] == 200) or sections or corpus_readable
    # 持有官方文件本身就是「该编号有批准记录」的证据；能不能技术阅读是另一节（技术参数）的事。
    status = PRESENT if readable or letter or held else ABSENT
    if readable:
        gap = ""
    elif letter:
        # 有原文、但没有摘要：这是**发布事实**，不是我们的缺口，说清楚免得读者以为是差一步。
        gap = "持有的是 FDA 决定函原文，不是摘要：可确认批准与商品名，无法技术阅读"
    elif held:
        # **顺序有讲究**：函件事实比「持有一份读不出的文件」更具体，必须排在前面。
        # 第一版把 held 放在前面，结果有函件事实的主体被套上了笼统文案——测试当场抓到。
        gap = f"持有官方文件但不能读出段落（状态 {text_state_label(held['text_state'])}）：可确认该编号有官方文件，技术内容不可读"
    elif corpus is not None and not corpus_published:
        gap = f"语料 corpus510k 记录：FDA 未公开该文件（HTTP {corpus_http if corpus_http is not None else '未知'}）"
    else:
        gap = "原件不可达且无正文段落：可用于确认批准事实，无法用于技术阅读"
    return _section("regulatory_basis", "监管依据", status, facts=facts, evidence=evidence, gap=gap)


def _has_table(connection: sqlite3.Connection, name: str) -> bool:
    return connection.execute("SELECT 1 FROM sqlite_master WHERE type='table' AND name=?",
                              (name,)).fetchone() is not None


def _display_quote(value: object) -> str:
    """Drop control characters that make PDF-extracted quotes unreadable, collapse whitespace."""
    text = re.sub(r"[\x00-\x08\x0b\x0c\x0e-\x1f\x7f-\x9f]", " ", str(value or ""))
    return re.sub(r"\s+", " ", text).strip()


def _event_when_label(event_date: Any, source_published_at: Any = "", first_detected_at: Any = "") -> str:
    """Date shown for a related event, naming the provenance when the event date itself is not recorded.

    Production 2026-12-31: all 247 BfArM/MHRA/ANSM/FDA-alert/MedWatch safety events with an empty
    ``event_date`` already had ``source_published_at``. Printing "日期不明" hid a known publication
    date. Publication and first-detection dates are not the regulator's event date, so they carry an
    explicit label instead of being promoted to one.
    """
    event = str(event_date or "").strip()
    if event:
        return event
    for value, label in ((source_published_at, "发布于"), (first_detected_at, "首次发现")):
        text = str(value or "").strip()
        if not text:
            continue
        matched = re.match(r"^(\d{4}-\d{2}-\d{2})", text)
        return f"{label} {matched.group(1) if matched else text[:10]}"
    return "日期不明"


def _spec_values(subject: str) -> tuple[list[str], str, str, int, list[dict[str, Any]], int, list[dict[str, Any]], int]:
    """(值+单位+章节 的示例, 第一条原句, 状态)。

    状态：`values` 取到值 · `no_sidecar` 本机没有这份 510(k) 归档正文 ·
    `empty_extract` 正文在盘上但当前提取器取到 0 条 · `garbled_text` 命中来自乱码/编码损坏原句 ·
    `unreadable` 文件读不了。返回值还带临床统计/样板文排除数、乱码排除数，以及当前可读参数数。
    第 358 轮：上一版只返回空列表，调用方于是对 PMA 记录也说「510(k) 的归档正文」、
    对正文在盘上的 K 号也说「本机没有」——两处都是错话。
    """
    root = Path(os.environ.get("MEDRADAR_CORPUS_DIR") or "/srv/medradar/intel/corpus510k")
    side = root / f"510k_summary_{subject}.json"
    if not side.is_file():
        return [], "", "no_sidecar", 0, [], 0, [], 0
    try:
        data = json.loads(side.read_text(encoding="utf-8"))
        sections = data.get("sections") or {}
        from .specs import specs_from_sections

        result = specs_from_sections(subject, sections)
        shown = [f"{p.value} {p.unit}（{p.section}）" for p in result.parameters[:12]]
        first_sentence = result.parameters[0].sentence if result.parameters else ""
        # 第 361 轮：把被「临床统计 / 样板文」排除的条数与样例也带出来（第 360 轮设备页已有，
        # 研究报告此前看不到——K262971 的 2/10/6 mL 就是这样悄悄丢过）。
        state = "values" if shown else ("garbled_text" if int(getattr(result, "unreadable", 0) or 0) else "empty_extract")
        return (shown, first_sentence, state,
                int(getattr(result, "excluded", 0) or 0),
                list(getattr(result, "excluded_examples", None) or []),
                int(getattr(result, "unreadable", 0) or 0),
                list(getattr(result, "unreadable_examples", None) or []),
                len(result.parameters))
    except Exception:  # noqa: BLE001 - a broken sidecar is "we cannot read now", not a crash
        return [], "", "unreadable", 0, [], 0, [], 0


def _specs_section(radar: sqlite3.Connection, subject: str) -> Section:
    if not _has_table(radar, "spec_counts"):
        return _section("specs", "技术参数", UNKNOWN, gap="radar.db 没有 spec_counts 表，未测量提取覆盖率")
    row = radar.execute("SELECT sections, specs, rejected, computed_at FROM spec_counts"
                        " WHERE identifier = ?", (subject,)).fetchone()
    if row is None and subject.startswith("P"):
        # Round 734. The lane now exists (`tools/ops/spec_counts_pma.py`), so "no lane" is no longer the reason
        # when a row is missing: this submission simply has no archived SSED here. Measured 2026-12-11: 11 PMA
        # SSEDs archived, all 11 written to spec_counts, 17 values in total.
        return _section("specs", "技术参数", UNKNOWN,
                        gap="本库没有这份 PMA 的 SSED 正文。是「FDA 未公开」还是「尚未采集」，"
                            "这一页不作判断——判断需要 pdf_link_check 的探测记录")
    if row is not None and subject.startswith("P"):
        # A PMA row comes from snippet sections truncated to 1,200 characters by the extracting node, so the count
        # is a lower bound and the section has to say so.
        # 第 358 轮：PMA 记录没有 510(k) sidecar（spec_counts 来自截断的 SSED 片段），
        # 第 356 轮给 K 号写的「本机没有这份 510(k) 的归档正文」对它不成立——这里如实说 PMA/SSED。
        _pma_facts = [f"从 {row['sections']} 段已归档段落抽到 {row['specs']} 条规格"
                      f"（丢弃 {row['rejected']} 条，算于 {row['computed_at']}）"
                      + ("" if int(row["specs"]) else "——段落被截断到 1,200 字，全文在主节点"),
                      "段落截断在 1,200 字：这个数是**下界**，不是这台器械的参数总量"]
        if int(row["specs"]):
            _pma_facts.append("本机没有这份 PMA 的 SSED 全文（spec_counts 来自被截断到 1,200 字的片段）；"
                              "只能报计数（不是没有参数）")
        return _section("specs", "技术参数", PRESENT if int(row["specs"]) else ABSENT,
                        facts=_pma_facts,
                        evidence=[{"table": "spec_counts", "key": subject,
                                   "rows": int(row["specs"])}],
                        gap="" if int(row["specs"]) else "截断后的段落里没有带单位的数值")
    if row is None:
        return _section("specs", "技术参数", UNKNOWN,
                        gap="spec_counts 里没有这个 K 号的行——本语料没有覆盖这份摘要，"
                            "不是「这台器械没有参数」")
    if not int(row["specs"]):
        return _section("specs", "技术参数", ABSENT,
                        facts=[f"分段 {row['sections']} 段 · 提取到 0 条 · 丢弃 {row['rejected']} 条"
                               f"（算于 {row['computed_at']}）"],
                        gap="有正文但没找到带单位的数值：不是没有参数，是提取器没在正文里找到",
                        evidence=[{"table": "spec_counts", "key": subject}])
    # 第 356 轮（创始人指令 CONVERGENCE-001 §五.C）：**不能只显示「提取到 N 条参数」**。
    # 有参数时把值读出来（值+单位+章节），并给出第一条原句——与 /device 的规格区同一份 sidecar。
    shown, sentence, state, excluded_n, excluded_examples, unreadable_n, _unreadable_examples, usable_n = _spec_values(subject)
    facts = [f"分段 {row['sections']} 段 · 提取到 {row['specs']} 条规格 · "
             f"丢弃 {row['rejected']} 条（算于 {row['computed_at']}）"]
    if excluded_n:
        _sample = "；".join(
            f"{e.get('value')} {e.get('unit')}（{e.get('why')}）"
            for e in excluded_examples[:3] if isinstance(e, dict))
        facts.append(f"另排除 {excluded_n} 条（临床统计 / 样板文，未计入上面的丢弃数）"
                     + (f"；样例：{_sample}" if _sample else ""))
    if unreadable_n:
        facts.append(f"可读性检查：当前提取器保留未命中乱码规则的候选 {usable_n} 条；另有 {unreadable_n} 条数字命中"
                     "来自乱码或编码损坏的原句，已排除，不作为规格事实")
    if shown:
        facts.append("示例值：" + "；".join(_display_quote(x) for x in shown))
    if sentence:
        facts.append("第一条原句：「" + _display_quote(sentence)[:240] + "」")
    if not shown:
        # P 开头的主体在上面已经单独返回（PMA / SSED），这里只剩 K 号。
        if state == "garbled_text":
            facts.append("归档正文存在，但当前提取器得到的候选值全部来自不可读乱码或编码损坏；"
                         "只保留历史计数，不把它们展示为规格")
            return _section("specs", "技术参数", UNKNOWN, facts=facts,
                            gap="归档正文的命中条款不可读（乱码或编码损坏），无法核对厂家参数",
                            evidence=[{"table": "spec_counts", "key": subject, "rows": int(row["specs"]),
                                       "usable": 0, "unreadable_candidates": unreadable_n}])
        if state == "no_sidecar":
            facts.append("本机没有这份 510(k) 的归档正文，只能报计数（不是没有参数）")
        elif state == "empty_extract":
            facts.append("归档正文在盘上，但当前提取器取到 0 条"
                         "（spec_counts 是更早一次提取的计数）；只能报计数（不是没有参数）")
        else:
            facts.append("归档正文读不出来（文件损坏或格式变了），只能报计数（不是没有参数）")
    evidence_item: dict[str, Any] = {"table": "spec_counts", "key": subject, "rows": int(row["specs"])}
    if unreadable_n:
        evidence_item.update({"usable": usable_n, "unreadable_candidates": unreadable_n})
    return _section("specs", "技术参数", PRESENT, facts=facts, evidence=[evidence_item])


def _corpus_lineage_numbers(subject: str) -> list[str]:
    """K numbers mentioned in the archived 510(k) summary sections (excluding the subject itself).

    Some OCR text splits a K number as 'K2 41201'; normalize that before matching. These are mentions,
    not a structured predicate claim, so the section says so explicitly."""
    path = Path(os.environ.get("MEDRADAR_CORPUS_DIR") or "/srv/medradar/intel/corpus510k") / f"510k_summary_{subject}.json"
    if not path.is_file():
        return []
    try:
        data = json.loads(path.read_text(encoding="utf-8"))
    except (OSError, ValueError):
        return []
    sections = data.get("sections") or {}
    text = json.dumps(sections, ensure_ascii=False)
    text = re.sub(r"\bK(\d)\s+(\d{5})\b", r"K\1\2", text)
    numbers: list[str] = []
    for token in re.findall(r"\bK\d{6}\b", text, re.I):
        number = token.upper()
        if number != subject.upper() and number not in numbers:
            numbers.append(number)
    return numbers


def _lineage_section(store: sqlite3.Connection, subject: str) -> Section:
    if not _has_table(store, "k510_lineage"):
        return _section("lineage", "前代与后来者", UNKNOWN, gap="参考库没有 k510_lineage 表")
    predicates = store.execute("SELECT predicate_k, section_name FROM k510_lineage"
                               " WHERE subject_k = ? ORDER BY predicate_k", (subject,)).fetchall()
    successors = store.execute("SELECT subject_k FROM k510_lineage"
                               " WHERE predicate_k = ? ORDER BY subject_k", (subject,)).fetchall()
    corpus_refs = _corpus_lineage_numbers(subject)
    if predicates:
        first_fact = (f"本批文声称前代 {len(predicates)} 台：" + ", ".join(r["predicate_k"] for r in predicates[:8]))
    elif corpus_refs:
        first_fact = "结构化血缘表无前代行；归档摘要语料提及以下 K 编号（可能为前代/参考器械，未与血缘表核对）"
    else:
        first_fact = "本批文没有声称前代（台账里无行，不等于事实没有）"
    facts = [first_fact, f"后来者：{len(successors)} 份批文把本器械当先前代"]
    if corpus_refs:
        facts.append("摘要语料提及：" + ", ".join(corpus_refs[:8]) +
                     f"（共 {len(corpus_refs)} 个，来自 510(k) 摘要正文）")
    if successors:
        facts.append("反查：" + ", ".join(r["subject_k"] for r in successors[:8]))
    status = PRESENT if predicates or successors or corpus_refs else ABSENT
    gap = "" if status is PRESENT else "前代链缺失的常见原因是前代本身没有决定页（实测 73%）"
    evidence = [{"table": "k510_lineage", "key": subject,
                 "predicates": len(predicates), "successors": len(successors)}]
    if corpus_refs:
        evidence.append({"table": "corpus510k", "key": subject, "rows": len(corpus_refs)})
    return _section("lineage", "前代与后来者", status, facts=facts, evidence=evidence, gap=gap)


def _failures_section(store: sqlite3.Connection, product_code: str | None) -> Section:
    if not _has_table(store, "maude_failure_index"):
        return _section("failures", "失效与召回", UNKNOWN, gap="参考库没有 maude_failure_index 表")
    if not product_code:
        return _section("failures", "失效与召回", UNKNOWN,
                        gap="没有 product_code，无法在 MAUDE 索引里定位该器械的失效记录")
    total = _count_rows(store, "SELECT count(*) FROM maude_failure_index WHERE product_code = ?",
                        (product_code,))
    latest = store.execute("SELECT max(date_received) FROM maude_failure_index WHERE product_code = ?",
                           (product_code,)).fetchone()[0]
    if not total:
        return _section("failures", "失效与召回", ABSENT,
                        gap=f"product_code {product_code} 在 MAUDE 索引里 0 行")
    return _section("failures", "失效与召回", PRESENT,
                    facts=[f"product_code {product_code} 的失效记录 {total:,} 条，最新 {latest or '日期不明'}",
                           "这是产品代码级（同类别所有厂商），不是该器械单独的事故率"],
                    evidence=[{"table": "maude_failure_index", "key": product_code, "rows": total}])


def _clean_paper_title(title: Any) -> str:
    """Decode HTML entities and strip markup from paper titles before display."""
    text = str(title or "")
    for _ in range(2):
        text = html.unescape(text)
        text = re.sub(r"<[^>]+>", "", text)
    return _clean_control(" ".join(text.split()))


def _papers_section(store: sqlite3.Connection, brand: str | None, company: str | None) -> Section:
    if not _has_table(store, "paper_device_link"):
        return _section("papers", "论文", UNKNOWN, gap="参考库没有 paper_device_link 表")
    if not brand and not company:
        return _section("papers", "论文", UNKNOWN, gap="没有品牌名或企业名，无法检索产品级论文")
    clauses: list[str] = []
    params: list[Any] = []
    if brand:
        clauses.append("brand = ?")
        params.append(brand)
    if company:
        core = _company_name_core(company)
        clauses.append("(company = ? OR upper(company) = ? OR upper(company) LIKE ?"
                       " OR ? LIKE upper(company) || ' %')")
        params.extend([company, core, core + " %", core])
    where_sql = " OR ".join(clauses) if clauses else "0"
    rows = store.execute(
        "SELECT brand, company, pmid, title, year, match_level FROM paper_device_link"
        " WHERE " + where_sql + " ORDER BY year DESC LIMIT 10", tuple(params)).fetchall()
    total = _count_rows(store,
                        "SELECT count(*) FROM paper_device_link WHERE " + where_sql,
                        tuple(params))
    if not total:
        return _section("papers", "论文", ABSENT,
                        gap="人工关联表里没有该品牌/企业；自动关联已证明不可行（语料不重叠），"
                            "这是已知边界不是本轮失败")
    facts = [f"论文关联 {total} 条（人工判据，title 级）"]
    if company:
        facts.append("企业名按归一化匹配（去除 Inc./Corp/LLC 等法律后缀或按子公司/母名前缀；公司级，不一定是本器械专属）")
    facts += [
        f"{row['year'] or '年份不明'} · {row['brand']} · {_clean_paper_title(row['title'])[:80]}"
        for row in rows[:5]]
    evidence = [{"table": "paper_device_link", "key": brand or company, "rows": total}]
    for row in rows[:5]:
        # PMID was already selected for the association. Keep the work-level identity instead of reducing
        # every paper to one brand-level count; only a numeric PMID can produce a canonical PubMed link.
        pmid = str(row["pmid"] or "").strip()
        clean_title = _clean_paper_title(row["title"])
        item = {"table": "paper_device_link", "key": pmid or clean_title,
                "pmid": pmid, "title": clean_title, "year": row["year"],
                "match_level": row["match_level"]}
        if pmid.isdigit():
            item["source_url"] = f"https://pubmed.ncbi.nlm.nih.gov/{pmid}/"
            item["source"] = "PubMed"
        evidence.append(item)
    return _section("papers", "论文", PRESENT, facts=facts, evidence=evidence)


def _company_name_core(company: str) -> str:
    """Upper-case company name without parentheticals/trailing legal suffixes for assignee matching."""
    return _strip_legal_suffixes(company).upper()


def _patents_section(store: sqlite3.Connection, company: str | None) -> Section:
    if not company:
        return _section("patents", "专利", UNKNOWN, gap="没有企业名，无法做受让人级检索")
    if not _has_table(store, "bulk_patent_assignee"):
        return _section("patents", "专利", UNKNOWN,
                        gap="参考库没有 bulk_patent_assignee 表：只能做公司级受让人匹配，不能做产品级")
    # `organization_norm` is the normalised applicant; the raw column is `organization`. Measured 2026-12-11:
    # 2,510 assignee rows, and a query against an invented column name is how this section first reported
    # `unknown` about a table that exists.
    core = _company_name_core(company)
    clauses = "upper(organization) = ? OR upper(organization_norm) = ?"
    params: list[Any] = [company.upper(), company.upper()]
    if core and core != company.upper():
        clauses += " OR upper(organization_norm) = ? OR upper(organization_norm) LIKE ?"
        params += [core, core + " %"]
    total = _count_rows(
        store,
        "SELECT count(DISTINCT patent_id) FROM bulk_patent_assignee WHERE " + clauses,
        tuple(params))
    if not total:
        return _section("patents", "专利", ABSENT,
                        gap=f"我们的专利语料不覆盖 {company}（语料集中在脊柱/骨科）——"
                            f"不是这家公司没有专利")
    facts = [f"公司级受让人匹配 {total} 件（C1 级：说明这家公司有这些专利，"
             f"不说明覆盖这台器械）"]
    if core and core != company.upper():
        facts.append("受让人名称按公司名归一化匹配（去除 Inc./Corp/LLC 等法律后缀；公司级，不区分母子公司）")
    return _section("patents", "专利", PRESENT, facts=facts,
                    evidence=[{"table": "bulk_patent_assignee", "key": company, "rows": total}])


def _fda_alert_title_issuer(title: str) -> str:
    """Conservative issuer extraction from FDA device-alert headlines (labelled heuristic)."""
    text = str(title or "").strip()
    segments = [segment.strip() for segment in text.split("·") if segment.strip()]
    payload = segments[-1] if segments else text
    if ": " in payload:
        payload = payload.split(": ", 1)[1].strip()
    payload = re.sub(r"^(?:Early Alert|Alert|Recall|Correction):\s*", "", payload, flags=re.I)
    match = re.match(
        r"^(.{2,60}?)\s+(?:Removes|Updates|Update|Issues|Initiates|Announces|Recalls|Corrects|Expands)\b",
        payload)
    if not match:
        return ""
    name = match.group(1).strip(" ,.")
    return name if 2 <= len(name) <= 60 else ""


def _event_source_url(payload: Any) -> str:
    """Return the first safe HTTP(S) URL in an event's existing evidence payload, never an invented URL."""
    from urllib.parse import urlparse

    try:
        items = json.loads(payload) if isinstance(payload, str) else payload
    except (TypeError, ValueError):
        return ""
    if isinstance(items, dict):
        items = [items]
    if not isinstance(items, list):
        return ""
    for item in items:
        if not isinstance(item, dict):
            continue
        raw = str(item.get("url") or item.get("source_url") or "").strip()
        try:
            parsed = urlparse(raw)
            if (parsed.scheme in {"http", "https"} and parsed.hostname
                    and not parsed.username and not parsed.password):
                return raw
        except ValueError:
            continue
    return ""


def _events_section(radar: sqlite3.Connection, subject: str) -> Section:
    if not _has_table(radar, "intel_event"):
        return _section("events", "情报事件", UNKNOWN, gap="radar.db 没有 intel_event 表")
    rows = radar.execute(
        "SELECT event_id, event_type, event_date, title, source_id, evidence_json FROM intel_event"
        " WHERE title LIKE ? OR title LIKE ? ORDER BY event_date DESC LIMIT 10",
        (f"%{subject}%", f"%{subject.replace('-', '')}%")).fetchall()
    if not rows:
        return _section("events", "情报事件", ABSENT, gap="事件台账里没有提到这个提交号的行")
    facts = [f"{row['event_date'] or '日期不明'} [{row['event_type']}] {row['title'][:90]}"
             f" · 事件 {row['event_id'] or '（未记录事件号）'}"
             for row in rows[:6]]
    evidence = [{"table": "intel_event", "key": subject, "rows": len(rows)}]
    for row in rows[:6]:
        item = {"table": "intel_event", "key": row["event_id"] or subject,
                "title": row["title"], "source": row["source_id"]}
        source_url = _event_source_url(row["evidence_json"])
        if source_url:
            item["source_url"] = source_url
        evidence.append(item)
    return _section("events", "情报事件", PRESENT, facts=facts, evidence=evidence)


def _open_questions(sections: Sequence[Section]) -> Section:
    """What this record could not answer, written as questions rather than as prose."""
    gaps = [f"{section.title}：{section.gap}" for section in sections
            if section.status != PRESENT and section.gap]
    if not gaps:
        return _section("open_questions", "待答问题", ABSENT,
                        gap="本轮九节都有证据；深度问题（结构变化、工艺、算法）不在本记录范围")
    return _section("open_questions", "待答问题", PRESENT,
                    facts=[f"{index + 1}. {gap}" for index, gap in enumerate(gaps)],
                    evidence=[])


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
        return {"subject": self.subject, "title": self.title,
                "sections": [section.as_dict() for section in self.sections],
                "facts_count": self.facts_count, "gaps_count": self.gaps_count,
                "evidence_count": self.evidence_count}


def research_subject(radar_db: str | Path, reference_db: str | Path, subject: str,
                     *, title: str = "") -> ResearchRecord:
    """Build the nine sections for one submission number. Reads only; writes nothing."""
    store = _ro(reference_db)
    radar = _ro(radar_db)
    try:
        identity = _identity_section(store, subject)
        ledger_identity = _ledger_identity(radar, subject)
        if identity.status != PRESENT and ledger_identity:
            identity = _identity_from_ledger(ledger_identity, subject)
        product_code = None
        pma = store.execute("SELECT product_code, applicant, trade_name FROM pma_approval"
                            " WHERE pma_number = ? LIMIT 1", (subject,)).fetchone()
        if pma:
            product_code = pma["product_code"]
            company = pma["applicant"]
            brand = pma["trade_name"]
        else:
            company = brand = None
            row = store.execute("SELECT name FROM product_name WHERE k_number = ?", (subject,)).fetchone()
            brand = row["name"] if row else None
            if ledger_identity:
                company = company or ledger_identity.get("company") or None
                brand = brand or ledger_identity.get("device_name") or None
        if not product_code and ledger_identity:
            product_code = ledger_identity.get("product_code") or None

        sections = [
            identity,
            _regulatory_section(store, radar, subject),
            _specs_section(radar, subject),
            _lineage_section(store, subject),
            _failures_section(store, product_code),
            _patents_section(store, company),
            _papers_section(store, brand, company),
            _events_section(radar, subject),
        ]
        sections.append(_open_questions(sections))
        report_title = _clean_control(title) or f"{subject} 研究记录"
        resolved_brand = _clean_control(brand or (ledger_identity or {}).get("device_name") or "")
        generic_title = not title or title == f"{subject} 研究记录"
        if resolved_brand and (generic_title or "（人工重排）" in title):
            manual_suffix = "（人工重排）" if "（人工重排）" in title else ""
            report_title = f"{subject}：{resolved_brand}{manual_suffix}"
        return ResearchRecord(subject=subject, title=_clean_title(report_title), sections=sections)
    finally:
        store.close()
        radar.close()



_EVENT_PLACEHOLDER_NAMES = {"（无厂商）", "无厂商", "(none)", "none", "unknown", "N/A"}
_EVENT_PLACEHOLDER_EXACT = {
    "all", "technology", "pursuant", "company", "assets", "the company", "by the company",
    "the assets", "certain assets", "certain assets related", "certain assets associated",
    "certain intangible assets", "all rights", "the step-up", "the issued share capital",
    "the entire issued share capital", "the remaining noncontrolling interest", "its remaining interest",
    "the irra flow product", "trademarks associated", "two parcels adjacent", "from the activities",
    "entities since the acquisition date", "and liabilities assumed is not yet finalized",
    "and effective december 31, 2023, we", "and 2024, respectively", "and 2025",
}
_EVENT_PLACEHOLDER_PREFIXES = (
    "by the ", "from the ", "from ", "certain ", "all ", "its ", "and ", "excluding ",
)


def _looks_like_placeholder_entity(name: Any) -> bool:
    """Conservative filter for regex fragments in acquisition entity extraction (e.g. by the Company)."""
    text = " ".join(str(name or "").split()).strip(" ,.;:")
    if not text:
        return True
    low = text.lower()
    if low in _EVENT_PLACEHOLDER_NAMES or low in _EVENT_PLACEHOLDER_EXACT:
        return True
    if len(text) > 60:
        return True
    if low.startswith(_EVENT_PLACEHOLDER_PREFIXES):
        return True
    if any(marker in low for marker in (" was ", " were ", " has been ", " records goodwill",
                                        " assumed the lease")):
        return True
    return False
_COMPANY_SUFFIXES = {
    "incorporated", "inc", "llc", "ltd", "limited", "gmbh", "corp", "corporation", "company", "co",
    "plc", "srl", "sas", "sa", "bv", "ab", "ag", "spa", "pte", "kft", "oyj", "oy", "as", "lp", "llp",
}
_GENERIC_COMPANY_CORES = {
    "diagnostics", "medical", "health", "systems", "devices", "surgical", "technology", "laboratories",
    "pharma", "group", "international", "solutions", "services",
}


def _strip_legal_suffixes(name: str) -> str:
    """Remove parentheticals and trailing legal-suffix tokens only (never a brand prefix like Co-Diagnostics)."""
    words = re.sub(r"\([^)]*\)", " ", str(name or "")).replace(".", " ").replace(",", " ").replace("/", " ").split()
    while words and words[-1].strip().lower() in _COMPANY_SUFFIXES:
        words.pop()
    return " ".join(words).strip(" -")


def _event_name_variants(name: str) -> list[str]:
    """Entity name plus a legal-suffix/parenthetical-stripped variant for name matching.

    Production 2026-12-17: FSN events carry regulator/notice entities plus extra_json.issuer; MAUDE names like
    'Abbott Medical (CRM-Sylmar)' or 'Farapulse, Inc.' otherwise never match approval titles that use the
    shorter applicant name. Suffixes are stripped only from the end: stripping 'Co' from 'Co-Diagnostics'
    turned it into the generic word 'DIAGNOSTICS' and matched 14 unrelated approvals."""
    raw = str(name or "").strip()
    if not raw or raw in _EVENT_PLACEHOLDER_NAMES:
        return []
    out = [raw]
    core = _strip_legal_suffixes(raw)
    if core and core != raw and len(core) >= 3 and core.upper() not in _GENERIC_COMPANY_CORES:
        out.append(core)
    return out


def _event_entities(text: Any) -> list[dict[str, Any]]:
    try:
        items = json.loads(text or "[]")
    except (TypeError, ValueError):
        return []
    return [item for item in items if isinstance(item, dict) and str(item.get("name") or "").strip()]


def _linked_recall_payload(radar: sqlite3.Connection, recall_no: str) -> tuple[dict[str, Any] | None, str]:
    """Read the latest stored openFDA recall payload for an official recall number; fail soft on old schemas."""
    token = str(recall_no or "").strip()
    if not token:
        return None, ""
    try:
        row = radar.execute(
            "SELECT o.observation_id, v.payload FROM observation o"
            " JOIN observation_version v ON v.version_id = o.latest_version_id"
            " WHERE o.source = 'openfda_recall' AND (o.official_identifier = ? OR o.source_record_id = ?)"
            " ORDER BY o.rowid DESC LIMIT 1", (token, "recall:" + token)).fetchone()
    except sqlite3.Error:
        return None, ""
    if row is None:
        return None, ""
    try:
        payload = json.loads(row[1] or "{}")
    except (TypeError, ValueError):
        return None, ""
    if not isinstance(payload, dict):
        return None, ""
    returned = str(payload.get("product_res_number") or "").strip()
    if returned and returned.upper() != token.upper():
        return None, ""
    return payload, str(row[0] or "")


def _official_recall_facts(payload: Mapping[str, Any]) -> list[str]:
    """Reader-facing facts from the stored FDA original wording; labels Chinese, long passages verbatim."""
    def txt(key: str) -> str:
        return _clean_control(" ".join(str(payload.get(key) or "").split()))
    out: list[str] = []
    brief: list[str] = []
    for label, key in (("召回号", "product_res_number"), ("召回状态", "recall_status"), ("FDA事件号", "res_event_number"), ("CFRES", "cfres_id"), ("召回企业", "recalling_firm"), ("原因分类", "root_cause_description")):
        value = txt(key)
        if value:
            brief.append(f"{label} {value}")
    quantity = txt("product_quantity")
    if quantity:
        if quantity.isdigit():
            quantity = f"{int(quantity):,}"
        brief.append(f"涉及数量 {quantity}（FDA product_quantity）")
    if brief:
        out.append("FDA召回原文要点：" + "；".join(brief))
    k_numbers = payload.get("k_numbers")
    if isinstance(k_numbers, (list, tuple)) and k_numbers:
        out.append("关联510(k)：" + "、".join(str(k) for k in k_numbers))
    distribution = txt("distribution_pattern")
    if distribution:
        out.append("分发范围：" + distribution)
    for label, key in (("受影响产品、型号与软件版本（FDA product_description 原文）", "product_description"), ("风险机制（FDA reason_for_recall 原文）", "reason_for_recall"), ("已通知的纠正措施（FDA action 原文）", "action")):
        value = txt(key)
        if value:
            out.append(label + "：" + value)
    return out


def event_research(radar_db: str | Path, reference_db: str | Path, event_id: str,
                   *, title: str = "") -> ResearchRecord:
    """Research record for a strategic event keyed by its event_id (acquisition / licensing / product launch).

    Reads only the event ledger and reference store: event facts, participating entities, related regulatory
    and safety events matched by entity name, plus the existing company-level patent/paper lookups. Every
    section keeps present/absent/unknown and names its evidence table; no model text is generated."""
    store = _ro(reference_db)
    radar = _ro(radar_db)
    try:
        event_columns = {str(col[1]) for col in radar.execute("PRAGMA table_info(intel_event)")}
        published_col = "source_published_at" if "source_published_at" in event_columns else "NULL"
        row = radar.execute(
            f"SELECT event_id, event_type, status, title, summary, event_date, {published_col} AS source_published_at, first_detected_at,"
            " source_id, importance, entities_json, evidence_json, extra_json"
            " FROM intel_event WHERE event_id = ?", (event_id,)).fetchone()
        if row is None:
            sections = [_section("event", "事件事实", UNKNOWN, gap=f"事件台账里没有事件号 {event_id}")]
            sections.append(_open_questions(sections))
            return ResearchRecord(subject=event_id, title=_clean_title(title or f"{event_id} 事件记录"), sections=sections)
        entities = _event_entities(row["entities_json"])
        entities = [entity for entity in entities
                    if not _looks_like_placeholder_entity(entity.get("name"))]
        display_title = _clean_control(" ".join(html.unescape(str(row["title"] or "")).split()))
        facts = [f"{row['event_date'] or row['first_detected_at'] or '日期不明'} · [{row['event_type']}] {display_title}"]
        if row["summary"]:
            summary_text = _clean_control(" ".join(html.unescape(str(row["summary"])).split()))
            facts.append(f"摘要：{summary_text[:300]}")
        facts.append(f"来源：{row['source_id'] or '不明'} · 重要度 {row['importance'] if row['importance'] is not None else '未记录'}")
        first_seen = str(row["first_detected_at"] or "").strip()
        event_day = str(row["event_date"] or "").strip()
        if first_seen and event_day and event_day[:10] < first_seen[:10]:
            facts.append(f"台账首次发现：{first_seen[:10]}（事件日期 {event_day}；"
                         f"事件日期早于发现日期，属历史/补录事件）")
        try:
            event_extra = json.loads(row["extra_json"] or "{}")
        except (TypeError, ValueError):
            event_extra = {}
        if isinstance(event_extra, dict):
            key_fields = []
            for key in ("k_number", "pma_number", "mdr_report_key", "recall_number", "notice_id",
                        "product_code", "product", "trade_name", "device_name", "root_cause",
                        "event_type_raw", "regulator", "issuer", "area", "notice_kind",
                        "decision_code", "accession", "news_id", "project_num", "award_amount_usd",
                        "contract_value", "buyer_subagency", "company_key", "product_category",
                        "sec_code", "sec_name", "announcement_id",
                        "ownership_percent", "stake_purchase",
                        "patent_id", "assignee_type", "industry_match"):
                value = event_extra.get(key)
                if value in (None, "", [], {}):
                    continue
                text_value = str(value)
                if len(text_value) > 120:
                    text_value = text_value[:120] + "…"
                key_fields.append(f"{key}={text_value}")
            if key_fields:
                facts.append("关键字段：" + " · ".join(key_fields[:8]))
            status_history = event_extra.get("status_history")
            if isinstance(status_history, list) and status_history:
                if len(status_history) > 1:
                    sequence = []
                    for item in status_history[-5:]:
                        if not isinstance(item, dict):
                            continue
                        status = str(item.get("status") or "").strip()
                        if status:
                            status_date = str(item.get("event_date") or "").strip()
                            sequence.append(status + "（" + (status_date or "日期不明") + "）")
                    if sequence:
                        facts.append("交易状态序列（extra_json.status_history）：" + " → ".join(sequence))
                else:
                    latest = status_history[0]
                    if isinstance(latest, dict):
                        status = str(latest.get("status") or "").strip()
                        status_date = str(latest.get("event_date") or "").strip()
                        if status:
                            facts.append("交易状态（extra_json.status_history 末条）："
                                         + status + "（" + (status_date or "日期不明") + "）")
        event_evidence: dict[str, Any] = {"table": "intel_event", "key": event_id,
                                          "fields": ["title", "summary", "source_id", "event_date",
                                                     "entities_json", "evidence_json", "extra_json"]}
        event_source_url = _event_source_url(row["evidence_json"])
        if event_source_url:
            event_evidence["source_url"] = event_source_url
        event_evidence_items = [event_evidence]
        if str(row["source_id"] or "") == "openfda_recall" and isinstance(event_extra, dict):
            recall_no = str(event_extra.get("recall_number") or "").strip()
            payload, observation_id = _linked_recall_payload(radar, recall_no)
            if payload:
                facts.extend(_official_recall_facts(payload))
                event_evidence_items.append({"table": "observation_version", "key": observation_id,
                                             "official_identifier": recall_no, "source": "openfda_recall",
                                             "fields": ["product_quantity", "product_description", "reason_for_recall", "action", "recall_status", "distribution_pattern"]})
        event_section = _section("event", "事件事实", PRESENT, facts=facts, evidence=event_evidence_items)
        issuer = str(event_extra.get("issuer") or "").strip() if isinstance(event_extra, dict) else ""
        company_hint = str(event_extra.get("company") or "").strip() if isinstance(event_extra, dict) else ""
        company_key = str(event_extra.get("company_key") or "").strip() if isinstance(event_extra, dict) else ""
        company_key = " ".join(company_key.replace("_", " ").replace("-", " ").split())
        has_company_entity = any(
            str(entity.get("role") or "").lower() not in ("regulator", "notice") for entity in entities)
        title_issuer = ""
        if (not issuer and not has_company_entity and row["source_id"] == "fda_device_alerts"):
            title_issuer = _fda_alert_title_issuer(str(row["title"] or ""))
        title_issuer_parts = [part.strip(" ,.") for part in re.split(
            r"\s*(?:/|\band\b)\s*", title_issuer, flags=re.I) if part.strip(" ,.")]
        raw_names = [issuer, company_hint, company_key] + title_issuer_parts + [
            str(entity.get("name") or "").strip() for entity in entities
            if str(entity.get("role") or "").lower() not in ("regulator", "notice", "contract", "buyer")]
        names: list[str] = []
        for raw_name in raw_names:
            for variant in _event_name_variants(raw_name):
                if variant not in names:
                    names.append(variant)
        product_hint = str(event_extra.get("product") or "").strip() if isinstance(event_extra, dict) else ""
        if entities:
            entity_facts = []
            for entity in entities[:8]:
                name = str(entity.get("name") or "").strip()
                role = str(entity.get("role") or "").strip() or "未标注角色"
                entity_facts.append(f"{name}（{role}）")
            non_regulator = [entity for entity in entities
                             if str(entity.get("role") or "").lower() not in ("regulator", "notice")]
            extra_bits = []
            if not non_regulator:
                if issuer:
                    extra_bits.append(f"厂商：{issuer}")
                elif title_issuer:
                    extra_bits.append(f"厂商（标题解析，启发式）：{title_issuer}")
                if product_hint:
                    extra_bits.append(f"产品：{product_hint}")
            if extra_bits:
                if title_issuer and not issuer:
                    prefix = "补充（厂商来自标题解析（启发式），产品来自 extra_json；非实体表）："
                else:
                    prefix = "补充（来自事件 extra_json，非实体表）："
                entity_facts.append(prefix + " · ".join(extra_bits))
            entity_section = _section("entities", "涉及实体", PRESENT, facts=entity_facts,
                                      evidence=[{"table": "intel_event", "key": event_id, "rows": len(entities)}])
        else:
            entity_section = _section("entities", "涉及实体", ABSENT,
                                      gap="事件台账里这条事件没有标注参与实体")

        def related(event_type: str, section_id: str, section_title: str, label: str) -> Section:
            if not names:
                return _section(section_id, section_title, UNKNOWN,
                                gap="该事件只有监管机构/通告号，没有可用的厂商或公司实体名；"
                                    "无法按实体名检索相关活动（这是通告信息边界，不是匹配失败）")
            matches: dict[str, tuple[str, str, str]] = {}
            matched_name = ""
            matched_names: list[str] = []
            for name in names[:4]:
                like = f"%{name}%"
                rows = radar.execute(
                    f"SELECT event_id, event_date, {published_col} AS source_published_at, first_detected_at, title FROM intel_event"
                    " WHERE event_type = ? AND event_id != ?"
                    " AND (title LIKE ? OR entities_json LIKE ?)"
                    f" ORDER BY COALESCE(event_date, {published_col}, first_detected_at) DESC",
                    (event_type, event_id, like, like)).fetchall()
                if not rows:
                    continue
                if not matched_name:
                    matched_name = name
                if name not in matched_names:
                    matched_names.append(name)
                for match in rows:
                    eid = str(match["event_id"] or "")
                    if eid and eid not in matches:
                        sort_key = str(match["event_date"] or match["source_published_at"] or match["first_detected_at"] or "")
                        when = _event_when_label(match["event_date"], match["source_published_at"], match["first_detected_at"])
                        matches[eid] = (sort_key, when, str(match["title"] or ""))
            total = len(matches)
            hits = [f"{when} · {title[:100]} · 事件 {eid}"
                    for eid, (_sort_key, when, title) in sorted(
                        matches.items(), key=lambda kv: kv[1][0] or "", reverse=True)]
            if not total:
                return _section(section_id, section_title, ABSENT,
                                gap=f"事件台账里没有与这些实体名称匹配的{label}（名称可能未对齐，这是名称匹配不是身份确认）")
            shown_name = matched_name or names[0]
            caveat = "名称匹配，不是身份确认"
            caveat += {
                "procurement_award": "；公司级历史信号，不表示与本次采购合同直接相关",
                "acquisition": "；公司级背景，不表示与本次交易直接相关",
                "patent": "；公司级背景，不表示与本次专利直接相关",
                "product_launch": "；公司级背景，不表示与本次产品发布直接相关",
                "licensing": "；公司级背景，不表示与本次授权交易直接相关",
                "corporate_change": "；公司级背景，不表示与本次公司变更直接相关",
                "regulatory_approval": "；公司级背景，不表示与本次审批直接相关",
            }.get(str(row["event_type"] or ""), "")
            if len(matched_names) > 1:
                fact = (f"按名称「{'、'.join(matched_names[:4])}」匹配到 {total} 条{label}（{caveat}）")
            else:
                match_kind = "公司关键词" if company_key and shown_name == company_key else "实体名"
                fact = f"按{match_kind}「{shown_name}」匹配到 {total} 条{label}（{caveat}）"
            return _section(section_id, section_title, PRESENT,
                            facts=[fact] + hits[:5],
                            evidence=[{"table": "intel_event", "key": shown_name, "rows": total}])

        regulatory = related("regulatory_approval", "related_regulatory", "相关监管活动", "监管审批事件")
        safety = related("safety_event", "related_safety", "相关安全信号", "安全事件")
        # CUA-008 (2026-12-29): a safety-event record used to exclude itself from "related safety" and then
        # report ABSENT when entity names did not match another row - contradicting its own event section.
        # The current event is direct evidence for this section; other rows remain a separate name-match boundary.
        if str(row["event_type"] or "") == "safety_event":
            self_day = _event_when_label(row["event_date"], row["source_published_at"], row["first_detected_at"])
            self_fact = f"本条事件本身即安全事件：{self_day} · {display_title[:100]} · 事件 {event_id}"
            self_evidence: dict[str, Any] = {"table": "intel_event", "key": event_id,
                                               "fields": ["event_type", "title", "event_date", "source_id"]}
            if event_source_url:
                self_evidence["source_url"] = event_source_url
            if safety.status == PRESENT:
                other_facts = list(safety.facts)
                if other_facts:
                    other_facts[0] = "除本条外，" + other_facts[0]
                safety = _section("related_safety", "相关安全信号", PRESENT,
                                  facts=[self_fact] + other_facts,
                                  evidence=[self_evidence] + list(safety.evidence))
            elif names:
                safety = _section("related_safety", "相关安全信号", PRESENT,
                                  facts=[self_fact,
                                         "除本条外，按上述实体名称未匹配到其他安全事件（名称可能未对齐，这是名称匹配范围，不否定本条已记录的安全事实）"],
                                  evidence=[self_evidence])
            else:
                safety = _section("related_safety", "相关安全信号", PRESENT,
                                  facts=[self_fact,
                                         "除本条外，该事件没有可用于检索其他安全事件的厂商或公司实体名（通告信息边界，不否定本条已记录的安全事实）"],
                                  evidence=[self_evidence])
        company = None
        for entity in entities:
            role = str(entity.get("role") or "").lower()
            if role in ("subject", "acquirer", "manufacturer", "company", "issuer", "applicant",
                        "owner", "assignee", "target"):
                company = str(entity.get("name") or "").strip() or None
                if company:
                    break
        if not company and (issuer or company_hint or company_key):
            company = issuer or company_hint or company_key
        if not company and names:
            for candidate in names:
                if not re.match(r"^[A-Z]{2,}[0-9]", str(candidate or "")):
                    company = candidate
                    break
            if not company:
                company = names[0]
        patents = _patents_section(store, company)
        papers = _papers_section(store, None, company)
        sections = [event_section, entity_section, regulatory, safety, patents, papers]
        sections.append(_open_questions(sections))
        return ResearchRecord(subject=event_id, title=_clean_title(title or display_title), sections=sections)
    finally:
        store.close()
        radar.close()


def refresh_reports(radar_db: str | Path, reference_db: str | Path, *,
                    limit: int = 50, subject: str = "", oldest_first: bool = False) -> dict[str, Any]:
    """第 357 轮（Dot #571 续）：把已存的研究报告按当前数据重生成。

    第 356 轮改了技术参数节（有值时给出值/单位/章节/原句），但旧记录是预存的——
    908 条里 243 条 specs=present 仍只报「提取到 N 条」。`research-enqueue` 的 dedupe_key
    唯一，已完成的 subject 排不进去（返回 already_queued），所以给了这个直接重生成的入口：
    每个 subject 取最新一条的标题，沿用原生成方式（research_subject + save_report）；
    save_report 写入新的 report_id，页面取最新一条，旧行保留可追溯。
    """
    ensure_research_tables(radar_db)
    from .event_focus import (FOCUS_OFF_TOPIC, GENERIC_NEWSWIRE_SOURCES, MIXED_FOCUS_SOURCES,
                              classify_event, requires_device_signal)

    connection = sqlite3.connect(str(radar_db), timeout=30)
    connection.row_factory = sqlite3.Row
    try:
        # research-refresh predates the reader-facing focus gate and regenerated every stored
        # subject.  A mixed-topic feed can therefore keep minting off-topic device dossiers after
        # enqueue is fixed (production ir_jnj drug releases, measured 2026-12-30).  Exclude those
        # event subjects before applying the rotation limit so they cannot consume refresh slots.
        # Device subjects and curated device/regulatory sources are unaffected.
        off_topic: set[str] = set()
        try:
            gated_sources = tuple(dict.fromkeys((*GENERIC_NEWSWIRE_SOURCES, *MIXED_FOCUS_SOURCES)))
            marks = ",".join("?" for _ in gated_sources)
            gated = connection.execute(
                "SELECT event_id, source_id, title, summary FROM intel_event"
                f" WHERE source_id LIKE 'news_prnews%' OR source_id IN ({marks})",
                gated_sources).fetchall()
            for item in gated:
                if not requires_device_signal(item["source_id"]):
                    continue
                if classify_event(dict(item))["focus"] == FOCUS_OFF_TOPIC:
                    off_topic.add(str(item["event_id"]))
            # SEC EDGAR acquisitions are normally curated, but explicit biopharma-only wording
            # (J&J/Halda, Ambrx, ...) and malformed "by the Company" targets must not consume
            # refresh slots or mint device dossiers. Device deals/sparse records stay core.
            sec_rows = connection.execute(
                "SELECT event_id, source_id, event_type, title, summary FROM intel_event"
                " WHERE source_id = 'sec_edgar' AND event_type = 'acquisition'").fetchall()
            for item in sec_rows:
                if classify_event(dict(item))["focus"] == FOCUS_OFF_TOPIC:
                    off_topic.add(str(item["event_id"]))
        except sqlite3.OperationalError as error:
            # Older/offline fixtures may contain only research_* tables, or the old minimal
            # intel_event schema without event_type; retain generic/mixed findings and skip SEC.
            message = str(error).lower()
            if "no such table: intel_event" in message:
                off_topic = set()
            elif "no such column: event_type" not in message:
                raise
        if subject:
            if subject in off_topic:
                rows = []
            else:
                rows = connection.execute(
                    "SELECT subject, title, kind FROM research_report WHERE subject = ? "
                    "ORDER BY generated_at DESC LIMIT 1", (subject,)).fetchall()
        else:
            exclude_sql = ""
            params: list[Any] = []
            if off_topic:
                # Only event reports are gated; an identical string used as a device subject is not.
                marks2 = ",".join("?" for _ in off_topic)
                exclude_sql = f" AND NOT (r.kind = 'event' AND r.subject IN ({marks2}))"
                params.extend(sorted(off_topic))
            order = "ASC" if oldest_first else "DESC"
            params.append(int(limit))
            rows = connection.execute(
                "SELECT subject, title, kind FROM research_report r WHERE generated_at = ("
                " SELECT max(generated_at) FROM research_report s WHERE s.subject = r.subject)"
                + exclude_sql + f" ORDER BY generated_at {order} LIMIT ?", tuple(params)).fetchall()
    finally:
        connection.close()
    stats: dict[str, Any] = {"candidates": len(rows), "regenerated": 0, "failed": 0,
                             "transient_retries": 0, "items": []}
    for row in rows:
        retry = 0
        while True:
            try:
                report_kind = (row["kind"] if "kind" in row.keys() else "device") or "device"
                if report_kind == "event":
                    record = event_research(radar_db, reference_db, row["subject"], title=row["title"] or "")
                else:
                    record = research_subject(radar_db, reference_db, row["subject"],
                                              title=row["title"] or "")
                report_id = save_report(radar_db, record, kind=report_kind)
                stats["regenerated"] += 1
                stats["items"].append({"subject": row["subject"], "report_id": report_id})
                break
            except sqlite3.OperationalError as error:
                transient = any(marker in str(error).lower() for marker in RESEARCH_TRANSIENT_SQLITE_MARKERS)
                if not transient or retry >= len(RESEARCH_RETRY_DELAYS):
                    stats["failed"] += 1
                    stats["items"].append({"subject": row["subject"],
                                           "error": f"{type(error).__name__}: {error}"[:200]})
                    break
                time.sleep(float(RESEARCH_RETRY_DELAYS[retry]))
                retry += 1
                stats["transient_retries"] += 1
            except Exception as error:  # noqa: BLE001 - one broken subject must not stop the batch
                stats["failed"] += 1
                stats["items"].append({"subject": row["subject"],
                                       "error": f"{type(error).__name__}: {error}"[:200]})
                break
    return stats


def save_report(db: str | Path, record: ResearchRecord, *, task_id: str = "", kind: str = "device",
                generated_at: str | None = None) -> str:
    connection = sqlite3.connect(str(db), timeout=30)
    try:
        connection.executescript(RESEARCH_SCHEMA)
        report_id = f"{kind}:{record.subject}:{(generated_at or _now())}"
        payload = record.as_dict()
        with connection:
            connection.execute(
                "INSERT OR REPLACE INTO research_report(report_id, task_id, kind, subject, title,"
                " generated_at, sections, facts_count, gaps_count, evidence_count)"
                " VALUES(?,?,?,?,?,?,?,?,?,?)",
                (report_id, task_id or None, kind, record.subject, record.title,
                 generated_at or _now(), json.dumps(payload["sections"], ensure_ascii=False),
                 record.facts_count, record.gaps_count, record.evidence_count))
        return report_id
    finally:
        connection.close()
