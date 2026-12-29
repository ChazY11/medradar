"""Patent grants as events - the E network's first source, using only real assignees.

Why this exists and what it refuses to do
----------------------------------------
The reference store already holds 990 patent grants (2005-2026) with dates and applicants, but E 知识产权 has been empty in the
source ledger: nothing turned them into observations or events, and the incremental upstream (Google Patents XHR) answers 503.

**The trap this module exists to avoid, measured 2026-12-08:** `bulk_patent_assignee` holds two kinds of rows and they are not the
same fact.

    assignee_type      rows      means
    query_matched     1,366      *the search term we used* - not an owner. It is why `US12697326B2` (「Methods of treating
                                 hepatic encephalopathy」, owned by Salix) appeared alongside Nuvasive, Medtronic and Globus.
    applicant           959      the real applicant from the patent record

Attributing `query_matched` rows would make this radar state that Medtronic owns a hepatic encephalopathy patent. So this module
reads **`applicant` only**, and 32 grants that have no applicant row are deliberately dropped rather than guessed.

Award-style honesty rules
--------------------------
* `discovery_phase='backfill'`: the grants existed before we looked.
* `source_published_at=patent_date`: **a granted patent is published on its grant date** - that is the day the document became
  public, so it is a real publication timestamp, not a fetch date. Round 173 corrected round 159 here: the earlier version
  refused to fill it and 400 events therefore counted as "latency unmeasurable" when they were measurable all along.
* `event_type='patent'` (already in the closed vocabulary) and `status='completed'` (a grant is done).
"""

from __future__ import annotations

import sqlite3
from pathlib import Path
from typing import Any

from .schema import Event, Entity, Evidence

#: 只有这些类型代表"专利记录里的受让人"。`query_matched` 是检索词，不是权利人（见模块文档）。
REAL_ASSIGNEE_TYPES = ("applicant",)

#: 相关性分档的第三档用词：标题里出现了器械方向的关键词。**这是弱证据，所以在事件里标明它弱**，
#: 而不是把这一档当成已确认的行业公司。
_DEVICE_WORDS = (
    "catheter", "stent", "implant", "surgical", "endoscop", "prosthe", "ablation", "ultrasound",
    "ventilat", "defibrillat", "pacemaker", "dialys", "infusion", "orthoped", "spinal", "arthroscop",
    "laparoscop", "biopsy", "syringe", "needle", "guidewire", "cochlear", "hearing aid", "glucose",
    "insulin pump", "patient", "medical", "clinical", "diagnos", "therapy", "treatment", "electrode",
)


def _fold(value: str) -> str:
    """去掉变音符号与非字母数字，用来把 `Medos International Saárl` 这类写法折叠成可比较的形式。"""
    import unicodedata

    decomposed = unicodedata.normalize("NFKD", str(value or ""))
    stripped = "".join(ch for ch in decomposed if not unicodedata.combining(ch))
    return " ".join("".join(ch if ch.isalnum() else " " for ch in stripped).split()).casefold()


def industry_tier(owner: str, title: str, summary: str, registry: object | None) -> str:
    """三档相关性。**任何一档都不丢**：丢会漏掉真公司，留则噪音可度量。

    实测 2026-12-08 在 250 条专利事件上的分布：registry 84 · title_keyword 67 · 其余 99。
    而"其余"里含 `Medos International Saárl`（DePuy Synthes 的子公司）——名字有变音，
    正是不能凭一个名单就丢弃的理由。
    """
    if registry is not None:
        for candidate in (owner, _fold(owner)):
            try:
                key, _, _ = registry.resolve(candidate)
            except Exception:  # noqa: BLE001 - 登记表的问题不该让整批失败
                key = None
            if key:
                return "registry"
    text = f"{title} {summary}".casefold()
    if any(word in text for word in _DEVICE_WORDS):
        return "title_keyword"
    return "unverified"


#: 每一档给不同的 importance：这是"影响竞争格局"的先验，不是事实本身。
_TIER_IMPORTANCE = {"registry": 0.6, "title_keyword": 0.35, "unverified": 0.15}

_CONFIDENCE = 0.85


def _connect(db: str | Path) -> sqlite3.Connection:
    connection = sqlite3.connect(f"file:{Path(db)}?mode=ro", uri=True, timeout=30)
    connection.row_factory = sqlite3.Row
    return connection


def collect(db: str | Path, *, limit: int | None = None, since: str | None = None,
            company_filter: str | None = None) -> list[Event]:
    """One event per (patent, real assignee). Read-only against the reference store.

    `limit=None` returns every eligible applicant row.  A top-N cap is not a
    complete scan: measured 2026-12-30, the reference held 1,130 eligible rows
    while the scheduled `LIMIT 400` window reached only 378 of the 413 events
    already in radar.db; 35 older events sat outside it and kept a null
    evidence publication date even after the writer was corrected.  Keep an
    explicit limit available for callers that ask for a bounded sample, but
    never make the scheduled lane silently starve older rows.
    """
    marks = ",".join("?" * len(REAL_ASSIGNEE_TYPES))
    sql = (
        "SELECT p.patent_id, p.title, p.patent_date, a.organization, a.organization_norm "
        "FROM bulk_patent p JOIN bulk_patent_assignee a ON a.patent_id = p.patent_id "
        f"WHERE a.assignee_type IN ({marks}) AND p.patent_date IS NOT NULL"
    )
    args: list[Any] = list(REAL_ASSIGNEE_TYPES)
    if since:
        sql += " AND p.patent_date >= ?"
        args.append(since)
    if company_filter:
        sql += " AND (a.organization LIKE ? OR a.organization_norm LIKE ?)"
        args.extend([f"%{company_filter}%", f"%{company_filter.upper()}%"])
    # Stable tie-breakers make an explicit LIMIT deterministic as well.
    sql += " ORDER BY p.patent_date DESC, p.patent_id DESC, a.organization DESC"
    if limit is not None:
        if limit <= 0:
            return []
        sql += " LIMIT ?"
        args.append(limit)

    events: list[Event] = []
    connection = _connect(db)
    try:
        rows = [dict(row) for row in connection.execute(sql, args)]
    except sqlite3.Error:
        return []
    finally:
        connection.close()

    registry = None
    try:
        from ...config import load_companies

        registry = load_companies("device")
    except Exception:  # noqa: BLE001 - 没有登记表时退回标题关键词档，不致命
        registry = None

    for row in rows:
        owner = str(row.get("organization") or "").strip()
        patent_id = str(row.get("patent_id") or "").strip()
        title = str(row.get("title") or "").strip()
        date = str(row.get("patent_date") or "")[:10] or None
        if not owner or not patent_id:
            continue
        tier = industry_tier(owner, title, f"{title} {patent_id}", registry)
        events.append(Event(
            event_type="patent",
            title=f"{owner} 获得专利授权 {patent_id}"[:300],
            summary=(f"{owner} 于 {date or '日期未知'} 获得专利 {patent_id}：{title or '（无标题）'}。"
                     "受让人只取专利记录里的 applicant；检索词命中的行不代表所有权。")[:1200],
            entities=[
                # 专利号进实体：否则同一权利人同一天授权的多件专利互相覆盖（实测 400 观测只剩 385 事件）。
                Entity(name=patent_id, role="patent", raw=patent_id),
                Entity(name=owner, role="owner", raw=owner,
                       resolved_by="alias" if row.get("organization_norm") else "verbatim"),
            ],
            evidence=[Evidence(
                url=f"https://patents.google.com/patent/{patent_id}",
                source_type="patent_registry",
                published_at=date,
                quote=f"{patent_id} · {title or '（无标题）'} · applicant={owner}",
                location="bulk_patent+bulk_patent_assignee",
            )],
            event_date=date,
            event_date_precision="day" if date else "unknown",
            # 第 173 轮修正：授权日**就是**授权文本公开的那一天，这是真实的发布时间，不是取数时间。
            # 第 159 轮拒绝填它，于是 400 条事件被算成"算不了延迟"——它们本来算得了。
            source_published_at=date,
            status="completed",
            confidence=_CONFIDENCE,
            # 单件专利对竞争格局的影响有限；真正的信号是"某公司在某方向的连续申请"，那需要后续聚合。
            # 重要性按相关性分档，档位写进 extra 供复核（见 industry_tier 的说明）。
            importance=_TIER_IMPORTANCE[tier],
            discovery_phase="backfill",
            extra={
                "patent_id": patent_id,
                "assignee_type": "applicant",
                "industry_match": tier,
                "date_basis": "patent_date",
                "excluded_assignee_types": ["query_matched"],
            },
        ))
    return events


def summarize(events: list[Event]) -> dict[str, Any]:
    owners = {event.entities[0].name for event in events if event.entities}
    dates = [event.event_date for event in events if event.event_date]
    return {
        "events": len(events),
        "owners": len(owners),
        "newest": max(dates) if dates else None,
    }
