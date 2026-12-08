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
* `source_published_at=None`: a grant date is not a publication timestamp; claiming one would manufacture a latency.
* `event_type='patent'` (already in the closed vocabulary) and `status='completed'` (a grant is done).
"""

from __future__ import annotations

import sqlite3
from pathlib import Path
from typing import Any

from .schema import Event, Entity, Evidence

#: 只有这些类型代表"专利记录里的受让人"。`query_matched` 是检索词，不是权利人（见模块文档）。
REAL_ASSIGNEE_TYPES = ("applicant",)

_CONFIDENCE = 0.85


def _connect(db: str | Path) -> sqlite3.Connection:
    connection = sqlite3.connect(f"file:{Path(db)}?mode=ro", uri=True, timeout=30)
    connection.row_factory = sqlite3.Row
    return connection


def collect(db: str | Path, *, limit: int = 400, since: str | None = None,
            company_filter: str | None = None) -> list[Event]:
    """One event per (patent, real assignee). Read-only against the reference store."""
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
    sql += " ORDER BY p.patent_date DESC LIMIT ?"
    args.append(limit)

    events: list[Event] = []
    connection = _connect(db)
    try:
        rows = [dict(row) for row in connection.execute(sql, args)]
    except sqlite3.Error:
        return []
    finally:
        connection.close()

    for row in rows:
        owner = str(row.get("organization") or "").strip()
        patent_id = str(row.get("patent_id") or "").strip()
        title = str(row.get("title") or "").strip()
        date = str(row.get("patent_date") or "")[:10] or None
        if not owner or not patent_id:
            continue
        events.append(Event(
            event_type="patent",
            title=f"{owner} 获得专利授权 {patent_id}"[:300],
            summary=(f"{owner} 于 {date or '日期未知'} 获得专利 {patent_id}：{title or '（无标题）'}。"
                     "受让人只取专利记录里的 applicant；检索词命中的行不代表所有权。")[:1200],
            entities=[
                Entity(name=owner, role="owner", raw=owner,
                       resolved_by="alias" if row.get("organization_norm") else "verbatim"),
            ],
            evidence=[Evidence(
                url=f"https://patents.google.com/patent/{patent_id}",
                source_type="patent_registry",
                published_at=None,
                quote=f"{patent_id} · {title or '（无标题）'} · applicant={owner}",
                location="bulk_patent+bulk_patent_assignee",
            )],
            event_date=date,
            event_date_precision="day" if date else "unknown",
            # 授权日不是"首次公开时间"；我们没有那个时间戳，所以不填，也不制造延迟。
            source_published_at=None,
            status="completed",
            confidence=_CONFIDENCE,
            # 单件专利对竞争格局的影响有限；真正的信号是"某公司在某方向的连续申请"，那需要后续聚合。
            importance=0.3,
            discovery_phase="backfill",
            extra={
                "patent_id": patent_id,
                "assignee_type": "applicant",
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
