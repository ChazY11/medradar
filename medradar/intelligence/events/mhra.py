"""MHRA medical device safety alerts as events - C network's first source outside the United States.

Why this source
---------------
Network C was entirely FDA: every regulatory event in the store was `openfda_*`. Measured 2026-12-09 on the live store: 41,660 C
observations, 73 C events, **all American**. The directive names MHRA explicitly, and a device that is withdrawn in the UK is a
material change for anyone tracking that company - we simply could not see it.

Probed before building (2026-12-09, `tc`):

    Health Canada open data API   200   (candidate for later)
    GOV.UK search API             200   3,225 MHRA items; 1,479 `medical_safety_alert`, 724 of them matching "device"
    TGA ARTG                      unreachable
    EUDAMED                       302 (needs a session)
    NMPA                          412 (WAF)

Why `published_at` is real here
-------------------------------
GOV.UK returns `public_timestamp`, the moment the alert was published. Unlike USAspending (a current snapshot) or patent grants
(a decision date), this lane can honestly measure **discovery latency**, so `source_published_at` is filled and `discovery_phase`
is computed from it rather than guessed.

What it refuses to do
---------------------
* No company attribution from the title. An alert names a device; extracting the manufacturer from prose is a separate problem
  with its own error rate. The entity is the **regulator** (MHRA), and the device name stays in the title where a reader can see it.
* No claim that an alert is an approval. `event_type` is `safety_event`, not `regulatory_approval`.
"""

from __future__ import annotations

from datetime import date, datetime, timedelta, timezone
from typing import Any, Iterable

from .schema import Event, Entity, Evidence

SEARCH = "https://www.gov.uk/api/search.json"
REGULATOR = "medicines-and-healthcare-products-regulatory-agency"
BASE = "https://www.gov.uk"


def _moment(value: str) -> datetime | None:
    try:
        moment = datetime.fromisoformat(str(value).replace("Z", "+00:00"))
    except (TypeError, ValueError):
        return None
    return moment if moment.tzinfo else moment.replace(tzinfo=timezone.utc)


def _phase(published: str | None) -> str:
    moment = _moment(published or "")
    if moment is None:
        return "backfill"
    return "live" if (datetime.now(timezone.utc) - moment).total_seconds() <= 48 * 3600 else "backfill"


def fetch(*, days: int = 7, limit: int = 50, query: str = "device",
          session: Any = None, today: datetime | None = None) -> list[dict[str, Any]]:
    """Ask GOV.UK for MHRA medical-safety alerts published in the last `days` days."""
    params = {
        "filter_organisations": REGULATOR,
        "filter_format": "medical_safety_alert",
        "order": "-public_timestamp",
        "count": str(limit),
        "fields": "title,link,public_timestamp,description",
    }
    if query:
        params["q"] = query
    url = SEARCH + "?" + "&".join(
        f"{key}={_quote(value)}" for key, value in params.items())
    getter = session or _default_getter
    payload = getter(url)
    rows = (payload or {}).get("results") or []
    reference = today or datetime.now(timezone.utc)
    if reference.tzinfo is None:
        reference = reference.replace(tzinfo=timezone.utc)
    cutoff = reference - timedelta(days=days)
    kept = []
    for row in rows:
        moment = _moment(str(row.get("public_timestamp") or ""))
        if moment is not None and moment < cutoff:
            continue
        kept.append(row)
    return kept


def _quote(value: str) -> str:
    from urllib.parse import quote

    return quote(str(value), safe="")


def _default_getter(url: str) -> dict:
    import json
    import urllib.request

    request = urllib.request.Request(url, headers={"User-Agent": "MedRadar/1.0 (regulatory monitoring)"})
    with urllib.request.urlopen(request, timeout=40) as response:  # noqa: S310 - fixed host, https
        return json.loads(response.read().decode("utf-8"))


def events_from_rows(rows: Iterable[dict[str, Any]], *, window: int = 7) -> list[Event]:
    out: list[Event] = []
    for row in rows:
        title = str(row.get("title") or "").strip()
        link = str(row.get("link") or "").strip()
        published = str(row.get("public_timestamp") or "").strip()
        if not title or not link:
            continue
        day = published[:10] or None
        out.append(Event(
            event_type="safety_event",
            title=f"MHRA：{title}"[:300],
            summary=(f"英国 MHRA 医疗器械安全通告 · {title}. "
                     "这是监管机构的安全事件，不是批准。")[:1200],
            entities=[
                Entity(name="MHRA", role="regulator", raw="Medicines and Healthcare products Regulatory Agency"),
                # 同一天可能有多条通告；身份需要"哪一条"的标识，取自 GOV.UK 的链接 slug，不从标题猜。
                Entity(name=link.rsplit("/", 1)[-1][:120] or title[:120], role="notice", raw=link),
            ],
            evidence=[Evidence(
                url=BASE + link if link.startswith("/") else link,
                source_type="mhra",
                published_at=published or None,
                quote=title[:200],
                location="GOV.UK search · medical_safety_alert",
            )],
            event_date=day,
            event_date_precision="day" if day else "unknown",
            # 这一条是真实的发布时间，不是快照时间：本车道可以算发现延迟。
            source_published_at=published or None,
            status="completed",
            confidence=0.92,
            importance=0.7,
            discovery_phase=_phase(published),
            extra={"window_days": window, "regulator": "MHRA", "govuk_link": link},
        ))
    return out


def collect(*, days: int = 7, limit: int = 50, query: str = "device", session: Any = None,
            today: datetime | None = None) -> list[Event]:
    return events_from_rows(fetch(days=days, limit=limit, query=query, session=session, today=today), window=days)
