"""One device, its whole public life.

Why this module exists
----------------------
Everything below is already in this repository and none of it was readable in one place:

* 5,258,159 UDI records, each with a labeler DUNS and a model number;
* 40,731 510(k) Summary documents with their sections extracted;
* 24,452 MAUDE failure rows keyed by product code and model;
* NIH awards whose organisation DUNS joins the same spine.

An engineer asking "what is this device, what was it cleared on, what does the filing say it
does, and has it failed" currently has to query four stores and join them by hand. This module
is that join, expressed once.

Design rules it keeps
---------------------
**Every gap names its cause.** A missing section is not the same as a section that does not
exist, and a clearance with no document is not the same as one whose document we failed to
read. Each absence carries a reason from a fixed vocabulary, because "empty" without a cause is
the single most misleading thing an intelligence product can show.

**Attribution is labelled.** A model-exact failure count and a brand-family count are different
claims. They are never added together and never presented as one number.

**No network.** This is a local view over local stores. Fetching belongs to the crawler; a view
that silently made requests would be unreproducible.
"""

from __future__ import annotations

import sqlite3
import time

import json
import re
from dataclasses import dataclass, field
from pathlib import Path
from typing import Any, Iterable, Mapping, Sequence

#: Why a piece of the picture is absent. A reader can act on these; "no data" they cannot.
GAP_DOCUMENT_NOT_PUBLISHED = "document_not_published_by_fda"
GAP_DOCUMENT_UNREADABLE = "document_present_but_unreadable"
GAP_SECTION_ABSENT = "section_absent_from_document"
#: Round 609. The document has text; the headings were not found. Kept separate from GAP_SECTION_ABSENT because
#: that one is a claim about the manufacturer and this one is a claim about our own splitter. Measured
#: 2026-12-10: 4,737 sidecars (11.1% of the corpus) have no sections, and two thirds of them carry more than
#: 5,000 characters of real text.
GAP_SECTIONS_NOT_SPLIT = "sections_present_but_not_split"
#: Round 627. **The text layer came out as binary noise, so no heading pattern will ever match it.**
#:
#: Measured 2026-12-10 across the 818 summaries that survived the +29 decode but still yielded no sections:
#:
#:     370  still noise after decoding   (raw text is `ä¾ Öî¼7¬Ûê\x90y…` — the PDF stream, not the font)
#:     362  same class, caught by the length filter
#:      53  a real summary whose headings are not in our patterns   <- the only group regex can help
#:      27  an administrative-change letter, which has no sections  <- returning empty is correct
#:       6  too short to be a summary
#:
#: So 732 of 818 are not 「卡在我们的分段器」 at all: the text was never readable. Saying the splitter failed
#: sends a reader (and a future maintainer) looking for heading patterns that could not possibly work.
GAP_TEXT_UNREADABLE = "text_layer_is_not_readable"
#: Round 632. **Some FDA filings are PDF *Portfolios* — a container of attachments, not a document.**
#:
#: Measured 2026-12-10: of the 78 sidecars with `has_text_layer: false`, **76 hold the same 90 characters**:
#:
#:     For the best experience, open this PDF portfolio in
#:     Acrobat X or Adobe Reader X, or later.
#:
#: `pdftoppm` renders exactly that one page, so OCR returns the sentence and nothing else — the actual 510(k)
#: summary is a *different PDF inside the container*. Telling those readers 「正文读出来是二进制噪声，是 PDF 的
#: 文本流没解开」 names a cause that is not theirs: nothing failed to decode, the content is one level down.
GAP_DOCUMENT_IS_A_PORTFOLIO = "document_is_a_portfolio"
#: The Portfolio notice is a fixed sentence; matching it is more reliable than guessing from the length alone.
_PORTFOLIO_HINT = "pdf portfolio"
#: Below this many characters a "text" document is the Portfolio notice rather than content.
_PORTFOLIO_MAX_CHARS = 200
#: Below this share of letters the text is binary noise rather than prose.
_UNREADABLE_LETTER_SHARE = 0.45
GAP_NOT_IN_INDEX = "device_not_in_udi_register"
GAP_NO_FAILURE_INDEX = "product_code_not_swept"
GAP_NO_PRODUCT_CODE = "device_has_no_product_code"
GAP_NO_FAILURE_MATCH = "no_failure_in_swept_window"
GAP_PATENT_CREDENTIAL = "patent_source_needs_credential"
GAP_NO_PATENT_SOURCE = "patent_bulk_tables_absent"
GAP_NO_PATENT_MATCH = "no_patent_for_this_assignee"
GAP_PATENT_NOT_FETCHED = "patent_assignee_not_fetched"
GAP_NO_TRIAL_SOURCE = "trials_table_absent"
GAP_NO_TRIAL_MATCH = "no_trial_for_this_sponsor"
GAP_NO_PAPER_SOURCE = "paper_index_absent"
GAP_NO_PAPER_MATCH = "no_paper_mentions_this_device"
GAP_NO_PAPER_GENERIC = "only_generic_words_in_this_name"

_SECTION_ORDER = (
    "indications", "intended_use", "device_description", "submission_identity",
    "applicant_identity", "device_names", "regulatory_info", "measurand", "test_type",
    "substantial_equivalence", "predicate_comparison", "performance_data", "bench_testing",
    "biocompatibility", "sterilization", "animal_testing", "clinical_data",
    "risks_mitigation", "conclusion",
)


@dataclass
class DeviceRef:
    """One registered device that matched the query."""

    device_key: str
    di: str | None
    brand_name: str | None
    version_or_model: str | None
    catalog_number: str | None
    company_name: str | None
    labeler_duns: str | None
    product_codes: list[str]
    gmdn_name: str | None
    publish_date: str | None
    matched_by: str

    def to_dict(self) -> dict[str, Any]:
        return {
            "device_key": self.device_key, "di": self.di, "brand_name": self.brand_name,
            "version_or_model": self.version_or_model, "catalog_number": self.catalog_number,
            "company_name": self.company_name, "labeler_duns": self.labeler_duns,
            "product_codes": self.product_codes, "gmdn_name": self.gmdn_name,
            "publish_date": self.publish_date, "matched_by": self.matched_by,
        }


@dataclass
class DocumentSummary:
    """What the stored 510(k) Summary says, or why it says nothing."""

    submission_number: str
    status: str | None = None
    text_source: str | None = None
    text_chars: int = 0
    sections: dict[str, str] = field(default_factory=dict)
    gap: str | None = None
    #: Round 611. The clearance's decision date, from the downloaded index — the sidecar has no date of any kind.
    #: None means the index does not know this number, which is different from 「approved without a date」.
    decision_date: str | None = None
    #: FDA's own device_name for this number. Used only when the letter head could not be read.
    index_device_name: str | None = None
    index_applicant: str | None = None
    #: Round 652. FDA's decision code, from the same index — `SESE` substantially equivalent, `SN` substantially
    #: **not** equivalent, and eight rarer forms. Measured 2026-12-10 over the 129,462 rows: SESE 126,486,
    #: SN 991, SESK 499, DENG 495, SESU 434, SEKD 252, ST 226, SESD 34, SESP 30, PT 14.
    #:
    #: This is the machine-readable answer to 「FDA 依据什么证据批准」, which §1 otherwise answers only by
    #: quoting the summary's prose. A `SN` is the most useful row on the page for a competitor study: it says
    #: this route was tried and refused.
    decision_code: str | None = None
    #: Receipt date, so a reader can see how long the review took. 100% populated in the same index.
    date_received: str | None = None
    #: Round 626. The text after the FDA cover letter arrived through a broken font and was recovered by
    #: `pdf_shift`. **The recovery is not lossless**: letters, spaces and punctuation come back, digits do not —
    #: they used a different font whose mapping is lost, not shifted. A page showing this text must say so, or a
    #: reader will take `L4W5P6` printed as `LW` for a typo by the manufacturer.
    text_was_shifted: bool = False

    def to_dict(self, *, section_chars: int = 1200) -> dict[str, Any]:
        return {
            "submission_number": self.submission_number,
            "status": self.status,
            "text_source": self.text_source,
            "text_chars": self.text_chars,
            "sections": {
                key: value[:section_chars] for key, value in self.sections.items()
            },
            "gap": self.gap,
            "decision_date": self.decision_date,
            "index_device_name": self.index_device_name,
            "index_applicant": self.index_applicant,
            "decision_code": self.decision_code,
            "date_received": self.date_received,
        }


@dataclass
class FailureHistory:
    """Failure counts for one device, with the strength of the claim spelled out."""

    method: str = "none"                     # model_exact | brand_exact | unavailable | none
    # None means the index could not be read - different from 0, which means it was read and held nothing.
    events: int | None = 0
    by_type: dict[str, int] = field(default_factory=dict)
    matched_on: str | None = None
    gap: str | None = None
    # Round 69: what the product codes hold, whoever filed them. A brand-string miss is not evidence of absence, and the
    # page needs both numbers to say so. None = not computed.
    code_scope: dict[str, Any] | None = None

    def to_dict(self) -> dict[str, Any]:
        return {"method": self.method, "events": self.events, "by_type": self.by_type,
                "matched_on": self.matched_on, "gap": self.gap, "code_scope": self.code_scope}


@dataclass
class PatentHistory:
    """What the patent sources say about this device's owner.

    ``available=False`` means the tables were never imported - a different fact from "the
    assignee holds no patents", and the two must not render the same.

    Round 617. **There are two sources and they answer two different questions, so there is a field for each.**

    Before this, `patent_history` returned the US bulk-table answer the moment it found one and never ran the
    European query at all. Measured 2026-12-10: `Alcon Inc.` had 1 European device publication in the ledger and
    `/device?query=Alcon` showed only 「来源：专利数据库按受让人匹配」 — the European figure existed and no reader
    could reach it. 「在美国注册表里有几件授权」and「在欧洲公布了哪些技术」are both true at once; a priority
    ordering silently discarded one of them.
    """

    available: bool = False
    organization: str | None = None
    patents: int = 0
    recent: list[dict[str, Any]] = field(default_factory=list)
    method: str = "none"
    gap: str | None = None
    #: Round 664. How many records the patent source returns for this **search name**, and how many the
    #: harvester has actually taken. Both come from `patent_query_total`, which `/ops` has been reading since
    #: it existed. Measured 2026-12-10: `Boston Scientific reported=125,037 fetched=10` — the 「9 件」 on a
    #: device page is ten fetched rows out of 125,037, and 「this company holds few patents」 and 「we took a
    #: small sample」 are opposite conclusions about a competitor.
    #:
    #: **`reported` is a name-match count, not a portfolio size.** It counts what the source returns for this
    #: search string; subsidiaries, spelling variants and unrelated companies sharing the name all land in it.
    #: Any page printing it must say so, or it becomes one more number about the wrong subject.
    reported: int | None = None
    fetched: int | None = None
    #: The European Publication Server answer, kept separate rather than merged into `patents`. A count that
    #: mixes granted US patents with European applications is a number about nothing.
    european: "PatentHistory | None" = None
    #: Round 618. EPO applicants whose name **starts with the same word** as this company's, on whose
    #: relationship to it we have no evidence. Reported, never merged: measured 2026-12-10, UDI calls the
    #: company `Boston Scientific Corporation` while the EPO prints `Boston Scientific Scimed, Inc.`; calling
    #: those one entity is an inference, and omitting them is a claim we cannot support.
    near_misses: list[str] = field(default_factory=list)

    def to_dict(self) -> dict[str, Any]:
        return {"available": self.available, "organization": self.organization,
                "patents": self.patents, "recent": self.recent[:5],
                "method": self.method, "gap": self.gap,
                "european": self.european.to_dict() if self.european else None,
                "near_misses": self.near_misses[:8]}


@dataclass
class TrialHistory:
    """Trials run by this device's company: work in progress rather than a claim made after it."""

    available: bool = False
    sponsor: str | None = None
    trials: int = 0
    recent: list[dict[str, Any]] = field(default_factory=list)
    method: str = "none"
    gap: str | None = None
    searched_names: int = 0
    #: Round 102: 集团级计数里，有多少条申报人写的就是本法人（own）、多少条是集团其它法人（group_other）。
    own: int = 0
    group_other: int = 0
    #: 第 286 轮：`group_other` 里有多少条来自医院/大学等机构，以及几个例子。
    #: 「集团其它法人」这个词对这批申报人不成立——它们是检索命中的别的申报人。
    other_academic: int = 0
    other_samples: list[str] = field(default_factory=list)
    academic_samples: list[str] = field(default_factory=list)
    #: 第 289 轮：`trials` 是**一个查询名**的数，而卡片写「集团级」——读者会以为那是全集团。
    #: 实测 `PITON™ TRI-ADAPTOR`：单键 1,678，名称族四键并集 1,682。
    group_keys: int = 0
    group_union: int = 0
    #: 表里真正用的查询键（`MEDTRONIC`），不是候选全名（`MEDTRONIC, INC.`）。
    query_key: str = ""
    unknown_sponsor: int = 0
    #: Round 103: 检索自报的总数大于已抓数量时，页面上的数是**上限截断后的**，必须写明。
    capped: bool = False
    reported: int | None = None
    #: Round 680. Trials under this sponsor query that carry a ClinicalTrials.gov indication, and those that
    #: do not. Measured 2026-12-10: 7,879 of 12,294 rows have one, and the 35 % without are complete by every
    #: other measure (90 % carry interventions, 99 % an enrolment, 88 % countries — the same profile as rows
    #: that do). So a blank is the trial's own omission, not a fetch we cut short, and the page must say which.
    condition_have: int = 0
    condition_blank: int = 0
    """How many company names the trial table was filled by - the denominator behind a "not searched" answer."""

    def to_dict(self) -> dict[str, Any]:
        return {"available": self.available, "sponsor": self.sponsor, "trials": self.trials,
                "recent": self.recent[:5], "method": self.method, "gap": self.gap,
                "own": self.own, "group_other": self.group_other,
        "other_academic": self.other_academic, "other_samples": list(self.other_samples),
        "academic_samples": list(self.academic_samples),
                  "group_keys": self.group_keys, "group_union": self.group_union,
          "query_key": self.query_key,
                "condition_have": self.condition_have, "condition_blank": self.condition_blank,
                "unknown_sponsor": self.unknown_sponsor,
                "capped": self.capped, "reported": self.reported}


@dataclass
class PaperHistory:
    """Papers whose harvested full text mentions this device's brand, model or company.

    A mention is not proof that the paper studies the device, so the count is reported as mentions
    and the sample carries ids and titles a reader can open. ``available=False`` means the index
    was never built, which is a different statement from "nothing was written about it".
    """

    available: bool = False
    papers: int = 0
    recent: list[dict[str, Any]] = field(default_factory=list)
    terms: list[str] = field(default_factory=list)
    level: str = "none"
    #: ENG-238：标题级直接研究（paper_device_link, match_level='title'）。
    #: 与 recent（全文提及）是两种主张，页面分开显示，不合并成「N 篇」。
    direct: list[dict[str, Any]] = field(default_factory=list)
    direct_level: str = "title"
    gap: str | None = None

    def to_dict(self) -> dict[str, Any]:
        return {"available": self.available, "papers": self.papers, "recent": self.recent[:5],
                "terms": self.terms[:8], "level": self.level, "direct": self.direct[:10], "direct_level": self.direct_level, "gap": self.gap}


@dataclass
class DeviceTimeline:
    query: str
    refs: list[DeviceRef] = field(default_factory=list)
    #: 第 345 轮。精确 K 号查询的**身份是批文**，不是它下面登记的某一台器械。
    #: 实测 2026-12-14：/device?q=K160176 把钉仓「Tri-Staple 2.0 / SIGRADXT / loading unit」
    #: 当成了平台，而 510(k) 正文写着 `Signia Stapler`。批文身份单独放这里，refs 保持
    #: 「登记器械」语义不变——试验、论文、Google 归属都按 refs 逐台取证据，混在一起会互相挤掉。
    clearance_identity: dict[str, Any] | None = None
    #: Unified flagship evidence resolution (docs/data/flagship/*.json); None when unavailable.
    flagship: dict[str, Any] | None = None
    clearances: dict[str, DocumentSummary] = field(default_factory=dict)
    failures: dict[str, FailureHistory] = field(default_factory=dict)
    patents: dict[str, PatentHistory] = field(default_factory=dict)
    trials: dict[str, TrialHistory] = field(default_factory=dict)
    papers: dict[str, PaperHistory] = field(default_factory=dict)
    specs: dict[str, dict[str, Any]] = field(default_factory=dict)
    #: Round 661. Question 7 — 「新材料/新结构/新算法/新工艺」 — quoted per clearance. Measured 2026-12-10:
    #: 11,379 of 45,929 summaries (24 %) contain a material term, so this question is not unreachable; the
    #: process terms are rarer (1,340, 2 %) and are kept apart for that reason.
    materials: dict[str, dict[str, Any]] = field(default_factory=dict)
    #: ENG-229：官方文件段落（Level A），按提交编号分组。
    #: 此前 official_documents() 定义有、测试有，但 build/render 从不调用——Level A 到不了页面。
    official: dict[str, list[dict[str, Any]]] = field(default_factory=dict)
    #: Product code -> FDA classification for this device, and the specialties those codes fall in.
    #: A dossier could describe clearances, failures, trials and papers without ever saying what kind
    #: of device it is looking at; this is that missing sentence.
    areas: dict[str, dict[str, str]] = field(default_factory=dict)
    #: The field this device is classified into, and what that field's papers talk about.
    field_specialty: str = ""
    field_topics: list[dict[str, Any]] = field(default_factory=list)
    #: "all" or "first:N" - which devices got their per-device sections computed. A page that reads
    #: only one device must not have paid for twenty-five, and a caller must not read an uncomputed
    #: section as an empty one.
    detail_scope: str = "all"
    gaps: list[str] = field(default_factory=list)

    def to_dict(self) -> dict[str, Any]:
        return {
            "query": self.query,
            "flagship": self.flagship,
            "devices": [ref.to_dict() for ref in self.refs],
            "clearances": {key: value.to_dict() for key, value in self.clearances.items()},
            "failures": {key: value.to_dict() for key, value in self.failures.items()},
            "patents": {key: value.to_dict() for key, value in self.patents.items()},
            "trials": {key: value.to_dict() for key, value in self.trials.items()},
            "papers": {key: value.to_dict() for key, value in self.papers.items()},
            "specs": self.specs,
            "materials": self.materials,
            "official": self.official,
            "areas": self.areas,
            "field_specialty": self.field_specialty,
            "field_topics": self.field_topics,
            "detail_scope": self.detail_scope,
            "gaps": self.gaps,
        }


# ------------------------------------------------------------------ resolution
#: How long a name-fragment scan may run before it is abandoned. Measured: the two contains-scans in
#: resolve() took 6.6 s on an English miss. A tenth of that is enough for the prefix hits a user
#: usually wants, and the page says when the search stopped early.
SCAN_BUDGET_SECONDS = 1.0


def _brand_fts(reference, text: str, limit: int) -> tuple[list[Mapping[str, Any]], bool, str | None]:
    """The same trick for `brand_name`, which has 339,101 distinct values over 5.2M rows.

    `brand_name LIKE '%x%'` is a scan of the whole column (~700 ms measured). The trigram index answers in single-digit milliseconds and, like
    the model index, its "nothing" is a reliable "nothing" for terms of three characters or more - so the scan can be skipped rather than
    repeated to prove the same absence.
    """
    term = str(text or "").strip()
    if len(term) < 3:
        return [], False, None
    # Round 665. **A longer name does not find a shorter registered brand.**
    #
    # Measured 2026-12-10 through the trigram index over `udi_device.brand_name` (5.2 M rows, 339,101 distinct):
    #
    #     WATCHMAN           → 3 rows   （WATCHMAN™ TruSeal™ Access System）
    #     WATCHMAN FLX       → 3 rows   （WATCHMAN FLX™）
    #     WATCHMAN FLX Pro   → 0 rows   ← the registry has no 「Pro」 form
    #     MICRA              → 3 rows   （Micra™ VR2 / Micra™ AV2）
    #     MICRA AV           → 0 rows   ← the registry writes 「Micra™ AV2」, not 「Micra AV」
    #     FREESTYLE LIBRE 3  → 3 rows
    #
    # FTS `MATCH` looks for the whole term, so dropping a word from the query is the only way to find an entry
    # whose registered name is shorter or differently suffixed. Each step removes the last word and requires at
    # least three characters, so `WATCHMAN FLX Pro` degrades to `WATCHMAN FLX` and then to `WATCHMAN`; the first
    # step that answers wins and the caller sees rows rather than 「nothing」. **The narrowing is not a guess about
    # the device** — it is the same prefix rule the brand search already uses everywhere else, applied to a query
    # that arrived with more words than the registry stores.
    attempts = [term]
    words = term.split()
    while len(words) > 1:
        words = words[:-1]
        shorter = " ".join(words)
        if len(shorter) >= 3:
            attempts.append(shorter)
    indexed_any = False
    for candidate in attempts:
        # Round 666. **After degrading, prefer the row that still contains the words we dropped.**
        #
        # Round 665 made `MICRA AV` return rows at all, by degrading to `MICRA` — but it returned the family's
        # first row (`Micra™ VR2`) for a query that said `AV`. Those are different devices with different
        # indications (rate-responsive pacing versus fixed-rate), so answering the wrong one is worse than
        # answering none: the page then shows a real UDI record for a device the reader did not ask about.
        #
        # The fix keeps the discarded words and, among the family rows, prefers those whose `brand_name` contains
        # them. `AV` appears in `Micra™ AV2` and not in `Micra™ VR2`, so the AV query lands on AV2. **This is not
        # an inference about the device** — it is a re-ranking of rows the registry already returned, using words
        # the reader typed.
        dropped = term[len(candidate):].strip().lower().split()
        try:
            duck = '"' + candidate.replace('"', '""') + '"'
            # Fetch a wider page than the caller asked for: the re-ranking needs candidates to choose between,
            # and `LIMIT 2` would only ever see the first two rows of a family that has several members.
            rows = reference.conn.execute(
                "SELECT d.* FROM udi_device d JOIN udi_brand_fts f ON f.rowid = d.rowid "
                "WHERE udi_brand_fts MATCH ? LIMIT ?", (duck, max(int(limit) * 8, 32))).fetchall()
        except Exception:  # noqa: BLE001 - no index available: the caller keeps its scan
            return [], False, None
        indexed_any = True
        if not rows:
            continue
        records = [dict(row) for row in rows]
        if dropped:
            preferred = [row for row in records
                         if all(word in str(row.get("brand_name") or "").lower() for word in dropped)]
            if preferred:
                return preferred[:int(limit)], True, candidate
        return records[:int(limit)], True, candidate
    return [], indexed_any, None


def _model_fts(reference, text: str, limit: int) -> list[Mapping[str, Any]]:
    """Substring model search through the trigram index, with the old scan as a fallback.

    Round 24. `version_or_model = ? COLLATE NOCASE` cannot use `idx_udi_model` and measured **~800 ms** as a scan of 5.2M rows; the substring
    path was the same. The index built this round (`udi_model_fts`, fts5 trigram, 5,258,131 rows, +200 MB) answers the same question in **2-5 ms**
    with identical counts (verified on DCTclock / INFINITY / Suprello). Two honest limits: a trigram needs **three characters**, so shorter input
    keeps the old scan; and the index is a snapshot, so a store built before the index (or a fixture) falls back to it as well rather than
    answering "nothing" - an absent index must never turn into a silent miss.
    """
    term = str(text or "").strip()
    if len(term) < 3:
        return [], False
    try:
        duck = '"' + term.replace('"', '""') + '"'
        rows = reference.conn.execute(
            "SELECT d.* FROM udi_device d JOIN udi_model_fts f ON f.rowid = d.rowid "
            "WHERE udi_model_fts MATCH ? LIMIT ?", (duck, int(limit))).fetchall()
    except Exception:  # noqa: BLE001 - no index, or an FTS query the tokenizer refuses: use the scan
        return [], False
    return [dict(row) for row in rows], True


def _ref_from_corpus(corpus_root: str | Path | None, k_number: str) -> DeviceRef | None:
    """A `DeviceRef` for a clearance we hold the summary of but the register does not list.

    Round 605. The register and the corpus answer different questions and only one of them was being asked.
    A row here means: we have the FDA's own summary for this K number, and we did **not** find it in the UDI
    register. Every field except the number itself therefore comes from the summary, and `matched_by` says so —
    a reader can tell which of the two sources produced the row.

    `device_key` is synthesised as `510k:<number>` because there is no UDI row to borrow a key from. That prefix
    is also what `build()` uses to recognise these refs when it collects submissions.
    """
    info = _corpus_identity(corpus_root, k_number)
    if info is None:
        return None
    entry = index_entry(corpus_root, k_number) or {}
    # #577: OCR applicant text can be a fragment (measured: "s Name and Address: Abbott Molecular , Inc.").
    # FDA's 510(k) index carries the applicant field; prefer it for the company identity/link when present.
    company_name = (str(entry.get("applicant") or "").strip()
                    or str(info.get("applicant") or "").strip() or None)
    brand_name = (str(info.get("device_name") or "").strip()
                  or str(entry.get("device_name") or "").strip() or None)
    product_code = (str(info.get("product_code") or "").strip()
                    or str(entry.get("product_code") or "").strip())
    product_codes = [part.strip() for part in re.split(r"[,;/]", product_code) if part.strip()]
    return DeviceRef(
        device_key=f"510k:{k_number}",
        di=None,
        brand_name=brand_name,
        version_or_model=None,
        catalog_number=None,
        company_name=company_name,
        labeler_duns=None,
        product_codes=product_codes,
        gmdn_name=None,
        publish_date=None,
        matched_by="cdrh_docs_summary",
    )


def _filter_query_tokens(refs: list[DeviceRef], text: str) -> list[DeviceRef]:
    """For multi-word letter queries, do not silently drop a word: every token must appear on the ref."""
    tokens = [t.lower() for t in re.findall(r"[A-Za-zÀ-ÿ0-9']+", text) if len(t) >= 2]
    if len(tokens) < 2:
        return refs
    kept: list[DeviceRef] = []
    for ref in refs:
        blob = " ".join(str(getattr(ref, name, "") or "") for name in (
            "brand_name", "company_name", "version_or_model", "catalog_number", "gmdn_name")).lower()
        if all(token in blob for token in tokens):
            kept.append(ref)
    return kept


def resolve(reference, query: str, *, limit: int = 25,
            corpus_root: str | Path | None = None) -> list[DeviceRef]:
    """Find devices by K number, DI, DUNS, model/catalog number, or company name.

    The match order is deliberate: an exact identifier first, then a model number, then a name.
    A name search that returns 4,000 devices is not an answer, so it is capped and the caller is
    told how many there were.
    """
    text = (query or "").strip()
    if not text:
        return []
    upper = text.upper()
    refs: list[DeviceRef] = []

    def add(rows: Iterable[Mapping[str, Any]], matched_by: str) -> None:
        for row in rows:
            refs.append(_to_ref(row, matched_by))

    # Round 151：**先问表里有没有这个批文号，再按前缀猜形状**。
    # 原来的条件只认 `K` 开头加数字，而 `udi_premarket.submission_number = 'BK040066'` 真实存在
    # （指向 `di:29120017573344`，该器械也在库里；全库 5,634 个批文号 100% 有器械关联、零悬空）。
    # `/device?query=BK040066` 于是走到文本分支、回「注册表里没有这个号码」——一句假话。
    # 前缀是形状猜测，表才是事实；这一次查表只有 20k 行的索引查找。
    # 第 345 轮（创始人指令 CONVERGENCE-001 §五.B）：精确 K 号的**身份是批文，器械是它下面的清单**。
    # 实测 2026-12-14，`/device?q=K160176` 标题是「Tri-Staple 2.0」（SIGRADXT，
    # GMDN `Surgical staple loading unit`——钉仓/耗材），而这份 510(k) 正文写着 `Signia Stapler`。
    #
    # 做法：refs 保持「登记器械」语义不变（试验、论文、Google 归属都按 refs 逐台取证据，
    # 把批文塞进 refs 会把这些证据挤掉——实测过，两条套件当场变红），
    # 批文身份另存到 `timeline.clearance_identity`，页面标题用它。
    _exact_k = bool(re.fullmatch(r"K\d{6}", upper))
    _corpus_first = _ref_from_corpus(corpus_root, upper) if _exact_k else None

    submission_exists = bool(_query(
        reference,
        "SELECT 1 FROM udi_premarket WHERE submission_number = ? LIMIT 1",
        (upper,)))
    if submission_exists:
        add(_rows_for_submission(reference, upper), "submission_number")
    elif upper.startswith("K") and upper[1:].isdigit():
        add(_rows_for_submission(reference, upper), "submission_number")
        # Round 605. **A clearance the register does not list is not a clearance we do not have.**
        #
        # Measured 2026-12-10: `udi_premarket` holds 5,624 K numbers (newest 「K994390」, i.e. 1999) while
        # `corpus510k` holds 39,727 parsed FDA summaries — 36,719 of them unreachable from this function. The page
        # answered 「没有找到」 for K260001 and K263860, both of which have their full clearance letter on disk.
        #
        # Only tried for a K-shaped identifier, and only after the register said nothing, so a register hit is
        # still answered by the register. `_ref_from_corpus` returns None when the corpus has no summary either,
        # which keeps the honest 「不在注册表里」 gap for numbers we genuinely lack.
        if not refs and _corpus_first is not None:
            refs.append(_corpus_first)
    elif upper.isdigit():
        if len(upper) >= 12:
            add(_query(reference, "SELECT * FROM udi_device WHERE di = ? LIMIT ?",
                       (text, limit)), "di")
        if not refs and len(upper) <= 10:
            add(_query(reference, "SELECT * FROM udi_device WHERE labeler_duns = ? LIMIT ?",
                       (text, limit)), "labeler_duns")
    if not refs:
        # Exact match first, because it uses idx_udi_model. The COLLATE NOCASE form cannot use a
        # BINARY index and measured 834 ms against 2 ms for the same row: a full scan of 5.2M rows
        # to answer a case difference. Case-insensitivity stays, as a fallback paid only when the
        # exact lookup found nothing.
        add(_query(reference,
                   "SELECT * FROM udi_device WHERE version_or_model = ? LIMIT ?",
                   (text, limit)), "version_or_model")
        add(_query(reference,
                   "SELECT * FROM udi_device WHERE catalog_number = ? LIMIT ?",
                   (text, limit)), "catalog_number")
    # Round 24: the substring path is the expensive one, and it is the one a scraper walks. Ask the trigram index first, for **any** text of
    # three characters or more - not only identifier-shaped input: `DCTclock` has no digit and used to skip this entirely, then pay ~800 ms
    # for a scan of 5,258,159 rows. If the index exists and answers "nothing", no substring of this column can match, so the scan below is
    # skipped rather than repeated to prove the same absence.
    # Round 644. **A letter-only query is a name, not a model number.**
    #
    # Measured 2026-12-10 on `/device?query=Micra`: the page resolved to `CARDINAL HEALTH` /
    # `SBA24MICRA` (a Cardinal Health 200 LLC product) instead of Medtronic's Micra pacemaker, and the papers
    # section then listed 「命中词：cardinal、cardinalhealth、sba24micra」 — the tokens were right for that device,
    # and it was the wrong device.
    #
    # The cause is this branch running before the brand search: `_model_fts` matched `SBA24MICRA` against the
    # query `Micra`, `refs` became non-empty, and every name path below is guarded by `if not refs:`. A model
    # number contains a digit; a brand name usually does not. So the model index is asked first only when the
    # query is identifier-shaped, exactly as the case-insensitive fallback below already does.
    model_fts_usable = False
    if not refs and any(ch.isdigit() for ch in text):
        fts_rows, model_fts_usable = _model_fts(reference, text, limit)
        if fts_rows:
            add(fts_rows, "version_or_model")
    # Identifier-shaped queries ("X1209255") get the case-insensitive model/catalog fallback before
    # the name paths: for those it is a plausible place to look. A letter-only query ("Clydesdale")
    # does not, because no model number is a brand name, and the fallback is the most expensive thing
    # in this function: `COLLATE NOCASE` cannot use idx_udi_model, so it scans 5.2M rows. Measured on
    # "Clydesdale": 705.7 ms for the model scan plus 864.4 ms for the catalog scan, every call, to
    # return nothing - 1.57 s of a 1.6 s resolve. For a letter-only query it now runs at the end,
    # only if nothing else matched, so recall is unchanged and the common case costs nothing.
    identifier_shaped = any(ch.isdigit() for ch in text)
    # Chinese input cannot match the register's text columns: GUDID names, models and catalog numbers
    # are ASCII. A Chinese query used to fall through to `brand_name LIKE '%…%'` and
    # `company_name LIKE '%…%'` plus the two COLLATE NOCASE scans - four full passes over 5.2M rows,
    # measured 20.7 s, to return nothing. The alias table resolves Chinese names to English above this
    # point, so anything still Chinese here is a miss; say so instead of scanning for it.
    cjk = any("\u4e00" <= ch <= "\u9fff" for ch in text)
    scan_truncated = False
    if not refs and identifier_shaped and not model_fts_usable:
        # The index already answered this column for any text of three characters or more; re-scanning it would only re-prove the absence.
        add(_query(reference,
                   "SELECT * FROM udi_device WHERE version_or_model = ? COLLATE NOCASE LIMIT ?",
                   (text, limit)), "version_or_model")
        add(_query(reference,
                   "SELECT * FROM udi_device WHERE catalog_number = ? COLLATE NOCASE LIMIT ?",
                   (text, limit)), "catalog_number")
    if not refs:
        # A name is resolved through the company table first, which is 12,537 rows and indexed,
        # then through the indexed labeler_duns. Measured: `company_name LIKE '%medtronic%'` on the
        # device table is a full scan of 5.2M rows and took a large part of the 24 s a company query
        # used to need. The like-scan stays as a fallback for a brand that is not a registered labeler.
        resolved_duns: list[str] = []
        try:
            for row in reference.conn.execute(
                    "SELECT labeler_duns FROM udi_company WHERE company_name LIKE ? "
                    "ORDER BY device_count DESC LIMIT 4", (f"%{text}%",)):
                if row and row[0]:
                    resolved_duns.append(str(row[0]))
        except Exception:  # noqa: BLE001 - a store without udi_company still uses the scan below
            resolved_duns = []
        for duns in resolved_duns:
            remaining = limit - len(refs)
            if remaining <= 0:
                break
            add(_query(reference, "SELECT * FROM udi_device WHERE labeler_duns = ? LIMIT ?",
                       (duns, remaining)), "company_name")
            if len(refs) >= limit:
                break
    if not refs:
        # Proving a negative was costing more than finding a positive. For an identifier that is not
        # in the register (K211411: a clearance whose device was never listed), the chain fell
        # through to `brand_name LIKE '%K211411%'` and `company_name LIKE '%K211411%'` - two full
        # scans of 5.2M rows, 3.3 s, to return nothing. A leading wildcard cannot use an index, so
        # the only fix is not to ask.
        #
        # The rule: an identifier-shaped query (contains a digit) has already been tried against
        # every indexed identifier column above; if none matched, a substring scan of names will not
        # find it either. A name-shaped query (letters only, e.g. "Clydesdale") still gets the scan,
        # because a brand may be registered under a company whose name contains it.
        if any(ch.isdigit() for ch in text):
            pass
        else:
            # A brand name is nearly always typed from its beginning, and a prefix rides
            # idx_udi_brand. Measured on "Clydesdale": the two contains-scans below cost 12.9 s and
            # were the whole of a 10 s page; the prefix ranges answer in 0.1 ms. The contains scan
            # stays for the case the prefix misses ("Star" inside "Galaxy Star"), which is rare and
            # is the only shape that still pays for a full scan.
            bounds = _prefix_bounds(text)
            if bounds:
                # Round 668. **A prefix hit is not an exact hit, and the column now says which.**
                #
                # _prefix_bounds builds a half-open range (>= x AND < y) — a real prefix test, not a
                # narrowing, so the previous round's worry was wrong. But 「注册表里有一个名字以你输入的字符串
                # 开头」 and 「注册表里有这个名字」 are still two different facts: MICRA VR lands on Micra™ VR2
                # by prefix, and a reader who is deciding whether the register knows 「MICRA VR」 deserves to see
                # that it only knows a longer name beginning with it.
                add(_query(reference,
                           "SELECT * FROM udi_device WHERE brand_name >= ? AND brand_name < ? "
                           "LIMIT ?", (bounds[0], bounds[1], limit)), "brand_name_prefix")
                add(_query(reference,
                           "SELECT * FROM udi_device WHERE company_name >= ? AND company_name < ? "
                           "LIMIT ?", (bounds[0], bounds[1], limit)), "company_name_prefix")
            if not refs and not cjk:
                # Round 25: the device table holds **four** company spellings that `udi_company` does not (measured: 12,392 distinct against
                # 12,537 rows, and the four are alternate spellings of labelers already there). The old code found them with a
                # `company_name LIKE '%x%'` scan of 5.26 M rows - about 700 ms per miss - to buy 1,391 devices. Resolving the spelling through
                # a four-row table costs microseconds and is exactly as complete, which is why the scan can go.
                try:
                    for row in reference.conn.execute(
                            "SELECT labeler_duns FROM company_spelling WHERE company_name = ? OR company_name LIKE ? LIMIT 4",
                            (text, f"%{text}%")):
                        add(_query(reference, "SELECT * FROM udi_device WHERE labeler_duns = ? LIMIT ?",
                                   (row[0], limit)), "company_name")
                        if len(refs) >= limit:
                            break
                except Exception:  # noqa: BLE001 - a store without the table keeps the old behaviour below
                    pass
            brand_usable = False
            if not refs and not cjk:
                # Round 24: the trigram index answers the brand column in single-digit milliseconds, so ask it before spending the scan budget.
                brand_rows, brand_usable, brand_used = _brand_fts(reference, text, limit)
                if brand_rows:
                    # Round 667. Tell the page **which string actually matched**. A degraded query
                    # (`MICRA AV` → `MICRA`, then re-ranked back to `Micra™ AV2`) becomes identical to a direct
                    # hit once the ref is built, and the difference matters to a reader: one means the registry
                    # knows this name, the other means we narrowed a family using the words they typed.
                    add(brand_rows,
                        f"brand_name:{brand_used}"
                        if brand_used and brand_used.lower() != text.lower() else "brand_name")
            if not refs and not cjk and not brand_usable:
                # Round 25: when the index has already answered this column for a term of three characters or more, its "nothing" is a
                # reliable "nothing" - scanning 5.26 M rows to re-prove the same absence cost 2.9 s on `Zzznotarealbrand` (measured in a script,
                # where nothing else competes).
                # A contains-scan cannot use an index. Measured: an English query that matches nothing
                # (zzzznotarealbrand) spent 6.6 s in these two statements. They are now given a budget
                # and abandoned when it runs out, and the page says the search was cut short instead of
                # pretending the name is absent.
                # Round 152：**预算扫描用自己的一条连接。**
                # 原来它在 `reference.conn` 上装 progress handler，而那条连接是 web 进程共享的：
                # 一个请求装上 handler 后，**另一个线程的短查询**也会被同一个 deadline 判死，
                # `_query` 把异常吞成 `[]`，于是 DI / K 号查询间歇性回"没找到"——而同一个函数在进程内跑是对的。
                # 这是第 21–23 轮三次不同症状背后的同一个根因。
                _scan_deadline = time.monotonic() + SCAN_BUDGET_SECONDS
                _scan_conn = None
                try:
                    _scan_conn = sqlite3.connect(f"file:{reference.path}?mode=ro", uri=True, timeout=5)
                    _scan_conn.row_factory = sqlite3.Row
                    _scan_conn.set_progress_handler(
                        lambda: 1 if time.monotonic() > _scan_deadline else 0, 10_000)
                    # Round 25: the `company_name LIKE` scan is gone. Its only unique contribution was four spellings, now resolved by
                    # `company_spelling` above; keeping it would re-buy those 1,391 devices at ~700 ms per query. The brand scan stays - it is
                    # the fallback for a brand that is not a registered labeler, and the trigram index answers it when the term is long enough.
                    add(_query(_ScanHandle(_scan_conn) if _scan_conn is not None else reference,
                               "SELECT * FROM udi_device WHERE brand_name LIKE ? LIMIT ?",
                               (f"%{text}%", limit)), "brand_name")
                except Exception:  # noqa: BLE001 - an aborted scan is a stated gap, not a crash
                    scan_truncated = True
                finally:
                    # 私有连接用完即关：共享连接上从此不再安装任何 progress handler。
                    if _scan_conn is not None:
                        try:
                            _scan_conn.close()
                        except Exception:  # noqa: BLE001
                            pass

    if not refs and not cjk:
        # Last resort for a letter-only query: a model or catalog number written in a different case
        # from the stored one. It is the same two lookups described above, paid only when nothing else
        # matched; they now use expression indexes, so this is 0.1 ms rather than two full scans.
        add(_query(reference,
                   "SELECT * FROM udi_device WHERE version_or_model = ? COLLATE NOCASE LIMIT ?",
                   (text, limit)), "version_or_model")
        add(_query(reference,
                   "SELECT * FROM udi_device WHERE catalog_number = ? COLLATE NOCASE LIMIT ?",
                   (text, limit)), "catalog_number")

    seen: set[str] = set()
    unique: list[DeviceRef] = []
    for ref in refs:
        if ref.device_key in seen:
            continue
        seen.add(ref.device_key)
        unique.append(ref)
    result = _filter_query_tokens(unique[:limit], text)
    # Round 153：**让解析器自己说出为什么没匹配上**。
    # 实测：`BK040066` 与一个 DI 在 web 进程里 0 结果、缺口是纯净的 `device_not_in_udi_register`，
    # 而同一句 SQL 在新连接里分别返回 1 行。三次部署都没能靠推理定论，于是留一条低频诊断：
    # 只对"看起来像标识符、且一行都没查到"的输入记一行，写到 RADAR_DIR 下，最多 200 行。
    if not result and len(text) >= 6 and text.replace(":", "").isalnum():
        try:
            import os as _os

            _dir = _os.environ.get("MEDRADAR_RADAR_DIR") or "/srv/medradar/data/radar"
            _path = Path(_dir) / ".device_lookup.log"
            # 第 156 轮：把**路径与文件存在性**也记下来。在此之前日志只有异常字符串，
            # 而我们已经逐个排除了 churn、CWD 被删、权限、磁盘、内存/OOM、fd 耗尽、文件被替换——
            # 剩下的只有"进程内部认为自己打不开某个具体路径"，那就必须把那个路径记出来。
            import os as _os2

            _path_hint = getattr(reference, "path", None)
            _line = (f"{time.strftime('%Y-%m-%dT%H:%M:%S')}\t{text}\t"
                     f"submission_exists={submission_exists}\t"
                     f"path={_path_hint}\texists={_os2.path.exists(str(_path_hint)) if _path_hint else None}\t"
                     f"errors={_LAST_QUERY_ERRORS[-2:]}\n")
            with _path.open("a", encoding="utf-8") as handle:
                handle.write(_line)
            if _path.stat().st_size > 60_000:
                _keep = _path.read_text(encoding="utf-8").splitlines()[-200:]
                _path.write_text("\n".join(_keep) + "\n", encoding="utf-8")
        except Exception:  # noqa: BLE001 - 诊断失败不能影响解析
            pass
    # 一条查询如果**一行都没查到、而且查询本身报过错**，那不是"注册表里没有"，是"我们查不了"。
    # 把原因挂上去，让页面说"说不了"，而不是接着下一句关于覆盖面的断言（第 149 轮的实测故障）。
    if not result and _LAST_QUERY_ERRORS:
        try:
            result.lookup_error = _LAST_QUERY_ERRORS[-1]
        except AttributeError:
            pass
        _LAST_QUERY_ERRORS.clear()
    # The caller needs to know the search was cut short, and a list cannot carry that, so the answer
    # carries it as an attribute rather than in a second return value that every caller would ignore.
    try:
        result.scan_truncated = scan_truncated
    except AttributeError:
        pass
    return result


def _prefix_bounds(text: str) -> tuple[str, str] | None:
    """The half-open range that means "begins with text", or None when it cannot be expressed.

    SQLite does not use an index for `LIKE 'Clydesdale%'` here - measured 697 ms as a full scan of
    5.2M rows against 0.1 ms for the equivalent range on idx_udi_brand. A range is also exact:
    incrementing the last character gives precisely the strings that start with the prefix.
    """
    if not text:
        return None
    last = text[-1]
    if ord(last) >= 0x10FFFF:
        return None
    return text, text[:-1] + chr(ord(last) + 1)


class _ScanHandle:
    """把一条**私有连接**包装成 `_query` 能用的形状（它只需要 `.conn`）。

    存在的理由是一次真实竞态：预算扫描把 progress handler 装在 web 进程共享的连接上，
    另一个线程的短查询被同一个 deadline 判死后，`_query` 把异常吞成 `[]`——查询失败变成了"没有"。
    """

    __slots__ = ("conn",)

    def __init__(self, conn) -> None:  # noqa: ANN001 - sqlite3.Connection
        self.conn = conn


#: 最近一次 `_query` 的失败原因。**吞掉异常等于把"查不了"说成"没有"**——
#: 第 149 轮实测：DI 与 K 号都在库里（各 1 行），`/device?query=<DI>` 却回「注册表里没有这个号码」，
#: 那是一句关于覆盖面的假声明。这里仍然返回 `[]`（很多调用点依赖它），但把原因留下来供上层判断。
_LAST_QUERY_ERRORS: list[str] = []

#: 观察到 `unable to open database file` 之后的降级窗口（秒）。存在理由：页面还有一层 120 秒的响应缓存，
#: CANTOPEN 窗口里渲染出来的那张「没有找到」会被缓存并服务两分钟——**一次失败被放大成两分钟的假事实**。
#: 命中这里时，页面走"不缓存"的路，每个请求重新渲染，窗口一过自然恢复。
_DEGRADED_UNTIL = 0.0
_DEGRADED_SECONDS = 60.0


def recently_degraded() -> bool:
    """这段时间内 store 打不开过：调用方应跳过缓存，而不是把一次失败存两分钟。"""
    return time.monotonic() < _DEGRADED_UNTIL


#: `unable to open database file` 触发的重连次数。这是 `reference.py` 里记着的一次未定性生产故障
#: （第 45 轮：20:59:40 起每个需要**新连接**的页面都报这个错，持续四分钟，重启才清；schema、权限、fd、磁盘都正常）。
#: 它当时只加了"重试一次"。五次部署都在追它的一个症状，所以这里也把它当成**可重试的瞬态**，
#: 而不是把它变成一句"注册表里没有这个号码"。
_OPEN_RETRIES = 0


def _query(reference, sql: str, args: Sequence[Any]) -> list[dict[str, Any]]:
    global _OPEN_RETRIES
    try:
        return [dict(row) for row in reference.conn.execute(sql, args)]
    except sqlite3.OperationalError as error:
        if "unable to open database file" in str(error):
            # 丢掉缓存的连接再试——重连是唯一被证明有效的恢复手段（重启能清，说明问题在连接不在数据）。
            # 第 155 轮实测：这个窗口是**秒级**的。同一分钟里 `db_watch.log` 记录到库的 mtime 在 16:30:33 变化，
            # 而两次 CANTOPEN 落在 16:30:45 / 16:30:56（inode 全程不变 789943，不是文件被替换）。
            # 一次重试撑不过秒级抖动，所以给一个有上限的退避：3 次、合计约 1.5 秒。
            # 第 155 轮进一步实测：CANTOPEN 与 `intel/pipeline.py all` 的写入阶段相关——
            # 该进程在跑时（PID 1342497，库 mtime 16:54:04），同一时刻 medradar 用户用 CLI 打开这个库只需 0.0 秒，
            # 而 web 进程连续多分钟打不开。所以这是"写入期间的窗口"，不是权限或磁盘问题。
            attempts = 0
            for delay in (0.15, 0.4, 0.9):
                attempts += 1
                _OPEN_RETRIES += 1
                time.sleep(delay)
                try:
                    reference._conn = None  # noqa: SLF001 - 本模块与 store 的既有约定
                    return [dict(row) for row in reference.conn.execute(sql, args)]
                except sqlite3.OperationalError as retry_error:  # noqa: PERF203
                    if "unable to open database file" not in str(retry_error):
                        _LAST_QUERY_ERRORS.append(f"retry {type(retry_error).__name__}: {retry_error}")
                        return []
                    last = retry_error
                except Exception as retry_error:  # noqa: BLE001
                    _LAST_QUERY_ERRORS.append(f"retry {type(retry_error).__name__}: {retry_error}")
                    return []
            # 记录**这一次调用**重试了几次。第一版写的是全局累计值，日志于是出现
            # 「gave up after 348 retries」——而这一次只试了 3 次。一个数在对错的题目上。
            global _DEGRADED_UNTIL
            _DEGRADED_UNTIL = time.monotonic() + _DEGRADED_SECONDS
            _LAST_QUERY_ERRORS.append(f"gave up after {attempts} retries: {last}")
            return []
        _LAST_QUERY_ERRORS.append(f"{type(error).__name__}: {error}")
        return []
    except Exception as error:  # noqa: BLE001 - a slim store may lack an optional column
        _LAST_QUERY_ERRORS.append(f"{type(error).__name__}: {error}")
        return []


def _rows_for_submission(reference, k_number: str) -> list[dict[str, Any]]:
    return _query(
        reference,
        """
        SELECT d.* FROM udi_premarket p JOIN udi_device d ON d.device_key = p.device_key
        WHERE p.submission_number = ? LIMIT 100
        """,
        (k_number,),
    )


def _to_ref(row: Mapping[str, Any], matched_by: str) -> DeviceRef:
    codes = row.get("product_codes")
    if isinstance(codes, str):
        try:
            codes = json.loads(codes)
        except ValueError:
            codes = []
    return DeviceRef(
        device_key=str(row.get("device_key") or ""),
        di=row.get("di"), brand_name=row.get("brand_name"),
        version_or_model=row.get("version_or_model"),
        catalog_number=row.get("catalog_number"),
        company_name=row.get("company_name"), labeler_duns=row.get("labeler_duns"),
        product_codes=[str(code) for code in (codes or [])],
        gmdn_name=row.get("gmdn_name"), publish_date=row.get("publish_date"),
        matched_by=matched_by,
    )


# ------------------------------------------------------------------ documents
def _sidecar(corpus_root: str | Path | None, k_number: str) -> dict[str, Any] | None:
    if not corpus_root:
        return None
    path = Path(corpus_root) / f"510k_summary_{k_number}.json"
    if not path.exists():
        return None
    try:
        return json.loads(path.read_text(encoding="utf-8"))
    except (OSError, ValueError):
        return None


#: Round 605. device_key for a clearance known only from the corpus. The prefix is the marker uild()
#: uses to tell those refs apart from register rows, so it is defined once and read in both places.
_CORPUS_KEY_PREFIX = "510k:"

#: Values must stay on one line and stop at the next field label.
#:
#: Round 606c. **Two real files put text in the name's place, and the boundary alone cannot tell.**
#:
#: Measured 2026-12-10 on the freshly backfilled corpus:
#:
#:     K263850  「Re: K263850 Trade/Device Name:」 then a newline, then
#:              「product submissions. The general controls provisions of the Act include …」
#:     K263887  「Re: K263887 Trade/Device Name: CORIOGRAPH Pre -」 then the same paragraph
#:
#: The PDF text layer emitted the boilerplate before the name, so `Trade/Device Name:` is followed by either
#: nothing on its line or a fragment. The previous boundary ended with `\s*$`, which let the capture run into the
#: next line; one page then showed a paragraph of statute as the product name. `[^\n]` keeps every value on its
#: own line, and `_name_is_plausible` rejects a fragment that is obviously not a device name — a wrong name is
#: worse than no name, because the reader has no way to tell it is wrong.
_IDENTITY_BOUNDARY = (
    r"(?=\s+(?:Trade/Device Name|Device Trade Name|Regulation Number|Regulation Name|"
    r"Regulatory Class|Product Code|Dated|Received|Applicant|Re)\s*:|$)"
)

_IDENTITY_VALUE = r"([^\n]+?)"

#: A device name is short, and never contains these. Measured against the boilerplate that leaked in.
_IMPLAUSIBLE_NAME = re.compile(
    r"\b(?:provisions|requirements|regulations|manufacturing|adulteration|misbranding|"
    r"submissions?|notification|enactment|amendments|controls)\b",
    re.I,
)


def _name_is_plausible(value: str | None) -> bool:
    """Whether a captured value could be a device name at all.

    15 characters is a floor, not a rule: measured device names in this corpus run 6 (「Mint ACE Pump」 is 13)
    to 60 characters, and the leaking boilerplate was a 200-character sentence. The vocabulary check is the
    sharper of the two — none of those words ever appears in a trade name.
    """
    if not value:
        return False
    text = value.strip()
    if len(text) < 4 or len(text) > 120:
        return False
    return not _IMPLAUSIBLE_NAME.search(text)


_CORPUS_IDENTITY = (
    re.compile(r"Trade/Device Name:\s*" + _IDENTITY_VALUE + _IDENTITY_BOUNDARY, re.M | re.I),
    re.compile(r"Device Trade Name:\s*" + _IDENTITY_VALUE + _IDENTITY_BOUNDARY, re.M | re.I),
    re.compile(r"Product Code:\s*" + _IDENTITY_VALUE + _IDENTITY_BOUNDARY, re.M | re.I),
    re.compile(r"Regulation Number:\s*" + _IDENTITY_VALUE + _IDENTITY_BOUNDARY, re.M | re.I),
    re.compile(r"Regulatory Class:\s*" + _IDENTITY_VALUE + _IDENTITY_BOUNDARY, re.M | re.I),
    re.compile(r"Applicant:\s*" + _IDENTITY_VALUE + _IDENTITY_BOUNDARY, re.M | re.I),
    re.compile(r"^Re:\s*(K\d{6})\s*$", re.M | re.I),
)

#: How a summary names the company that filed it, for documents whose splitter found no `applicant_identity`
#: section. Round 650. The parsed section is preferred; these are the fallback.
_CORPUS_APPLICANT = (
    re.compile(r"^\s*Applicant:\s*" + _IDENTITY_VALUE + _IDENTITY_BOUNDARY, re.M | re.I),
    re.compile(r"^\s*Submitter:\s*" + _IDENTITY_VALUE + _IDENTITY_BOUNDARY, re.M | re.I),
    re.compile(r"^\s*Applicant Name:\s*" + _IDENTITY_VALUE + _IDENTITY_BOUNDARY, re.M | re.I),
)


def _corpus_identity(corpus_root: str | Path | None, k_number: str) -> dict[str, Any] | None:
    """What a stored 510(k) summary says about its own identity, or None.

    Round 605. **The corpus was 39,727 summaries and `resolve()` never looked at it.**

    Measured 2026-12-10 on production:

        /srv/medradar/intel/corpus510k   39,727 K numbers, 1.4 GB, 99.3% of texts over 2 KB
        udi_premarket (what resolve() reads)  5,624 K numbers, newest 「K994390」 — 1999
        intersection                     3,008
        has a summary but the page cannot find it   36,719

    `build()` already passed `corpus_root` down — to `summarise_document()`, which is only reached for a clearance
    the *register* already knows about. `resolve()` ran before that and only ever asked `udi_premarket`. So 91% of
    the documents we had already downloaded and parsed were unreachable by the query a reader actually types:
    `/device?query=K260001` answered 「没有找到」 while a 37,831-character FDA clearance letter for K260001 sat on
    disk.

    This reads only the first few kilobytes — the identity block at the top of the letter — because the rest is
    already covered by `summarise_document()`.
    """
    if not corpus_root:
        return None
    root = Path(corpus_root)
    sidecar = _sidecar(root, k_number)
    if sidecar is None:
        return None
    status = str(sidecar.get("status") or "")
    if status == "not_published":
        return None

    info: dict[str, Any] = {
        "identifier": k_number,
        "status": status,
        "text_chars": int(sidecar.get("text_chars") or 0),
        "has_sections": bool(sidecar.get("sections")),
        "url": sidecar.get("url"),
    }
    text_path = root / f"510k_summary_{k_number}.txt"
    try:
        with text_path.open(encoding="utf-8", errors="replace") as handle:
            head = "".join(handle.readline() for _ in range(60))
    except OSError:
        return info

    # Round 650. **The page said 「厂商未知」 while the summary's first line held the company.**
    #
    # Measured 2026-12-10 on `/device?query=K133006`: the header read `K133006` / `厂商未知`, and
    # `applicant_identity` in the same sidecar read
    #
    #     G.N.S neoLaser Ltd.
    #     Ha'Eshel St. 7, 38900, Caesarea ISRAEL, P0 Box 3203
    #     Contact: Gil Shapira, CEO
    #
    # `_ref_from_corpus` builds the DeviceRef from this dict with `company_name=info.get("applicant")`, but this
    # function never set `applicant` — the key did not exist, so the lookup was `None` for every corpus-only
    # clearance. A reader evaluating a competitor could not see who makes it.
    #
    # Taken from the parsed `applicant_identity` section rather than by scanning `head`: the section is the
    # parser's answer to exactly this question, it is already in memory (the sidecar was read above), and the
    # first line of it is the applicant name by construction. `head` is the fallback for documents whose splitter
    # found no sections.
    applicant = None
    _sections = sidecar.get("sections") or {}
    _identity = str(_sections.get("applicant_identity") or "").strip()
    if _identity:
        _first = next((ln.strip() for ln in _identity.splitlines() if ln.strip()), "")
        if _first and _name_is_plausible(_first):
            applicant = _first[:120]
    if applicant is None and head:
        # No sections: the same label-driven shapes used for the device name, but anchored on the company
        # wording a summary uses above its address block.
        for pattern in _CORPUS_APPLICANT:
            if match := pattern.search(head):
                candidate = match.group(1).strip()
                if _name_is_plausible(candidate):
                    applicant = candidate[:120]
                    break
    info["applicant"] = applicant

    name = None
    for pattern in _CORPUS_IDENTITY[:2]:
        if match := pattern.search(head):
            candidate = match.group(1).strip()
            if _name_is_plausible(candidate):
                name = candidate[:120]
                break
    if name is None:
        # 第 344 轮。**第四种形状：FDA「Indications for Use」表格里，`Device Name` 独占一行，
        # 名字在下一行**（没有冒号，所以 `Trade/Device Name:` 那条匹配不到）。
        # 实测 K212301（Sonicision 7）：
        #     Device Name
        #     Sonicisionm 7 Curved Jaw Cordless Ultrasonic Dissector; SonicisionM 7 Reusable Ultrasonic Generator
        # 页面上原来只显示编号 K212301——一个精确监管号只能回答「这是哪台器械」，不能回答编号本身。
        _lines = [ln.strip() for ln in head.splitlines()]
        for _i, _line in enumerate(_lines):
            if _line.rstrip(":").strip().lower() != "device name":
                continue
            # **只看紧跟标签的那一行**，并在 `;` 处截断：这一行可能是
            # `Sonicisionm 7 Curved Jaw …; SonicisionM 7 Reusable Ultrasonic Generator; and … Reusable`
            # 而换行后的第二行是 `Battery`。第一版扫两行，把 `Battery` 当成了器械名（实测）。
            _first = _lines[_i + 1] if _i + 1 < len(_lines) else ""
            _first = _first.split(";")[0].strip()
            if _first and _name_is_plausible(_first) and not _first.rstrip().endswith(":"):
                name = _first[:120]
            break
    if name is None:
        # Round 607. **A third shape: the name sits alone on the line after 「Re: K…」.**
        #
        # Measured 2026-12-10 on `510k_summary_K243979.txt`:
        #
        #     Re: K243979
        #     Aptiva APS IgA Reagent
        #
        # There is no 「Trade/Device Name:」 label anywhere in that letter, so every label-driven pattern misses and
        # the page fell back to the bare number. The line after 「Re:」 is the name — but so is a paragraph of
        # statute in the files that leaked boilerplate (K263850), which is why `_name_is_plausible` runs here too
        # and why the candidate must be a single line of ordinary length.
        lines = [ln.strip() for ln in head.splitlines()]
        for index, line in enumerate(lines):
            if not re.match(r"^Re:\s*K\d{6}\s*$", line, re.I):
                continue
            # Exactly one candidate: the line immediately after 「Re:」. Widening this to two lines let the
            # fallback skip the rejected statute line and pick up 「Product Code: XYZ」 as the device name —
            # a field label with no forbidden word in it, so the plausibility check could not catch it.
            if index + 1 < len(lines):
                candidate = lines[index + 1]
                if _name_is_plausible(candidate) and not candidate.lower().startswith(("dear", "re:")):
                    name = candidate[:120]
            break
    if name:
        info["device_name"] = name
    if match := _CORPUS_IDENTITY[2].search(head):
        info["product_code"] = match.group(1).strip()[:24]
    if match := _CORPUS_IDENTITY[3].search(head):
        info["regulation_number"] = match.group(1).strip()[:40]
    if match := _CORPUS_IDENTITY[4].search(head):
        info["device_class"] = match.group(1).strip()[:20]
    if match := _CORPUS_IDENTITY[5].search(head):
        info["applicant"] = match.group(1).strip()[:120]
    else:
        # No 「Applicant:」 line in a 510(k) summary — the addressee block is the applicant, and the first line
        # after the letter's date is the recipient's name. Measured on `510k_summary_K260001.txt`:
        #
        #     U.S. Food & Drug Administration / 10903 New Hampshire Avenue / ... / Silver Spring, MD 20993
        #     September 11, 2026          <- the date
        #     Beta Bionics, Inc.          <- the applicant
        #     Douglas Ferguson            <- a person
        #     11 Hughes / Irvine, California 92618
        #     Re: K260001
        #
        # A previous version walked backwards from 「Re:」 and took the nearest line that was not a date or a
        # street number, which is `Irvine, California 92618`. The date is the reliable anchor; the applicant is
        # the line after it.
        lines = [ln.strip() for ln in head.splitlines()]
        for index, line in enumerate(lines):
            if not re.match(r"^[A-Z][a-z]+ \d{1,2},? \d{4}$", line):
                continue
            for candidate in lines[index + 1:index + 3]:
                if candidate and not re.match(r"^\d", candidate) and "@" not in candidate:
                    info["applicant"] = candidate[:120]
                    break
            break
    return info


#: Round 611. The downloaded 510(k) index: `k_number -> {decision_date, device_name, applicant, …}`.
#:
#: Measured 2026-12-10: `/srv/medradar/intel/510k_index.json` holds **129,462** clearances (every one the API
#: declares for 1990-2026), 29.6 MB, refreshed in 152 requests / 185 seconds by `tools/fetch_510k_index.py`.
#:
#: It answers two things the corpus cannot. First, the **decision date** — the sidecars carry no date at all, so
#: `/device` used to say 「批文确实没有日期可放」 and the nightly report could not group by approval year. Second,
#: a **fallback device name** for the filings whose letter head our regex cannot read (the European template, the
#: Caesar-shifted font, the image-only scan). The name in the letter still wins when it parses, because that is
#: what the manufacturer wrote; the index is FDA's database field and is used only when ours is absent.
_INDEX_FILENAME = "510k_index.json"
_index_cache: dict[str, Any] | None = None
_index_loaded_from: str | None = None


def _load_index(corpus_root: str | Path | None) -> dict[str, Any]:
    """The index next to the corpus, read once per process.

    Cached by path so a redeploy (a new release directory, same corpus) does not re-read 29 MB on every request.
    Returns an empty dict when the file is absent — every caller treats a miss as 「the index has nothing to say」,
    never as 「this clearance has no date」.
    """
    global _index_cache, _index_loaded_from
    if not corpus_root:
        return {}
    path = Path(corpus_root).parent / _INDEX_FILENAME
    key = str(path)
    if _index_cache is not None and _index_loaded_from == key:
        return _index_cache
    try:
        payload = json.loads(path.read_text(encoding="utf-8"))
        records = payload.get("records") or {}
        _index_cache = records if isinstance(records, dict) else {}
    except (OSError, ValueError):
        _index_cache = {}
    _index_loaded_from = key
    return _index_cache


def index_entry(corpus_root: str | Path | None, k_number: str) -> dict[str, Any] | None:
    """One clearance's row from the downloaded index, or None."""
    entry = _load_index(corpus_root).get(str(k_number).strip().upper())
    return entry if isinstance(entry, dict) else None


def summarise_document(corpus_root: str | Path | None, k_number: str) -> DocumentSummary:
    """The sections for one clearance, or the reason there are none.

    Round 611: every return now carries the index row (decision date, FDA device name and applicant) because a
    reader who is told 「this summary was not split」 still wants to know when it was approved and what it was
    called. Those three facts come from 510k_index.json, not from the sidecar.
    """
    entry = index_entry(corpus_root, k_number) or {}
    extra = {
        "decision_date": entry.get("decision_date"),
        "index_device_name": entry.get("device_name"),
        "index_applicant": entry.get("applicant"),
        "decision_code": entry.get("decision_code"),
        "date_received": entry.get("date_received"),
    }
    payload = _sidecar(corpus_root, k_number)
    if payload is None:
        return DocumentSummary(k_number, gap=GAP_DOCUMENT_NOT_PUBLISHED, **extra)
    status = str(payload.get("status") or "")
    if status == "not_published":
        return DocumentSummary(k_number, status=status, gap=GAP_DOCUMENT_NOT_PUBLISHED, **extra)
    if status != "text":
        return DocumentSummary(k_number, status=status,
                               gap=GAP_DOCUMENT_UNREADABLE, **extra)
    sections = {str(key): str(value) for key, value in (payload.get("sections") or {}).items()}
    # Round 631. **A stored `sections: {}` may be an answer, not an absence.**
    #
    # Measured 2026-12-10: 298 sidecars held an empty answer about text the current patterns split into 2–7
    # sections without decoding anything (`K101057` → 7, including a 1,748-character predicate comparison).
    # The patterns had grown after those files were written; a stored answer does not update itself, and
    # nothing said a backfill was due.
    #
    # So when the answer is empty and the recorded parser version is older than this one, recompute here.
    # Cost is one regex pass over text we are about to read anyway; the alternative is a number that stays
    # wrong until a human remembers.
    # Round 633. **A non-empty answer can be just as stale as an empty one.**
    #
    # Measured 2026-12-10 on `K183524`: version 2 could not see `B. Device Name:`, so the whole 3,808-character
    # summary landed in one `applicant_identity` block; version 3 splits the same text into seven sections. The
    # earlier `if not sections:` guard meant the recompute never ran for that file — the fix reached the code and
    # never reached the page.
    _stored_version = int(payload.get("sections_parser_version") or 0)
    from .documents import SECTION_PARSER_VERSION

    if _stored_version < SECTION_PARSER_VERSION and status == "text":
        from .documents import split_sections
        from .pdf_shift import decode_document

        try:
            root = Path(corpus_root) if corpus_root else None
            if root is not None:
                raw = (root / f"510k_summary_{k_number}.txt").read_text(
                    encoding="utf-8", errors="replace")
                recovered, _decoded = decode_document(raw)
                refreshed = split_sections(recovered)
                if refreshed:
                    sections = refreshed
        except OSError:
            pass
    if not sections:
        text_chars = int(payload.get("text_chars") or 0)
        # Round 609. **「原文就没有」was being said about files that plainly have the text.**
        #
        # Measured 2026-12-10 on `/device?query=K101791`, a 20,077-character clearance letter:
        #
        #     没有数据，原因：这份文件里没有这一章节——不是我们没提取，是原文就没有
        #     section_absent_from_document
        #
        # The letter exists, was downloaded, and yields twenty thousand characters. What failed is
        # `split_sections()`: that particular filing is a French manufacturer's summary on a European template
        # (「2 Device name :」, 「3 Predicate devices」) and none of the nineteen heading patterns match. Telling the
        # reader the source has no such section is a claim about the manufacturer that we cannot support, and it
        # is the one thing the founder's rules forbid outright: 查不到不许说成不存在.
        #
        # Split into two facts that are both true:
        #   text_chars == 0  -> there really is no text (an image-only PDF we could not read)  -> GAP_SECTION_ABSENT
        #   text_chars >  0  -> we have the text and could not find the headings               -> GAP_SECTIONS_NOT_SPLIT
        if text_chars <= 0:
            return DocumentSummary(
                k_number, status=status, text_source=payload.get("text_source"),
                text_chars=0, gap=GAP_SECTION_ABSENT, **extra,
            )
        # Round 627. **「有正文」is not the same as 「正文可读」.**
        #
        # Measured 2026-12-10: of the 818 summaries that produced no sections, 732 hold binary noise — the raw
        # text of K102000 is ä¾ Öî¼7¬Ûê\x90y…, which is an undecoded PDF stream, not prose with unusual
        # headings. Telling that reader 「卡在我们的分段器」 names the wrong cause and sends the next maintainer
        # to look for heading patterns that cannot help. Only 53 of the 818 are a real summary with headings we
        # do not recognise.
        letter_share = 0.0
        try:
            root = Path(corpus_root) if corpus_root else None
            if root is None:
                letter_share = 1.0
            else:
                sample = (root / f"510k_summary_{k_number}.txt").read_text(
                    encoding="utf-8", errors="replace")[:4000]
                # **ASCII letters, not `isalpha()`.** The noise in these files is full of Latin-1 letters
                # (ä, ¾, Ö), so a Unicode-aware count reads binary garbage as prose: measured on
                # K102000 the isalpha share is high enough to pass, while the ASCII share is not.
                ascii_letters = sum(1 for ch in sample if ch.isascii() and ch.isalpha())
                letter_share = (ascii_letters / len(sample)) if sample else 1.0
        except OSError:
            # An unreadable file is not evidence that the text is noise; fall through to the splitter gap.
            letter_share = 1.0
        # No lower bound: a share of **zero** is the worst case, not an excluded one. `ä¾Öî¼` repeated has no
        # ASCII letters at all, and an earlier `0 < share` guard let exactly that through.
        # Round 632. The Portfolio notice is not noise and not an unrecognised heading — it is a container we
        # never opened. Checking it first keeps the three causes from being reported as each other.
        try:
            _folio = (Path(corpus_root) / f"510k_summary_{k_number}.txt").read_text(
                encoding="utf-8", errors="replace") if corpus_root else ""
        except OSError:
            _folio = ""
        if len(_folio) <= _PORTFOLIO_MAX_CHARS and _PORTFOLIO_HINT in _folio.lower():
            return DocumentSummary(
                k_number, status=status, text_source=payload.get("text_source"),
                text_chars=text_chars, gap=GAP_DOCUMENT_IS_A_PORTFOLIO, **extra,
            )
        if letter_share < _UNREADABLE_LETTER_SHARE:
            return DocumentSummary(
                k_number, status=status, text_source=payload.get("text_source"),
                text_chars=text_chars, gap=GAP_TEXT_UNREADABLE, **extra,
            )
        # 110 OCR summaries now keep a readable .txt but no heading matched (see OCR fallback).
        # Show the recovered reading as one labelled section instead of a dead-end gap.
        if str(payload.get("text_source") or "") == "ocr":
            try:
                root = Path(corpus_root) if corpus_root else None
                ocr_text = (root / f"510k_summary_{k_number}.txt").read_text(
                    encoding="utf-8", errors="replace") if root else ""
            except OSError:
                ocr_text = ""
            if ocr_text.strip():
                return DocumentSummary(
                    k_number, status=status, text_source="ocr", text_chars=text_chars,
                    sections={"ocr_full_text": ocr_text}, **extra,
                )
        return DocumentSummary(
            k_number, status=status, text_source=payload.get("text_source"),
            text_chars=text_chars, gap=GAP_SECTIONS_NOT_SPLIT, **extra,
        )
    return DocumentSummary(
        k_number, status=status, text_source=payload.get("text_source"),
        text_chars=int(payload.get("text_chars") or 0), sections=sections,
        # Round 626. The flag travels with the stored summary so the page can say the digits are missing.
        text_was_shifted=bool(payload.get("text_was_shifted")), **extra,
    )


# ------------------------------------------------------------------- failures
def official_documents(reference, submission_id: str, *,
                       limit: int = 12) -> list[dict[str, Any]]:
    """某个提交编号（K/P/DEN）的**官方文件段落**，带证据等级。

    这是指令 §6 的 Level A 通路在器械视图里的入口：文件 → 段落 → 原文片段 → 等级 + 依据。
    与 `failure_history` / `patent_history` / `trial_history` 同一形状：**没有数据就返回空列表**，
    不抛异常、不编造占位内容。

    注意：`DeviceRef` 目前只有 UDI 侧标识（device_key / di），不带 FDA 提交编号；
    调用方必须显式给出 `submission_id`。把 UDI 产品关联到提交编号是下一步的实体工作，
    这里不做猜测性匹配——猜错会把别人的段落挂到这款产品上。
    """
    identifier = str(submission_id or "").strip().upper()
    if not identifier:
        return []
    # 路径解析**不在** try 里：句柄给不出库路径是调用方的错，必须让它看到。
    path = _reference_path(reference)
    try:
        from medradar.radar import fda_documents
        connection = fda_documents.connect(path)
    except Exception:
        return []
    try:
        rows = fda_documents.trace(connection, identifier)
    except Exception:
        return []
    finally:
        connection.close()
    return [row for row in rows if row.get("section_name")][:int(limit)]


def _reference_path(reference) -> str:
    """从 reference 句柄里取底层数据库路径——取不到就抛，让调用方看到真实原因。

    ENG-243 实测：生产的 `UdiReference` **没有** `path`/`db_path` 属性（它把路径留在 `__init__`
    的局部里，只暴露 `conn`），于是 `_title_paper_links()`/`official_documents()` 每次都静默返回空——
    页面上「官方文件段落 0 · 标题级直接研究 0」，看起来像「没有数据」，其实是**读不到库**。
    所以这里补第三条路：向连接问自己的文件名（`PRAGMA database_list`）。
    """
    for attribute in ("path", "db_path", "filename"):
        value = getattr(reference, attribute, None)
        if isinstance(value, str) and value:
            return value
        uri = getattr(value, "uri", None)
        if isinstance(uri, str) and uri:
            return uri
    connection = getattr(reference, "conn", None)
    if connection is not None:
        try:
            for row in connection.execute("PRAGMA database_list"):
                # (seq, name, file)：name='main' 的那条是主库
                if len(row) >= 3 and str(row[1]) == "main" and row[2]:
                    return str(row[2])
        except Exception:
            pass
    raise RuntimeError("reference 句柄没有可用的数据库路径")


def failure_history(reference, ref: DeviceRef) -> FailureHistory:
    """Model-exact first, then the brand family, and say which one answered."""
    from .failure_index import failures_for_brand, failures_for_model

    for candidate in (ref.version_or_model, ref.catalog_number):
        if not candidate:
            continue
        result = failures_for_model(reference, candidate, product_codes=ref.product_codes or None)
        if result.get("method") == "unavailable":
            # Measured 2026-11-29: this path raised and took /device down with it. Now it says so.
            return FailureHistory(method="unavailable", events=None,
                                  gap="failure_index_unreadable")
        if result["events"]:
            return FailureHistory(method="model_exact", events=result["events"],
                                  by_type=result["by_type"], matched_on=str(candidate))
    if not ref.product_codes:
        # "This device has no product code" is not "we have not swept this product code". The first
        # is a property of the register row; the second is our own backlog. Reported as one thing,
        # the reader cannot tell whether waiting would fix it.
        return FailureHistory(gap=GAP_NO_PRODUCT_CODE)
    from .code_census import swept_codes

    swept = swept_codes(reference)
    if not swept.intersection(ref.product_codes or []):
        return FailureHistory(gap=GAP_NO_FAILURE_INDEX)
    brand = failures_for_brand(reference, ref.brand_name or "",
                               product_codes=ref.product_codes or None)
    if brand["events"]:
        return FailureHistory(method="brand_exact", events=brand["events"],
                              by_type=brand["by_type"], matched_on=ref.brand_name)
    from .failure_index import events_for_codes

    scope = events_for_codes(reference, ref.product_codes or [])
    return FailureHistory(gap=GAP_NO_FAILURE_MATCH, code_scope=scope)


# ---------------------------------------------------------------------- patents
def patent_history(reference, ref: DeviceRef, *, limit: int = 5,
                   ledger_path: str | Path | None = None) -> PatentHistory:
    """Patents held by this device's company, from the bulk tables if they were imported.

    The company name is tried first, then the brand, because a large group files under the
    subsidiary that makes the device and the disambiguated assignee is usually that subsidiary.

    Round 616. **Two patent sources now, and the European one has no bulk table at all.**

    `bulk_patent` (991 rows, title only) says nothing for most companies, and the previous code
    returned `patent_assignee_not_fetched` —「我们没抓过」— which is a statement about us, not about the
    company. Since round 615 the EPO Publication Server writes real device patents into the ledger
    (`source='epo_publication_server'`, 20 active at the time of writing, each with applicant, IPC,
    claim count and figure count), so that is consulted when the bulk table yields nothing.
    """
    from .patents_bulk import patents_for_assignee, tables_present

    # Round 617. The two sources are now both consulted and both reported. The US table no longer short-circuits
    # the European query: 「几件美国授权」and「哪些欧洲公开」are answers to different questions.
    european = patent_history_european(ref, limit=limit, ledger_path=ledger_path)

    searched_for_any = 0
    if tables_present(reference):
        for candidate in (ref.company_name, ref.brand_name):
            if not candidate:
                continue
            result = patents_for_assignee(reference, candidate, limit=limit)
            if result["patents"]:
                return PatentHistory(available=True, organization=str(candidate),
                                     patents=int(result["patents"]), recent=result["recent"],
                                     method=str(result["method"]), european=european,
                                     reported=result.get("reported"), fetched=result.get("fetched"))
            searched_for_any += int(result.get("searched_for") or 0)

    if european is not None:
        # Nothing in the US table, something at the EPO: the European answer is the whole answer, and its own
        # `method` says where it came from so the page labels it correctly.
        return european

    if not tables_present(reference):
        return PatentHistory(available=False, gap=GAP_NO_PATENT_SOURCE)
    # The table has rows but no applicant row for this company. If we did search for the name and
    # the documents name somebody else as applicant, that is a finding. If we never searched, it is
    # our backlog - 263 patents over 92 assignees is a sample of the register, and "absent from our
    # table" must not read as "this company holds no patents".
    gap = GAP_NO_PATENT_MATCH if searched_for_any else GAP_PATENT_NOT_FETCHED
    return PatentHistory(available=True, gap=gap)


#: How many applicants the EPO query will try per device. A group files under subsidiaries, so the company
#: name and the brand both get a turn; more than this would turn a page render into a table scan.
_EPO_APPLICANT_ATTEMPTS = 3


def patent_history_european(ref: DeviceRef, *, limit: int = 5,
                            ledger_path: str | Path | None = None) -> PatentHistory | None:
    """Device patents this company published at the EPO, from the ledger. None when there is nothing to say.

    Round 616. Why this is a separate function rather than a branch inside `patent_history`: the two sources
    answer different questions and must stay distinguishable in the UI. `bulk_patent` is a US registry sample
    keyed by assignee string; this is the European Publication Server keyed by the applicant **as printed on
    the publication**. A reader who sees 「欧洲 N 件」 needs to know it came from publications, not grants of
    a US patent, and `method` carries that.

    The ledger stores `source_record_id` as `{patent_id}:{owner}`, so the applicant is matched by suffix. A
    LIKE with a leading wildcard cannot use an index, which is why the attempt count is capped and why this
    runs only after the bulk table has already failed to answer.

    Returns None — not an empty history — when the ledger cannot be read or holds no EPO rows at all. The
    caller then falls back to whatever the bulk tables said, so an unreadable ledger degrades to the old
    behaviour instead of claiming the company holds no patents.
    """
    import sqlite3

    candidates = [str(c) for c in (ref.company_name, ref.brand_name) if c]
    if not candidates:
        return None
    if ledger_path is None:
        try:
            from .paths import radar_paths

            # `.ledger` not `.ledger_path`: round 616 tripped on that name and the broad except below turned
            # an AttributeError into "this source has nothing to say", so every company returned None while
            # the ledger plainly held their patents. A wrong attribute name must not read as 「没有数据」.
            ledger_path = radar_paths().ledger
        except Exception:  # noqa: BLE001 - a missing path module is a deployment fact, not a device fact
            return None
    try:
        connection = sqlite3.connect(f"file:{ledger_path}?mode=ro", uri=True, timeout=5)
    except sqlite3.Error:
        return None
    try:
        total = connection.execute(
            "SELECT COUNT(*) FROM observation WHERE source = 'epo_publication_server'"
        ).fetchone()[0]
        if not total:
            return None
        for candidate in candidates[:_EPO_APPLICANT_ATTEMPTS]:
            rows = connection.execute(
                """SELECT official_identifier, title, event_at
                   FROM observation
                   WHERE source = 'epo_publication_server'
                     AND observation_status = 'ACTIVE'
                     AND source_record_id LIKE ?
                   ORDER BY event_at DESC LIMIT ?""",
                (f"%:{candidate}", limit),
            ).fetchall()
            if not rows:
                continue
            count = connection.execute(
                """SELECT COUNT(*) FROM observation
                   WHERE source = 'epo_publication_server'
                     AND observation_status = 'ACTIVE'
                     AND source_record_id LIKE ?""",
                (f"%:{candidate}",),
            ).fetchone()[0]
            return PatentHistory(
                available=True,
                organization=candidate,
                patents=int(count),
                # `patent_date` not `date`: the page's patent table already reads that key, and two sources
                # feeding one table must not disagree about the field name.
                recent=[{"patent_id": row[0], "title": row[1], "patent_date": row[2]}
                        for row in rows],
                method="epo_publication_server",
                near_misses=_near_miss_applicants(connection, candidates, limit=6),
            )

        # Nothing matched the register's spelling. Round 618: **a silent miss reads as 「this company has no
        # European publications」, the one claim we may not make without looking.** Measured 2026-12-10: the UDI
        # register says `Boston Scientific Corporation`, the EPO prints `Boston Scientific Scimed, Inc.`, and
        # `/device?query=K263827` showed no European row at all. `patents=0` plus a gap keeps the caller from
        # treating this as an answer while still carrying the names we did see.
        misses = _near_miss_applicants(connection, candidates, limit=6)
        if misses:
            return PatentHistory(available=True, patents=0, gap=GAP_NO_PATENT_MATCH,
                                 near_misses=misses)
    except sqlite3.Error:
        return None
    finally:
        connection.close()
    return None


def _near_miss_applicants(connection, candidates: list[str], *, limit: int = 6) -> list[str]:
    """EPO applicants whose name starts with the same word as one of ours, and that we did not count.

    Round 618. **This exists because a silent miss is the worst outcome available to us.**

    Measured 2026-12-10: the UDI register calls the company `Boston Scientific Corporation`, while the EPO
    publication prints `Boston Scientific Scimed, Inc.`. An exact-name query therefore returns nothing, and
    before this the page simply showed no European row — indistinguishable from 「this company has no European
    publications」, which is the one thing the founder's rules forbid (查不到不许说成不存在).

    The match is by **first word only**, and the result is labelled a name coincidence, not a corporate
    relationship: `Boston Scientific Scimed, Inc.` may be a subsidiary, a predecessor, or an unrelated legal
    entity, and we have no evidence which. Merging them would be an inference presented as a fact; omitting
    them is a claim we cannot support. Naming them with that caveat is the only honest option.
    """
    firsts: list[str] = []
    for candidate in candidates:
        parts = candidate.split()
        token = parts[0] if parts else ""
        # Four characters minimum: a shorter token matches half the register and would list noise.
        if len(token) >= 4 and token not in firsts:
            firsts.append(token)
    found: list[str] = []
    try:
        for token in firsts[:2]:
            for row in connection.execute(
                """SELECT DISTINCT source_record_id FROM observation
                   WHERE source = 'epo_publication_server'
                     AND observation_status = 'ACTIVE'
                     AND source_record_id LIKE ?
                   LIMIT 200""",
                (f"%:{token}%",),
            ):
                record = str(row[0] or "")
                owner = record.split(":", 1)[1] if ":" in record else ""
                if owner and owner not in candidates and owner not in found:
                    found.append(owner)
    except sqlite3.Error:
        return []
    return found[:limit]


# ---------------------------------------------------------------------- trials
def trial_history(reference, ref: DeviceRef, *, limit: int = 5) -> TrialHistory:
    """Clinical trials run by this device's company.

    Attached by the sponsor query that fetched the rows, not by string similarity: registry
    sponsors are subsidiaries ("Medtronic - MITG") and a fuzzy join would have produced
    confident nonsense. The full legal name is tried first; if it yields nothing, the group token
    is tried and the answer is labelled as group-level, because it is a weaker claim.
    """
    from .trials import tables_present, trials_for_sponsor

    if not tables_present(reference):
        return TrialHistory(available=False, gap=GAP_NO_TRIAL_SOURCE)
    candidates: list[tuple[str, str]] = []
    for candidate in (ref.company_name, ref.brand_name):
        if candidate:
            candidates.append((str(candidate), "sponsor_query"))
    if ref.company_name:
        first = str(ref.company_name).replace(",", " ").split()
        if first and len(first[0]) >= 5:
            candidates.append((first[0], "sponsor_group"))
    for candidate, method in candidates:
        from .trials import normalise_sponsor as _norm_sponsor

        result = trials_for_sponsor(reference, candidate, limit=limit,
                                    core=_norm_sponsor(ref.company_name or ""))
        if result["trials"]:
            # Round 84, measured on `PITON™ TRI-ADAPTOR` (DI 70681490225747): the page said **1,678 在研试验** with no label. The count came from
            # `_query_key("MEDTRONIC, INC.") = "MEDTRONIC"` - the **group** key - but the method was recorded as "sponsor_query", which is the label
            # for an exact company match, so the page's 「集团级」 note never fired. Decide by comparing keys, not by which candidate won.
            from .trials import _query_key as _trial_key

            key = _trial_key(candidate)
            first_token = str(candidate).replace(",", " ").split()
            token_key = _trial_key(first_token[0]) if first_token else key
            basis = "sponsor_group" if key == token_key else method
            split = result.get("split") or {}
            # 第 289 轮修正：`MEDTRONIC%` 只匹配到 3 个键（漏了 COVIDIEN——它在集团键表里）。
            # 并集要按**集团配置的查询名**算，不能按名称前缀猜。
            _group_keys, _group_union = 0, 0
            try:
                from .groups import by_key as _group_by_key

                # 实测：`by_key("MEDTRONIC, INC.")` 返回 None（带逗号与后缀），
                # 而 `by_key("MEDTRONIC")` 命中。所以要试全名、候选、以及首个词三种写法。
                _token = str(ref.company_name or "").replace(",", " ").split()
                _names = [str(ref.company_name or ""), str(candidate),
                          (_token[0] if _token else "")]
                _group = None
                for _n in _names:
                    if _n:
                        _group = _group_by_key(_n)
                        if _group is not None:
                            break
                _keys = tuple(getattr(_group, "query_keys", ()) or ())
                if len(_keys) > 1:
                    _marks = ",".join("?" for _ in _keys)
                    _group_union = int(reference.conn.execute(
                        f"SELECT COUNT(DISTINCT nct_id) FROM trial WHERE query_key IN ({_marks})",
                        _keys).fetchone()[0] or 0)
                    _group_keys = len(_keys)
            except Exception:  # noqa: BLE001 - 集团表读不到就不写这句，不拦页面
                _group_keys, _group_union = 0, 0
            return TrialHistory(available=True, sponsor=candidate,
                                trials=int(result["trials"]), recent=result["recent"],
                                method=basis, own=int(split.get("own") or 0),
                                group_other=int(split.get("group_other") or 0),
                                # 第 286 轮：这两个字段原来没接过来，于是页面文案虽改好，
                                # 「其中 200 条来自医院/大学」永远显示不出来（部署后实测仍为 0）。
                                other_academic=int(split.get("other_academic") or 0),
                                other_samples=[str(x) for x in (split.get("other_samples") or [])],
        academic_samples=[str(x) for x in (split.get("academic_samples") or [])],
        # 同集团其它查询名与并集：让「集团级」这个词有具体口径，而不是一个笼统的形容词。
        group_keys=_group_keys, group_union=_group_union,
        # `key` 是 device_view 自己算出来的查询键（`_trial_key(candidate)`）——用它，
        # 不依赖下游返回里有没有 `key`（实测第一次就没带出来）。
        query_key=str(key),
                                unknown_sponsor=int(split.get("unknown") or 0),
                                capped=bool(result.get("capped")),
                                condition_have=int(result.get("condition_have") or 0),
                                condition_blank=int(result.get("condition_blank") or 0),
                                reported=(int(result["reported"]) if result.get("reported") is not None else None))
    # Nothing matched: was this company ever searched for? If not, the gap is our backlog, not their inactivity.
    from .trials import searched_keys

    keys = searched_keys(reference)
    token = str(ref.company_name or "").replace(",", " ").split()
    looked = bool(keys) and (
        any(key and (key in str(ref.company_name or "").upper()) for key in keys)
        or (token and token[0].upper() in keys))
    return TrialHistory(available=True,
                        gap=GAP_NO_TRIAL_MATCH if looked else "trial_sponsor_not_searched",
                        searched_names=len(keys))


# ---------------------------------------------------------------------- papers
#: How many times the batched paper prefetch fell back to per-device queries in this process (see the `except` in `build`).
_PAPER_PREFETCH_FAILURES: list[str] = []


def _paper_term_lists(ref: DeviceRef) -> tuple[list[str], list[str]]:
    """The device-level and company-level term lists `paper_history` asks about, in one place.

    Extracted in round 52 so the batched prefetch and the single-device path cannot drift apart: two copies of "how a brand name becomes search
    terms" is how the batched version would quietly answer a different question.
    """
    device_terms: list[str] = []
    company_terms: list[str] = []
    for values, bucket, minimum in ((ref.brand_name, device_terms, 4),
                                    (ref.version_or_model, device_terms, 4),
                                    (ref.company_name, company_terms, 6)):
        if not values:
            continue
        text = str(values)
        for token in text.replace(",", " ").split():
            token = token.strip("-.").lower()
            # A punctuation-bearing brand such as Silk'n must not be split into the generic word
            # "silk" by the paper tokenizer; the compact form ("silkn") below is the identity.
            if not token.isalnum():
                continue
            if len(token) >= minimum:
                bucket.append(token)
        # The register spaces a brand out; a paper usually does not.
        joined = re.sub(r"[^a-z0-9]", "", text.lower())
        if len(joined) >= minimum:
            bucket.append(joined)
    return device_terms, company_terms


def prefetch_paper_terms(reference, refs, *, limit: int = 5) -> dict[tuple[tuple[str, ...], int], dict[str, Any]]:
    """Answer every device's paper question with **one** query over the union of their terms.

    Round 52, measured: 25 devices spent 694 ms in `paper_history`, of which `distinctive_terms` was only 70 ms - the rest was 50 small queries
    (count + grouped rows, twice per device). The union of those 25 devices' terms was **21 terms**, matching **236 (paper, term) rows / 224
    papers**, and the single query took **2 ms**.

    Semantics are deliberately identical to `papers_for_tokens`: the same `distinctive_terms` filter, the same "count distinct paper_id", the same
    ordering by summed hits, the same `generic_terms` hand-back. The only change is where the rows come from.
    """
    # Round 52: the first version imported `_total_papers`, which does not exist in `papers_index` - so the whole prefetch raised inside the
    # caller's try/except and the page silently fell back to 25 per-device queries. Measured before and after: Zimmer 694 -> 676 ms, which is
    # "nothing changed", and that is what it was. Only what is actually exported is imported here.
    from .papers_index import distinctive_terms, tokens as _tokens

    lists: dict[tuple[tuple[str, ...], int], list[str]] = {}
    usable_by_key: dict[tuple[tuple[str, ...], int], list[str]] = {}
    generic_by_key: dict[tuple[tuple[str, ...], int], list[str]] = {}
    for ref in refs:
        device_terms, company_terms = _paper_term_lists(ref)
        for terms in (device_terms, company_terms):
            if not terms:
                continue
            key = (tuple(terms), limit)
            if key in lists:
                continue
            cleaned = [t for t in dict.fromkeys(_tokens(" ".join(terms))) if t]
            if not cleaned:
                lists[key] = []
                usable_by_key[key] = []
                generic_by_key[key] = []
                continue
            usable, generic = distinctive_terms(reference, cleaned, max_df_ratio=0.02)
            lists[key] = usable
            usable_by_key[key] = usable
            generic_by_key[key] = generic

    union = sorted({term for usable in usable_by_key.values() for term in usable})
    rows: dict[str, dict[str, tuple[int, str, str]]] = {}
    if union:
        placeholders = ",".join("?" for _ in union)
        for paper_id, term, hits, title, year in reference.conn.execute(
                f"SELECT paper_id, term, SUM(hits), MAX(title), MAX(year) "
                f"FROM paper_term WHERE term IN ({placeholders}) GROUP BY paper_id, term", union):
            rows.setdefault(paper_id, {})[term] = (int(hits or 0), title or "", year or "")

    out: dict[tuple[tuple[str, ...], int], dict[str, Any]] = {}
    for key, usable in usable_by_key.items():
        if not usable:
            out[key] = {"available": True, "papers": 0, "recent": [], "terms": [],
                        "generic_terms": generic_by_key.get(key, [])}
            continue
        wanted = set(usable)
        scored: list[tuple[int, str, str, str]] = []
        for paper_id, by_term in rows.items():
            matched = wanted.intersection(by_term)
            if not matched:
                continue
            hits = sum(by_term[term][0] for term in matched)
            title = max((by_term[term][1] for term in matched), default="")
            year = max((by_term[term][2] for term in matched), default="")
            scored.append((hits, paper_id, title, year))
        scored.sort(key=lambda item: (-item[0], item[1]))
        out[key] = {
            "available": True,
            "papers": len(scored),
            "recent": [{"paper_id": pid, "title": title, "year": year, "hits": hits}
                       for hits, pid, title, year in scored[:max(1, limit)]],
            "terms": list(usable),
            "generic_terms": generic_by_key.get(key, []),
        }
    return out


_SUBMISSION_TOKEN = re.compile(r"^(?:K|P|DEN)\d{6}$")


def submission_tokens(*candidates):
    """精确挑出 K/P/DEN 提交号（不做模糊匹配）。"""
    seen = []
    for candidate in candidates:
        token = str(candidate or "").strip().upper()
        if _SUBMISSION_TOKEN.match(token) and token not in seen:
            seen.append(token)
    return seen


def _title_paper_links(reference, ref, *, limit: int = 5):
    """标题级直接研究（contract 在 paper_links 模块里）。拿不到库路径就返回空。"""
    try:
        from medradar.radar import paper_links
        path = _reference_path(reference)
    except Exception:
        return []
    try:
        brand = getattr(ref, "brand_name", None)
        # ENG-247：UDI 品牌带 ™ 与型号后缀（WATCHMAN FLX™ Pro），论文侧只写 WATCHMAN。
        # 先查 paper_brand_link 翻译，翻译不到再退回原始品牌（那样多半是 0，但不会静默猜）。
        candidates = paper_links.paper_brands_for(path, brand) or [brand]
        rows: list[dict] = []
        for candidate in candidates:
            rows.extend(paper_links.links_for(path, candidate, limit=limit))
        return rows[:limit]
    except Exception:
        return []


def paper_history(reference, ref: DeviceRef, *, limit: int = 5,
                  memo: dict[tuple[tuple[str, ...], int], Any] | None = None) -> PaperHistory:
    """Harvested papers that name this device, or failing that, its manufacturer.

    Two levels, because they are different claims. A brand or model token identifies *this* device;
    a company token identifies whoever made it, and papers mentioning "Shanghai" or "Medtronic" are
    not papers about this catheter. Measured on the real corpus: a brand name of ordinary words
    ("Clydesdale Spinal System" -> spinal, system) matched 1,759 of 2,552 papers, and a model that
    appears nowhere in the corpus was still "matched" by the company's home city. Both are reported
    as what they are instead of being counted as device evidence.
    """
    from .papers_index import papers_for_tokens

    # Round 642. **`direct` is computed once, before any early return.**
    #
    # `_title_paper_links` is a different question from `papers_for_tokens`: it asks whether a paper's *title*
    # names this device, while the token search asks whether its *full text* mentions the name. Measured
    # 2026-12-10 on `/device?query=MITRACLIP`: 14 title-level links in `paper_device_link`, and the page said
    # 「已入库的论文里没有提到这个名称」 — because that sentence came from the `papers == 0` branch, and `direct`
    # was only assigned inside the branch that runs *when* `papers > 0`. So the strongest evidence the corpus held
    # about that device was dropped by an early return.
    _direct_links = _title_paper_links(reference, ref, limit=limit)

    device_terms: list[str] = []
    company_terms: list[str] = []
    for values, bucket, minimum in ((ref.brand_name, device_terms, 4),
                                    (ref.version_or_model, device_terms, 4),
                                    (ref.company_name, company_terms, 6)):
        if not values:
            continue
        text = str(values)
        for token in text.replace(",", " ").split():
            token = token.strip("-.").lower()
            # A punctuation-bearing brand such as Silk'n must not be split into the generic word
            # "silk" by the paper tokenizer; the compact form ("silkn") below is the identity.
            if not token.isalnum():
                continue
            if len(token) >= minimum:
                bucket.append(token)
        # The register spaces a brand out; a paper usually does not.
        joined = re.sub(r"[^a-z0-9]", "", text.lower())
        if len(joined) >= minimum:
            bucket.append(joined)

    for terms, level in ((device_terms, "device"), (company_terms, "company")):
        if not terms:
            continue
        # Round 42, measured: a company query resolving 25 devices spends **563-641 ms** in this function, and the company-level fallback is the
        # same query for every device of that company (`papers_for_tokens(['medtronic'])` is 22 ms and answered "no match" every time). The memo is
        # keyed by the term tuple, so identical questions inside one build are asked once; a different device still asks its own.
        cache = memo if memo is not None else {}
        cache_key = (tuple(terms), limit)
        if cache_key in cache:
            result = cache[cache_key]
        else:
            result = papers_for_tokens(reference, terms, limit=limit)
            cache[cache_key] = result
        if not result["available"]:
            return PaperHistory(available=False, gap=GAP_NO_PAPER_SOURCE, direct=_direct_links)
        if result["papers"]:
            return PaperHistory(available=True, papers=int(result["papers"]),
                                recent=result["recent"], terms=result["terms"], level=level,
                                direct=_direct_links)
        # Round 639. **A name is not 「only generic words」 just because some of its words are generic.**
        #
        # Measured 2026-12-10 on `/device?query=K263827` (`FARA DRIVE+ Steerable Sheath`), whose page said
        # 「这个名称里只有通用词（如 spinal、system），无法定位到具体论文」. What `papers_for_tokens` actually
        # returns for that name:
        #
        #     tokens         ['fara', 'drive', 'steerable', 'sheath']
        #     distinctive    ['fara']                          ← 0 papers in the corpus, but a real name
        #     generic        ['drive', 'steerable', 'sheath']
        #     papers         0
        #
        # `fara` is a discriminating term; the corpus simply does not contain it. So the honest answer is
        # 「corpus 里没有出现」, not 「这个名字没有可检索的词」 — the second sentence tells the reader their
        # product name is too generic to search, which is false and blames them.
        #
        # The generic gap is only correct when **nothing** usable came back at this level.
        if level == "device" and result.get("generic_terms") and not result.get("terms"):
            generic_seen = list(result["generic_terms"])
            continue
    generic_seen = locals().get("generic_seen") or []
    if generic_seen:
        return PaperHistory(available=True, gap=GAP_NO_PAPER_GENERIC, terms=generic_seen,
                            direct=_direct_links)
    # Nothing matched at either level: the name may simply not occur in the harvested corpus.
    return PaperHistory(available=True, gap=GAP_NO_PAPER_MATCH, direct=_direct_links)


# ---------------------------------------------------------------------- build
def build(reference, query: str, *, corpus_root: str | Path | None = None,
          limit: int = 25, failures: bool = True, patents: bool = True,
          trials: bool = True, papers: bool = True, specs: bool = True,
          detail_for: int | None = None,
          observations_db: str | Path | None = None) -> DeviceTimeline:
    """One device, its whole public life.

    ``detail_for`` limits the per-device sections (failures, papers) to the first N devices. The
    dossier page reads only ``refs[0]``'s sections - it computed ten to twenty-five of them and threw
    all but one away, which was most of a five-second cold page. The scope is recorded on the result
    so a caller can never mistake an uncomputed section for an empty one.

    ``observations_db`` is the ledger (`radar.db`) the European patent rows live in. Defaults to
    `paths.radar_paths().ledger_path`, so no caller has to know it; pass a path in tests.
    """
    from . import phases as _phases

    timeline = DeviceTimeline(query=query)
    timeline.detail_scope = "all" if detail_for is None else f"first:{int(detail_for)}"
    with _phases.phase("resolve"):
        timeline.refs = resolve(reference, query, limit=limit, corpus_root=corpus_root)
    try:
        from .flagship_evidence import resolve_flagship as _resolve_flagship
        timeline.flagship = _resolve_flagship(query, refs=timeline.refs)
    except Exception:  # noqa: BLE001 - flagship evidence must never break the device view
        timeline.flagship = None
    # 精确 K 号：批文身份单独记下来（refs 仍是登记器械，见 clearance_identity 的注释）
    if re.fullmatch(r"K\d{6}", (query or "").strip().upper()):
        try:
            timeline.clearance_identity = _corpus_identity(
                corpus_root, (query or "").strip().upper())
        except Exception as problem:  # noqa: BLE001 - 身份读不到不该让整页失败
            timeline.clearance_identity = None
            import logging
            logging.getLogger("medradar.device_view").warning("批文身份读取失败：%s", problem)
    if getattr(timeline.refs, "scan_truncated", False):
        # The scan stopped at its budget, so "not found" would be a claim this search cannot support.
        timeline.gaps.append("name_scan_stopped_at_budget")
    if not timeline.refs and getattr(timeline.refs, "lookup_error", None):
        # Round 149：查询本身失败了。此时说「不在注册表里」是一句关于覆盖面的假声明——
        # 实测：DI 与 K 号都在 udi_device / udi_premarket 里（各 1 行），页面却回「注册表里没有这个号码」。
        timeline.gaps.append("lookup_failed")
        timeline.lookup_error = str(getattr(timeline.refs, "lookup_error"))
        return timeline
    if not timeline.refs:
        # ENG-245 实测：K263827 这类**没有 UDI 命中**的提交号在这里就早返回，
        # 于是官方证据永远不查——库里有这份文件，页面却什么都不显示。
        # 早返回前按精确提交号补一次（幂等，查不到就什么都不加）。
        for token in submission_tokens(query):
            try:
                _reference_path(reference)
            except RuntimeError:
                break
            rows = official_documents(reference, token)
            if rows:
                timeline.official[token] = rows
        # ENG-248 实测：`?query=FARAPULSE` 页面只说「没有找到」，而库里躺着 10 条
        # 标题级研究——UDI 里没有这个品牌名（器械按 FARAWAVE/FARADRIVE 注册）。
        # 「数据库没收这个名字」不等于「我们没有关于它的证据」，所以这里把品牌级
        # 论文挂到 papers 上，让页面能显示它确实有的东西。
        try:
            path = _reference_path(reference)
        except RuntimeError:
            path = ""
        if path:
            from medradar.radar import paper_links
            brand_rows: list[dict] = []
            for candidate in ([query] + paper_links.paper_brands_for(path, query))[:2]:
                brand_rows.extend(paper_links.links_for(path, candidate, limit=6))
            if brand_rows:
                timeline.papers[f"brand:{query}"] = PaperHistory(
                    available=True, papers=len(brand_rows), level="brand",
                    direct=brand_rows[:6],
                )
        timeline.gaps.append(GAP_NOT_IN_INDEX)
        return timeline

    submissions: set[str] = set()
    with _phases.phase("submissions"):
        for ref in timeline.refs:
            # Round 605. A ref that came from the corpus has no UDI row to look a submission number up in —
            # its `device_key` is the synthesised `510k:<number>`, which is itself the submission number.
            # Without this branch the corpus ref would resolve and then produce an empty clearance list,
            # which is the 「we have the document but show you nothing」 failure this round exists to remove.
            if ref.device_key.startswith(_CORPUS_KEY_PREFIX):
                number = ref.device_key[len(_CORPUS_KEY_PREFIX):].strip().upper()
                if number:
                    submissions.add(number)
                continue
            for row in _query(
                reference,
                "SELECT submission_number FROM udi_premarket WHERE device_key = ?",
                (ref.device_key,),
            ):
                number = str(row.get("submission_number") or "").strip().upper()
                if number:
                    submissions.add(number)

            # build() 也常被测试用「轻量 reference 句柄」调用（没有数据库路径）；CI 实测：
            # 不守卫会让既有用例 RuntimeError。有路径才查，没有就整块跳过；
            # official_documents() 单独调用时仍抛错（那是调用方的错）。
            try:
                _reference_path(reference)
            except RuntimeError:
                pass
            else:
                for number in sorted(submissions):
                    rows = official_documents(reference, number)
                    if rows:
                        timeline.official[number] = rows

    # ENG-244 实测：udi_premarket 里没有 P230030，于是 submissions 为空、官方证据永远是 0——
    # 不是读不到，是根本没人去问 fda_document。这里按**精确提交号**补一次（幂等）。
    for token in submission_tokens(query, *[ref.device_key for ref in timeline.refs]):
        if token in timeline.official:
            continue
        try:
            _reference_path(reference)
        except RuntimeError:
            break
        rows = official_documents(reference, token)
        if rows:
            timeline.official[token] = rows
            submissions.add(token)

    with _phases.phase("clearances"):
        for number in sorted(submissions):
            timeline.clearances[number] = summarise_document(corpus_root, number)

    # Parameters the manufacturer wrote in the filing. Extracted from the same stored sections the
    # summary already carries, so this costs a pass over text that is already in memory and needs no
    # second source. A rejected count travels with the result: a silently shorter list is
    # indistinguishable from a filing that said less.
    if specs:
        with _phases.phase("specs"):
            from .specs import specs_from_sections

            for number, summary in timeline.clearances.items():
                if not summary.sections:
                    continue
                found = specs_from_sections(number, summary.sections).to_dict()
                if (found.get("count") or found.get("rejected_implausible")
                        or found.get("excluded_unreadable")):
                    timeline.specs[number] = found

        # Round 661. Same shape as specs: quoted per clearance, only when the summary states something. A summary
        # that never says what the device is made of gets no entry, and the page's own gap text says so.
        with _phases.phase("materials"):
            from .materials import materials_from_sections

            for number, summary in timeline.clearances.items():
                if not summary.sections:
                    continue
                found = materials_from_sections(number, summary.sections).to_dict()
                if found.get("mentions"):
                    timeline.materials[number] = found

        # Only the devices whose sections someone will read. See `detail_for`.
    detailed = timeline.refs if detail_for is None else timeline.refs[:max(0, int(detail_for))]

    if failures:
        with _phases.phase("failures"):
            for ref in detailed:
                timeline.failures[ref.device_key] = failure_history(reference, ref)

    if patents:
        # Trials and patents are properties of the company, not of the device row: a company query
        # resolves up to 25 devices and used to run the same two lookups 25 times each. Memoise per
        # company inside one build so a name search costs one lookup, not twenty-five.
        with _phases.phase("patents"):
            by_company: dict[str, PatentHistory] = {}
            for ref in timeline.refs:
                key = str(ref.company_name or "")
                if key and key in by_company:
                    timeline.patents[ref.device_key] = by_company[key]
                    continue
                history = patent_history(reference, ref, ledger_path=observations_db)
                timeline.patents[ref.device_key] = history
                if key:
                    by_company[key] = history

    if trials:
        with _phases.phase("trials"):
            by_company_trials: dict[str, TrialHistory] = {}
            for ref in timeline.refs:
                key = str(ref.company_name or "")
                if key and key in by_company_trials:
                    timeline.trials[ref.device_key] = by_company_trials[key]
                    continue
                history = trial_history(reference, ref)
                timeline.trials[ref.device_key] = history
                if key:
                    by_company_trials[key] = history

    if papers:
        with _phases.phase("papers"):
            # Round 52: one query answers the whole batch (25 devices: 694 ms -> see the measurement in prefetch_paper_terms). The per-device path
            # stays as the fallback whenever prefetch cannot answer, so a single-device request is unaffected.
            papers_memo: dict[tuple[tuple[str, ...], int], Any] = {}
            try:
                papers_memo = prefetch_paper_terms(reference, detailed)
            except Exception as problem:  # noqa: BLE001 - a failed prefetch must not cost the page its evidence
                # Round 52: this `except` hid a `RecursionError` in the prefetch itself, so the "batched" path never ran and the measurement said
                # "no change" - which I read as noise. A fallback that cannot be seen is the same blindness one level down.
                import logging
                _PAPER_PREFETCH_FAILURES.append(type(problem).__name__)
                logging.getLogger("medradar.device_view").warning(
                    "论文预取失败，回退到逐台查询：%s: %s（累计 %d 次）",
                    type(problem).__name__, problem, len(_PAPER_PREFETCH_FAILURES))
                papers_memo = {}
            for ref in detailed:
                timeline.papers[ref.device_key] = paper_history(reference, ref, memo=papers_memo)

    if not submissions:
        timeline.gaps.append("no_clearance_linked_to_this_device")
    if not any(summary.sections for summary in timeline.clearances.values()):
        timeline.gaps.append("no_readable_summary_for_any_clearance")

    # What kind of device this is, in FDA's own classification. An area is a claim about the
    # register, not about the literature, so an unclassified code is a stated gap rather than a
    # silent omission.
    codes = [str(code).upper() for ref in timeline.refs[:1] for code in (ref.product_codes or [])]
    if codes:
        from .product_codes import classes_for_codes, table_present as classification_present

        if classification_present(reference):
            timeline.areas = classes_for_codes(reference, codes)
            missing = [code for code in codes if code not in timeline.areas]
            if missing:
                timeline.gaps.append("product_code_not_classified")
            # What this device's field is talking about, so a reader can step from one product to the
            # research around it. The field comes from the classification, not from a guess about the
            # brand, and the terms are the ones the field's own papers use.
            try:
                from .paper_passes import field_topics

                specialties = [str(meta.get("medical_specialty") or "")
                               for meta in timeline.areas.values()]
                primary = next((s for s in specialties if s), "")
                if primary:
                    timeline.field_specialty = primary
                    # Round 28: measured at ~700 ms on a cold `/device` for the worst case - the last block that recorded nothing. Its input is
                    # one of 21 specialties, so it is cached like the specialty page already is; a query is not a reason to re-read the papers of
                    # a field.
                    with _phases.phase("topics"):
                        timeline.field_topics = field_topics(reference, primary, limit=8)
            except Exception:  # noqa: BLE001 - no literature yet is a stated gap
                timeline.field_topics = []
        else:
            timeline.gaps.append("product_classification_absent")
    # The patent and trial gaps are reported from the data, not asserted: a deployment with the
    # tables imported has answers, and one without them says which source is missing.
    if patents and timeline.patents:
        for state in sorted({h.gap for h in timeline.patents.values() if h.gap}):
            timeline.gaps.append(str(state))
    if trials and timeline.trials:
        for state in sorted({h.gap for h in timeline.trials.values() if h.gap}):
            timeline.gaps.append(str(state))
    if papers and timeline.papers:
        for state in sorted({h.gap for h in timeline.papers.values() if h.gap}):
            timeline.gaps.append(str(state))
    return timeline


# --------------------------------------------------------------------- render
def render(timeline: DeviceTimeline, *, section_chars: int = 900,
           max_devices: int = 5) -> str:
    """Human-readable view. Every absence is printed with its reason, never left blank."""
    lines: list[str] = [f"query: {timeline.query}", ""]
    if not timeline.refs:
        lines.append(f"  没有任何设备匹配（{GAP_NOT_IN_INDEX}）")
        return "\n".join(lines)

    lines.append(f"设备 {len(timeline.refs)} 台（按 {timeline.refs[0].matched_by} 匹配）")
    for ref in timeline.refs[:max_devices]:
        header = " · ".join(filter(None, [ref.company_name, ref.brand_name,
                                          ref.version_or_model]))
        lines.append(f"  - {header}")
        detail = [f"DI {ref.di}" if ref.di else None,
                  f"DUNS {ref.labeler_duns}" if ref.labeler_duns else None,
                  f"目录号 {ref.catalog_number}" if ref.catalog_number else None,
                  f"产品码 {','.join(ref.product_codes)}" if ref.product_codes else None]
        if any(detail):
            lines.append("      " + " · ".join(d for d in detail if d))
    if len(timeline.refs) > max_devices:
        lines.append(f"  …另有 {len(timeline.refs) - max_devices} 台")

    lines.append("")
    lines.append("批文与文件")
    if not timeline.clearances:
        lines.append("  （无关联批文）")
    for number, summary in sorted(timeline.clearances.items()):
        if summary.sections:
            source = "OCR 文本" if summary.text_source == "ocr" else "出版方文字层"
            lines.append(f"  {number}  {summary.text_chars:,} 字符（{source}）")
            if summary.text_source == "ocr":
                # Measured on K100175: OCR renders "Grade I" as "Grade |" and "S1" as "$1".
                # Presenting that as the manufacturer's own words without a caveat would be the
                # quiet kind of inaccuracy this project exists to avoid.
                lines.append("      注意：OCR 结果有字符级错误（如 I→|、S1→$1），"
                             "引用前需对照原件")
            for key in _SECTION_ORDER:
                body = summary.sections.get(key)
                if not body:
                    continue
                snippet = " ".join(body.split())[:section_chars]
                lines.append(f"    [{key}] {snippet}")
        else:
            lines.append(f"  {number}  — {summary.gap}")

    lines.append("")
    lines.append("现场失效")
    # A K-number query can resolve to dozens of devices that share one submission. Printing
    # "no failure" once per device buries the one line a reader needs, so the misses are
    # collapsed into a single statement that still names the reason.
    hits = {key: history for key, history in timeline.failures.items() if history.events}
    if hits:
        for key, history in hits.items():
            label = "型号精确" if history.method == "model_exact" else "品牌族（较弱）"
            parts = ", ".join(f"{name} {count:,}"
                              for name, count in sorted(history.by_type.items(),
                                                        key=lambda kv: -kv[1]))
            lines.append(f"  {key}  {label} · 匹配 {history.matched_on} · "
                         f"共 {history.events:,} 条")
            lines.append(f"      {parts}")
        missed = len(timeline.failures) - len(hits)
        if missed:
            lines.append(f"  另 {missed} 台未匹配到失效记录")
    elif timeline.failures:
        reasons = sorted({h.gap for h in timeline.failures.values() if h.gap})
        lines.append(f"  {len(timeline.failures)} 台均未匹配到失效记录"
                     f"（原因：{', '.join(reasons) or 'unknown'}）")

    lines.append("")
    lines.append("专利")
    if not timeline.patents:
        lines.append("  （未查询）")
    else:
        hits = {key: history for key, history in timeline.patents.items()
                if history.available and history.patents}
        if hits:
            for key, history in hits.items():
                lines.append(f"  {key}  受让人「{history.organization}」· 共 {history.patents:,} 件")
                for item in history.recent[:3]:
                    date = item.get("patent_date") or "日期未知"
                    lines.append(f"      {date}  {item.get('patent_id')}  "
                                 f"{(item.get('title') or '')[:70]}")
            missed = len(timeline.patents) - len(hits)
            if missed:
                lines.append(f"  另 {missed} 台未匹配到受让人")
        elif any(history.available for history in timeline.patents.values()):
            lines.append(f"  未匹配到受让人（{GAP_NO_PATENT_MATCH}）")
        else:
            lines.append(f"  专利表未导入（{GAP_NO_PATENT_SOURCE}）")

    lines.append("")
    lines.append("临床试验（在研，不是事后声明）")
    if not timeline.trials:
        lines.append("  （未查询）")
    else:
        trial_hits = {key: history for key, history in timeline.trials.items()
                      if history.available and history.trials}
        if trial_hits:
            for key, history in trial_hits.items():
                level = "集团级" if history.method == "sponsor_group" else "精确"
                lines.append(f"  {key}  申办方「{history.sponsor}」"
                             f"（{level}）· 共 {history.trials:,} 项")
                for item in history.recent[:3]:
                    date = item.get("start_date") or "起始未知"
                    enroll = item.get("enrollment")
                    enroll_text = f"入组 {enroll}" if enroll else "入组未知"
                    lines.append(f"      {date}  {item.get('nct_id')}  "
                                 f"[{item.get('status') or '?'}] "
                                 f"{(item.get('title') or '')[:60]}")
                    extra = " · ".join(filter(None, [
                        (item.get("interventions") or "")[:60] or None, enroll_text]))
                    if extra:
                        lines.append(f"          {extra}")
        elif any(history.available for history in timeline.trials.values()):
            lines.append(f"  未匹配到申办方（{GAP_NO_TRIAL_MATCH}）")
        else:
            lines.append(f"  试验表未导入（{GAP_NO_TRIAL_SOURCE}）")

    lines.append("")
    lines.append("论文（全文里提到这个名称，不等于研究它）")
    if not timeline.papers:
        lines.append("  （未查询）")
    else:
        paper_hits = {key: history for key, history in timeline.papers.items()
                      if history.available and history.papers}
        if paper_hits:
            for key, history in paper_hits.items():
                terms = "、".join(history.terms[:4])
                level = "公司级，不是这台设备" if history.level == "company" else "设备名"
                lines.append(f"  {key}  提到「{terms}」（{level}）· 共 {history.papers:,} 篇")
                for item in history.recent[:3]:
                    year = item.get("year") or "年份未知"
                    lines.append(f"      {year}  {item.get('paper_id')}  "
                                 f"{(item.get('title') or '')[:70]}")
        elif any(history.available for history in timeline.papers.values()):
            generic = sorted({t for h in timeline.papers.values() for t in (h.terms or [])})
            if generic and all(not h.papers and h.terms for h in timeline.papers.values()):
                shown = "、".join(generic[:5])
                lines.append(f"  名称里只有通用词（{shown}），无法定位到论文"
                             f"（{GAP_NO_PAPER_GENERIC}）")
            else:
                lines.append(f"  没有论文提到这个名称（{GAP_NO_PAPER_MATCH}）")
        else:
            lines.append(f"  论文索引未构建（{GAP_NO_PAPER_SOURCE}）")

    # ENG-239：标题级直接研究单独一节。它与上面「全文提及」是两种主张，各带各的数，
    # 绝不合并成一个「N 篇」——合并会让读者以为 37 篇都在研究这台器械。
    direct_rows = [(key, row) for key, history in (timeline.papers or {}).items()
                   for row in (getattr(history, "direct", None) or [])]
    if timeline.papers:
        lines.append("")
        lines.append("标题级直接研究（Level B · 论文标题里出现这台器械名，检索时带厂商名）")
        if direct_rows:
            for key, row in direct_rows[:12]:
                lines.append(f"      {row.get('year') or '?'}  {row.get('paper_id')}  {(row.get('title') or '')[:70]}")
        else:
            lines.append("      0 篇（这一档目前为空——不等于没有相关研究，只是标题级尚未命中）")


    if timeline.official:
        lines.append("")
        lines.append("官方文件段落（Level A · 厂商写在 FDA 文件里的话，不是我们的总结）")
        for number, rows in sorted(timeline.official.items()):
            lines.append(f"  {number}  {len(rows)} 段")
            for row in rows[:6]:
                name = row.get("section_name") or "?"
                level = row.get("evidence_level") or "unclassified"
                span = f"[{row.get('char_start')}-{row.get('char_end')}]"
                snippet = " ".join(str(row.get("snippet") or "").split())[:section_chars]
                lines.append(f"      [{level}] {name:24} {span}  {snippet}")

    if timeline.specs:
        lines.append("")
        lines.append("规格（厂家在 510(k) 里自己写的，不是第三方测得）")
        for number, block in list(timeline.specs.items())[:3]:
            lines.append(f"  {number}  提取 {block['count']} 条"
                         f"（丢弃不合理 {block['rejected_implausible']} 条）")
            unreadable = int(block.get("excluded_unreadable") or 0)
            if unreadable:
                lines.append(f"      另有 {unreadable} 条数字命中来自乱码 / 编码损坏的原句，"
                             "已扣留，不作为规格事实")
            for quantity, items in list((block.get("by_quantity") or {}).items())[:4]:
                shown = "、".join(f"{item['value']} {item['unit']}" for item in items[:4])
                lines.append(f"      {quantity:12} {shown}")

    if timeline.gaps:
        lines.append("")
        lines.append("缺口（原因明确，不是「没有」）")
        for gap in dict.fromkeys(timeline.gaps):
            lines.append(f"  · {gap}")
    return "\n".join(lines)


__all__ = [
    "DeviceRef",
    "DeviceTimeline",
    "DocumentSummary",
    "FailureHistory",
    "GAP_DOCUMENT_NOT_PUBLISHED",
    "GAP_DOCUMENT_UNREADABLE",
    "GAP_NO_FAILURE_INDEX",
    "GAP_NO_FAILURE_MATCH",
    "GAP_NO_PATENT_MATCH",
    "GAP_NO_PATENT_SOURCE",
    "GAP_NO_TRIAL_MATCH",
    "GAP_NO_TRIAL_SOURCE",
    "GAP_NOT_IN_INDEX",
    "GAP_PATENT_CREDENTIAL",
    "GAP_SECTION_ABSENT",
    "GAP_SECTIONS_NOT_SPLIT",
    "GAP_TEXT_UNREADABLE",
    "GAP_DOCUMENT_IS_A_PORTFOLIO",
    "PatentHistory",
    "TrialHistory",
    "build",
    "failure_history",
    "patent_history",
    "render",
    "resolve",
    "summarise_document",
    "trial_history",
]
