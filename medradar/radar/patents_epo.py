"""EPO 欧洲专利公布服务器：读出书目与技术字段，不镜像语料。

Round 612. 这个通道是 MedRadar 自己的历史分支（`18a75808` / HORIZON-001 / PR #29）发现的，
验收记录在 `docs/radar/OPEN_SOURCE_EPO_VERDICT.md`。本模块只重写解析层，不搬那份 1,000 行
connector 的任何代码——它依赖 `hz.*` 16 个文件，与 `medradar.radar` 的观察台账不兼容。

为什么它值得写
--------------
`device_view` 的专利一节现在只会说两件事：`patent_assignee_not_fetched`（没抓过）和
`patent_source_needs_credential`（要凭据）。而 `reference_slim.db` 的 `bulk_patent` 只有 991 行、
4 列（`patent_id · title · patent_date · patent_type`）——只有标题。
EPO 这条路无 key、无注册、无登录，且给我们**完整说明书、权利要求、附图引用和 IPC 分类**。

成本账（2026-12-10 实测）
------------------------
    一周的 sitemap              298 KB gzip → 9.8 MB XML → 4,813 份文件
    一份 document.xml           84 KB（A1 85,076 字符 / B1 83,613 字符）
    如果全存                     4,813 × 84 KB = 404 MB / 周      ← 磁盘只有 9 G，不可行
    只存提取后的字段              约 2 KB / 份，A61* 约 12.5% →  约 1.2 MB / 周   ← 可行

所以本模块**永远不保存 XML**，只返回结构化的字段。这是许可证要求也是容量要求：
EPO 的 `open_no_explicit_licence` 允许存派生的书目记录，不允许镜像语料。

kind 的实测分布（2026-12-09 那一周）
-----------------------------------
    B1 2,231  授权
    A1 1,885  申请公布    ← 有 <abstract>，B1 没有
    A3   339  检索报告
    A2   308  A8 3 · B2 23 · B8 23 · B9 1

A1 与 B1 的 XML 结构**相同**（同一个 `ep-patent-document` DTD 1.7.1），唯一差别是 A1 带 `<abstract>`。
所以一套解析覆盖两者，不需要按 kind 分支。
"""

from __future__ import annotations

import gzip
import re
import xml.etree.ElementTree as ET
from dataclasses import dataclass, field
from datetime import date
from typing import Any, Iterable

SITEMAP_INDEX = "https://data.epo.org/publication-server/sitemap.xml"
DOC_BASE = ("https://data.epo.org/publication-server/rest/v1.2/"
            "publication-dates/{day}/patents/{ident}")
SOURCE_ID = "epo_publication_server"
KIND_RECORD = "patent_grant"
LICENCE_STATUS = "open_no_explicit_licence"
LICENCE_URL = "https://www.epo.org/en/legal/terms-of-use"

#: IPC 里真正是「器械本体」的三类。**`A61P` 不在这里**——它是化合物的医药用途，属于药，不属于器械。
#: 把 A61P 当器械会把化药专利混进器械谱系，而那是本模块最不该犯的错。
MEDTECH_IPC_PREFIXES = (
    "A61B",  # 诊断；外科；鉴定
    "A61F",  # 假体；矫形；护理
    "A61M",  # 输注；吸引；呼吸
    "A61N",  # 电疗；磁疗；放射疗
    "A61H",  # 理疗；按摩
    "A61C",  # 牙科
    "A61G",  # 搬运；手术台
    "A61J",  # 药品容器；喂食
)

#: 明确**排除**——它是药不是器械。留着这条是因为它最容易混进来。
NOT_DEVICE_IPC_PREFIXES = ("A61P", "A61K")

_NS = re.compile(r"\{[^}]*\}")
_SITEMAP_LOC = re.compile(r"<loc>\s*([^<]+?)\s*</loc>")
_DOC_URL = re.compile(r"/publication-dates/(\d{4}-\d{2}-\d{2})/patents/(EP\d+\w+)/document\.html$")


def week_sitemap_urls(index_xml: str | bytes) -> list[tuple[str, str]]:
    """`[(day, url), …]` from the sitemap index, in the order the server lists them.

    Each weekly entry looks like `sitemap.2026-12-09.xml.gz`. The day is pulled out here so a caller can pick a
    recent window without parsing the filename again.
    """
    text = index_xml.decode("utf-8", "replace") if isinstance(index_xml, bytes) else index_xml
    out: list[tuple[str, str]] = []
    for loc in _SITEMAP_LOC.findall(text):
        m = re.search(r"sitemap\.(\d{4}-\d{2}-\d{2})\.xml\.gz$", loc)
        if m:
            out.append((m.group(1), loc))
    return out


def publication_refs(week_xml: bytes) -> list[tuple[str, str]]:
    """`[(day, ident), …]` from one weekly sitemap.

    The sitemap lists each publication **twice** (a `.pdf` and a `.html` loc) and never a `.xml` loc, so the
    identifier is extracted from the `.html` entry and the caller assembles `document.xml` from it.

    Measured 2026-12-09: 9,626 locs → 4,813 distinct publications.  Counting locs would double every number.
    """
    raw = gzip.decompress(week_xml) if week_xml[:2] == b"\x1f\x8b" else week_xml
    text = raw.decode("utf-8", "replace")
    seen: set[str] = set()
    out: list[tuple[str, str]] = []
    for loc in _SITEMAP_LOC.findall(text):
        m = _DOC_URL.search(loc)
        if not m:
            continue
        day, ident = m.group(1), m.group(2)
        if ident in seen:
            continue
        seen.add(ident)
        out.append((day, ident))
    return out


@dataclass
class EpoPublication:
    """One EP publication, as fields. No XML, no PDF — the licence allows derived records only."""

    ident: str
    kind: str
    country: str
    doc_number: str
    publication_date: str | None = None
    title: str | None = None
    applicants: list[str] = field(default_factory=list)
    inventors: list[str] = field(default_factory=list)
    ipc: list[str] = field(default_factory=list)
    abstract: str | None = None
    first_paragraph: str | None = None
    claim_count: int = 0
    figure_count: int = 0
    citation_count: int = 0
    in_force: bool = False

    @property
    def is_medtech(self) -> bool:
        """True only for device classes. A pharmaceutical use (`A61P`) is deliberately not a device."""
        if any(code.startswith(NOT_DEVICE_IPC_PREFIXES) for code in self.ipc):
            # A patent can carry both (a device plus a compound claim). Only count it as a device when a device
            # class is actually present.
            return any(code.startswith(MEDTECH_IPC_PREFIXES) for code in self.ipc)
        return any(code.startswith(MEDTECH_IPC_PREFIXES) for code in self.ipc)

    def to_dict(self) -> dict[str, Any]:
        return {
            "ident": self.ident,
            "kind": self.kind,
            "country": self.country,
            "doc_number": self.doc_number,
            "publication_date": self.publication_date,
            "title": self.title,
            "applicants": self.applicants,
            "inventors": self.inventors,
            "ipc": self.ipc,
            "abstract": self.abstract,
            "first_paragraph": self.first_paragraph,
            "claim_count": self.claim_count,
            "figure_count": self.figure_count,
            "citation_count": self.citation_count,
            "is_medtech": self.is_medtech,
            "source": SOURCE_ID,
            "licence": LICENCE_STATUS,
        }


def _text_of(elem: ET.Element | None) -> str | None:
    if elem is None:
        return None
    text = " ".join("".join(elem.itertext()).split())
    return text or None


def _local(elem: ET.Element) -> str:
    return _NS.sub("", elem.tag)


def _b_children(root: ET.Element, code: str) -> list[ET.Element]:
    """Direct children named `<B…>` with the given INID code, anywhere in the tree.

    EPO wraps them in section elements (`<B500>`, `<B700>`) whose nesting differs between document versions, so
    the code is matched by tag rather than by path.
    """
    out: list[ET.Element] = []
    for elem in root.iter():
        if _local(elem) == code:
            out.append(elem)
    return out


def _title_from_b540(root: ET.Element) -> str | None:
    """`<B540>` holds paired `<B541>lang</B541><B542>title</B542>` children — pick English, else the first.

    Measured 2026-12-10 on `EP4850564NWA1`:

        <B540><B541>de</B541><B542>HAARBEHANDLUNGSGERÄT</B542>
              <B541>en</B541><B542>A HAIR TREATMENT APPARATUS</B542>
              <B541>fr</B541>…

    Taking the first `<B542>` would give the German title to an English-language reader.
    """
    for b540 in _b_children(root, "B540"):
        pairs: list[tuple[str, str]] = []
        lang: str | None = None
        for child in list(b540):
            tag = _local(child)
            text = _text_of(child)
            if tag == "B541" and text:
                lang = text.strip().lower()
            elif tag == "B542" and text:
                pairs.append((lang or "", text.strip()))
        for code, value in pairs:
            if code.startswith("en"):
                return value
        if pairs:
            return pairs[0][1]
    return None


def _parties(root: ET.Element) -> tuple[list[str], list[str]]:
    """`(applicants, inventors)` from INID B710/B730 and B720.

    **Which code holds the applicant depends on the kind**, and getting it backwards attributes a patent to its
    inventor:

        A1 (application)  <B710> applicant        <B720> inventor     no B730
        B1 (grant)        <B730> proprietor       <B720> inventor     no B710

    Measured 2026-12-10: `EP4850564NWA1` has B710 = 「Koninklijke Philips N.V.」, while `EP4410786NWB1` has no
    B710 at all and B730 = 「Chengdu Shibeikang Biomedical Technology Co., Ltd.」. A parser that only looked at
    `<snm>` anywhere returned 「ZENG, Yanqun」 — the inventor — as the applicant for both.
    """
    applicants: list[str] = []
    inventors: list[str] = []
    for code, bucket in (("B710", applicants), ("B730", applicants), ("B720", inventors)):
        for part in _b_children(root, code):
            for child in part.iter():
                if _local(child) == "snm":
                    name = _text_of(child)
                    if name and name not in bucket:
                        bucket.append(name)
    return applicants, inventors


def _ipc_codes(root: ET.Element) -> list[str]:
    """IPC classes from `<classification-ipcr>` / `<classification-ipc>`.

    Measured 2026-12-10: the element is **`classification-ipcr`** (with the trailing `r`) in current documents;
    older ones use `classification-ipc`. Both are read, and the padding that follows the code in the text
    (`C07D 401/12 20060101AFI20260625BHEP`) is dropped at the first space.
    """
    codes: list[str] = []
    for elem in root.iter():
        tag = _local(elem)
        if tag not in ("classification-ipc", "classification-ipcr"):
            continue
        for child in elem.iter():
            if _local(child) != "text":
                continue
            text = _text_of(child)
            if not text:
                continue
            code = text.split()[0]
            if code and code not in codes:
                codes.append(code)
    return codes


def parse_document(xml: bytes | str, *, ident: str = "") -> EpoPublication | None:
    """Parse one `document.xml`.

    Returns None when the payload is not an `ep-patent-document` — a truncated or error page must not be reported
    as a patent with empty fields.

    The element names below are the ones that actually carry the data, measured 2026-12-10 against
    `EP4595857NWB1` (B1), `EP4850564NWA1` (A1) and `EP4410786NWB1` (B1). The obvious guesses — `<invention-title>`,
    `<classification-ipc>` without the `r`, and `<snm>` anywhere — are all wrong on at least one document.
    """
    try:
        root = ET.fromstring(xml)
    except ET.ParseError:
        return None
    if _local(root) != "ep-patent-document":
        return None

    attrs = root.attrib
    pub = EpoPublication(
        ident=ident or attrs.get("id") or "",
        kind=str(attrs.get("kind") or ""),
        country=str(attrs.get("country") or ""),
        doc_number=str(attrs.get("doc-number") or ""),
        publication_date=_iso_date(attrs.get("date-publ")),
    )

    pub.title = _title_from_b540(root)
    pub.applicants, pub.inventors = _parties(root)
    pub.ipc = _ipc_codes(root)

    for elem in root.iter():
        tag = _local(elem)
        if tag == "abstract":
            pub.abstract = pub.abstract or _text_of(elem)
        elif tag == "claim":
            pub.claim_count += 1
        elif tag == "figure":
            pub.figure_count += 1
        elif tag == "patcit":
            pub.citation_count += 1

    for elem in root.iter():
        if _local(elem) == "p" and elem.attrib.get("id") == "p0001":
            pub.first_paragraph = _text_of(elem)
            break

    # B140 carries the publication date inside SDOBI when the root attribute is absent.
    if not pub.publication_date:
        for b140 in _b_children(root, "B140"):
            for child in b140.iter():
                if _local(child) == "date":
                    pub.publication_date = _iso_date(_text_of(child))
                    break
            if pub.publication_date:
                break
    return pub


def _iso_date(value: object) -> str | None:
    """`20261209` → `2026-12-09`. Anything else is returned as-is or dropped, never guessed."""
    text = str(value or "").strip()
    if len(text) == 8 and text.isdigit():
        try:
            return date(int(text[:4]), int(text[4:6]), int(text[6:8])).isoformat()
        except ValueError:
            return None
    if re.fullmatch(r"\d{4}-\d{2}-\d{2}", text):
        return text
    return None


def document_url(day: str, ident: str) -> str:
    return f"{DOC_BASE.format(day=day, ident=ident)}/document.xml"


def medtech_only(rows: Iterable[EpoPublication]) -> list[EpoPublication]:
    return [row for row in rows if row.is_medtech]
