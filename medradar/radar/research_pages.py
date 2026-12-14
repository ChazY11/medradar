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

    try:
        parsed = urlparse(str(value))
    except ValueError:
        return False
    if parsed.scheme in ("http", "https"):
        return False
    host = (parsed.hostname or "")
    return "." not in host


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
        return "主机未通过核验（非 FDA 域名）"
    return ""


def _has_table(connection: sqlite3.Connection) -> bool:
    return connection.execute(
        "SELECT 1 FROM sqlite_master WHERE type='table' AND name='research_report'").fetchone() is not None


STATUS_LABEL = {PRESENT: "有证据", ABSENT: "查过没有", UNKNOWN: "查不了"}
STATUS_CLASS = {PRESENT: "ok", ABSENT: "gap", UNKNOWN: "gap"}


def reports(ledger_path: str | Path, *, limit: int = 50, needle: str = "",
            offset: int = 0) -> list[dict[str, Any]]:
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
        wanted = " ".join(str(needle or "").split())
        where = ""
        args: list[Any] = []
        if wanted:
            where = " AND (r.subject LIKE ? OR r.title LIKE ?)"
            args = ["%" + wanted + "%", "%" + wanted + "%"]
        rows = connection.execute(
            "SELECT subject, title, facts_count, gaps_count, evidence_count, generated_at, report_id"
            " FROM research_report r WHERE generated_at = ("
            "   SELECT max(generated_at) FROM research_report s WHERE s.subject = r.subject)"
            + where +
            " ORDER BY generated_at DESC LIMIT ? OFFSET ?",
            (*args, int(limit), int(offset))).fetchall()
        return [dict(row) for row in rows]
    finally:
        connection.close()


def count(ledger_path: str | Path, *, needle: str = "") -> int:
    """How many records the list has in total (latest per subject) — the number the list never said (第 41 轮)."""
    connection = _connect(ledger_path)
    if connection is None:
        return 0
    try:
        if not _has_table(connection):
            return 0
        wanted = " ".join(str(needle or "").split())
        where = ""
        args: list[Any] = []
        if wanted:
            where = " AND (r.subject LIKE ? OR r.title LIKE ?)"
            args = ["%" + wanted + "%", "%" + wanted + "%"]
        row = connection.execute(
            "SELECT COUNT(*) FROM research_report r WHERE generated_at = ("
            "   SELECT max(generated_at) FROM research_report s WHERE s.subject = r.subject)"
            + where, tuple(args)).fetchone()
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
               offset: int = 0) -> str:
    """Use the progressive directory without giving up server-side search, counts or pagination."""
    rows = reports(ledger_path, limit=limit, needle=needle, offset=offset)
    total = count(ledger_path, needle=needle)
    from .research_experience import render_index

    return render_index(rows, total=total, needle=needle, offset=offset, limit=limit)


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


def detail_body(ledger_path: str | Path, subject: str) -> str | None:
    """Read the stored payload here; keep its progressive presentation in a separate, reviewable component.

    The reader accepts both the legacy table/key evidence and newer source_url / quotation / specification fields.
    A missing subject still returns None so the existing route keeps its 404 contract.
    """
    payload = report(ledger_path, subject)
    if payload is None:
        return None
    from .research_experience import render_report


    return render_report(payload, subject=subject)
