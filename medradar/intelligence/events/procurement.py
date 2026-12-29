"""US federal procurement awards as events - the F network's first source.

Why this module exists
----------------------
`procurement_us` has been collecting USAspending awards into the intelligence store for a while, but nothing ever
turned them into events, so the source registry reported **F 产业活动 空白** on 2026-12-08 while 1,082 real awards sat
in the store (largest: OLYMPUS AMERICA INC · $22.5M · Department of Veterans Affairs).

A federal contract award is a dated, official, machine-readable statement that a buyer committed money to a supplier.
That is exactly what this programme calls an event: it names two parties, it has a date, and it is verifiable.

What this module refuses to claim
---------------------------------
* **`discovery_phase` is `backfill`, never `live`.** USAspending is a current snapshot: we went looking after the fact.
  Calling that "live" would make the latency metric measure our own importer.
* **Award Amount is an obligation, not revenue.** The summary says so in words.
* **No award date is invented.** The search response exposes performance dates, not the signed date, so `event_date`
  is the period start and `extra["date_basis"]` says which field it came from.
"""

from __future__ import annotations

import sqlite3
from pathlib import Path
from typing import Any, Iterable

from .schema import Event, Entity, Evidence

#: 一个合同金额的"重要性"没有客观刻度，所以用一个**写明**的分档，而不是凭感觉给小数。
#: 分档边界取自实测分布：2026-12-08 的 1,082 条里，>$10M 的 12 条、$1M–10M 的 61 条、其余更小。
_IMPORTANCE_BANDS = ((10_000_000, 0.9), (1_000_000, 0.7), (100_000, 0.5), (0, 0.3))

#: 美国联邦采购是官方一手记录：存在性几乎无疑，但它是"承诺"而不是"交付"，所以不给 1.0。
_CONFIDENCE = 0.9


def _importance(value: float | None) -> float:
    amount = float(value or 0)
    for floor, score in _IMPORTANCE_BANDS:
        if amount >= floor:
            return score
    return 0.3


def _money(value: float | None) -> str:
    if value is None:
        return "金额未知"
    return f"${float(value):,.0f}"


def _fpds_modified(row: dict) -> str | None:
    """FPDS 记录的最后修改时间（`payload.last_modified_date`，形如 `2026-07-06 11:34:37`）。

    返回 ISO 形式（空格换成 `T` 并补 UTC），拿不到就返回 None——**不猜**。
    """
    import json as _json

    payload = row.get("payload")
    if not payload:
        return None
    try:
        data = _json.loads(payload) if isinstance(payload, str) else dict(payload)
    except (ValueError, TypeError):
        return None
    raw = str(data.get("last_modified_date") or "").strip()
    if len(raw) < 10:
        return None
    stamp = raw.replace(" ", "T")
    # 只有"带日期时间但没写时区"才补 Z；写错会得到 `2026-07-06T11:34:37`（无时区），
    # 与第一次发现时间相减会抛 offset-naive/aware（第 172 轮踩过）。
    return stamp if ("+" in stamp or stamp.endswith("Z")) else stamp + "Z"


def _rows(db: str | Path, *, limit: int | None = None, since: str | None = None) -> list[dict[str, Any]]:
    if limit is not None and limit <= 0:
        return []
    path = Path(db)
    if not path.is_file():
        return []
    connection = sqlite3.connect(f"file:{path}?mode=ro", uri=True, timeout=30)
    connection.row_factory = sqlite3.Row
    try:
        sql = ("SELECT procurement_id, buyer, buyer_subagency, supplier, company_key, product_category, "
               "contract_value, period_start, period_end, source_url, available_at, matched_alias, payload "
               "FROM procurement_awards")
        args: list[Any] = []
        if since:
            sql += " WHERE COALESCE(period_start, available_at) >= ?"
            args.append(since)
        sql += " ORDER BY contract_value DESC, procurement_id DESC"
        if limit is not None:
            sql += " LIMIT ?"
            args.append(limit)
        try:
            return [dict(row) for row in connection.execute(sql, args)]
        except sqlite3.Error:
            return []
    finally:
        connection.close()


def collect(db: str | Path, *, limit: int | None = None, since: str | None = None) -> list[Event]:
    """Turn stored awards into events. Read-only against the intelligence store.

    `limit=None` covers every eligible award.  Measured read-only on production
    2026-12-30: medradar.sqlite held 1,218 awards with both supplier and buyer,
    radar.db held 328 procurement events, and the scheduled `--limit 300`
    window (ordered by contract_value DESC) contained exactly those 300 already
    repaired events.  The remaining 28 events were all outside that window and
    all still carried the stale snapshot evidence timestamp.  A bounded sample
    remains available when explicitly requested; the default must not starve
    smaller-value contracts forever.
    """
    events: list[Event] = []
    for row in _rows(db, limit=limit, since=since):
        supplier = str(row.get("supplier") or "").strip()
        buyer = str(row.get("buyer") or "").strip()
        if not supplier or not buyer:
            continue
        value = row.get("contract_value")
        date = str(row.get("period_start") or row.get("available_at") or "")[:10] or None
        category = str(row.get("product_category") or "").strip()
        entities = [
            # 合同号进实体：同一供应商同一天可能拿到多份合同（实测 300 条观测只剩 214 条事件）。
            Entity(name=str(row.get("procurement_id") or "")[:120].strip() or supplier,
                   role="contract", raw=str(row.get("procurement_id") or "")),
            Entity(name=supplier, role="supplier", raw=supplier,
                   resolved_by="alias" if row.get("matched_alias") else "verbatim",
                   identifier=str(row.get("company_key") or "") or None),
            Entity(name=buyer, role="buyer", raw=buyer),
        ]
        title = f"{supplier} 获得 {buyer} 的采购合同 {_money(value)}"
        summary = (
            f"{buyer} 授予 {supplier} 一份采购合同，承诺金额 {_money(value)}"
            + (f"，品类「{category}」" if category else "")
            + "。Award Amount 是**承诺额**，不是交付额，也不是营收。"
        )
        events.append(Event(
            event_type="procurement_award",
            title=title[:300],
            summary=summary[:1200],
            entities=entities,
            evidence=[Evidence(
                url=str(row.get("source_url") or ""),
                source_type="usaspending",
                published_at=_fpds_modified(row),
                quote=(f"Award {row.get('procurement_id')} · {buyer} · {_money(value)}"
                       + (f" · {category}" if category else "")),
                location="spending_by_award",
            )],
            event_date=date,
            event_date_precision="day" if date else "unknown",
            # **不要用采集时刻充当公开发布时刻。** 第一版用了 `available_at`（"我们取到快照的那天"），
            # 结果 300 条事件的延迟全部恰好 12 小时，而履约期跨 2020–2026。USAspending 不暴露首次公开时间，
            # 所以这里是 None：延迟指标对这条车道应当回答"说不了"，而不是给一个对所有行都相同的数。
            # 第 173 轮：改用 FPDS 记录的**最后修改时间**（payload.last_modified_date）。
            # 它不是"首次公开时间"，但它是这条记录在源里存在的时间点；真实公开时刻 ≤ 它，
            # 所以算出来的延迟是我们真实延迟的**下界**（"我们最多慢了多少"），这一点写进 extra 供复核。
            # 仍**不**使用 `available_at`（我们取快照那天）——那是第 160 轮造出"300 条全是 12 小时"的原因。
            source_published_at=_fpds_modified(row),
            status="completed",
            confidence=_CONFIDENCE,
            importance=_importance(value),
            # 见模块文档：这是事后回捞，不是实时看到。
            discovery_phase="backfill",
            extra={
                "contract_value": value,
                "buyer_subagency": row.get("buyer_subagency"),
                "company_key": row.get("company_key"),
                "product_category": category or None,
                "date_basis": "period_start" if row.get("period_start") else "available_at",
            "latency_basis": "lower_bound_from_fpds_last_modified" if _fpds_modified(row) else None,
                "amount_basis": "obligation_not_revenue",
            },
        ))
    return events


def summarize(events: Iterable[Event]) -> dict[str, Any]:
    rows = list(events)
    values = [float((event.extra or {}).get("contract_value") or 0) for event in rows]
    return {
        "events": len(rows),
        "obligation_usd": round(sum(values), 2),
        "largest": max(values) if values else 0.0,
        "suppliers": len({event.entities[0].name for event in rows if event.entities}),
    }
