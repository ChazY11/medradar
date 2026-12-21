"""Health Canada recalls as events - C network's second regulator outside the United States.

Why this source
---------------
Round 170 gave C its first non-US regulator (MHRA, United Kingdom). Canada is the second, and it comes with a bulk open-data file
rather than a search API, so the whole recall history is queryable in one request.

Probed and measured 2026-12-09 on `tc`:

    https://recalls-rappels.canada.ca/sites/default/files/opendata-donneesouvertes/HCRSAMOpenData.json
    16 MB · 34,488 records · Category "Medical devices" = **6,804** · dates 1991-07-17 → 2026-12-03
    fields: NID, Title, URL, Organization, Product, Issue, Category, Recall class, Last updated, Archived, What you should do

The trap this module avoids
---------------------------
`Category` is not a device/not-device flag: the same file carries Food, Drugs, Car, SUV, Truck, Household items. Filtering on the
word "device" anywhere in the row would pull in cars ("device compatibility" appears in vehicle recalls). The filter is
`Category == "Medical devices"`, and the count above is what that filter yields.

What it refuses to do
---------------------
* No company attribution. `Organization` is the regulator branch ("Drugs and health products"), not the manufacturer; the product
  name lives in the title. Guessing a manufacturer from prose is a separate problem with its own error rate.
* The regulator entity is marked `role="regulator"` so the company index can skip it - otherwise "Health Canada" would be
  counted as a company with recalls.
"""

from __future__ import annotations

import json
import urllib.error
import urllib.request
import time
from datetime import datetime, timedelta, timezone
from pathlib import Path
from typing import Any, Iterable

from .schema import Event, Entity, Evidence

DATASET = "https://recalls-rappels.canada.ca/sites/default/files/opendata-donneesouvertes/HCRSAMOpenData.json"
DEVICE_CATEGORY = "medical devices"


def _moment(value: str) -> datetime | None:
    try:
        moment = datetime.fromisoformat(str(value)[:19].replace("Z", "+00:00"))
    except (TypeError, ValueError):
        return None
    return moment if moment.tzinfo else moment.replace(tzinfo=timezone.utc)


def _phase(published: str | None) -> str:
    moment = _moment(published or "")
    if moment is None:
        return "backfill"
    return "live" if (datetime.now(timezone.utc) - moment).total_seconds() <= 48 * 3600 else "backfill"



def _parsed_cache_path(cache_path: str | Path) -> Path:
    return Path(str(cache_path) + ".parsed")


def _load_parsed(cache_path: Path) -> list[dict[str, Any]] | None:
    """读「已解析」的副本。

    为什么要它（第 190 轮实测）：16 MB 原文 `json.loads` 要 **约 550 ms**，而条件请求只省了网络；
    字节从 16 MB 降到 0 之后，解析成了唯一的成本。把解析结果按原文的 mtime 绑定存一份，
    原文没变就直接用，不再解析。
    """
    parsed = _parsed_cache_path(cache_path)
    if not parsed.is_file():
        return None
    try:
        if parsed.stat().st_mtime < cache_path.stat().st_mtime:
            return None  # 原文更新过，解析结果过期
        import pickle

        with parsed.open("rb") as handle:
            value = pickle.load(handle)  # noqa: S301 - 本机缓存文件，内容由本进程写入
        return value if isinstance(value, list) else None
    except (OSError, ValueError, EOFError, pickle.UnpicklingError):  # type: ignore[name-defined]
        return None


def _store_parsed(cache_path: Path, rows: list[dict[str, Any]]) -> None:
    try:
        import pickle

        with _parsed_cache_path(cache_path).open("wb") as handle:
            pickle.dump(rows, handle, protocol=pickle.HIGHEST_PROTOCOL)
    except OSError:
        pass  # 写不进去只意味着下次还要解析一遍


def _download_resilient(url: str, headers: dict[str, str], *, timeout: float = 180.0):
    """Download a large open-data file, resuming with Range when a read is truncated."""
    import http.client
    request = urllib.request.Request(url, headers=headers)
    fresh_etag = ""
    with urllib.request.urlopen(request, timeout=timeout) as response:  # noqa: S310 - fixed host, https
        fresh_etag = response.headers.get("ETag") or ""
        expected = int(response.headers.get("Content-Length") or 0)
        try:
            data = response.read()
        except http.client.IncompleteRead as exc:
            data = exc.partial or b""
            if not expected:
                expected = len(data) + int(getattr(exc, "expected", 0) or 0)
    attempts = 0
    while expected and len(data) < expected and attempts < 12:
        attempts += 1
        range_headers = dict(headers)
        range_headers["Range"] = f"bytes={len(data)}-"
        request2 = urllib.request.Request(url, headers=range_headers)
        with urllib.request.urlopen(request2, timeout=timeout) as response2:  # noqa: S310
            part = b""
            try:
                part = response2.read()
            except http.client.IncompleteRead as exc2:
                part = exc2.partial or b""
        if not part:
            break
        data += part
    if expected and len(data) < expected:
        raise OSError(f"incomplete download: got {len(data)} of {expected} bytes")
    return data, fresh_etag

def fetch(*, url: str = DATASET, getter: Any = None,
          cache_path: str | Path | None = None, max_age_hours: float = 6.0) -> list[dict[str, Any]]:
    """The whole open-data file. One request; the caller decides how much of it to turn into events.

    **缓存不是优化，是必要的**：这个文件 16 MB，而扫描链每两小时跑一次——不缓存就是每天约 190 MB 的无谓下载。
    `max_age_hours` 之内直接读本地副本；超过才重新取。缓存只是"同一份数据的本地副本"，不改变任何判据。
    """
    if getter is not None:
        return getter(url)
    if cache_path is not None:
        path = Path(cache_path)
        if path.is_file():
            age_hours = (time.time() - path.stat().st_mtime) / 3600.0
            if age_hours <= max_age_hours:
                # 先试「已解析」的副本：原文没变就不必再 json.loads 一遍（16 MB ≈ 550 ms）。
                parsed_rows = _load_parsed(path)
                if parsed_rows is not None:
                    return parsed_rows
                try:
                    rows = json.loads(path.read_text(encoding="utf-8", errors="replace"))
                except (json.JSONDecodeError, OSError):
                    rows = None  # 缓存坏了就重新取，不在这里纠缠
                if rows is not None:
                    _store_parsed(path, rows)
                    return rows
    # 第 189 轮实测：这个文件 **16 MB**，而它支持条件请求——
    #   GET + If-None-Match: "6b176e49-f346cd" → 304 · 0 字节 · 0.05 秒
    # 缓存过期后先问"变了吗"，没变就不下载。ETag 存在缓存旁边的 `.etag` 文件里；
    # 拿不到 ETag 或服务端不认，就退回整份下载（行为与以前完全一致）。
    etag_path = Path(str(cache_path) + ".etag") if cache_path is not None else None
    headers = {"User-Agent": "MedRadar/1.0 (regulatory monitoring)"}
    if etag_path is not None and etag_path.is_file():
        try:
            stored = etag_path.read_text(encoding="utf-8").strip()
        except OSError:
            stored = ""
        if stored:
            headers["If-None-Match"] = stored
    try:
        payload_bytes, fresh_etag = _download_resilient(url, headers)
        payload = payload_bytes.decode("utf-8", errors="replace")
    except urllib.error.HTTPError as error:
        if error.code == 304 and cache_path is not None:
            # 没变：复用本地副本，并把时间戳刷新——否则下一轮又要问一次（问也无害，但没必要）。
            path = Path(cache_path)
            if path.is_file():
                # **先读解析缓存，再 touch**：顺序反了就是自废武功——`touch()` 把原文 mtime 刷新得
                # 比 pickle 新，`_load_parsed` 立刻判定过期（实测：304 路径 418 ms，比不做缓存还慢）。
                parsed_rows = _load_parsed(path)
                if parsed_rows is not None:
                    return parsed_rows
                try:
                    path.touch()
                except OSError:
                    pass
                try:
                    rows = json.loads(path.read_text(encoding="utf-8", errors="replace"))
                except (json.JSONDecodeError, OSError):
                    rows = None
                if rows is not None:
                    _store_parsed(path, rows)
                    return rows
        raise
    if etag_path is not None and fresh_etag:
        try:
            etag_path.parent.mkdir(parents=True, exist_ok=True)
            etag_path.write_text(fresh_etag, encoding="utf-8")
        except OSError:
            pass  # 记不住 ETag 只是少一次 304，不影响结果
    rows = json.loads(payload)
    if cache_path is not None:
        try:
            path = Path(cache_path)
            path.parent.mkdir(parents=True, exist_ok=True)
            path.write_text(payload, encoding="utf-8")
            _store_parsed(path, rows)
        except OSError:
            pass  # 缓存写不进去不影响这次的结果
    return rows


def device_rows(rows: Iterable[dict[str, Any]], *, days: int = 90,
                today: datetime | None = None, include_archived: bool = True) -> list[dict[str, Any]]:
    """Medical-device recalls updated within `days`. Archived rows are kept - an archived recall still happened."""
    cutoff = (today or datetime.now(timezone.utc)) - timedelta(days=days)
    kept = []
    for row in rows:
        if str(row.get("Category") or "").strip().casefold() != DEVICE_CATEGORY:
            continue
        if not include_archived and str(row.get("Archived") or "").strip().casefold() in ("true", "yes", "1"):
            continue
        moment = _moment(str(row.get("Last updated") or ""))
        if moment is not None and moment < cutoff:
            continue
        kept.append(row)
    return kept


def events_from_rows(rows: Iterable[dict[str, Any]], *, window: int = 90) -> list[Event]:
    out: list[Event] = []
    for row in rows:
        title = str(row.get("Title") or "").strip()
        url = str(row.get("URL") or "").strip()
        nid = str(row.get("NID") or "").strip()
        updated = str(row.get("Last updated") or "").strip()
        if not title or not url:
            continue
        day = updated[:10] or None
        issue = str(row.get("Issue") or "").strip()
        recall_class = str(row.get("Recall class") or "").strip()
        out.append(Event(
            event_type="safety_event",
            title=f"Health Canada 召回：{title}"[:300],
            summary=(f"加拿大卫生部器械召回 · 问题 {issue or '未分类'}"
                     f"{(' · 召回分级 ' + recall_class) if recall_class else ''} · 这是监管机构的安全事件，不是批准。")[:1200],
            entities=[
                Entity(name="Health Canada", role="regulator", raw="Health Canada"),
                # 产品进事件不是装饰：`event_id` 由「类型+日期+参与方」决定，而监管机构是同一天所有通告的共同参与方。
                # 只有监管机构时，同一天的两条召回会拿到同一个 id 并互相覆盖（实测 3 条观测只剩 2 条事件）。
                Entity(name=(str(row.get("Product") or title))[:120], role="product", raw=str(row.get("Product") or "")),
            ],
            evidence=[Evidence(
                url=url,
                source_type="health_canada",
                published_at=updated or None,
                quote=f"NID={nid} · {title[:120]}",
                location="Health Canada open data · Recalls and Safety Alerts",
            )],
            event_date=day,
            event_date_precision="day" if day else "unknown",
            source_published_at=updated or None,
            status="completed",
            confidence=0.92,
            # III 类召回与 UK 的 Field Safety Notice 同级；分类信息写进 extra 供排序。
            importance=0.7,
            discovery_phase=_phase(updated),
            extra={"nid": nid, "recall_class": recall_class or None, "issue": issue or None,
                   "archived": str(row.get("Archived") or "").strip().casefold() in ("true", "yes", "1"),
                   "window_days": window, "regulator": "Health Canada"},
        ))
    return out


def collect(*, days: int = 90, getter: Any = None, today: datetime | None = None,
            cache_path: str | Path | None = None, max_age_hours: float = 6.0) -> list[Event]:
    rows = fetch(getter=getter, cache_path=cache_path, max_age_hours=max_age_hours)
    return events_from_rows(device_rows(rows, days=days, today=today), window=days)
