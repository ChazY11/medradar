"""PHASE III full event library + identifier trace (2026-12-29 P0, Z-0739-2027).

Why this exists
---------------
The daily brief is an editorial digest (a capped list). The recall Z-0739-2027 was ingested into
observation/intel_event on 2026-12-25 but never appeared in the brief because the recall lane kept
only six firms. A reader who wants "every event we hold" or "did MedRadar ever see Z-0739-2027?"
had no page to ask. These routes read radar.db directly (intel_event / observation / admission) and
never drop rows because of a digest quota.

Routes: GET /event-library (library, filters, pagination), GET /event-library/trace?q=..., GET /event-library/{event_id}.
"""
from __future__ import annotations

import html as _html
import json
import os
import re
import sqlite3
from pathlib import Path
from typing import Any
from urllib.parse import quote
from datetime import datetime as _datetime, timedelta as _timedelta, timezone as _timezone

_CST = _timezone(_timedelta(hours=8))


def _earliest_utc(rows: list[Any], key: str) -> _datetime | None:
    """Earliest timezone-aware timestamp in a trace column; naive values are treated as UTC."""
    values: list[_datetime] = []
    for row in rows:
        try:
            raw = row[key]
        except (KeyError, IndexError, TypeError):
            continue
        text = str(raw or "").strip()
        if not text:
            continue
        try:
            value = _datetime.fromisoformat(text.replace("Z", "+00:00"))
        except ValueError:
            continue
        if value.tzinfo is None:
            value = value.replace(tzinfo=_timezone.utc)
        values.append(value)
    return min(values) if values else None


def _when(value: Any, *, zone: bool = False) -> str:
    """A timestamp a reader can compare with the rest of the page: Beijing time, minute precision.

    Raw DB values are UTC ISO strings like 2026-12-25T08:36:39+00:00; the brief shows Beijing dates elsewhere,
    so the detail/trace pages convert instead of printing the raw offset. Date-only values pass through.
    """
    s = str(value or "").strip()
    if not s:
        return "—"
    try:
        d = _datetime.fromisoformat(s.replace("Z", "+00:00"))
    except ValueError:
        return s[:19]
    if d.tzinfo is None:
        return d.strftime("%Y-%m-%d %H:%M")
    d = d.astimezone(_CST)
    return d.strftime("%Y-%m-%d %H:%M") + ("（北京时间）" if zone else "")

_EVENT_TYPE_LABEL = {
    "safety_event": "安全事件", "regulatory_approval": "批文/获批", "patent": "专利",
    "procurement_award": "采购", "investment": "融资", "corporate_change": "公司变动",
    "acquisition": "并购", "product_launch": "上市", "licensing": "授权",
    "clinical_result": "临床结果", "clinical_trial_started": "临床试验启动",
}
_SOURCE_LABEL = {
    "openfda_recall": "FDA 召回", "openfda_510k": "FDA 510(k)", "openfda_pma": "FDA PMA",
    "openfda_maude": "FDA MAUDE", "openfda_device": "FDA 设备", "uspto_patents": "USPTO 专利",
    "bfarm_fsn": "德国 BfArM 安全通告", "mhra_fsn": "英国 MHRA 安全通告",
    "ansm_alerts": "法国 ANSM 安全决定",
    "medwatch_alerts": "FDA MedWatch 器械安全通讯",
    "cninfo_announcements": "巨潮公告", "usaspending_procurement": "USAspending 采购",
    "nih_reporter": "NIH RePORTER", "sec_edgar": "SEC EDGAR", "news_prnews_health": "PR Newswire",
}


def _e(v: Any) -> str:
    return _html.escape("" if v is None else str(v), quote=True)


def _clip_title(value: Any, limit: int) -> str:
    """Trim a long title for the trace view and say honestly that it was cut."""
    text = str(value or "")
    return text if len(text) <= limit else text[:limit].rstrip() + "…"


def _db_path() -> Path:
    root = os.environ.get("MEDRADAR_RADAR_DIR", "") or str(Path(__file__).resolve().parents[2] / "data" / "radar")
    return Path(root) / "radar.db"


def _connect() -> sqlite3.Connection | None:
    p = _db_path()
    if not p.is_file():
        return None
    con = sqlite3.connect(f"file:{p}?mode=ro", uri=True, timeout=5)
    con.row_factory = sqlite3.Row
    con.execute("PRAGMA busy_timeout=5000")
    return con


def _daily_dir() -> Path:
    root = os.environ.get("MEDRADAR_RADAR_DIR", "") or str(Path(__file__).resolve().parents[2] / "data" / "radar")
    return Path(root) / "daily"


#: Unified-search identifiers with a dedicated audit page.  Narrow on purpose: device clearance / PMA / DUNS
#: queries must keep their existing /device routes; only recall numbers and internal event ids are claimed here.
_RECALL_ID_RE = re.compile(r"^(?:recall:)?(Z-\d{4}-\d{4})$", re.I)
_EVENT_ID_RE = re.compile(r"^ev_[A-Za-z0-9_-]{6,}$", re.I)


def unified_search_target(q: Any) -> str | None:
    """Return the identifier-trace route for an official recall number or event id (CUA-002).

    The unified box used to send `Z-0739-2027` to `/device`, which only reads the UDI register and answered
    「没有找到」 while the full event library held the recall.  Identifier-shaped queries belong to the
    event-library trace, which explains store → admission → event → daily honestly.  K / P numbers, DUNS
    and ordinary words are deliberately left on their existing routes.
    """
    text = " ".join(str(q or "").split())
    recall = _RECALL_ID_RE.fullmatch(text)
    if recall:
        token = recall.group(1).upper()
        return "/event-library/trace?q=" + quote(token, safe="")
    if _EVENT_ID_RE.fullmatch(text):
        return "/event-library/trace?q=" + quote(text.lower(), safe="")
    return None


def _qs(q="", source="", kind="", days=0, page=0) -> str:
    parts = []
    if q: parts.append("q=" + quote(q))
    if source: parts.append("source=" + quote(source))
    if kind: parts.append("kind=" + quote(kind))
    if days: parts.append("days=" + str(int(days)))
    if page and int(page) > 0: parts.append("page=" + str(int(page)))
    return "/event-library?" + "&".join(parts) if parts else "/event-library"


def _pager(cur: int, total: int, q, source, kind, days) -> str:
    if total <= 1:
        return ""
    links = []
    if cur > 1:
        links.append(f'<a class="chip" href="{_e(_qs(q, source, kind, days, cur-1))}">← 上一页</a>')
    nums = [n for n in range(1, total + 1) if n in (1, total) or abs(n - cur) <= 2]
    prev = 0
    for n in nums:
        if prev and n - prev > 1:
            links.append('<span class="muted">…</span>')
        if n == cur:
            links.append(f'<span class="chip" aria-current="page"><b>{n}</b></span>')
        else:
            links.append(f'<a class="chip" href="{_e(_qs(q, source, kind, days, n))}">{n}</a>')
        prev = n
    if cur < total:
        links.append(f'<a class="chip" href="{_e(_qs(q, source, kind, days, cur+1))}">下一页 →</a>')
    return ('<nav class="chips" aria-label="事件分页" style="margin:14px 0"><span class="small muted">第 '
            + str(cur) + ' / ' + str(total) + ' 页</span>' + "".join(links) + '</nav>')


def events_page(q: str = "", source: str = "", kind: str = "", days: int = 0, page: int = 1) -> str:
    """Layer 1: complete event library read straight from radar.db.intel_event (no digest quota)."""
    from .pages import layout
    q = " ".join(str(q or "").split())
    source = str(source or "").strip()
    kind = str(kind or "").strip()
    try:
        days = int(days or 0)
    except (TypeError, ValueError):
        days = 0
    per = 30
    try:
        page = max(1, int(page or 1))
    except (TypeError, ValueError):
        page = 1
    con = _connect()
    if con is None:
        body = '<h1>完整事件库</h1><div class="gap"><b>radar.db 暂时无法读取。</b>事件库不可用，不表示没有事件。</div>'
        return layout(title="完整事件库 · MedRadar", body=body, active="daily")
    try:
        where, params = [], []
        if days > 0:
            where.append("datetime(first_detected_at) >= datetime('now', ?)")
            params.append(f"-{days} days")
        if source:
            where.append("source_id = ?")
            params.append(source)
        if kind:
            where.append("event_type = ?")
            params.append(kind)
        if q:
            like = "%" + q.replace("%", "").replace("_", "").lower() + "%"
            where.append("(lower(title) LIKE ? OR lower(COALESCE(summary,'')) LIKE ? OR event_id LIKE ? OR lower(COALESCE(evidence_json,'')) LIKE ?)")
            params.extend([like, like, "%" + q + "%", like])
        clause = (" WHERE " + " AND ".join(where)) if where else ""
        total = int(con.execute("SELECT COUNT(*) FROM intel_event" + clause, tuple(params)).fetchone()[0] or 0)
        pages = max(1, (total + per - 1) // per)
        page = min(page, pages)
        rows = con.execute(
            "SELECT event_id, event_type, status, title, summary, event_date, source_published_at,"
            " first_detected_at, last_verified_at, importance, source_id, evidence_json, extra_json"
            " FROM intel_event" + clause + " ORDER BY datetime(first_detected_at) DESC, event_id LIMIT ? OFFSET ?",
            tuple(params) + (per, (page - 1) * per)).fetchall()
        sources = [r[0] for r in con.execute("SELECT source_id, COUNT(*) c FROM intel_event GROUP BY 1 ORDER BY c DESC LIMIT 24")]
        kinds = [r[0] for r in con.execute("SELECT event_type, COUNT(*) c FROM intel_event GROUP BY 1 ORDER BY c DESC")]
    except sqlite3.Error as error:
        # PHASE III round 54 (radar ledger fault simulation): sqlite3.connect() is lazy, so a corrupt/encrypted
        # radar.db got past _connect() and raised from the first SELECT → JSON 500. Name the read failure and keep
        # the crucial distinction: an unreadable ledger is not evidence that no event exists.
        body = ('<h1>完整事件库</h1><div class="gap"><b>radar.db 读不出来。</b>'
                f'读库失败：<code>{_e(type(error).__name__)}: {_e(str(error)[:120])}</code>。'
                '事件库当前不可用，<b>不表示没有事件</b>；请稍后重试。</div>')
        return layout(title="完整事件库 · MedRadar", body=body, active="daily")
    finally:
        con.close()
    cards = []
    for r in rows:
        url = ""
        try:
            for it in json.loads(r["evidence_json"] or "[]"):
                if isinstance(it, dict) and str(it.get("url") or "").startswith(("http://", "https://")):
                    url = str(it["url"]); break
        except Exception:
            url = ""
        src = _SOURCE_LABEL.get(str(r["source_id"] or ""), str(r["source_id"] or "—"))
        typ = _EVENT_TYPE_LABEL.get(str(r["event_type"] or ""), str(r["event_type"] or "—"))
        summ = _clip_title((str(r["summary"] or "") or "").replace("\n", " "), 180)
        cards.append(
            '<article class="card" style="margin:10px 0;padding:12px 14px">'
            f'<div class="small muted">{_e(typ)} · {_e(src)} · 首次发现 {_e(_when(r["first_detected_at"]))}'
            f' · 官方发布 {_e(str(r["source_published_at"] or r["event_date"] or "—")[:10])}</div>'
            f'<h3 style="margin:4px 0;font-size:16px"><a href="/event-library/{_e(r["event_id"])}">{_e(r["title"])}</a></h3>'
            + (f'<p class="small" style="margin:2px 0">{_e(summ)}</p>' if summ else "")
            + (f'<p class="small" style="margin:2px 0"><a href="{_e(url)}" target="_blank" rel="noopener noreferrer">原始证据 ↗</a></p>' if url else "")
            + '</article>')
    src_opts = "".join(f'<option value="{_e(s)}"{" selected" if s == source else ""}>{_e(_SOURCE_LABEL.get(s, s))}（{n}）</option>' for s, n in [(s, 0) for s in sources])
    # counts for options (keep simple: labels only)
    src_opts = "".join(f'<option value="{_e(s)}"{" selected" if s == source else ""}>{_e(_SOURCE_LABEL.get(s, s))}</option>' for s in sources)
    kind_opts = "".join(f'<option value="{_e(k)}"{" selected" if k == kind else ""}>{_e(_EVENT_TYPE_LABEL.get(k, k))}</option>' for k in kinds)
    day_opts = "".join(f'<option value="{d}"{" selected" if days == d else ""}>近 {d} 天</option>' for d in (7, 30, 90))
    body = (
        '<div class="dir-head"><div class="kicker">Event library · 完整事件库</div>'
        '<h1>完整事件库</h1>'
        '<p class="lede">这里列出 MedRadar 已入库的<b>全部事件</b>，不受每日精选篇幅、同厂去重或展示配额限制——'
        '每日精选看不到的事件，在这里按时间、来源、类型、关键词都能找到，并可点开看原始证据。</p>'
        f'<p class="small muted">共 {total} 条匹配 · 每页 {per} 条 · 按 MedRadar 首次发现时间倒序</p></div>'
        '<form class="card" method="get" action="/event-library" role="search" style="display:flex;flex-wrap:wrap;gap:8px;padding:12px">'
        f'<input type="search" name="q" value="{_e(q)}" placeholder="召回号 / 事件号 / 企业 / 标题，如 Z-0739-2027" aria-label="搜索事件" style="min-width:240px">'
        f'<select name="source" aria-label="按来源"><option value="">全部来源</option>{src_opts}</select>'
        f'<select name="kind" aria-label="按类型"><option value="">全部类型</option>{kind_opts}</select>'
        f'<select name="days" aria-label="按时间"><option value="0">全部时间（默认）</option>{day_opts}</select>'
        '<button type="submit">筛选事件</button>'
        f'<a class="chip" href="/event-library/trace?q={quote(q or "")}">按编号追踪状态 →</a>'
        '</form>'
        + _pager(page, pages, q, source, kind, days)
        + ("".join(cards) if cards else '<div class="gap">没有匹配的事件。可清空筛选重试，或用 <a href="/event-library/trace">编号追踪</a> 核对某个编号是否入库。</div>')
        + _pager(page, pages, q, source, kind, days)
    )
    return layout(title="完整事件库 · MedRadar", body=body, active="daily")


def _match_observations(con: sqlite3.Connection, token: str) -> list[sqlite3.Row]:
    """Find observations by official identifier / record id / title, then (for pure numbers only) FDA payload ids.

    Performance (2026-12-29): the first version always ran one JOIN over all 109,839 observation_version rows with
    json_extract(payload) - 1.4-2.1 s per call, multiplied by every related identifier, and production
    /event-library/trace took 22-70 s. The official identifier is indexed (2 ms) and the payload ids only exist on
    openfda_recall rows (6,952 of 100,904), so numeric tokens are the only ones that touch payload, restricted to
    that source (0.65 s); everything else never joins observation_version.
    """
    cols = "observation_id, source, source_record_id, record_type, official_identifier, title, source_url, first_observed_at, published_at"
    like = "%" + token.replace("%", "").replace("_", "") + "%"
    rows: list[sqlite3.Row] = []
    seen: set[str] = set()

    def add(found: list[sqlite3.Row]) -> None:
        for r in found:
            oid = str(r["observation_id"])
            if oid not in seen and len(rows) < 12:
                seen.add(oid)
                rows.append(r)

    numeric = token.isdigit() and len(token) >= 4
    try:
        add(con.execute(f"SELECT {cols} FROM observation WHERE official_identifier = ? LIMIT 12", (token,)).fetchall())
        if not numeric:
            # Substring search is for names / recall numbers (Z-0739-2027, K250854, ev_...). A pure number is an FDA
            # payload id (cfres_id / res_event_number): LIKE '%100425%' also matched a Crossref DOI
            # (10.1016/j.apro.2026.100425) and a dialysis product code (100425-10-DEX100) - unrelated records.
            add(con.execute(f"SELECT {cols} FROM observation WHERE source_record_id LIKE ? LIMIT 12", (like,)).fetchall())
            if len(rows) < 12:
                add(con.execute(f"SELECT {cols} FROM observation WHERE title LIKE ? LIMIT 12", (like,)).fetchall())
    except Exception as first_error:
        try:
            add(con.execute(f"SELECT {cols} FROM observation WHERE official_identifier = ? OR source_record_id LIKE ? OR title LIKE ? LIMIT 12",
                            (token, like, like)).fetchall())
        except sqlite3.Error:
            # PHASE III round 54: do not turn an unreadable ledger into 「未找到观察记录」. Let trace_page render
            # the named read-failure page. (A missing optional column still falls back above; only a sqlite
            # failure on both paths is raised.)
            raise first_error
        except Exception:
            return rows
    if len(rows) < 12 and numeric:
        try:
            add(con.execute(
                "SELECT o.observation_id, o.source, o.source_record_id, o.record_type, o.official_identifier, o.title,"
                " o.source_url, o.first_observed_at, o.published_at FROM observation o"
                " JOIN observation_version v ON v.version_id = o.latest_version_id"
                " WHERE o.source = 'openfda_recall'"
                " AND (json_extract(v.payload, '$.cfres_id') = ? OR json_extract(v.payload, '$.res_event_number') = ?)"
                " LIMIT 12", (token, token)).fetchall())
        except sqlite3.Error:
            raise
        except Exception:
            pass
    return rows[:12]

def _match_events(con: sqlite3.Connection, token: str) -> list[sqlite3.Row]:
    like = "%" + token.replace("%", "").replace("_", "") + "%"
    try:
        return con.execute(
            "SELECT event_id, event_type, status, title, summary, event_date, source_published_at,"
            " first_detected_at, last_verified_at, source_id, evidence_json FROM intel_event"
            " WHERE event_id = ? OR lower(title) LIKE ? OR lower(COALESCE(summary,'')) LIKE ?"
            " OR lower(COALESCE(evidence_json,'')) LIKE ? LIMIT 12",
            (token, like, like, like)).fetchall()
    except sqlite3.Error:
        raise  # PHASE III round 54: unreadable ledger is a read failure, not an empty event match
    except Exception:
        return []


def _daily_hits(token: str) -> list[tuple[str, list[str]]]:
    out: list[tuple[str, list[str]]] = []
    d = _daily_dir()
    if not d.is_dir():
        return out
    low = token.lower()
    for f in sorted(d.glob("??????????.json")):  # YYYY-MM-DD.json
        try:
            payload = json.loads(f.read_text(encoding="utf-8"))
        except Exception:
            continue
        hits = []
        for it in payload.get("items") or []:
            blob = " ".join(str(it.get(k) or "") for k in ("identifier", "title", "summary", "url", "company")).lower()
            if low in blob:
                hits.append(str(it.get("identifier") or it.get("title") or "")[:80])
        if hits:
            out.append((f.stem, hits))
    return out


def _related_tokens(token: str, obs: list[sqlite3.Row], events: list[sqlite3.Row]) -> list[str]:
    """Identifiers reachable from a matched record.

    Real Chrome experience (2026-12-29): clicking "追踪此事件编号" on a detail page queries q=ev_..., but the daily
    brief item carries a different event_id and the observation row is keyed by the recall number. Tracing the
    event id alone therefore said "未进每日精选" for an event that was in the 2026-12-29 brief. A matched record
    names its identifiers (observation.official_identifier / source_record_id, event title / evidence quote);
    follow those so every layer is checked by the numbers that actually join them. Correspondence only - no
    entity merging is implied.

    Only identifier-shaped tokens are followed: a DOI or a free-text company name is a search hit, not a key that
    joins records (100425 also substring-matched a Crossref DOI and a product code).
    """
    import re as _re
    ident = _re.compile(r"^[A-Za-z0-9][A-Za-z0-9_-]{3,}$")

    def looks_like_id(value: str) -> bool:
        return bool(ident.match(value)) and not value.lower().startswith("doi")

    if not looks_like_id(token):
        return []
    out: list[str] = []

    def add(value: Any) -> None:
        text = str(value or "").strip()
        if looks_like_id(text) and text.lower() != token.lower() and text not in out:
            out.append(text)

    for o in obs:
        add(o["official_identifier"])
        sr = str(o["source_record_id"] or "")
        if ":" in sr:
            add(sr.split(":", 1)[1])
    for e in events:
        blob = str(e["title"] or "") + " " + str(e["evidence_json"] or "")
        for m in _re.findall(r"[A-Z]{1,3}-\d{3,6}(?:-\d{3,6})+", blob):
            add(m)
        for m in _re.findall(r"(?:product_res_number|recall_number|res_event_number|cfres_id|k_number|pma_number)[:=]([A-Za-z0-9-]{4,})", blob):
            add(m)
    return out[:4]


def trace_page(q: str = "") -> str:
    """Layer: audit trace for any number (recall no / event id / cfres id) through store → admission → event → daily."""
    from .pages import layout
    token = " ".join(str(q or "").split())
    if not token:
        body = ('<div class="dir-head"><div class="kicker">Event trace · 编号追踪</div><h1>按编号追踪</h1>'
                '<p class="lede">输入召回号（Z-0739-2027）、FDA 事件号（100425）、FDA Record ID（224189）或事件编号，'
                '逐层查看：是否入库、是否准入、是否生成事件、是否进入日报，以及在哪一步被过滤。</p></div>'
                '<form class="card" method="get" action="/event-library/trace" role="search" style="padding:12px">'
                '<input type="search" name="q" placeholder="Z-0739-2027 / 100425 / 224189 / ev_..." aria-label="编号">'
                '<button type="submit">追踪</button></form>')
        return layout(title="事件编号追踪 · MedRadar", body=body, active="daily")
    con = _connect()
    if con is None:
        body = '<h1>编号追踪</h1><div class="gap">radar.db 暂时无法读取——此结果不代表事件不存在。</div>'
        return layout(title="事件编号追踪 · MedRadar", body=body, active="daily")
    related: list[str] = []
    try:
        obs = list(_match_observations(con, token))
        events = list(_match_events(con, token))
        related = _related_tokens(token, obs, events)
        seen_o = {str(o["observation_id"]) for o in obs}
        seen_e = {str(e["event_id"]) for e in events}
        for t in related:
            for o in _match_observations(con, t):
                if str(o["observation_id"]) not in seen_o:
                    seen_o.add(str(o["observation_id"]))
                    obs.append(o)
            for e in _match_events(con, t):
                if str(e["event_id"]) not in seen_e:
                    seen_e.add(str(e["event_id"]))
                    events.append(e)
        admissions: dict[str, Any] = {}
        for o in obs[:12]:
            try:
                admissions[o["observation_id"]] = con.execute(
                    "SELECT tier, category, score, decision, reasons FROM observation_admission WHERE observation_id = ?",
                    (o["observation_id"],)).fetchone()
            except Exception:
                pass
    except sqlite3.Error as error:
        # PHASE III round 54: corrupt radar.db raised from _match_observations → JSON 500. Say the ledger is
        # unreadable; never claim the identifier is absent when the lookup itself failed.
        body = ('<h1>编号追踪</h1><div class="gap"><b>radar.db 读不出来。</b>'
                f'读库失败：<code>{_e(type(error).__name__)}: {_e(str(error)[:120])}</code>。'
                '这次追踪没有完成，<b>不代表该编号不存在或没有入库</b>；请稍后重试。</div>')
        return layout(title="事件编号追踪 · MedRadar", body=body, active="daily")
    finally:
        con.close()
    daily_map: dict[str, list[str]] = {}
    for src in [token] + related:
        for day, hits in _daily_hits(src):
            bucket = daily_map.setdefault(day, [])
            for h in hits:
                if h not in bucket:
                    bucket.append(h)
    daily = sorted(daily_map.items())
    steps = []
    if related:
        steps.append(("关联编号", True, "由命中记录解析出：" + "、".join(related) + "；以下各层按这些编号一并核对（只做编号对应，不合并实体）"))
    steps.append(("1 · 采集入库 observation", bool(obs), f"命中 {len(obs)} 条" if obs else "未找到匹配的观察记录（可能未采集、编号写法不同，或不在本库范围）"))
    if obs:
        for o in obs[:6]:
            adm = admissions.get(o["observation_id"])
            adm_txt = (f"准入 {adm['tier']} / {adm['category']} / score {adm['score']} / decision {adm['decision']}" if adm else "无准入记录")
            steps.append((f"    {o['source']} · {o['official_identifier'] or o['source_record_id']}",
                          True,
                          f"首次观察 {_when(o['first_observed_at'], zone=True)} · 官方发布 {o['published_at'] or '—'} · {adm_txt} · 标题：{_clip_title(o['title'], 90)}"))
    steps.append(("2 · 生成事件 intel_event", bool(events), f"命中 {len(events)} 条" if events else "未找到事件记录（观察存在但未生成事件，或编号只出现在观察 payload 中）"))
    for e in events[:6]:
        steps.append((f"    {e['event_id']} · {e['event_type']} · {e['status']}", True,
                      f"首次发现 {_when(e['first_detected_at'], zone=True)} · 官方发布 {e['source_published_at'] or e['event_date'] or '—'} · {_clip_title(e['title'], 100)}"))
    steps.append(("3 · 进入每日精选 daily", bool(daily), ("命中日期：" + "、".join(d for d, _ in daily)) if daily else "未出现在任何一天每日精选（每日精选有篇幅/规则限制，完整记录请见 /event-library）"))
    for day, hits in daily:
        steps.append((f"    {day}", True, "；".join(hits[:3])))
    badge = "已进入每日精选" if daily else ("已入库但未进每日精选" if (obs or events) else "库内未发现")
    # Naming the pipeline layers does not make them a strict causal chain. Measured production R189:
    # Z-0739-2027 intel_event.first_detected_at=2026-12-25T08:36:39Z (evidence retrieved_at the same
    # second) predates the matching observation's first_observed_at=11:43:50Z. The event extractor's
    # openFDA API lane wrote intel_event first; ObservationLedger registered the same recall later.
    # Explain that mixed-clock case instead of rewriting either historical timestamp.
    obs_first = _earliest_utc(obs, "first_observed_at")
    event_first = _earliest_utc(events, "first_detected_at")
    timing_note = ""
    if obs_first is not None and event_first is not None and event_first < obs_first:
        timing_note = (
            '<div class="gap" role="note"><b>时间口径说明：</b>'
            f'事件记录「首次发现」{_e(_when(event_first.isoformat(), zone=True))}'
            f'早于匹配观察的「首次观察」{_e(_when(obs_first.isoformat(), zone=True))}。'
            '本库允许事件抽取通道先于观察账本落库；两条记录按编号对应，步骤编号表示核验层次，不代表严格因果先后。'
            '</div>'
        )
    rows = "".join(f'<div class="card" style="margin:8px 0;padding:10px 12px"><b>{_e(title)}</b> <span class="small muted">{_e(detail)}</span></div>'
                   for title, ok, detail in steps)
    ev_links = ""
    if events:
        ev_links = '<p class="small">查看事件详情：' + " · ".join(f'<a href="/event-library/{_e(e["event_id"])}">{_e(e["event_id"])}</a>' for e in events[:6]) + '</p>'
    if obs:
        ev_links += '<p class="small">原始记录：' + " · ".join(f'<a href="{_e(o["source_url"])}" target="_blank" rel="noopener noreferrer">{_e(o["official_identifier"] or o["source_record_id"])} ↗</a>' for o in obs[:6] if str(o["source_url"] or "").startswith("http")) + '</p>'
    body = (f'<div class="dir-head"><div class="kicker">Event trace · 编号追踪</div><h1>追踪：{_e(token)}</h1>'
            f'<p class="lede">结论：<b>{_e(badge)}</b></p></div>'
            '<form class="card" method="get" action="/event-library/trace" role="search" style="padding:12px">'
            f'<input type="search" name="q" value="{_e(token)}" aria-label="编号"><button type="submit">追踪</button>'
            ' <a class="chip" href="/event-library">回完整事件库</a></form>'
            + timing_note + rows + ev_links)
    return layout(title=f"编号追踪 {token} · MedRadar", body=body, active="daily")

def event_detail_page(event_id: str) -> str | None:
    from .pages import layout
    con = _connect()
    if con is None:
        return None
    try:
        try:
            row = con.execute("SELECT * FROM intel_event WHERE event_id = ?", (event_id,)).fetchone()
        except sqlite3.Error as error:
            # PHASE III round 54: unreadable ledger must not become the route's 404 「事件未找到」.
            return layout(title="事件库读不出来 · MedRadar", active="daily",
                          body=('<h1>事件库读不出来</h1><div class="gap"><b>radar.db 读不出来。</b>'
                                f'读库失败：<code>{_e(type(error).__name__)}: {_e(str(error)[:120])}</code>。'
                                '这是读取失败，<b>不代表该事件不存在</b>；请稍后重试。</div>'))
    finally:
        con.close()
    if row is None:
        return None
    r = dict(row)
    evid = ""
    try:
        evid = "".join(f'<li><a href="{_e(it.get("url"))}" target="_blank" rel="noopener noreferrer">{_e(it.get("title") or it.get("url"))} ↗</a></li>'
                       for it in json.loads(r.get("evidence_json") or "[]") if isinstance(it, dict) and str(it.get("url") or "").startswith("http"))
    except Exception:
        evid = ""
    body = (f'<div class="dir-head"><div class="kicker">Event · 完整事件库</div><h1>{_e(r.get("title"))}</h1>'
            f'<p class="lede">{_e(r.get("summary") or "")}</p></div>'
            '<div class="card" style="padding:12px"><table><tbody>'
            f'<tr><th>事件编号</th><td>{_e(r.get("event_id"))}</td></tr>'
            f'<tr><th>类型 / 来源</th><td>{_e(_EVENT_TYPE_LABEL.get(str(r.get("event_type")), r.get("event_type")))} · {_e(_SOURCE_LABEL.get(str(r.get("source_id")), r.get("source_id")))}</td></tr>'
            f'<tr><th>事件日期</th><td>{_e(r.get("event_date"))}</td></tr>'
            f'<tr><th>官方发布</th><td>{_e(r.get("source_published_at"))}</td></tr>'
            f'<tr><th>MedRadar 首次发现</th><td>{_e(_when(r.get("first_detected_at"), zone=True))}</td></tr>'
            f'<tr><th>最后核实</th><td>{_e(_when(r.get("last_verified_at"), zone=True))}</td></tr>'
            '</tbody></table>'
            + (f'<h3>原始证据</h3><ul>{evid}</ul>' if evid else "")
            + f'<p class="small muted"><a href="/event-library/trace?q={quote(str(r.get("event_id") or ""))}">追踪此事件编号 →</a> · <a href="/event-library">回完整事件库</a></p></div>')
    return layout(title=f"{r.get('title')} · 事件库", body=body, active="daily")


def register(router: Any) -> None:
    from fastapi import Query
    from fastapi.responses import HTMLResponse
    from starlette.responses import Response

    @router.get("/event-library", response_class=HTMLResponse)
    def events_view(q: str = Query("", max_length=120), source: str = Query("", max_length=60),
                    kind: str = Query("", max_length=60), days: int = Query(0, ge=0, le=3650),
                    page: int = Query(1, ge=1, le=10000)) -> Any:
        return HTMLResponse(events_page(q=q, source=source, kind=kind, days=days, page=page))

    @router.get("/event-library/trace", response_class=HTMLResponse)
    def events_trace_view(q: str = Query("", max_length=120)) -> Any:
        return HTMLResponse(trace_page(q=q))

    @router.get("/event-library/{event_id}", response_class=HTMLResponse)
    def event_detail_view(event_id: str) -> Any:
        html = event_detail_page(event_id)
        if html is None:
            return Response('<h1>事件未找到</h1><p>该事件编号不在完整事件库中。<a href="/event-library">回事件库</a></p>',
                            status_code=404, media_type="text/html; charset=utf-8")
        return HTMLResponse(html)
