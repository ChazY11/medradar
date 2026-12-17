"""What this deployment actually holds, and what it does not.

The coverage page used to print raw JSON blobs and an empty source table, and its paper count
disagreed with the landing page by five because each counted at a different moment. A page whose job
is to say "this is what we know" cannot itself be approximate.

So coverage is assembled in one place: the materialised counts for the expensive numbers (so the
page agrees with the landing page), a handful of cheap live queries for the shape of each set, and an
explicit list of what is still missing.
"""

from __future__ import annotations

import json
import os

from datetime import datetime, timezone
from pathlib import Path
from typing import Any

# 第 284 轮：源失败原因的分类器只有一份实现（`medradar/radar/source_health.py`）。
# 我最初把它写成函数内导入，锚点落错地方，导致 `/sources` 500（NameError）——模块级更稳。
from .source_health import classify_failure, networks_of  # noqa: E402

#: Two scheduler cycles plus slack. Beyond this the graph is history, not a radar.
STALE_AFTER_HOURS = 12.0

#: (key, label, count-key, note). ``None`` for the note means "say nothing extra".
DATASETS: tuple[tuple[str, str, str, str], ...] = (
    ("devices", "UDI 设备注册", "devices", "FDA GUDID 全量释放文件"),
    ("corpus", "510(k) 批文语料", "corpus", "已归档的批文正文，逐份可查"),
    ("failures", "MAUDE 失效记录", "failures", "按产品码扫过；未扫的码见下方缺口"),
    ("trials", "临床试验", "trials", "ClinicalTrials.gov，按器械干预筛选"),
    ("patents", "专利", "patents", "Google Patents 分批抓取，覆盖有限"),
    ("papers", "论文全文", "papers", "已归档全文，不是摘要"),
    ("codes", "FDA 产品码分类", "codes", "每个产品码对应的器械类别与专科"),
)


def _scalar(reference, sql: str, default: int = 0) -> int:
    try:
        row = reference.conn.execute(sql).fetchone()
        return int(row[0] or 0) if row else default
    except Exception:  # noqa: BLE001 - an absent table is a zero with a reason elsewhere
        return default


def _distinct(reference, sql: str) -> int:
    return _scalar(reference, sql)


def shape(reference) -> dict[str, Any]:
    """The shape of each dataset: how many codes, models, sponsors, assignees it covers."""
    return {
        "failure_codes": _distinct(
            reference, "SELECT COUNT(DISTINCT product_code) FROM maude_failure_index"),
        "failure_models": _distinct(
            reference, "SELECT COUNT(DISTINCT model_norm) FROM maude_failure_index"),
        "failure_brands": _distinct(
            reference, "SELECT COUNT(DISTINCT brand_norm) FROM maude_failure_index"),
        "trial_sponsors": _distinct(
            reference, "SELECT COUNT(DISTINCT lead_sponsor) FROM trial"),
        "patent_assignees": _distinct(
            reference, "SELECT COUNT(DISTINCT organization_norm) FROM bulk_patent_assignee "
                       "WHERE COALESCE(assignee_type,'applicant') <> 'query_matched'"),
        "specialties": _distinct(
            reference, "SELECT COUNT(DISTINCT medical_specialty) FROM product_code_class"),
        "register_codes": _distinct(
            reference, "SELECT COUNT(DISTINCT j.value) FROM udi_device d, "
                       "json_each(d.product_codes) j"),
        # Do the leader table and the failure index cover the same codes? Both are built from the
        # clearance-bearing census, so the failure codes should be a subset. Audit 17 asked; this answers with
        # numbers and fails loudly if a future run breaks the invariant.
        **_code_windows(reference),
    }


def _map_companies(service: Any) -> tuple[int, list[str]]:
    """How many companies the technology map actually tracks, read from its own snapshot."""
    candidates = []
    try:
        candidates.append(Path(str(getattr(getattr(service, "paths", None), "root", "") or "")))
        candidates.append(Path(str(getattr(service, "radar_dir", "") or "")))
        candidates.append(Path(os.environ.get("MEDRADAR_RADAR_DIR") or ""))
        candidates.append(Path("/srv/medradar/data/radar"))
    except Exception:  # noqa: BLE001 - no candidate, no line
        candidates = []
    try:
        root = next(path for path in candidates if str(path) and (path / "map_page.json").is_file())
        payload = json.loads((root / "map_page.json").read_text(encoding="utf-8"))
        raw = payload.get("companies") or []
        # Measured on the live snapshot: `companies` is a list of **id strings** (["draeger", "ge", "philips"]),
        # and the display names live on the topic rows. A dict form is accepted too, because the shape changed
        # once already and both readers must survive it.
        items = list(raw.values()) if isinstance(raw, dict) else list(raw)
        names = []
        for item in items:
            if isinstance(item, dict):
                names.append(str(item.get("display_name") or item.get("organization_id") or ""))
            elif isinstance(item, str):
                names.append(item)
        if not any(isinstance(item, dict) for item in items):
            # No display names on the top-level list; take them from the topics, which carry both id and name.
            seen: dict[str, str] = {}
            for topic in payload.get("topics") or []:
                for company in (topic.get("companies") or []):
                    key = str(company.get("organization_id") or "")
                    label = str(company.get("display_name") or company.get("label_zh") or key)
                    if key and key not in seen:
                        seen[key] = label
            if seen:
                names = [seen.get(name, name) for name in names] or list(seen.values())
        names = [name for name in names if name]
        return len(names), names[:4]
    except Exception:  # noqa: BLE001 - no snapshot, no gap line
        return 0, []


#: The goal's targets for the patent lane, and the per-query cap the fetcher currently uses.
TARGET_APPLICANT_ROWS = 3000
TARGET_ASSIGNEES = 500
#: Round 158: how many consecutive real nights with zero net applicant rows before this lane is declared stalled rather than slow.
#: Ten is not a magic number - it is roughly two weeks of the timer, long enough that a window reopening would almost certainly have
#: been caught by one of the three attempts per night, and short enough that nobody keeps waiting for it out of habit.
PATENT_STOP_AFTER_NIGHTS = 10
PER_QUERY_CAP = 40
#: The backoff ladder lives in `patent_status.BACKOFF_SCHEDULE`; there is deliberately no second copy of it here.
#: What a deeper crawl of one company yields, and what it costs. Measured, not estimated.
DEEP_CRAWL_RECORDS = 174
DEEP_CRAWL_SECONDS = 35
#: Round 73, measured twice on the live source: 12 pages of one company returns 120 rows in 23 s, and 24 page requests
#: (2 companies x 12) stay under the 26-request point where the source starts answering 503 for >25 minutes.
NIGHTLY_COMPANIES = 2
NIGHTLY_PAGES = 12
BURST_REQUEST_LIMIT = 26
#: Round 77, measured once on the live source with the window open: 2 companies x 12 pages wrote 120 rows each and the
#: applicant table grew by **89**. Before this night the recorded history held eight consecutive runs at net 0.
NIGHTLY_NET_MEASURED = 89


def _patent_lane(reference, state: Mapping[str, Any], labelers: int) -> dict[str, Any]:
    """How the patent lane is doing, as numbers: what we hold, what the last run managed, what is left.

    Measured 2026-11-29 after a 40-company run: 394 records, 148 organizations, 129 with the applicant field
    naming them, 3 of 40 companies refused by the source. Without these numbers "专利还在补" is a sentence; with
    them it is a state a reader can judge.
    """
    def _count(sql: str) -> int | None:
        try:
            return int(reference.conn.execute(sql).fetchone()[0] or 0)
        except Exception:  # noqa: BLE001 - a missing table is unknown, not zero
            return None

    rows = _count("SELECT COUNT(*) FROM bulk_patent")
    organizations = _count("SELECT COUNT(DISTINCT organization_norm) FROM bulk_patent_assignee")
    attributed = _count("SELECT COUNT(DISTINCT organization_norm) FROM bulk_patent_assignee"
                        " WHERE COALESCE(assignee_type,'applicant') <> 'query_matched'")
    # Three populations, kept apart on purpose. `applicant_rows` is the only one that is evidence about who filed;
    # `query_matched_rows` is what a text search returned and must never be added to it (round 178's rule).
    applicant_rows = _count("SELECT COUNT(*) FROM bulk_patent_assignee"
                            " WHERE COALESCE(assignee_type,'applicant') <> 'query_matched'")
    matched_rows = _count("SELECT COUNT(*) FROM bulk_patent_assignee"
                          " WHERE assignee_type = 'query_matched'")
    # Round 51: the arithmetic behind the target, so the page can say what closing the gap would take instead of quoting a
    # number nobody can act on. Measured 2026-11-30: 365 applicant records over 129 organizations = 2.83 each, and 8
    # organizations already sit exactly on a per-query cap of 40 - which means they hold more than we fetched.
    gap: dict[str, Any] = {}
    try:
        need_records = max(TARGET_APPLICANT_ROWS - int(applicant_rows or 0), 0)
        need_orgs = max(TARGET_ASSIGNEES - int(attributed or 0), 0)
        per_org = round(int(applicant_rows or 0) / int(attributed), 2) if attributed else 0.0
        cap_hits = _count("SELECT COUNT(*) FROM (SELECT organization_norm, COUNT(*) c"
                          " FROM bulk_patent_assignee GROUP BY 1 HAVING c = "
                          f"{int(PER_QUERY_CAP)})")
        # Round 84: the rate comes from the ledger, not from one manual run. `patent_nights` says how many recorded nights
        # actually gained; when none has, the page must not print a nights-left figure at all.
        ledger: dict[str, object] = {}
        try:
            from .nightly import patent_nights as _patent_nights

            ledger = _patent_nights(None)   # ledger_path() resolves MEDRADAR_RADAR_DIR itself
        except Exception:  # noqa: BLE001 - the lane renders without the ledger
            ledger = {}
        observed = ledger.get("average_of_gaining")
        nights = (int(need_records / observed) + 1) if (need_records and observed) else 0
        gap = {"need_records": need_records, "need_orgs": need_orgs, "per_org": per_org,
               "nightly_net": int(observed) if observed else 0, "nights_left": nights,
               "nights_real": int(ledger.get("real_nights") or 0),
               "nights_gaining": int(ledger.get("with_gain") or 0),
               "nights_total_net": int(ledger.get("total_net") or 0),
               "nights_available": bool(ledger.get("available")),
               "requests": int(ledger.get("requests") or 0),
               "blocked": int(ledger.get("blocked") or 0),
               "net_per_request": ledger.get("net_per_request"),
               "capped_orgs": cap_hits, "cap": int(PER_QUERY_CAP),
               # Measured 2026-11-30 on a copy of the live database, one company, Google Patents: 4 pages -> 40 rows,
               # 18 pages -> 174 rows (the source reported 175), 35 seconds. Depth is the cheaper route to the target,
               # so the page offers it with its own numbers instead of only asking for more companies.
               "deep_records": DEEP_CRAWL_RECORDS, "deep_seconds": DEEP_CRAWL_SECONDS}
    except (TypeError, ValueError):
        gap = {}
    # Per-company refusals: which names, when, with what answer. "2 家被拒" without names is a number a reader cannot
    # act on - and repeating the same two names every night is a fact worth seeing.
    try:
        from .patent_status import cooldown, failure_counts, recent_failures

        failures = recent_failures(reference, limit=5)
        counts = failure_counts(reference)
        # Round 55: no override here. Passing a fixed window made the page report a different set of companies than the
        # fetcher skipped (page said 4 until 02:09, the ladder said 2 until 16:09) - the same "one caller overrides the
        # rule" mistake that `cooldown_names` had.
        cooling = cooldown(reference)
    except Exception:  # noqa: BLE001 - the lane renders without them
        failures, counts, cooling = [], {}, {}
    return {"rows": rows, "organizations": organizations, "attributed": attributed,
            "applicant_rows": applicant_rows, "query_matched_rows": matched_rows, "gap": gap,
            "last_failures": failures, "failure_counts": counts,
            "cooling_count": len(cooling),
            "cooling_until": min((item["retry_at"] for item in cooling.values()), default=""),
            "labelers": int(labelers or 0) or None,
            "share": (100.0 * attributed / labelers) if attributed and labelers else None,
            "attempted": int(state.get("attempted") or 0),
            "failed": int(state.get("failed") or 0),
            "refused": bool(state.get("refused")),
            "attempted_at": state.get("attempted_at"), "available": bool(state.get("available"))}


def _code_windows(reference) -> dict[str, Any]:
    try:
        from .failure_index import code_windows

        state = code_windows(reference)
    except Exception as error:  # noqa: BLE001 - the page shows what it can
        return {"leader_codes": None, "swept_codes": None, "swept_outside_leader": None,
                "code_windows_error": str(error) or type(error).__name__}
    return {"leader_codes": state.get("leader"), "swept_codes": state.get("swept"),
            "swept_outside_leader": state.get("only_in_swept")}


def source_gap(source: dict) -> dict | None:
    """Wording for a failing source gap; deferred Retry-After and BLOCKED are not active failures."""
    source_id = str(source.get("source_id") or "")
    failures = int(source.get("consecutive_failures") or 0)
    if failures < 5:
        return None
    tail = ((f"，最后成功 {str(source.get('last_success'))[:10]}" if source.get("last_success")
             else "，从未成功")
            + (f"；原因：{str(source.get('reason') or '')[:80]}" if source.get("reason") else ""))
    if source.get("deferred_until"):
        return {"title": f"源 {source_id} 暂缓重试（Retry-After）",
                "detail": (f"连续失败 {failures} 次" + tail
                           + f"；按 Retry-After 延迟到 {str(source['deferred_until'])[:19]} 再试。")}
    if str(source.get("access_state") or "") == "BLOCKED":
        return {"title": f"源 {source_id} 已按访问策略停用",
                "detail": (f"历史失败 {failures} 次（访问策略已停用，不再调度）" + tail
                           + "。这个源贡献的数据停在那一刻。")}
    if source.get("status") == "FAILED":
        return {"title": f"源 {source_id} 持续失败",
                "detail": f"连续失败 {failures} 次{tail}。这个源贡献的数据停在那一刻。"}
    return None


def _deferred_sources(ledger: Any, now: datetime | None = None) -> dict[str, str]:
    """Sources whose latest source_failure has a future retry_after_at (Retry-After deferral)."""
    current = now or datetime.now(timezone.utc)
    try:
        rows = ledger.raw(
            "SELECT source, MAX(retry_after_at) AS retry_after_at FROM source_failure"
            " WHERE retry_after_at IS NOT NULL GROUP BY source")
    except Exception:  # noqa: BLE001 - old ledgers may not have source_failure
        return {}
    deferred: dict[str, str] = {}
    for row in rows:
        raw = str(row.get("retry_after_at") or "")
        try:
            stamp = datetime.fromisoformat(raw.replace("Z", "+00:00"))
        except ValueError:
            continue
        if stamp.tzinfo is None:
            stamp = stamp.replace(tzinfo=timezone.utc)
        if stamp > current:
            deferred[str(row.get("source") or "")] = raw
    return deferred


def source_health(service: Any) -> dict[str, Any]:
    """Per-source status and how stale the graph is, for the coverage page.

    Measured 2026-11-26: the radar's three monitored sources had been refusing this host for days -
    draeger_official 403 Forbidden, 355 consecutive failures, newest observation 211 hours old - while
    /sources said only "the map covers three companies". A graph that has stopped updating and does
    not say so is the failure this whole product exists to avoid: the page looks fine and the numbers
    are historical.

    Everything here is read from the ledger's own records; nothing is inferred.
    """
    report: dict[str, Any] = {"available": False, "sources": [], "newest_observation": None,
                              "stale_hours": None, "stale": False, "reason": None}
    try:
        from .health import source_status

        with service.ledger() as ledger:
            rows = source_status(ledger, service.taxonomy())
            deferred = _deferred_sources(ledger)
            try:
                newest = ledger.raw(
                    "SELECT MAX(first_observed_at) AS newest FROM observation")[0]["newest"]
            except Exception:  # noqa: BLE001 - an empty ledger has no newest
                newest = None
    except Exception as error:  # noqa: BLE001 - no ledger is a state, not a crash
        report["reason"] = type(error).__name__
        return report

    sources = []
    now = datetime.now(timezone.utc)
    for row in rows:
        # `source_status` names these last_success_check_at / newest_observation_at /
        # last_failure_message; reading the wrong key silently printed "from never" for every source.
        last_success = (row.get("last_success_check_at")
                        or row.get("newest_observation_at"))
        hours = row.get("hours_since_success")
        if hours is None and last_success:
            try:
                stamp = datetime.fromisoformat(str(last_success).replace("Z", "+00:00"))
                if stamp.tzinfo is None:
                    stamp = stamp.replace(tzinfo=timezone.utc)
                hours = round((now - stamp).total_seconds() / 3600.0, 1)
            except ValueError:
                hours = None
        sources.append({
            "source_id": str(row.get("source_id") or ""),
            "status": str(row.get("status") or "UNKNOWN"),
            "enabled": bool(row.get("enabled", True)),
            "last_success": last_success,
            "hours_since_success": hours,
            "consecutive_failures": int(row.get("consecutive_failures") or 0),
            # A failure counter only ever grows: it never resets until a run succeeds, so "1,143 failures"
            # reads as "broken now" even when the last attempt was hours ago and the endpoint has since
            # recovered (measured 2026-11-28: europepmc showed 1,143 while the same query answered 200 from
            # this host). The watermark is the number a reader actually needs - how current is the data.
            "last_failure_at": row.get("last_failure_at"),
            "watermark": row.get("watermark"),
            "reason": str(row.get("last_failure_message") or row.get("access_reason") or ""),
            "deferred_until": deferred.get(str(row.get("source_id") or "")),
            # 第 284 轮：光有原因还不够——读者要知道**该等还是该查**。
            # 实测：europepmc 的 24 次失败原文是 503（上游关门），旧页面与旧检查都把它说成「这个源坏了」。
            "failure_kind": classify_failure(str(row.get("last_failure_message") or ""))[0],
            # 第 285 轮：一条源停了，读者最想知道的是「所以我看到的哪块是旧的」。
            "networks": networks_of(str(row.get("source_id") or "")),
            "access_state": str(row.get("access_state") or ""),
            "observations": int(row.get("observations_total") or 0),
            "cadence_hours": row.get("cadence_hours"),
        })
    report["sources"] = sources
    report["available"] = True
    report["newest_observation"] = newest

    # Staleness is a fact about the graph, not about any one source: the newest observation any
    # source managed to record. Beyond two scheduler cycles without one, the page must say so.
    if newest:
        try:
            stamp = datetime.fromisoformat(str(newest).replace("Z", "+00:00"))
            if stamp.tzinfo is None:
                stamp = stamp.replace(tzinfo=timezone.utc)
            hours = (datetime.now(timezone.utc) - stamp).total_seconds() / 3600.0
            report["stale_hours"] = round(hours, 1)
            report["stale"] = hours >= STALE_AFTER_HOURS
        except ValueError:
            report["stale_hours"] = None
    return report


def coverage(reference, *, corpus_dir: str | Path | None = None,
             service: Any = None) -> dict[str, Any]:
    """Everything the coverage page prints, from the stored counts plus live shape queries."""
    from .store_stats import read as read_stats

    stored = read_stats(reference)
    counts = dict(stored.get("counts") or {})
    if not counts.get("corpus") and corpus_dir is not None:
        try:
            counts["corpus"] = sum(1 for _ in Path(corpus_dir).glob("*.json"))
        except OSError:
            counts["corpus"] = 0

    # The shape of each set is materialised too. Measured: `register_codes` expands the JSON product
    # codes of 5.2M rows (6.7 s warm), and reading it live made this page take 21.5 s. A live query
    # runs only for the keys the nightly pass has never written.
    keys = ("failure_codes", "failure_models", "failure_brands", "trial_sponsors",
            "patent_assignees", "specialties", "register_codes")
    parts = {key: int(counts[key]) for key in keys if key in counts}
    if len(parts) < len(keys):
        live = shape(reference)
        for key in keys:
            parts.setdefault(key, int(live.get(key) or 0))

    datasets = []
    for key, label, count_key, note in DATASETS:
        item = {"key": key, "label": label, "count": int(counts.get(count_key) or 0),
                "note": note}
        if key == "papers":
            # Files beside the index that are not in it. Measured 2026-11-28: 5,755 corpus files, 5,485
            # indexed, and 270 that produced no vocabulary term - invisible until the indexer counted
            # them, so the page called 5,485 the whole literature lane.
            files = int(counts.get("paper_files") or 0)
            indexed = int(counts.get("paper_indexed") or item["count"] or 0)
            if files and files > indexed:
                item["beside"] = (f'语料目录里还有 {files - indexed} 个文件没有被索引：'
                                  f'它们没有命中注册表词表的词，无法检索。')
            # Which years the corpus actually covers. Measured 2026-11-28: 4,676 of 5,485 are 2026 and
            # 4 are dated 2027 (journal pre-fills). A reader comparing "论文 5,485" with another source
            # needs to know that this is one recent crawl, not a decade of the literature.
            try:
                years = reference.conn.execute(
                    "SELECT substr(published_at,1,4) AS y, COUNT(*) FROM paper_meta"
                    " WHERE COALESCE(published_at,'') <> '' GROUP BY y ORDER BY y DESC"
                ).fetchall()
            except Exception:  # noqa: BLE001 - no index yet
                years = []
            if years:
                # Not `parts`: that name is the shape mapping used further down this function, and
                # rebinding it here made every later `parts.get(...)` fail on a list.
                year_parts = [f'{str(y)} 年 {int(nn):,}' for y, nn in years[:4]]
                older = int(sum(int(nn) for y, nn in years[4:]))
                if older:
                    year_parts.append(f'更早 {older:,}')
                item["years"] = ("按发表日期：" + " · ".join(year_parts)
                                 + "（一轮抓取的结果，年份集中）")
        datasets.append(item)

    # Gaps are computed, not remembered: each one names what is missing and why.
    gaps: list[dict[str, str]] = []
    with_rows = parts.get("failure_codes") or 0
    register_codes = parts.get("register_codes") or 0
    # "Checked" and "had records" are different numbers, and printing one where the other belongs is
    # how this page claimed 838 of 5,229 forever: 838 counted codes that produced rows, so a code that
    # was swept and found empty could never be counted as covered. The sweep record fixes the count;
    # this sentence reports both halves of it.
    try:
        from .code_census import product_code_census, swept_codes
        from .failure_index import sweep_state

        checked_state = sweep_state(reference)
        # The union, not the maximum: the codes that produced rows and the codes that were checked
        # and found empty are disjoint sets, and taking either alone undercounts the work done.
        checked = len(swept_codes(reference))
        # The sweep can only reach codes that sit on a device with a clearance; the register holds
        # more codes than that. Reporting progress against the larger number would make complete
        # coverage of everything reachable look like partial coverage forever.
        sweeper_census = len(product_code_census(reference))
    except Exception:  # noqa: BLE001 - no sweep table yet
        checked_state = {"swept": 0, "empty": 0, "last_swept_at": None}
        checked, sweeper_census = 0, 0
    empty = int(checked_state.get("empty") or 0)
    parts["failure_codes_checked"] = checked
    parts["failure_codes_empty"] = empty
    # The two code windows, checked against each other (audit 17's second question). `code_leader` and the
    # failure sweep are both built from the clearance-bearing census, so the swept codes should sit inside the
    # leader codes; this is the number that says whether they do. Measured 2026-11-29: 838 of 946, none outside.
    windows = _code_windows(reference)
    parts["leader_codes"] = windows.get("leader_codes")
    parts["swept_codes"] = windows.get("swept_codes")
    parts["swept_outside_leader"] = windows.get("swept_outside_leader")
    denominator = sweeper_census or register_codes
    # Round 341 (audit 10/20). `checked` is `None` when the census could not be read, and `None < 946` raises
    # TypeError - so the degraded path would crash the page instead of saying it could not tell. Measured by
    # disabling the census against the production store.
    if denominator and checked is not None and checked < denominator:
        detail = (f"已检查 {checked:,} 个产品码（其中 {empty:,} 个查了没有任何可连接的失效记录）。"
                  f"可扫的码是那些出现在某台有批文设备上的码，共 {denominator:,} 个；"
                  f"寄存器里还有 {max(0, register_codes - denominator):,} 个码没有和任何批文关联，"
                  f"扫不到。没查到的码下，设备会显示「产品码还没扫过」，而不是「没有失效」。")
        if checked_state.get("last_swept_at"):
            detail += f"最近一次扫描：{str(checked_state['last_swept_at'])[:16]}。"
        gaps.append({"title": "失效记录只扫了部分产品码", "detail": detail})
    elif denominator:
        gaps.append({
            "title": "失效记录已覆盖全部可扫产品码",
            "detail": (f"已检查 {denominator:,} 个可扫的产品码，其中 {empty:,} 个查了没有可连接的"
                       f"失效记录。「没有失效」是查过的结论，不是空白。"),
        })
    labelers = int(counts.get("labelers") or _scalar(
        reference, "SELECT COUNT(DISTINCT labeler_duns) FROM udi_device"))
    # "Behind" and "refused" are different facts. Measured: eight companies returned HTTP 503 every
    # night for a week; the page said only that 92 of 12,537 had patents, which reads as "the job is
    # catching up" when in reality the source had stopped answering this host.
    try:
        from .patent_status import read as read_patent_status

        patent_state = read_patent_status(reference)
    except Exception:  # noqa: BLE001 - no status table yet
        patent_state = {"available": False}
    parts["patent_lane"] = _patent_lane(reference, patent_state, labelers)
    # The materialised counter is written by the nightly and was measured a day stale on 2026-11-29: it said 92
    # assignees while a live COUNT said 129, so this page printed both numbers for one fact. The lane's count is
    # a single indexed COUNT, so it wins - the page may not state two answers to one question.
    if parts["patent_lane"].get("attributed") is not None:
        parts["patent_assignees"] = int(parts["patent_lane"]["attributed"])
    # Read after the override: reading it above printed 92 (the frozen counter) in the gap and 129 (live) in the
    # lane line, on one page, for one fact.
    covered_assignees = parts.get("patent_assignees") or 0
    if patent_state.get("available") and patent_state.get("refused"):
        gaps.append({
            "title": "专利源拒绝本机",
            "detail": (f"Google Patents 对自动化请求返回 503（拦截页），最近一次尝试 "
                       f"{str(patent_state.get('attempted_at'))[:16]}："
                       f"{patent_state.get('failed')}/{patent_state.get('attempted')} 家公司全部失败。"
                       f"这不是抓得慢，是抓不到；专利数停在 {int(counts.get('patents') or 0):,} 条，"
                       f"覆盖 {covered_assignees:,} 个受让人。EPO OPS 的账号仍在审核，"
                       f"换源需要 key，不是改几行代码能解决的。"),
        })
    elif covered_assignees and labelers and covered_assignees < labelers:
        gaps.append({
            "title": "专利只覆盖了部分受让人",
            "detail": f"{covered_assignees:,} 个受让人有专利数据，注册表里有 {labelers:,} 个 labeler。"
                      f"没有记录的公司在页面上会写「还没抓过」，不是「没有专利」。",
        })
    if not counts.get("patents"):
        gaps.append({"title": "专利源未接通",
                     "detail": "EPO OPS 账号仍在审核（受理号 51279）。"})
    gaps.append({
        "title": "预印本抓取被拒",
        "detail": "bioRxiv/medRxiv 拒绝本机出口地址；论文增量目前靠 europepmc 那条线。",
    })
    # The company list is read from the map snapshot, not remembered here: it was hard-coded as "3 家公司
    # (Philips / GE / Dräger)" and would have gone on saying three after a fourth was added.
    graph_companies, graph_names = _map_companies(service)
    if graph_companies:
        gaps.append({
            "title": f"图谱只覆盖 {graph_companies} 家公司",
            "detail": f"科技地图追踪 {' / '.join(graph_names) if graph_names else '已登记的公司'}。"
                      "其余公司有「技术领域」（按产品码分类），但没有图谱。",
        })
    # A source that has failed for days is worth its own gap, even when the graph as a whole is
    # still moving: draeger_official had refused this host 356 times while crossref published
    # normally, and "the map covers three companies" said nothing about that.
    health = source_health(service) if service is not None else {}
    for source in health.get("sources") or []:
        gap = source_gap(source)
        if gap is not None:
            gaps.append(gap)

    if health.get("stale"):
        gaps.insert(0, {
            "title": "图谱数据已停止更新",
            "detail": f"最新的观测记录是 {health.get('stale_hours')} 小时前。"
                      f"科技地图与实时雷达展示的是历史快照，不是当前状态。",
        })
    return {"datasets": datasets, "shape": parts, "gaps": gaps,
            "updated_at": stored.get("updated_at"), "available": stored.get("available", False),
            "health": health}


__all__ = ["DATASETS", "STALE_AFTER_HOURS", "coverage", "shape", "source_health"]
