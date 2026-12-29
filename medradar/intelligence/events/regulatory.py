"""监管增量：不是"我们有多少条历史注册记录"，而是"监管今天做了什么"。

Round 117. Network C had a big historical table and no incremental perception. This module reads the regulator's own records for a **rolling
window**, and it refuses to pretend the window is fresh when the source is behind:

* openFDA's newest data trails the system clock by days. Measured this round: 510(k) `decision_date` has **3,035** records in 2026 and **500** in
  Oct–Dec, but a "last 7 days" query answers **404 No matches** — because the frontier is a few days behind. So the window widens (7 → 30 → 90 → 365)
  until rows appear, and the newest date actually seen is reported as `frontier`. A source that is 5 days behind says so instead of inventing a number.
* Date columns come back as `YYYY-MM-DD` while the query syntax wants `YYYYMMDD`; mixing them silently returns 404, which reads like "no news".

Every event here is a **regulator's own record** — 510(k) clearance, recall, MDR report — so confidence is high (0.85–0.9) and the evidence is the
openFDA query URL plus the record's own identifier. That is the opposite of the RSS lead layer, where the ceiling is 0.45.
"""
from __future__ import annotations

import json
import urllib.error
import urllib.parse
import urllib.request
from dataclasses import dataclass
from datetime import date, datetime, timedelta, timezone
from typing import Iterable

from .entity_alias import canonical, is_known
from .schema import Entity, Event, Evidence

USER_AGENT = "MedRadar research (founder@medradar.icu)"
BASE = "https://api.fda.gov/device/{endpoint}.json"

#: (endpoint, date field, event type, confidence, importance)
SOURCES: tuple[tuple[str, str, str, float, float], ...] = (
    ("510k", "decision_date", "regulatory_approval", 0.90, 0.55),
    # Round 165: PMA（上市前批准及其补充）此前**有观测、没有事件**——台账里 999 条 openfda_pma 观测、0 条事件。
    # 它是 C 网络里最重的一类信号：III 类器械进入市场的那一次批准。重要性高于 510(k)（后者是中低风险通道）。
    ("pma", "decision_date", "regulatory_approval", 0.90, 0.65),
    ("recall", "event_date_posted", "safety_event", 0.90, 0.70),
    ("event", "date_received", "safety_event", 0.85, 0.60),
)

#: 窗口阶梯：先从最近的开始，取不到就放宽。宽到 365 天还没有数据，说明这个源这段时间真的没有增量（或已失效），要如实报告。
WINDOWS = (7, 30, 90, 365)


@dataclass
class WindowResult:
    endpoint: str
    rows: list[dict]
    window_days: int
    frontier: str | None


def _compact(day: date) -> str:
    return day.strftime("%Y%m%d")


def _query(endpoint: str, date_field: str, start: date, end: date, *, limit: int = 50,
           skip: int = 0, timeout: float = 45.0) -> list[dict]:
    """一次 openFDA 查询。返回空列表代表"这个窗口没有记录"，不是错误。"""
    # openFDA 的日期范围语法里，`+TO+` 必须是**字面加号**。用 urlencode 会把它变成 `%2B`，服务端解析失败并答 **500**——
    # 这个 500 与非空数据无关：实测同一窗口手写 `+` 返回 200，urlencode 返回 500。所以查询串手写，只对值做最小转义。
    query = f"{date_field}:%5B{_compact(start)}+TO+{_compact(end)}%5D"
    # Round 742 (R32). **Sort by the date field, descending.**
    #
    # Measured 2026-12-11: `openfda_maude` was 18 days behind its own source (upstream newest 2026-10-30, ours
    # 2026-10-12). The 90-day window asked for 50 rows with no sort, so openFDA returned the fifty records it
    # happened to pick - which ended at 2026-10-06. We were reading an arbitrary page of a wide window and
    # calling its last row the frontier. With `sort=date_received:desc` the same window starts at the newest
    # record, so the frontier is real and the window can be widened without losing the present.
    sort = f"&sort={date_field}:desc"
    url = BASE.format(endpoint=endpoint) + f"?search={query}&limit={int(limit)}&skip={int(skip)}{sort}"
    request = urllib.request.Request(url, headers={"User-Agent": USER_AGENT})
    try:
        with urllib.request.urlopen(request, timeout=timeout) as response:
            payload = json.loads(response.read())
    except urllib.error.HTTPError as error:
        if error.code == 404:  # openFDA 对"没有匹配"答 404
            return []
        raise RuntimeError(f"openFDA {endpoint}: HTTP {error.code}") from error
    return list(payload.get("results") or [])


def _paged_rows(endpoint: str, date_field: str, start: date, end: date, page_limit: int) -> list[dict]:
    """Fetch one bounded window, paging until the API page is short or the safety cap is hit."""
    rows = []
    skip = 0
    # Page the whole window; a single 50-row page used to skip everything older than the newest 50.
    while len(rows) < 5000 and skip <= 25000:
        page = _query(endpoint, date_field, start, end, limit=page_limit, skip=skip)
        if not page:
            break
        rows.extend(page)
        if len(page) < page_limit:
            break
        skip += len(page)
    return rows


def collect_endpoint(endpoint: str, date_field: str, *, days: int = 7, limit: int = 50,
                     today: date | None = None, since: date | None = None,
                     until: date | None = None) -> WindowResult:
    """按窗口阶梯取数，返回记录与实际使用的窗口、以及数据前沿。

    Deliberate historical backfill can pass an explicit inclusive ``since``/``until``
    window. In that mode no roll-forward widening happens: an empty answer means the
    requested history had no rows, not that a newer window should be substituted.
    """
    page_limit = min(max(1, int(limit)), 999)
    if since is not None:
        end = until or today or datetime.now(timezone.utc).date()
        if since > end:
            raise ValueError(f"since {since.isoformat()} is after until {end.isoformat()}")
        rows = _paged_rows(endpoint, date_field, since, end, page_limit)
        dates = sorted(str(row.get(date_field) or "") for row in rows)
        return WindowResult(endpoint=endpoint, rows=rows, window_days=(end - since).days + 1,
                            frontier=dates[-1] if dates and dates[-1] else None)
    if until is not None:
        raise ValueError("until requires an explicit since")
    end = today or datetime.now(timezone.utc).date()
    for window in (days, *[w for w in WINDOWS if w > days]):
        start = end - timedelta(days=window)
        rows = _paged_rows(endpoint, date_field, start, end, page_limit)
        if rows:
            stamp = date_field
            dates = sorted(str(row.get(stamp) or "") for row in rows)
            return WindowResult(endpoint=endpoint, rows=rows, window_days=window,
                                frontier=dates[-1] if dates and dates[-1] else None)
    return WindowResult(endpoint=endpoint, rows=[], window_days=WINDOWS[-1], frontier=None)


def _iso_date(value: str | None) -> str | None:
    """把 `20260907` 或 `2026-09-07` 统一成 `YYYY-MM-DD`；认不出就返回原值。"""
    text = str(value or "").strip()
    if len(text) == 8 and text.isdigit():
        return f"{text[:4]}-{text[4:6]}-{text[6:]}"
    return text or None


def _phase(published: str | None) -> str:
    if not published:
        return "backfill"
    text = str(published).strip()
    try:
        # MAUDE 的 `date_received` 是紧凑格式 `20261006`，510(k)/召回是 `2026-11-19`——两种都要认，否则一律被当成 backfill。
        moment = (datetime.strptime(text, "%Y%m%d") if len(text) == 8 and text.isdigit()
                  else datetime.fromisoformat(text.replace("Z", "+00:00")))
    except ValueError:
        return "backfill"
    if moment.tzinfo is None:
        moment = moment.replace(tzinfo=timezone.utc)
    return "live" if (datetime.now(timezone.utc) - moment).total_seconds() <= 48 * 3600 else "backfill"


def _manufacturer_entity(name: str | None, fallback: str) -> Entity:
    """Attach a canonical identifier only when the curated alias table knows this name.

    Keep the source name and role unchanged so Event.event_id remains stable. Unknown or
    subsidiary-specific names stay verbatim: a shared brand prefix is not proof that an
    arbitrary legal entity is the same organization.
    """
    raw = str(name or "").strip()
    label = raw or fallback
    if raw and is_known(raw):
        return Entity(name=label, role="manufacturer", raw=raw,
                      identifier=canonical(raw), resolved_by="alias")
    return Entity(name=label, role="manufacturer", raw=raw)


def _events_from_510k(rows: Iterable[dict], *, window: int) -> list[Event]:
    out = []
    for row in rows:
        applicant = str(row.get("applicant") or "").strip()
        device = str(row.get("device_name") or "").strip()
        number = str(row.get("k_number") or "").strip()
        decided = str(row.get("decision_date") or "").strip()
        code = str(row.get("decision_code") or "").strip()
        if not number or not decided:
            continue
        # openFDA's device/510k feed also carries De Novo grants (k_number DEN*, decision_code DENG).
        # CUA matrix 2026-12-29: DEN260005 was published as a 510(k) clearance. Keep the grant visible
        # as a marketing authorization but name its actual pathway.
        is_denovo = code.upper() == "DENG" or number.upper().startswith("DEN")
        title = (f"{applicant} 获 FDA De Novo 授权 {number}：{device[:60]}" if is_denovo
                 else f"{applicant} 获 510(k) 清关 {number}：{device[:60]}")
        summary = ((f"FDA De Novo grant · {row.get('clearance_type') or ''} · {device[:120]}") if is_denovo
                   else f"FDA 510(k) clearance · {row.get('clearance_type') or ''} · {device[:120]}")
        out.append(Event(
            event_type="regulatory_approval",
            title=title,
            summary=summary,
            entities=[_manufacturer_entity(applicant, "（无申请人）")],
            evidence=[Evidence(url=BASE.format(endpoint="510k") + f"?search=k_number:{number}", source_type="openfda_510k",
                               published_at=decided, quote=f"k_number={number} decision_date={decided}",
                               location="openFDA device/510k")],
            event_date=decided, event_date_precision="day", source_published_at=decided,
            status="completed", confidence=0.90, importance=0.55,
            discovery_phase=_phase(decided),
            extra={"k_number": number, "window_days": window, "device_name": device,
                   "decision_code": code or None, "pathway": "de_novo" if is_denovo else "510k",
                   "product_code": str(row.get("product_code") or "").strip().upper() or None},
        ))
    return out


def _events_from_pma(rows: Iterable[dict], *, window: int) -> list[Event]:
    """PMA 决定 → regulatory_approval 事件。补充（S 号）也是事件：换适应症、换型号都算一次监管变化。"""
    out = []
    for row in rows:
        applicant = str(row.get("applicant") or "").strip()
        trade = str(row.get("trade_name") or "").strip()
        number = str(row.get("pma_number") or "").strip()
        supplement = str(row.get("supplement_number") or "").strip()
        decided = str(row.get("decision_date") or "").strip()
        code = str(row.get("decision_code") or "").strip()
        supplement_type = str(row.get("supplement_type") or "").strip()
        if not number or not decided:
            continue
        label = f"{number}" + (f"/{supplement}" if supplement else "")
        # OK30 / 30-Day Notice is a manufacturing-change notification, not a PMA approval.
        # Matrix audit 2026-12-29: 63/97 PMA rows in the window were OK30 and all 63 were told
        # they had "获 PMA 批准". Do not let the feed's row shape redefine the regulatory action.
        is_notice = code.upper() == "OK30" or supplement_type.lower() == "30-day notice"
        title = (f"{applicant} PMA 30 天变更通知 {label}（非批准）：{trade[:60]}" if is_notice
                 else f"{applicant} 获 PMA 批准 {label}：{trade[:60]}")
        summary = ((f"FDA PMA 30-Day Notice · decision code {code or 'OK30'} · 非批准 · {trade[:120]}")
                   if is_notice else
                   (f"FDA PMA decision {code or '（未给决定码）'} · {trade[:120]}"
                    + (f" · 补充 {supplement}" if supplement else "")))
        out.append(Event(
            event_type="other" if is_notice else "regulatory_approval",
            title=title,
            summary=summary,
            entities=[_manufacturer_entity(applicant, "（无申请人）")],
            evidence=[Evidence(url=BASE.format(endpoint="pma") + f"?search=pma_number:{number}",
                               source_type="openfda_pma",
                               published_at=decided,
                               quote=f"pma_number={number} decision_date={decided} decision_code={code}",
                               location="openFDA device/pma")],
            event_date=decided, event_date_precision="day", source_published_at=decided,
            status="completed", confidence=0.90, importance=0.35 if is_notice else 0.65,
            discovery_phase=_phase(decided),
            extra={"pma_number": number, "supplement_number": supplement or None,
                   "decision_code": code or None, "supplement_type": supplement_type or None,
                   "regulatory_action": "30day_notice" if is_notice else "approval",
                   "window_days": window, "trade_name": trade,
                   "product_code": str(row.get("product_code") or "").strip().upper() or None},
        ))
    return out


def _events_from_recall(rows: Iterable[dict], *, window: int) -> list[Event]:
    out = []
    for row in rows:
        firm = str(row.get("recalling_firm") or "").strip()
        product = str(row.get("product_description") or "").strip()
        # 第 347 轮（Dot #926）。**三个时间、两个编号分开**：
        #   event_date_initiated  厂商发起召回的日子       → event_date（事件发生时间）
        #   event_date_posted     FDA 公开这条记录的日子   → source_published_at（来源发布时间）
        #   first_detected_at     本站发现它的时刻         → events 层按入库时间记
        # 旧代码把 posted 同时写进两个字段，把「什么时候发生的」换成了「FDA 什么时候挂上网」。
        # 实测 TREO（Z-0611-2027）：initiated 2026-11-03、posted 2026-12-04，旧代码只留下 12-04。
        # 编号：product_res_number 是这条**产品记录**；res_event_number 是一次**召回行动**的号，
        # 一条行动可覆盖多条产品记录——旧代码在缺 product_res_number 时拿它当记录号，链接因此指向不存在的记录。
        number = str(row.get("product_res_number") or "").strip()
        initiated = str(row.get("event_date_initiated") or "").strip()
        posted = str(row.get("event_date_posted") or "").strip()
        occurred = initiated or posted
        published = posted or initiated
        if not number or not occurred:
            continue
        out.append(Event(
            event_type="safety_event",
            title=f"{firm} 召回 {product[:56]}（{number}）",
            summary=f"FDA 召回 · 原因：{row.get('root_cause_description') or '未列'} · {product[:120]}",
            entities=[_manufacturer_entity(firm, "（无企业名）")],
            evidence=[Evidence(url=BASE.format(endpoint="recall") + f"?search=product_res_number:{number}",
                               source_type="openfda_recall", published_at=published,
                               quote=(f"product_res_number={number}"
                                      f" event_date_initiated={initiated or 'NULL'}"
                                      f" event_date_posted={posted or 'NULL'}"),
                               location="openFDA device/recall")],
            event_date=occurred, event_date_precision="day", source_published_at=published,
            status="completed", confidence=0.90, importance=0.70,
            discovery_phase=_phase(occurred),
            extra={"recall_number": number, "window_days": window, "product": product,
                   "root_cause": row.get("root_cause_description"),
                   "event_date_initiated": initiated or None,
                   "event_date_posted": posted or None,
                   "recall_event_number": str(row.get("res_event_number") or "").strip() or None,
                   "cfres_id": str(row.get("cfres_id") or "").strip() or None},
        ))
    return out


def _events_from_maude(rows: Iterable[dict], *, window: int) -> list[Event]:
    out = []
    for row in rows:
        devices = row.get("device") or [{}]
        device = devices[0] if isinstance(devices, list) and devices else {}
        maker = str((device or {}).get("manufacturer_d_name") or "").strip()
        key = str(row.get("mdr_report_key") or "").strip()
        received = str(row.get("date_received") or "").strip()
        if not key or not received:
            continue
        kind = str(row.get("event_type") or "").strip()
        out.append(Event(
            event_type="safety_event",
            title=f"{maker or '（无厂商）'} MDR {key}（{kind or '不良事件'}）",
            summary=f"FDA MAUDE 不良事件报告 · 类型 {kind or '未列'}",
            entities=[_manufacturer_entity(maker, "（无厂商）")],
            evidence=[Evidence(url=BASE.format(endpoint="event") + f"?search=mdr_report_key:{key}",
                               source_type="openfda_maude", published_at=_iso_date(received),
                               quote=f"mdr_report_key={key} date_received={received}",
                               location="openFDA device/event")],
            # MAUDE 的 `date_received` 是紧凑 `20260907`，其余源是 ISO `2026-11-20`。写库前统一成 ISO——
            # 事件库里两种格式混放会让排序、延迟计算和页面展示各错一次（round 120 审计时发现）。
            # 第 198 轮：`received` 是 FDA 的紧凑日期（`20261006`），与所有其它源的 `2026-10-06`
            # 不一致——库里混着两种形状，任何按日期排序/比较/算天数的地方都会静默出错
            # （第 197 轮就因此把 maude 算成「64 天前」）。**统一成 ISO。**
            event_date=_iso_date(received), event_date_precision="day",
            source_published_at=_iso_date(received),
            status="completed", confidence=0.85, importance=0.60,
            discovery_phase=_phase(received),
            extra={"mdr_report_key": key, "window_days": window, "event_type_raw": kind},
        ))
    return out


_BUILDERS = {
    "510k": _events_from_510k,
    "pma": _events_from_pma,
    "recall": _events_from_recall,
    "event": _events_from_maude,
}


def collect(*, days: int = 7, limit: int = 50, today: date | None = None,
            since: date | None = None, until: date | None = None) -> tuple[list[Event], list[WindowResult]]:
    """取监管表增量；显式 since/until 用于可复跑的定向历史回填。"""
    events: list[Event] = []
    windows: list[WindowResult] = []
    for endpoint, date_field, _type, _conf, _imp in SOURCES:
        result = collect_endpoint(endpoint, date_field, days=days, limit=limit, today=today,
                                  since=since, until=until)
        windows.append(result)
        builder = _BUILDERS[endpoint]
        events.extend(builder(result.rows, window=result.window_days))
    return events, windows
