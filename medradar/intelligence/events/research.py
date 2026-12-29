"""D 网络（科研临床）：把 NIH 资助记录变成事件。

为什么是这条（round 128）
------------------------
四个科研源一直在采（nih_reporter 5,292 · crossref 12,961 · openalex 1,639 · europepmc 1,112），但**一条事件都没有**——
六网里 D 是最大的结构性空洞：有数据，没有"发生了什么"。

论文不能直接当事件（一篇论文不是一次行业变化），但**资助记录可以**：一笔新立项说明某个方向刚刚拿到了钱、谁在带队、
做的是什么。这是"行业变化"的早期证据，而且来源是官方记录，不是二手转述。

口径：
* `event_type=investment`（钱投向某个技术方向），`extra.funding_kind="nih_grant"` 标明是资助而非股权；
* 参与方：受资助机构 = `subject`（它是执行方），资助机构（NIH 下属院所）= `counterparty`；
* 日期用 `award_notice_date`（公告日），没有则退回 `project_start_date`，再没有就不造；
* `confidence=0.85`：官方记录，但"这笔钱改变了什么"还要时间；
* **去噪**：金额缺失或为 0 的记录仍保留（"立项了但金额未公布"本身是事实），但 importance 按金额分档，缺金额给低分。

不做的：不把论文摘要当突破，不把"某实验室发了文章"当行业事件。宁可 D 网络事件少，也不要噪声。
"""
from __future__ import annotations

import json
import sqlite3
from datetime import datetime, timezone
from typing import Iterable

from .schema import Entity, Event, Evidence

SOURCE_ID = "nih_reporter"

#: 器械相关词。NIH 的资助池里大部分与器械无关（心理健康、行为干预……），把它们全收进来会把雷达变成科研经费流水。
#: 只收题目里点明装置/技术/影像/材料的项目——**这是过滤器，不是能力声明**：题目没写器械的器械项目会被漏掉，
#: 这条限制要写在报告里，不能假装覆盖完整。
DEVICE_TERMS = (
    "catheter", "stent", "implant", "prosthes", "sensor", "wearable", "ultrasound", "mri", "ct ",
    "imaging", "endoscop", "robot", "laparoscop", "ablation", "pacemaker", "defibrillat", "insulin pump",
    "microfluidic", "biosensor", "biomaterial", "hydrogel", "scaffold", "3d-print", "3d print", "bioprint",
    "assistive device", "exoskeleton", "prosthetic", "dialysis", "ventilator", "monitor", "coating",
    "nanoparticle", "electrode", "optogenetic", "brachytherapy", "guidewire", "cannula", "surgical",
)


def is_device_related(title: str) -> bool:
    low = f" {str(title or '').lower()} "
    return any(term in low for term in DEVICE_TERMS)


def project_key(project_num: str) -> str:
    """同一个课题的多次资助（`5R01MH134833-02` / `-03`）是同一件事，只留一条。去掉末尾的 -NN。"""
    text = str(project_num or "").strip()
    base, _, tail = text.rpartition("-")
    return base if base and tail.isdigit() else text


def _moment(value: object) -> datetime | None:
    if not value:
        return None
    try:
        stamp = datetime.fromisoformat(str(value).replace("Z", "+00:00"))
    except ValueError:
        return None
    return stamp if stamp.tzinfo else stamp.replace(tzinfo=timezone.utc)


def _importance(amount: float | None) -> float:
    """金额分档。缺金额不假装小——给一档"未知"，比按 0 处理诚实。"""
    if amount is None:
        return 0.35
    if amount >= 2_000_000:
        return 0.70
    if amount >= 750_000:
        return 0.60
    if amount >= 250_000:
        return 0.50
    return 0.40


# 第 208 轮：**按公告日排，不按采集时间排**。
# 实测（tc 2026-12-09）：这条道有 5,402 条观测、近 3 天进了 110 条，采集完全正常，
# 但事件停在 2026-09-17 达 83 天。原因不是上游没数据——全库 `award_notice_date` 最新到 **2026-11-18**，
# 有 5 条记录的公告日比事件的最后一条还新。它们采集于 2026-11-24，而旧排序取的是
# `first_observed_at DESC` 的前 N 条；窗口被 2026-12-08 采集的「无日期」记录（最近 120 条里 104 条）
# 占满，那 5 条**永远排不进去**——不管跑多少轮、limit 调多大。这是个死循环，不是慢。
def observations(db: str, *, source: str = SOURCE_ID, limit: int | None = None) -> list[dict]:
    """读该来源观测及其 payload。只读；省略 limit 扫描全部，显式正数保留为有界抽样。

    2026-12-30 生产只读：5,418 条观测按公告日排序取最新400条，只有106条通过器械相关过滤，
    生产已有186个distinct project key中有80个在该窗口外；全量可得到1,086个合格项目。
    固定 top-N 会永久饿死较旧或公告日较早的合格资助，不能作为完整覆盖。
    """
    if limit is not None and limit <= 0:
        return []
    conn = sqlite3.connect(f"file:{db}?mode=ro", uri=True, timeout=60)
    try:
        sql = (
            "SELECT o.observation_id, o.source_record_id, o.record_type, o.title, o.source_url, o.first_observed_at,"
            " (SELECT payload FROM observation_version v WHERE v.observation_id = o.observation_id"
            "  ORDER BY v.version_seq DESC LIMIT 1) AS p"
            " FROM observation o WHERE o.source = ?"
            " ORDER BY COALESCE(json_extract(p, '$.award_notice_date'),"
            "                   json_extract(p, '$.project_start_date'), '') DESC,"
            "          o.first_observed_at DESC, o.observation_id DESC"
        )
        args: list[object] = [source]
        if limit is not None:
            sql += " LIMIT ?"
            args.append(int(limit))
        rows = conn.execute(sql, args).fetchall()
    finally:
        conn.close()
    out: list[dict] = []
    for row in rows:
        payload: dict = {}
        if row[6]:
            try:
                payload = json.loads(row[6])
            except ValueError:
                payload = {}
        out.append({"observation_id": row[0], "record_id": row[1], "record_type": row[2], "title": row[3],
                    "url": row[4], "first_observed_at": row[5], "payload": payload})
    return out


def event_from_grant(item: dict) -> Event | None:
    """一条 NIH 资助记录 → 一条事件。信息不足就返回 None（不造）。"""
    payload = item.get("payload") or {}
    title = (item.get("title") or "").strip()
    organization = str(payload.get("organization") or "").strip()
    project = str(payload.get("project_num") or item.get("record_id") or "").strip()
    if not title or not organization or not project:
        return None

    notice = _moment(payload.get("award_notice_date"))
    start = _moment(payload.get("project_start_date"))
    when = notice or start
    amount_raw = payload.get("award_amount")
    amount = None
    if amount_raw not in (None, ""):
        try:
            amount = float(amount_raw)
        except (TypeError, ValueError):
            amount = None

    agency = str(payload.get("agency") or "NIH").strip()
    pis = payload.get("principal_investigators") or []
    if isinstance(pis, str):
        pis = [pis]
    pis = [str(p).strip() for p in pis if str(p).strip()]

    entities = [Entity(name=organization, role="subject", raw=organization),
                Entity(name=agency, role="counterparty", raw=agency)]
    extra = {
        "funding_kind": "nih_grant",
        "project_num": project,
        "agency": agency,
        "fiscal_year": payload.get("fiscal_year"),
        "award_amount_usd": amount,
        "principal_investigators": pis[:5],
        "project_start_date": payload.get("project_start_date"),
        "project_end_date": payload.get("project_end_date"),
        "observation_id": item.get("observation_id"),
        "evidence_basis": "NIH RePORTER 资助记录（官方），金额单位为美元",
    }
    evidence = [Evidence(
        url=str(item.get("url") or ""), source_type="nih_reporter",
        published_at=when.date().isoformat() if when else None,
        quote=f"{agency} · {project} · {amount if amount is not None else '金额未公布'}",
        location="NIH RePORTER 项目记录",
    )]
    return Event(
        event_type="investment",
        title=f"{organization} 获 {agency} 资助 · {title[:120]}",
        summary=f"NIH 立项 {project}（{extra['fiscal_year'] or '财年未知'}）"
                f"{'，金额 $' + format(amount, ',.0f') if amount is not None else '，金额未公布'}。"
                f"研究题目：{title[:160]}",
        entities=entities,
        evidence=evidence,
        event_date=when.date().isoformat() if when else None,
        event_date_precision="day" if when else "unknown",
        source_published_at=when.isoformat() if when else None,
        status="announced",
        confidence=0.85,
        importance=_importance(amount),
        extra=extra,
    )


def collect(db: str, *, limit: int | None = None) -> tuple[list[Event], dict[str, str]]:
    """返回（事件, 失败）。失败按原因归类，不吞。"""
    failures: dict[str, str] = {}
    events: list[Event] = []
    try:
        items = observations(db, limit=limit)
    except sqlite3.Error as error:
        failures[SOURCE_ID] = f"读不到观测表：{type(error).__name__}: {error}"
        return [], failures
    skipped = 0
    off_topic = 0
    seen: set[str] = set()
    for item in items:
        if str(item.get("record_type") or "") != "grant_award":
            skipped += 1
            continue
        if not is_device_related(item.get("title") or ""):
            off_topic += 1
            continue
        event = event_from_grant(item)
        if event is None:
            skipped += 1
            continue
        key = project_key(event.extra.get("project_num") or "")
        if key in seen:
            skipped += 1
            continue
        seen.add(key)
        events.append(event)
    failures["filter"] = (f"器械相关 {len(events)} 条 · 题目未提器械 {off_topic} 条（过滤掉，不是没有）"
                          f" · 同课题重复/字段不全 {skipped} 条")
    return events, failures


if __name__ == "__main__":  # pragma: no cover - 手工探查用
    import sys

    found, why = collect(sys.argv[1] if len(sys.argv) > 1 else "/srv/medradar/data/radar/radar.db", limit=20)
    print(f"  事件 {len(found)} 条 · {why}")
    for event in found[:5]:
        print(f"    {event.event_date} · {event.title[:80]}")
