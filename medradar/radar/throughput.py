"""R36: "does each source still supply?" as a package module, so the health check and the CLI share one rule.

R35 wrote the classifier inside `tools/ops/source_throughput.py`. The health check needs the same rule, and a tool
the package imports is a tool that can drift from it - so the measurement moves here (standard library, read-only)
and the CLI becomes a thin printer.

The rule, measured on production 2026-12-11:

    expected_gap = median gap, in days, between the days on which the source produced something new
    silent       = days_since_last_new > max(2 days, 3 × expected_gap)

Two decisions encoded here, both from measurement rather than taste:

* **Cadence, not a flat 48 hours.** `openfda_recall` batch-refreshes every ~8 days; a flat rule calls it broken and
  an alarm that cries wolf twice gets ignored. Sources with too little history to have a cadence get a conservative
  default week, marked so the reader knows the limit was not measured - the first version gave them *no* limit,
  which made the least-known source look the safest (`draeger_official` sat 24.1 days quiet and was reported SLOW).
* **Three blanks that used to be invisible.** Measured 2026-12-11, the supply table showed 22 sources and hid
  three different kinds of hole:
  `gehealthcare_official` (in `source_state`, BLOCKED, never once succeeded, zero observations - it simply did not
  appear), `openfda_510k` (state ENABLED with a success an hour ago, **zero observations** but 326 events - it writes
  events without going through the observation ledger, so observation-based supply cannot judge it), and
  `epo_publication_server` (121 observations, **no `source_state` row at all** - nothing tracks it).
  A table that silently omits these is a coverage claim that cannot be checked. They now have verdicts:
  `NEVER-RAN`, `EVENTS-ONLY`, `UNTRACKED`.
* **Declared exemptions instead of silence.** Two vendor sites have been dark for weeks (`draeger_official`,
  `philips_official`) because their sites answer 403 to everything we send. Leaving them on the source list while
  they produce nothing promises a signal that does not exist; removing them quietly hides a coverage claim. So they
  are exempt **with a written reason and a review date**, they still appear in the measurement, and the health check
  distinguishes "known dark" (WARN, with the reason) from "went dark unexpectedly" (FAIL).
"""
from __future__ import annotations

import sqlite3
from datetime import datetime, timezone
from statistics import median
from typing import Any

#: 快照类来源：本来就只抓一次全量，之后只在有变化时更新，不该按「每天新增」评判。
SNAPSHOT_SOURCES = frozenset({"openfda_device"})

#: 静默判定的下限：任何源安静超过这么久都值得看一眼，即使它本来就很慢。
MIN_SILENT_DAYS = 2.0

#: 没有节奏数据时（只做过一次批量装载、或新增天数太少）用什么节奏。见模块注释：不能给 None。
DEFAULT_GAP_DAYS = 7.0

#: 要几个「有新增的日子」才敢用中位间隔当节奏。实测 2026-12-11：`philips_official` 只有 10 条观测、
#: 集中在两三天里（一次批量装载），于是算出「节奏 2 天、限值 6 天」，被判成 SILENT——**一个批量装载被误读成
#: 高频节奏**。三天以下的样本不足以描述节奏，退回默认值。
MIN_DAYS_FOR_CADENCE = 4

#: 事件源里**记录本身是不可变事实**的那些：一条 510(k) 批文、一次召回、一份 MDR、一份 8-K。
#:
#: Round 748（EVOLUTION-002 R39）。实测 2026-12-11：19 个产出事件的源里有 7 个只写 `intel_event`、不写
#: `observation`，因此**没有版本与变更历史**——台账侧有 85,911 行 `observation_version` / 85,942 行
#: `observation_change`，而这 7 个源一行都没有。
#:
#: 对不可变事实这不构成损失：新事实是新记录，不是对旧记录的修改（一条批文不会「变成」另一条批文）。
#: 对**可被编辑的文档**（新闻稿）才是损失，而新闻稿的编辑对这家产品的读者不重要。所以这张表不是「豁免」，
#: 而是把判断写下来：谁不需要变更历史，为什么，以及损失落在哪里。
# 用 dict 而不是 frozenset：frozenset(\{...: "..."\}) 会把理由丢掉，只留键——理由才是这张表的价值。
IMMUTABLE_FACT_SOURCES: dict[str, str] = {
    "openfda_510k": "批文：一条 k_number 是终局决定，不会被编辑成另一条",
    "openfda_pma": "PMA 批件以 P-number 为键，批准即终局，不会被编辑成另一条",
    "openfda_recall": "召回以 recall_number 与批次为键，发布后不再改写内容",
    "openfda_maude": "MDR 以 mdr_report_key 为键，收到即定稿（补充报告是新 key）",
    "sec_edgar": "8-K 以 accession 为键，提交后不可编辑（更正走新文件）",
    "hkex_news": "披露易公告以公告编号为键，发布即定稿",
    "cninfo_announcements": "A 股公告以公告编号为键，发布即定稿",
}

#: 已知并接受的静默源：写清原因与复核日期。**它们仍然出现在测量结果里**，只是不把整台机器判成故障。
#:
#: 2026-12-11 实测：两家厂商站对我们的请求一律 403（`KNOWN_ISSUES` 记录 567 次连续失败），分别安静 24.1 天
#: 与 10.5 天。要么修抓取，要么从源清单下线——两条路都还没定，所以在定之前既不假装它们在供货，也不让它们
#: 每晚把巡检变成 FAIL（那样其他告警会被淹没）。
KNOWN_SILENT: dict[str, dict[str, str]] = {
    "draeger_official": {
        "reason": "厂商站对所有请求返回 403；DRÄGER 的公开新闻页需要浏览器上下文，抓取未通过",
        "since": "2026-11-17",
        "review": "2026-12-31",
    },
    # Philips 原本也写在这里，理由是「同样 403」——**实测推翻了它**：source_state 里它是 ENABLED、连续失败 0、
    # 最近成功 2026-12-10T17:28，站点请求也只是 301 跳转到 /about/news-and-insights 后 200。它安静是因为
    # 它自己的新闻归档最新一篇就是 2026-11-30（不定期更新），不是被挡。声明表里删掉它，不是放宽标准，
    # 而是把没有证据的那一条撤回。
}


def _parse(value: object) -> datetime | None:
    if not value:
        return None
    try:
        moment = datetime.fromisoformat(str(value).replace("Z", "+00:00"))
    except ValueError:
        return None
    return moment if moment.tzinfo else moment.replace(tzinfo=timezone.utc)


def measure(db: str, *, window_days: int = 30, now: datetime | None = None) -> dict[str, Any]:
    """Per-source supply: how much, how recently, and whether that is out of character."""
    now = now or datetime.now(timezone.utc)
    try:
        connection = sqlite3.connect(f"file:{db}?mode=ro", uri=True, timeout=30)
    except sqlite3.Error:
        return {"available": False, "reason": "ledger not readable", "rows": [], "silent": [],
                "exempt_silent": [], "unexpected_silent": [], "upstream_quiet": [], "sources": 0,
                "checked_at": now.isoformat(timespec="seconds")}
    connection.row_factory = sqlite3.Row
    try:
        rows = connection.execute(
            "SELECT source, first_observed_at FROM observation"
            " WHERE first_observed_at IS NOT NULL").fetchall()
    except sqlite3.Error:
        return {"available": False, "reason": "observation not readable", "rows": [], "silent": [],
                "exempt_silent": [], "unexpected_silent": [], "sources": 0,
                "checked_at": now.isoformat(timespec="seconds")}
    # Does the fetch itself still work? A source that answers us and has nothing new is a quiet publisher, not a
    # broken pipeline - and confusing the two is how an alarm becomes noise. A missing or partial `source_state`
    # is not fatal: the answer becomes "unknown fetch state", never an exception, because a supply table must
    # render even on a ledger that predates the column.
    fetch_state: dict[str, dict[str, object]] = {}
    # Two shapes, on purpose. `enabled` exists on the live ledger but not on every older one (nor in the test
    # fixtures that predate R38). Asking for an absent column raises, and the first version treated that as "no
    # source_state at all" - which silently turned every source into an untracked one. Falling back keeps the
    # measurement readable on an old ledger instead of blanking it.
    for query, has_enabled in (((
            "SELECT source_id, access_state, consecutive_failures, last_success_check_at,"
            " first_success_at, enabled FROM source_state"), True), ((
            "SELECT source_id, access_state, consecutive_failures, last_success_check_at,"
            " first_success_at FROM source_state"), False)):
        try:
            for row in connection.execute(query):
                fetch_state[str(row["source_id"])] = {
                    "access_state": row["access_state"],
                    "consecutive_failures": row["consecutive_failures"],
                    "last_success_check_at": row["last_success_check_at"],
                    "first_success_at": row["first_success_at"],
                    "enabled": row["enabled"] if has_enabled else 1,
                }
            break
        except sqlite3.Error:
            fetch_state = {}
            continue
    connection.close()

    events_by_source: dict[str, int] = {}
    try:
        connection2 = sqlite3.connect(f"file:{db}?mode=ro", uri=True, timeout=30)
        connection2.row_factory = sqlite3.Row  # 少了这一行，row["source_id"] 抛 TypeError
        for row in connection2.execute("SELECT source_id, COUNT(*) AS n FROM intel_event GROUP BY 1"):
            events_by_source[str(row["source_id"])] = int(row["n"])
        connection2.close()
    except sqlite3.Error:
        events_by_source = {}

    by_source: dict[str, list[datetime]] = {}
    for row in rows:
        moment = _parse(row["first_observed_at"])
        if moment is not None:
            by_source.setdefault(str(row["source"]), []).append(moment)

    report: list[dict[str, Any]] = []
    # The union matters: a source with a state row and no observations, or observations and no state row, is a
    # coverage hole that an observation-only table hides by omission.
    for source in sorted(set(by_source) | set(fetch_state)):
        moments = by_source.get(source, [])
        if not moments:
            state = fetch_state.get(source) or {}
            first_ok = _parse(state.get("first_success_at"))
            last_ok = _parse(state.get("last_success_check_at"))
            events = events_by_source.get(source, 0)
            if first_ok is None and last_ok is None and not events:
                verdict = "NEVER-RAN"
            elif events and not fetch_state.get(source, {}).get("access_state") == "BLOCKED":
                # Succeeds, produces events, but never an observation: it bypasses the ledger, so its supply can
                # only be judged by its events, not by this table.
                verdict = "EVENTS-ONLY"
            elif events:
                verdict = "EVENTS-ONLY"
            else:
                verdict = "NO-OUTPUT"
            report.append({
                "source": source, "observations": 0, "last_48h": 0, "days_since_new": None,
                "expected_gap_days": DEFAULT_GAP_DAYS, "gap_is_default": True,
                "silent_after_days": 3 * DEFAULT_GAP_DAYS, "last_observed_at": None,
                "events": events,
                # Accepted means: no change history by design, and the doc says what that costs.
                "accepted_events_only": source in IMMUTABLE_FACT_SOURCES,
                "record_semantics": IMMUTABLE_FACT_SOURCES.get(source, ""),
                # A parked source (enabled=0) is not a coverage claim; the health check reports it without failing.
                "enabled": bool(fetch_state.get(source, {}).get("enabled", 1)),
                "fetch_ok": bool(fetch_state.get(source)) and not (fetch_state[source].get("consecutive_failures") or 0)
                            and last_ok is not None,
                "tracked": bool(fetch_state.get(source)),
                "fetch_failures": (fetch_state.get(source) or {}).get("consecutive_failures"),
                "verdict": verdict,
            })
            continue
        moments.sort()
        last = moments[-1]
        days_since = (now - last).total_seconds() / 86400.0
        recent = [moment for moment in moments
                  if (now - moment).total_seconds() <= window_days * 86400]
        in_48h = sum(1 for moment in moments if (now - moment).total_seconds() <= 2 * 86400)

        days = sorted({moment.date() for moment in recent})
        gaps = [(b - a).days for a, b in zip(days, days[1:])]
        # Too few distinct days describes a bulk load, not a rhythm (measured: Philips looked like a 2-day cadence
        # from one batch and was reported SILENT).
        expected_gap = float(median(gaps)) if gaps and len(days) >= MIN_DAYS_FOR_CADENCE else None
        gap_is_default = expected_gap is None
        if gap_is_default:
            expected_gap = DEFAULT_GAP_DAYS
        silent_after = max(MIN_SILENT_DAYS, 3.0 * expected_gap)

        state = fetch_state.get(source) or {}
        failures = state.get("consecutive_failures")
        last_ok = _parse(state.get("last_success_check_at"))
        fetch_ok = bool(state) and not (failures or 0) and last_ok is not None \
            and (now - last_ok).total_seconds() <= 2 * 86400

        if source in SNAPSHOT_SOURCES:
            verdict = "SNAPSHOT"
        elif in_48h:
            verdict = "SUPPLYING"
        elif days_since > silent_after and fetch_ok:
            # The fetcher ran recently, succeeded, and found nothing new: the publisher is quiet, not the pipeline.
            verdict = "UPSTREAM-QUIET"
        elif days_since > silent_after:
            verdict = "SILENT"
        elif days_since > MIN_SILENT_DAYS:
            verdict = "SLOW"
        else:
            verdict = "SUPPLYING"
        report.append({
            "source": source,
            "observations": len(moments),
            "last_48h": in_48h,
            "days_since_new": round(days_since, 1),
            "expected_gap_days": round(expected_gap, 1),
            "gap_is_default": gap_is_default,
            "silent_after_days": round(silent_after, 1),
            "last_observed_at": last.isoformat(timespec="seconds"),
            "fetch_ok": fetch_ok,
            "fetch_failures": failures,
            "events": events_by_source.get(source, 0),
            # Accepted means: no change history by design, and the doc says what that costs.
            "accepted_events_only": source in IMMUTABLE_FACT_SOURCES,
            "record_semantics": IMMUTABLE_FACT_SOURCES.get(source, ""),
            "tracked": bool(fetch_state.get(source)),
            "verdict": verdict,
        })
    # A source with no observations has days_since_new=None; sorting on None raises. Send them last.
    report.sort(key=lambda item: (-(item["days_since_new"] if item["days_since_new"] is not None else -1.0),
                                  item["source"]))
    silent = [item["source"] for item in report if item["verdict"] == "SILENT"]
    quiet_upstream = [item["source"] for item in report if item["verdict"] == "UPSTREAM-QUIET"]
    exempt = [source for source in silent if source in KNOWN_SILENT]
    return {
        "available": True,
        "checked_at": now.isoformat(timespec="seconds"),
        "window_days": window_days,
        "sources": len(report),
        "silent": silent,
        "exempt_silent": exempt,
        "upstream_quiet": quiet_upstream,
        "never_ran": [item["source"] for item in report if item["verdict"] == "NEVER-RAN"],
        "events_only": [item["source"] for item in report if item["verdict"] == "EVENTS-ONLY"],
        "events_only_accepted": [item["source"] for item in report
                                 if item["verdict"] == "EVENTS-ONLY" and item.get("accepted_events_only")],
        "events_only_unexplained": [item["source"] for item in report
                                    if item["verdict"] == "EVENTS-ONLY" and not item.get("accepted_events_only")],
        "untracked": [item["source"] for item in report if not item.get("tracked", True)],
        "unexpected_silent": [source for source in silent if source not in KNOWN_SILENT],
        "rows": report,
    }
