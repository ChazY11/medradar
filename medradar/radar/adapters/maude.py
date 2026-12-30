"""MAUDE adapter - FDA device adverse-event reports, narrative included.

Why this source matters more than a market estimate
---------------------------------------------------
MAUDE is the only public corpus in which a clinician or a manufacturer describes, in free
text, *how* a device failed: "when catheter was removed from the artery, after the third
pass, the balloon and spring tip were missing". 513,481 device event reports are currently
indexed through openFDA. Nobody sells this as an engineering corpus, and a design engineer
cannot get it from any market-intelligence platform.

Time semantics, stated because a safety record is the easiest place to invent freshness:

* ``date_of_event`` is when the event happened. It is the record's ``event_at``.
* ``date_received`` is when FDA received the report. It is the incremental bound, because
  that is the only date that is monotonic in the feed.
* ``date_added`` is when the record entered the MAUDE database. It is used as
  ``published_at`` - the closest thing to "a member of the public could have read this" -
  and it is labelled as a database-add date in ``extra``, not as a publication timestamp.
  This is a real advantage over 510(k)/PMA, which publish no such field at all.
* ``first_observed_at`` is still written by the ledger from the real clock, so a 1997 report
  first seen today is honestly both.
"""

from __future__ import annotations
from ..watermark import utc_today

from datetime import date, timedelta
from typing import Any, Mapping, Sequence

from ..adapter import CollectContext
from ..http import OPENFDA_MAX_LIMIT_WITHOUT_KEY, with_openfda_key
from ..records import (
    PRECISION_DATE,
    MappingResult,
    Page,
    RawRecord,
    Scope,
    normalize_moment,
)

DEFAULT_BASE = "https://api.fda.gov"
ENDPOINT = "/device/event.json"
#: openFDA refuses limit=1000 from an unidentified client (measured 2026-11-21:
#: 999 -> 200, 1000 -> 403 API_KEY_MISSING). One shared constant, one place to change.
PAGE_SIZE = OPENFDA_MAX_LIMIT_WITHOUT_KEY
WINDOW_DAYS = 30
#: openFDA refuses `skip` above 25,000: measured 2026-12-05, `skip=25000` answers 200 and
#: `skip=25001` answers 400 with `"Skip value must 25000 or less."` The cap below used to be
#: 40,000, which is 15,000 past the wall - so the "row cap reached, resume next cycle" guard could
#: never fire, and a cursor that had once advanced past 25,000 returned 400 on every attempt
#: forever. That is the whole of `openfda_maude`'s 580 consecutive failures with
#: `watermark: null, last_success: null`: the guard was set beyond the limit it was guarding.
#:
#: The cap must stay under the skip ceiling so the guard fires *before* the API refuses, which
#: ends the scope with `next_cursor=None` and lets the next cycle open a fresh window from the
#: watermark instead of resuming a dead cursor.
MAX_ROWS_PER_SCOPE = 20_000

#: 近期车道的窗口天数。ENG-250：90 天足够覆盖 FDA 的录入滞后，且一轮能取完。
RECENT_DAYS = 90

#: The fields that constitute one event's content. The ledger hashes exactly these, so a
#: re-fetch of an unchanged report is idempotent and an FDA correction is a new version.
_FIELDS = (
    "mdr_report_key", "report_number", "event_type", "date_of_event", "date_received",
    "date_report", "date_added", "mdr_report_key", "manufacturer_name", "product_problems",
    "type_of_report", "report_source_code", "adverse_event_flag",
)

_TEXT_TYPES = (
    "Description of Event or Problem",
    "Manufacturer Narrative",
    "Additional Manufacturer Narrative",
)


def _plain(value: Any) -> str:
    """Unescape entities, strip real HTML tags, remove zero-width and collapse spaces."""
    import html
    import re

    text = html.unescape(str(value or ""))
    text = re.sub(r"</?[A-Za-z][^>]*>", " ", text)
    text = re.sub(r"[\u200b\u200c\u200d\ufeff]", "", text)
    return " ".join(text.split())


class MaudeAdapter:
    source_id = "openfda_maude"
    label = "FDA device adverse events (MAUDE, openFDA)"
    adapter_version = "radar-maude-1"
    declared_cadence_hours = 24.0
    record_types = ("regulatory_record",)

    def __init__(
        self,
        taxonomy,
        *,
        base: str = DEFAULT_BASE,
        product_codes: Sequence[str] | None = None,
        page_size: int = PAGE_SIZE,
        max_rows: int = MAX_ROWS_PER_SCOPE,
    ) -> None:
        self.taxonomy = taxonomy
        self.base = base.rstrip("/")
        self.product_codes = tuple(product_codes or _codes_from(taxonomy))
        self.page_size = min(int(page_size), OPENFDA_MAX_LIMIT_WITHOUT_KEY)
        self.max_rows = int(max_rows)

    # --------------------------------------------------------------------- plan
    def plan(self, ctx: CollectContext) -> list[Scope]:
        # ENG-250 实测：上游 MAUDE 共 **26,849,547** 条，我方 26,921 条（0.1%）。
        # 原策略只按 `date_received` **升序**从 1997 往回扫、每轮上限 20,000 行，
        # 算下来还需要 **1,341 轮**才能扫到今天——对一个雷达产品，这等于永远看不到现在。
        # 所以分成两条车道：**近期车道先跑**（最近 90 天，倒序），历史回填照旧慢推。
        return [Scope("recent"), Scope("window")]

    # -------------------------------------------------------------------- fetch
    def fetch_page(self, ctx: CollectContext, scope: Scope, cursor: str | None) -> Page:
        if scope.scope_id not in ("window", "recent"):
            raise ValueError(f"unknown scope {scope.scope_id!r}")
        skip = int(cursor or 0)
        if skip >= self.max_rows:
            return Page(records=[], next_cursor=None, watermark=ctx.watermark,
                        note=f"row cap {self.max_rows} reached; resume in a later cycle")
        end = utc_today().isoformat()
        if scope.scope_id == "recent":
            # 近期车道：窗口固定在最近 RECENT_DAYS 天、**倒序**取最新的报告。
            # 它不推进水位（水位属于历史回填），只保证「昨天发生的」今天就在库里。
            since = (utc_today() - timedelta(days=RECENT_DAYS)).isoformat()
            descending = True
        else:
            # 历史回填车道：从水位往后（升序）推。
            since = _window_start(ctx.watermark)
            descending = False
        # Round 117：这里曾连续失败 **692 次**，原因是 watermark 已经走到（或越过）今天，于是窗口变成
        # `[20261207 TO 20261206]` —— 一个倒置区间，openFDA 判 **400 Bad Request**。区间为空时不该发请求：
        # 没有新窗口就是"没有新记录"，不是"这个源坏了"。
        if since and since >= end:
            return Page(records=[], next_cursor=None, watermark=ctx.watermark,
                        note=f"no window to query: watermark {since} has reached {end}")
        # Round 117：`date_received` 只认**紧凑日期**。实测同一查询：`[2026-11-17 TO 2026-12-06]` → **404**，
        # `[20261017 TO 20261106]` → **200**。`_window_start()` 返回的是 ISO 带破折号格式，于是每一次带下界的采集
        # 都"没有匹配"，连续失败 693 次，而错误被记成 FETCH_FAILED 400——一个格式问题伪装成网络/凭据问题。
        since_compact = str(since).replace("-", "") if since else None
        end_compact = str(end).replace("-", "")
        clause = (f"date_received:[{since_compact} TO {end_compact}]" if since_compact
                  else f"date_received:[* TO {end_compact}]")
        if self.product_codes:
            codes = " OR ".join(f'device.device_report_product_code:"{code}"'
                                for code in self.product_codes)
            clause = f"({codes}) AND {clause}"
        params = with_openfda_key({
            "search": clause, "limit": self.page_size, "skip": skip,
            # 近期车道倒序取最新；历史回填保持升序（否则水位会倒退）。
            "sort": "date_received:desc" if descending else "date_received:asc",
        })
        try:
            data = ctx.fetcher.get_json(self.base + ENDPOINT, params=params, allow_not_found=True)
        except Exception as error:  # noqa: BLE001
            # Round 117：实测 checkpoint 里存着 `skip=25974`，而窗口收窄后只有 173 条记录——**skip 超出结果集**，
            # openFDA 答 400（实测 skip=30000 → 400，skip=25000 → 200）。这与 openalex 的过期游标同类：
            # 恢复态失效不等于源坏了，应当从 0 重开这一片，而不是把整个来源判死（此前连续失败 694 次）。
            from ..http import FetchError

            if skip == 0 or not isinstance(error, FetchError):
                raise
            params["skip"] = 0
            data = ctx.fetcher.get_json(self.base + ENDPOINT, params=params, allow_not_found=True)
            skip = 0
        rows = _results(data)
        total = _total(data)
        records = [record for row in rows if (record := self._record(row))]
        advance = skip + len(rows)
        next_cursor = str(advance) if len(rows) >= self.page_size and advance < total else None
        return Page(
            records=records,
            next_cursor=next_cursor,
            # 近期车道**不碰水位**：水位属于历史回填的进度，近期车道只补最新。
            watermark=None if descending else (_max_received(rows) or ctx.watermark),
                watermark_inclusive=(not descending) and bool(_max_received(rows)),
            note=f"MAUDE date_received window since {since or 'unbounded'}: "
                 f"{len(rows)} of {total} rows",
        )

    # ------------------------------------------------------------------- record
    def _record(self, raw: Mapping[str, Any]) -> RawRecord | None:
        key = str(raw.get("mdr_report_key") or "").strip()
        if not key:
            return None
        devices = raw.get("device") or []
        first = devices[0] if isinstance(devices, list) and devices else {}
        if not isinstance(first, Mapping):
            first = {}
        brand = _plain(first.get("brand_name") or "")
        generic = _plain(first.get("generic_name") or "")
        manufacturer = (
            _plain(first.get("manufacturer_d_name") or "")
            or _plain(raw.get("manufacturer_name") or "")
        )
        report_number = str(raw.get("report_number") or "").strip()
        event = normalize_moment(raw.get("date_of_event"))
        received = normalize_moment(raw.get("date_received"))
        added = normalize_moment(raw.get("date_added"))
        event_type = _plain(raw.get("event_type") or "")
        problems = [str(value) for value in (raw.get("product_problems") or []) if value]
        narratives, skipped = _narratives(raw)

        title = brand or generic or f"MDR {report_number or key}"
        if event_type:
            title = f"{event_type}: {title}"

        return RawRecord(
            source=self.source_id,
            source_record_id=f"mdr:{key}",
            official_identifier=report_number or key,
            record_type="regulatory_record",
            title=title[:400],
            url=(
                "https://www.accessdata.fda.gov/scripts/cdrh/cfdocs/cfMAUDE/detail.cfm"
                f"?mdrfoi__id={key}"
            ),
            event_at=event[0] or received[0],
            event_at_precision=event[1] if event[0] else received[1],
            published_at=added[0],
            published_at_precision=added[1] if added[0] else PRECISION_DATE,
            payload={
                "mdr_report_key": key,
                "report_number": report_number,
                "event_type": event_type,
                "date_of_event": raw.get("date_of_event"),
                "date_received": raw.get("date_received"),
                "date_added": raw.get("date_added"),
                "manufacturer": manufacturer,
                "brand_name": brand,
                "generic_name": generic,
                "model_number": first.get("model_number"),
                "catalog_number": first.get("catalog_number"),
                "baseline_510k": first.get("baseline_510_k__number"),
                "product_problems": problems,
            },
            text=" ".join(filter(None, [brand, generic, " ".join(problems), narratives]))[:8000],
            extra={
                "organization_hint": manufacturer or None,
                "organization_role": "adverse_event_manufacturer",
                "product_codes": [
                    str(device.get("device_report_product_code") or "").strip()
                    for device in devices
                    if isinstance(device, Mapping) and device.get("device_report_product_code")
                ],
                "product_hint": brand or generic or None,
                "product_identifier": first.get("model_number") or first.get("catalog_number"),
                "official_identifier": report_number or key,
                "published_at_status": "database_add_date" if added[0] else "not_published_by_source",
                "maude": {
                    "event_type": event_type,
                    "product_problems": problems,
                    "narrative_chars": len(narratives),
                    "narrative_blocks_kept": len(_TEXT_TYPES) - len(skipped),
                    "narrative_blocks_skipped": skipped,
                    "has_model_number": bool(first.get("model_number")),
                    "has_baseline_510k": bool(first.get("baseline_510_k__number")),
                },
            },
        )

    # ------------------------------------------------------------------ mapping
    def map_record(self, record: RawRecord, ctx: CollectContext) -> MappingResult:
        from ..classify import RuleMapper

        return RuleMapper(self.taxonomy).map(record)


def _narratives(raw: Mapping[str, Any]) -> tuple[str, list[str]]:
    """Join the narrative blocks, reporting which types were not present.

    The skipped list is recorded rather than dropped: "the manufacturer narrative is
    missing" is a fact about the report, and a reader comparing two events needs to know
    that one of them has no explanation in it.
    """
    blocks = raw.get("mdr_text") or []
    found: dict[str, list[str]] = {}
    for block in blocks:
        if not isinstance(block, Mapping):
            continue
        kind = str(block.get("text_type_code") or "").strip()
        text = " ".join(str(block.get("text") or "").split())
        if text and kind in _TEXT_TYPES:
            found.setdefault(kind, []).append(text)
    ordered = [" ".join(found.get(kind, [])) for kind in _TEXT_TYPES]
    skipped = [kind for kind in _TEXT_TYPES if kind not in found]
    return " ".join(part for part in ordered if part), skipped


def _codes_from(taxonomy) -> tuple[str, ...]:
    codes: list[str] = []
    for topic in taxonomy.topics:
        for code in topic.product_codes:
            if code not in codes:
                codes.append(code)
    return tuple(sorted(codes))


def _results(data: Any) -> list[dict[str, Any]]:
    if not isinstance(data, dict):
        return []
    rows = data.get("results") or []
    return [row for row in rows if isinstance(row, dict)]


def _total(data: Any) -> int:
    if not isinstance(data, dict):
        return 0
    return int(((data.get("meta") or {}).get("results") or {}).get("total") or 0)


def _max_received(rows: Sequence[Mapping[str, Any]]) -> str | None:
    dates = [str(row.get("date_received") or "").strip() for row in rows]
    dates = [value for value in dates if value]
    return max(dates) if dates else None


def _window_start(watermark: str | None) -> str | None:
    """Open the window ``WINDOW_DAYS`` before the watermark.

    The overlap is deliberate: a report can be entered late with an earlier ``date_received``
    than the newest row already seen, and a zero-overlap window would silently skip it.
    """
    if not watermark:
        return None
    moment = normalize_moment(watermark)[0]
    if not moment:
        return None
    try:
        anchor = date.fromisoformat(moment[:10])
    except ValueError:
        return None
    return (anchor - timedelta(days=WINDOW_DAYS)).isoformat()


__all__ = ["MaudeAdapter"]
