"""FDA 官方文件的**正文存储层**：文件 → 段落 → 原文片段，四层可追溯。

为什么需要它（ENG-220 实测）
---------------------------
`tools/probes/probe-pdf-text.py` 已经证明：真实的 510(k) Summary 与 PMA SSED 里，
`Principles of Operation` / `Device Description` / `Performance Testing` 等段落**确实存在且能抽出来**
（两份 Boston Scientific 文件合计命中 11/12 个目标段落，P230035 抽出 251,066 字符）。

但抽出来之后**没有地方放**：`reference_slim.db` 46 张表里没有一张存过 FDA 文件正文，
`device_view` 因此只能回答「K263827 是什么、什么时候批准」，回答不了「它怎么工作」。

这一层只做三件事，不重新发明抽取逻辑：
1. 存**文件身份**（来源 URL、SHA-256、字节数、页数、获取时间、许可边界）；
2. 存**段落**（段落名、页码、字符区间、原文片段）——原文片段保存是为了让读者核对，不是为了再加工；
3. 提供**四层查回**：产品标识（K/P 号）→ 文件 → 段落 → 原文。

刻意不做的事
------------
* 不做 OCR、不做表格重建、不做图片理解（那是另一件事，且会引入不可复核的推断）；
* 不把段落内容「总结成结论」——`specs.py` 负责从段落里抽参数，这里只负责**原文与位置**；
* 不在缺页/缺文本时静默成功：`text_chars == 0` 的文件必须记为 `text_state='empty'`。
"""

from __future__ import annotations

import hashlib
import json
import re
import sqlite3
from dataclasses import dataclass
from datetime import datetime, timezone
from pathlib import Path
from typing import Any, Iterable, Mapping

SCHEMA = """
CREATE TABLE IF NOT EXISTS fda_document (
    document_id     INTEGER PRIMARY KEY,
    product_id      TEXT NOT NULL,              -- K263827 / P230035：我们能追到的最小产品标识
    submission_kind TEXT NOT NULL,              -- 510k_summary | pma_ssed | pma_supplement | denovo | label
    source_url      TEXT NOT NULL,
    sha256          TEXT NOT NULL,
    bytes           INTEGER NOT NULL,
    pages           INTEGER,
    text_chars      INTEGER NOT NULL DEFAULT 0,
    text_state      TEXT NOT NULL DEFAULT 'unknown',  -- extracted | empty | failed
    title           TEXT,
    fetched_at      TEXT NOT NULL,
    licence_note    TEXT,
    UNIQUE (product_id, submission_kind, sha256)
);

-- Round 718. Whether a derived PDF URL resolves. `http_status` is the real code we saw; 0 means the
-- request itself failed (DNS, timeout, TLS), which must not be read as "the file does not exist".
CREATE TABLE IF NOT EXISTS pdf_link_check (
    k_number        TEXT PRIMARY KEY,
    url             TEXT NOT NULL,
    http_status     INTEGER NOT NULL,
    content_bytes   INTEGER,
    content_type    TEXT,
    checked_at      TEXT NOT NULL,
    note            TEXT
);

CREATE TABLE IF NOT EXISTS fda_document_section (
    section_id      INTEGER PRIMARY KEY,
    document_id     INTEGER NOT NULL REFERENCES fda_document(document_id) ON DELETE CASCADE,
    section_name    TEXT NOT NULL,              -- device_description | principles_of_operation | ...
    heading_text    TEXT,                       -- 文件里实际出现的标题原样（可能是中文/变体）
    char_start      INTEGER NOT NULL,
    char_end        INTEGER NOT NULL,
    snippet         TEXT NOT NULL,              -- 原文片段，供人工核对（1,200 字上限）
    -- Round 776 (EVOLUTION-002 R87). **加一列，不改 snippet 的语义。** 实测 2026-12-11：数值落在段落第 1,200 字
    -- 之后，于是 P010033 全文 21 条、截断后 0 条；P030053 全文 90 条、截断后 0 条。snippet 继续给页面做人工核对，
    -- body 供抽取读全文——两件事混在一列上，改语义会让别的页面悄悄变样。
    body            TEXT,
    UNIQUE (document_id, section_name, char_start)
);

CREATE INDEX IF NOT EXISTS idx_fda_document_product ON fda_document(product_id);
CREATE INDEX IF NOT EXISTS idx_fda_section_doc ON fda_document_section(document_id);
CREATE INDEX IF NOT EXISTS idx_fda_section_name ON fda_document_section(section_name);
"""

#: 指令 §4 点名的段落 → 在文件里可能出现的标题写法。
#: 只认**文件中真实出现的标题**；找不到就不写这条段落，绝不按顺序猜位置。
SECTION_HEADINGS: Mapping[str, tuple[str, ...]] = {
    "device_description": ("device description", "description of the device", "device overview"),
    "principles_of_operation": ("principles of operation", "principle of operation",
                                "mechanism of action", "mode of operation"),
    "technological_characteristics": ("technological characteristics",),
    "substantial_equivalence": ("substantial equivalence", "substantial equivalency"),
    "predicate_device": ("predicate device", "predicate devices"),
    "performance_testing": ("performance testing", "performance data", "bench testing",
                            "bench test", "laboratory testing"),
    "biocompatibility": ("biocompatibility",),
    "sterilization": ("sterilization", "sterility"),
    "clinical_studies": ("clinical studies", "clinical study", "clinical data"),
    "materials": ("materials",),
    "indications_for_use": ("indications for use", "indication for use"),
    "limitations": ("limitations", "contraindications"),
}

#: 段落片段最多存多少字符——存全文会让这张表变成第二个 PDF 仓库，
#: 而我们要的是「能核对这一句」，不是「在这里重读整份文件」。
SNIPPET_LIMIT = 1200


#: 指令想覆盖、但**在真实官方文件里从不用作段落标题**的概念（ENG-224 实测三份文件）：
#:
#:   Technological Characteristics   三份文件出现 0 次（老的 510(k) 模板才用这个词）
#:   Substantial Equivalence         只出现在叙述句里：「FDA's issuance of a substantial
#:                                   equivalence determination does not mean …」
#:   Clinical Studies / Clinical Data 只出现在「please see Section X」这类句子中
#:   Materials                       只出现在「Sheath and dilator materials」与项目符号里
#:
#: 把它们当成标题去匹配，会切出**假段落**——正是指令 §10 禁止的「用低质量匹配制造功能强大的假象」。
#: 所以：`SECTION_HEADINGS` 只放真的会当标题的写法；这张表单独记「概念存在但无标题」，
#: 覆盖率的分子分母都按**真实标题**算，不按概念算。
#: 证据分级（指令 §6）。**只有官方文件能到 Level A**，而且只有当我们确实持有该文件时才算。
#: 这里给的是「文件类型 → 级别 + 依据」的机械映射；判断不了就写 unclassified，不拔高。
EVIDENCE_LEVELS: Mapping[str, tuple[str, str]] = {
    "510k_summary": ("A", "FDA 510(k) Summary 原文（官方直接证据，含厂商自述的技术特征与性能测试）"),
    "pma_ssed": ("A", "FDA Summary of Safety and Effectiveness Data 原文（官方直接证据）"),
    "pma_supplement": ("A", "FDA PMA 补充批准文件原文"),
    "denovo": ("A", "FDA De Novo 决定文件原文"),
    "label": ("A", "FDA 批准的标签/说明书原文"),
    "unknown": ("unclassified", "提交类型未识别，无法定级——不猜"),
}


def evidence_level(submission_kind: str) -> tuple[str, str]:
    """返回 (级别, 依据)。**未知类型返回 unclassified**，不默认成 A。"""
    return EVIDENCE_LEVELS.get(submission_kind, EVIDENCE_LEVELS["unknown"])


CONCEPTS_WITHOUT_HEADING: Mapping[str, str] = {
    "technological_characteristics": "实测三份文件 0 次（旧版 510(k) 模板用词）",
    "substantial_equivalence": "只出现在叙述句，不作标题",
    "clinical_studies": "只出现在「see Section X」这类句子",
    "materials": "只出现在正文短语与项目符号，不作标题",
}


@dataclass(frozen=True)
class Document:
    product_id: str
    submission_kind: str
    source_url: str
    sha256: str
    bytes: int
    pages: int | None
    text_chars: int
    text_state: str
    title: str | None
    fetched_at: str
    licence_note: str | None = None


def connect(path: str | Path) -> sqlite3.Connection:
    """打开并确保表存在（含老库的 `body` 列迁移）。调用方负责关闭。"""
    connection = sqlite3.connect(str(path))
    connection.execute("PRAGMA foreign_keys = ON")
    connection.executescript(SCHEMA)
    # `CREATE TABLE IF NOT EXISTS` 不会给已存在的表加列，老库需要显式迁移。
    columns = {row[1] for row in connection.execute("PRAGMA table_info(fda_document_section)")}
    if "body" not in columns:
        connection.execute("ALTER TABLE fda_document_section ADD COLUMN body TEXT")
    connection.commit()
    return connection


def record_link_check(connection: sqlite3.Connection, *, k_number: str, url: str,
                      http_status: int, content_bytes: int | None = None,
                      content_type: str | None = None, note: str | None = None) -> None:
    """Upsert one probe result. Re-running replaces the row; the table is a cache, not a log."""
    connection.execute(
        "INSERT INTO pdf_link_check(k_number, url, http_status, content_bytes, content_type,"
        " checked_at, note) VALUES(?,?,?,?,?,?,?)"
        " ON CONFLICT(k_number) DO UPDATE SET url=excluded.url, http_status=excluded.http_status,"
        " content_bytes=excluded.content_bytes, content_type=excluded.content_type,"
        " checked_at=excluded.checked_at, note=excluded.note",
        (str(k_number).strip().upper(), url, int(http_status), content_bytes,
         content_type, _now(), note),
    )


def link_index(connection: sqlite3.Connection) -> dict[str, dict[str, Any]]:
    """Every recorded check, keyed by K number. Small: one row per distinct 510(k)."""
    try:
        rows = connection.execute(
            "SELECT k_number, url, http_status, content_bytes, checked_at FROM pdf_link_check").fetchall()
    except sqlite3.OperationalError:
        return {}
    return {str(row[0]).upper(): {"url": row[1], "http_status": int(row[2]),
                                  "content_bytes": row[3], "checked_at": row[4]}
            for row in rows}


def _now() -> str:
    return datetime.now(timezone.utc).isoformat().replace("+00:00", "Z")


def digest(data: bytes) -> str:
    return hashlib.sha256(data).hexdigest()


def guess_submission_kind(url: str) -> str:
    """按文件名猜提交类型——只用于**标注**，猜不出就写 unknown，不假装知道。"""
    name = url.rsplit("/", 1)[-1].upper()
    if name.startswith("P"):
        return "pma_ssed"
    if name.startswith("K"):
        return "510k_summary"
    if name.startswith("DEN"):
        return "denovo"
    return "unknown"


def product_id_from_url(url: str) -> str:
    """从 cdrh_docs 的 PDF 文件名里取 K/P/DEN 号（去掉末尾的 B/S 等分卷字母）。"""
    stem = Path(url.rsplit("/", 1)[-1]).stem.upper()
    match = re.match(r"^(K\d{6}|P\d{6}|DEN\d{6})", stem)
    return match.group(1) if match else stem


def store_document(connection: sqlite3.Connection, document: Document) -> int:
    """幂等写入（同一 product+kind+sha256 只存一份），返回 document_id。"""
    connection.execute(
        "INSERT OR IGNORE INTO fda_document"
        " (product_id, submission_kind, source_url, sha256, bytes, pages, text_chars,"
        "  text_state, title, fetched_at, licence_note)"
        " VALUES (?,?,?,?,?,?,?,?,?,?,?)",
        (document.product_id, document.submission_kind, document.source_url, document.sha256,
         document.bytes, document.pages, document.text_chars, document.text_state,
         document.title, document.fetched_at, document.licence_note),
    )
    row = connection.execute(
        "SELECT document_id FROM fda_document WHERE product_id=? AND submission_kind=? AND sha256=?",
        (document.product_id, document.submission_kind, document.sha256),
    ).fetchone()
    connection.commit()
    return int(row[0])


def find_sections(text: str) -> list[dict[str, Any]]:
    """在正文里定位段落标题，段落体取到**下一个已知标题**为止。

    这是本模块唯一有判断的地方，所以规则写死、可复核：
    * 标题必须**独立成行**（`^\\s*标题\\s*$`，大小写不敏感）或行首跟随冒号——正文中间偶尔出现的
      「sterilization」不构成段落；
    * 找不到下一个标题就截到文末，并把 `char_end` 记为文本长度，读者能看到范围；
    * 段落体少于 40 字符的丢弃（那多半是目录页的一次提及，不是段落）。
    """
    normalised = text.replace("\r\n", "\n").replace("\r", "\n")
    lines = normalised.split("\n")

    # 行首偏移表：定位标题所在行
    offsets: list[int] = []
    cursor = 0
    for line in lines:
        offsets.append(cursor)
        cursor += len(line) + 1

    variants: dict[str, tuple[str, int]] = {}
    for name, headings in SECTION_HEADINGS.items():
        for heading in headings:
            variants[heading] = (name, len(heading))

    hits: list[tuple[int, int, str, str]] = []  # (start, body_start, section_name, heading_text)
    # 编号前缀：3. ) •，**以及实测到的两种** —— II. INDICATIONS FOR USE（罗马数字 + 全大写）
    # 与 4.2 Device Description（多级编号）。R99 之前只认前三种，于是 P160042 那份 77,784 字的文档
    # 一个段落都落不了库：标题明明写着「II. INDICATIONS FOR USE」。
    numbering = re.compile(
        r"^(?:\(?\d{1,2}(?:\.\d{1,2})*\)?[.)]?\s*|\b[IVXLC]{1,7}[.)]\s*|[a-z][.)]\s*|[-•*]\s*)",
        re.IGNORECASE)
    for index, line in enumerate(lines):
        stripped = line.strip()
        if not stripped:
            continue
        # 去掉「3.」「a)」「•」这类编号后再比标题
        probe_line = numbering.sub("", stripped).strip()
        if len(probe_line) > 400:
            continue
        lowered = probe_line.lower()
        for heading, (name, _length) in variants.items():
            if not lowered.startswith(heading):
                continue
            rest = probe_line[len(heading):]
            # 三种合法形态，其余一律不算段落：
            #   1) 标题独行                    「Principles of Operation」
            #   2) 标题 + 冒号 + 同行正文      「Device Description: The device is …」
            #   3) 表格单元格：标题后接 2 个以上空格 + 右侧内容
            #      「 Predicate Device   FARADRIVE™ Steerable Sheath (M004PF21M402)」
            # 第 3 种是 ENG-222 实测补的：510(k) Summary 常用两列表格，`pdftotext -layout`
            # 会保留列间距，标题与内容之间就是空格而不是冒号。
            looks_like_cell = bool(rest) and len(rest) - len(rest.lstrip()) >= 2 and len(rest.strip()) >= 20
            if rest and not rest.lstrip().startswith(":") and not looks_like_cell:
                continue
            start = offsets[index]
            body_start = start + len(line) - len(rest.lstrip(":").lstrip()) if rest else start + len(line) + 1
            hits.append((start, body_start, name, stripped[:90]))
            break
        else:
            # 第四种形态：**大写标题落在行尾**，前面同一行还有别的字段。实测 P160042：
            #     「Expedited Access Pathway (EAP): No II. INDICATIONS FOR USE」
            # 行首不是标题，所以上面三种全落空；而后面跟着整段正文。判据刻意收紧到「全大写 + 行尾 + 长度≥8」，
            # 正文里的普通提及（大小写混杂、后面还有字）不会命中。
            lowered_line = stripped.lower()
            for heading, (name, _length) in variants.items():
                if len(heading) < 8 or not lowered_line.endswith(heading):
                    continue
                tail_start = len(stripped) - len(heading)
                tail = stripped[tail_start:]
                if tail != tail.upper():
                    continue
                start = offsets[index] + tail_start
                hits.append((start, offsets[index] + len(line) + 1, name, stripped[:90]))
                break

    if not hits:
        return []
    hits.sort()

    sections: list[dict[str, Any]] = []
    for position, (start, body_start, name, heading_text) in enumerate(hits):
        end = hits[position + 1][0] if position + 1 < len(hits) else len(normalised)
        body = normalised[body_start:end].strip()
        if len(body) < 40:
            continue
        sections.append({
            "section_name": name,
            "heading_text": heading_text,
            "char_start": start,
            "char_end": end,
            "body": body,
        })
    return sections


def store_sections(connection: sqlite3.Connection, document_id: int,
                   sections: Iterable[Mapping[str, Any]]) -> int:
    written = 0
    for section in sections:
        body = str(section.get("body") or "")
        connection.execute(
            "INSERT OR IGNORE INTO fda_document_section"
            " (document_id, section_name, heading_text, char_start, char_end, snippet, body)"
            " VALUES (?,?,?,?,?,?,?)",
            (document_id, str(section["section_name"]), str(section.get("heading_text") or ""),
             int(section["char_start"]), int(section["char_end"]), body[:SNIPPET_LIMIT], body),
        )
        written += connection.total_changes
    connection.commit()
    return len(connection.execute(
        "SELECT 1 FROM fda_document_section WHERE document_id=?", (document_id,)).fetchall())


def trace(connection: sqlite3.Connection, product_id: str) -> list[dict[str, Any]]:
    """四层查回：产品 → 文件 → 段落 → 原文片段。**没有段落就返回空，不编造。**"""
    rows = connection.execute(
        "SELECT d.document_id, d.product_id, d.submission_kind, d.source_url, d.sha256,"
        "       d.text_chars, d.text_state, d.fetched_at,"
        "       s.section_name, s.heading_text, s.char_start, s.char_end, s.snippet"
        " FROM fda_document d"
        " LEFT JOIN fda_document_section s ON s.document_id = d.document_id"
        " WHERE d.product_id = ?"
        " ORDER BY d.submission_kind, s.char_start",
        (product_id,),
    ).fetchall()
    out: list[dict[str, Any]] = []
    for row in rows:
        out.append({
            "document_id": row[0], "product_id": row[1], "submission_kind": row[2],
            "source_url": row[3], "sha256": row[4], "text_chars": row[5],
            "text_state": row[6], "fetched_at": row[7],
            "section_name": row[8], "heading_text": row[9],
            "char_start": row[10], "char_end": row[11], "snippet": row[12],
            # 证据分级跟着「文件类型」走，不跟段落走：同一份官方文件里每段都是 Level A，
            # 级别描述的是「这条证据的来源权威性」，不是「这段文字有多重要」。
            "evidence_level": evidence_level(row[2])[0],
            "evidence_basis": evidence_level(row[2])[1],
        })
    return out


def coverage(connection: sqlite3.Connection) -> dict[str, Any]:
    """给验收用的计数：文件数、有正文的文件数、段落数、覆盖了哪些段落名。"""
    documents = connection.execute("SELECT COUNT(*) FROM fda_document").fetchone()[0]
    with_text = connection.execute(
        "SELECT COUNT(*) FROM fda_document WHERE text_state='extracted'").fetchone()[0]
    sections = connection.execute("SELECT COUNT(*) FROM fda_document_section").fetchone()[0]
    names = [row[0] for row in connection.execute(
        "SELECT DISTINCT section_name FROM fda_document_section ORDER BY 1")]
    heading_targets = len(SECTION_HEADINGS) - len(
        [n for n in CONCEPTS_WITHOUT_HEADING if n in SECTION_HEADINGS])
    return {"documents": documents, "with_text": with_text,
            "sections": sections, "section_names": names,
            # 分母只算「真的会当标题」的写法，不把 4 个从不用作标题的概念算进来
            "headings_covered": f"{len([n for n in names if n not in CONCEPTS_WITHOUT_HEADING])}"
                                f"/{heading_targets}",
            "concepts_without_heading": sorted(CONCEPTS_WITHOUT_HEADING)}
