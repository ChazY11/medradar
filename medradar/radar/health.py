"""Source status, detection latency and backlog - the monitoring view of the radar.

Every field here answers a question an operator actually asks, and each answer is a measured
value or an explicit unknown. In particular:

* **Detection latency** is only computed from records whose publication timestamp has
  ``datetime`` precision. A date-precision publication date is anchored at 00:00 for
  arithmetic, so it is reported separately as approximate instead of being mixed into an
  exact median. When no exact sample exists the field is ``None``, never zero.
* **Last observed update** is the last time a source actually produced a NEW or UPDATED
  observation. A source that answers "no change" every day has a fresh ``last_checked_at``
  and an old ``last_observed_update_at`` - which is the point.
* **A blocked source is not a failing source.** It has no check times at all, and it is
  labelled as an access-policy state rather than "unknown freshness".
* **Backlog** counts observations that have been observed but not yet published, so a slow
  AI stage is visible and cannot hide behind a green health light.
"""

from __future__ import annotations

import shutil
import statistics
from datetime import datetime, timedelta, timezone
from pathlib import Path
from typing import Any, Iterable, Mapping

from .ledger import ObservationLedger
from .records import (
    CHANGE_NEW,
    CHANGE_UPDATED,
    PHASE_BACKFILL,
    PHASE_INCREMENTAL,
    PHASE_INITIAL,
    PROC_PUBLISHED,
    SOURCE_STATUS_BLOCKED,
    SOURCE_STATUS_DEGRADED,
    SOURCE_STATUS_FAILED,
    SOURCE_STATUS_NEVER_RUN,
    SOURCE_STATUS_OK,
    SOURCE_STATUS_PAUSED,
    hours_between,
    parse_moment,
)
from .resources import snapshot as resource_snapshot
from ..intelligence.events.retired import is_retired


def _now() -> datetime:
    return datetime.now(timezone.utc)


def _parse(value: Any) -> datetime | None:
    return parse_moment(value)


def detection_latencies(ledger: ObservationLedger, sources: Sequence[str], *,
                        limit_per_source: int = 500) -> dict[str, dict[str, Any]]:
    """Publication-to-observation latency for many sources in one pass.

    Called once per source it cost 27 ms each - twelve of those was 324 ms of a page that reads a
    status table. The plans showed why: `source=?` uses ix_obs_source and then sorts in a temp B-tree,
    because there is no composite (source, first_observed_at) index.

    One ordered read of the newest samples, then bucketed in Python, is a single scan instead of twelve.
    The window is 500 samples per source rather than 5,000: measured on the live ledger, the SQL was
    107 ms and the remaining 220 ms was Python parsing 47,756 publication dates - the median of the
    newest 500 readings describes recent behaviour at least as well as the median of 5,000.
    """
    wanted = {str(item) for item in sources}
    rows = ledger.raw(
        "SELECT source, first_observed_at, published_at, published_at_precision"
        " FROM observation WHERE published_at IS NOT NULL"
        " ORDER BY first_observed_at DESC LIMIT ?",
        (int(limit_per_source) * max(1, len(wanted) or 1),),
    )
    buckets: dict[str, list[dict[str, Any]]] = {name: [] for name in wanted}
    for row in rows:
        name = str(row.get("source") or "")
        if name in buckets and len(buckets[name]) < limit_per_source:
            buckets[name].append(row)
    return {name: _latency_from_rows(name, bucket) for name, bucket in buckets.items()}


def _published_precision(row: Mapping[str, Any]) -> str:
    """What the stored value actually is, not what its label says.

    Round 749 (EVOLUTION-002 R40). Measured 2026-12-11 on the production ledger: **0 of 5,000** observations
    counted as exact, so the only latency the ledger could report was an *approximate* median of 1,740.82 h -
    live and backfill merged into one number. The label was the reason: rows carrying a full timestamp
    (`2026-12-08T08:42:09+00:00`, `2026-12-08T13:59:54Z`) were labelled `date`, so `detection_latency` filed them
    as day-precision and refused to compute an exact median.

    A label that contradicts the value it labels is not a lesser version of the value; it is a second, wrong
    statement about it. The value decides. A `00:00:00` time is not evidence of precision - it is what a day-only
    date becomes when someone stores it as a datetime - so that stays approximate.
    """
    label = str(row.get("published_at_precision") or "")
    value = str(row.get("published_at") or "")
    if label == "datetime":
        return "datetime"
    if "T" not in value and " " not in value:
        return "day"
    time_part = value.replace("T", " ").split(" ")[-1].split("+")[0].split("Z")[0]
    return "day" if time_part in ("", "00:00:00", "00:00") else "datetime"


def _latency_from_rows(source: str | None, rows: Sequence[Mapping[str, Any]]) -> dict[str, Any]:
    """The statistics half of detection_latency, so both entry points agree by construction."""
    exact: list[float] = []
    approximate: list[float] = []
    for row in rows:
        delta = hours_between(row["published_at"], row["first_observed_at"])
        if delta is None:
            continue
        if _published_precision(row) == "datetime":
            exact.append(delta)
        else:
            approximate.append(delta)
    return {
        "source": source,
        "exact_samples": len(exact),
        "approximate_samples": len(approximate),
        "exact_median_hours": round(statistics.median(exact), 2) if exact else None,
        "exact_p90_hours": round(_percentile(exact, 0.9), 2) if exact else None,
        "exact_min_hours": round(min(exact), 2) if exact else None,
        "exact_max_hours": round(max(exact), 2) if exact else None,
        "approximate_median_hours": round(statistics.median(approximate), 2) if approximate else None,
    }


def detection_latency(ledger: ObservationLedger, *, source: str | None = None,
                      limit: int = 5000, exact_only: bool = False) -> dict[str, Any]:
    """Measured hours from a source-stated publication time to first observation.

    Only ``datetime``-precision publication timestamps produce an exact sample. Everything
    else is counted as approximate and kept out of the exact median.

    Round 749 (R40). `exact_only=True` selects rows whose **value** carries a time component (`published_at LIKE
    '%:%'`) instead of the most recent `limit` rows. Without it the window hides them: measured 2026-12-11, the
    5,000 most recent observations are dominated by MAUDE and crossref (all day-precision), so the exact median was
    computed over the two rows that survived the window and presented as a distribution. A sample chosen by
    recency is not a sample of the rows that can answer the question.
    """
    clause = " AND source=?" if source else ""
    params: tuple[Any, ...] = (source,) if source else ()
    shape = " AND published_at LIKE '%:%'" if exact_only else ""
    rows = ledger.raw(
        "SELECT first_observed_at, published_at, published_at_precision, discovery_phase"
        f" FROM observation WHERE published_at IS NOT NULL{clause}{shape}"
        " ORDER BY first_observed_at DESC LIMIT ?",
        (*params, int(limit)),
    )
    return _latency_from_rows(source, rows)


def _percentile(values: list[float], fraction: float) -> float:
    if not values:
        return 0.0
    ordered = sorted(values)
    index = min(len(ordered) - 1, max(0, int(round(fraction * (len(ordered) - 1)))))
    return ordered[index]


def source_status(ledger: ObservationLedger, taxonomy=None) -> list[dict[str, Any]]:
    """One row per registered source, with measured status and explicit unknowns."""
    rows: list[dict[str, Any]] = []
    now = _now()
    counters = {
        row["source"]: row
        for row in ledger.raw(
            "SELECT source, COUNT(*) AS total, MAX(first_observed_at) AS newest,"
            " SUM(CASE WHEN processing_state IN ('RAW','CLASSIFIED','LINKED') THEN 1 ELSE 0 END)"
            "   AS publish_backlog,"
            " SUM(CASE WHEN processing_state = 'AI_PENDING' THEN 1 ELSE 0 END) AS ai_backlog"
            " FROM observation GROUP BY source"
        )
    }
    phases = {
        (row["source"], row["discovery_phase"]): int(row["n"])
        for row in ledger.raw(
            "SELECT source, discovery_phase, COUNT(*) AS n FROM observation GROUP BY source, discovery_phase"
        )
    }
    # One pass for all sources instead of one query each: twelve per-source reads cost 324 ms of a
    # page that only displays a status table, because `source=?` needs a temp B-tree sort.
    latencies = detection_latencies(ledger, [str(item["source_id"]) for item in ledger.list_sources()])
    for state in ledger.list_sources():
        source_id = state["source_id"]
        spec = taxonomy.source(source_id) if taxonomy is not None else None
        latency = latencies.get(source_id) or _latency_from_rows(source_id, [])
        counter = counters.get(source_id, {})
        enabled = bool(state.get("enabled", 1))
        access_state = str(state.get("access_state") or "UNVERIFIED")
        last_checked = _parse(state.get("last_checked_at"))
        last_success = _parse(state.get("last_success_check_at"))
        failures = int(state.get("consecutive_failures") or 0)
        if access_state == "BLOCKED":
            status = SOURCE_STATUS_BLOCKED
        elif not enabled:
            status = SOURCE_STATUS_PAUSED
        elif last_checked is None:
            status = SOURCE_STATUS_NEVER_RUN
        elif failures >= 3:
            status = SOURCE_STATUS_FAILED
        elif failures > 0:
            status = SOURCE_STATUS_DEGRADED
        else:
            status = SOURCE_STATUS_OK
        cadence = float(state.get("cadence_hours") or 12.0)
        next_due = None
        if last_checked is not None:
            next_due = (last_checked + timedelta(hours=cadence)).strftime("%Y-%m-%dT%H:%M:%SZ")
        rows.append({
            "source_id": source_id,
            "label": state.get("label"),
            "enabled": enabled,
            "access_state": access_state,
            "access_reason": state.get("access_reason"),
            "status": status,
            "cadence_hours": cadence,
            "declared_cadence_basis": (spec or {}).get("cadence_basis"),
            "licence": (spec or {}).get("licence"),
            "last_checked_at": state.get("last_checked_at"),
            "last_success_check_at": state.get("last_success_check_at"),
            "last_observed_update_at": state.get("last_observed_update_at"),
            "watermark": state.get("watermark"),
            "cursor": state.get("cursor"),
            "consecutive_failures": failures,
            "last_failure_at": state.get("last_failure_at"),
            "last_failure_message": state.get("last_failure_message"),
            "last_run_outcome": state.get("last_run_outcome"),
            "next_due_at": next_due,
            "due": bool(last_checked is None or (now - last_checked).total_seconds() >= cadence * 3600),
            "observations_total": int(counter.get("total") or 0),
            "newest_observation_at": counter.get("newest"),
            "backlog": int(counter.get("publish_backlog") or 0),
            "ai_backlog": int(counter.get("ai_backlog") or 0),
            "detection_latency": latency,
            "discovery_phases": {
                "initial": phases.get((source_id, PHASE_INITIAL), 0),
                "incremental": phases.get((source_id, PHASE_INCREMENTAL), 0),
                "backfill": phases.get((source_id, PHASE_BACKFILL), 0),
            },
            "adapter_version": state.get("adapter_version"),
        })
    return rows


def change_stream(ledger: ObservationLedger, *, since: str | None = None,
                  limit: int = 30) -> dict[str, Any]:
    clause = " AND observed_at > ?" if since else ""
    params: tuple[Any, ...] = (since,) if since else ()
    rows = ledger.raw(
        "SELECT observation_id, source, change_state, observed_at, first_observed_at, title, url,"
        " record_type, published_at, event_at, changed_fields, discovery_phase, run_id"
        " FROM observation_change WHERE change_state IN ('NEW','UPDATED','REMOVED_OR_UNAVAILABLE')"
        f"{clause} ORDER BY observed_at DESC LIMIT ?",
        (*params, int(limit)),
    )
    return {
        "since": since,
        "items": rows,
        "count": len(rows),
        "note": (
            "This is a change MedRadar observed. A NEW row whose first_observed_at is in the "
            "INITIAL_DISCOVERY phase is a historical record that was already public when the "
            "source was switched on - it is not a new event."
        ),
    }


# ------------------------------------------------------------------ health verdicts
# Four verdicts, and only four. The defect this replaces was not that the checks were missing -
# consistency problems, watermarks and per-source failures were all computed - but that they were
# displayed next to a green light instead of changing it.
HEALTHY = "HEALTHY"
DEGRADED = "DEGRADED"
UNHEALTHY = "UNHEALTHY"
UNKNOWN = "UNKNOWN"

SEVERITY_CRITICAL = "CRITICAL"
SEVERITY_MAJOR = "MAJOR"
SEVERITY_MINOR = "MINOR"

PASS = "PASS"
WARN = "WARN"
FAIL = "FAIL"
UNDETERMINED = "UNKNOWN"

# Which sources the narrowed V1 product cannot serve without. A fault in one of these is a
# product fault; a fault anywhere else is still reported, weighted MAJOR so it degrades the
# verdict. The list is explicit because how much a source matters is a product decision, not a
# property of the connector, and hard-coding "everything is equal" is what made a stalled core
# channel look like background noise.
V1_CRITICAL_SOURCES = frozenset({
    "openfda_recall",    # the safety-event channel: recalls are the product first promise
    "openfda_device",    # the regulatory record behind a device performance claim
    "pubmed",            # device performance literature
    "crossref",          # the second, independent copy of the same literature
})

# Problems that mean the stored history itself is inconsistent, as opposed to incomplete.
_STRUCTURAL_PROBLEMS = frozenset({
    "orphan_versions",
    "orphan_changes",
    "latest_version_missing",
    "first_observed_at_drift",
})
_WATERMARK_PROBLEMS = frozenset({
    "watermark_in_future",
    "watermark_without_successful_run",
})

# A source that has completed successful checks but produced nothing for this many of its own
# cadence intervals is worth showing to an operator. It is NOT a fault: a quiet source and a
# broken source must stay distinguishable, because treating quiet as broken trains people to
# ignore the light.
# A watermark can legitimately lead the UTC date by a day: a source that timestamps in its own
# timezone can report tomorrow before UTC reaches it (measured on production: PubMed
# advanced to 2026-11-19 at 2026-11-18T18:24Z). The adapter clamps a future watermark to
# today, so a small lead costs overlap, not discovery capability - it is reported as a
# warning. A lead beyond this window is a broken coverage claim and is a failure.
WATERMARK_FUTURE_GRACE_DAYS = 1
QUIET_INTERVALS_BEFORE_NOTE = 12
# A scheduler heartbeat older than this is not "between cycles".
HEARTBEAT_INTERVALS = 3
MIN_HEARTBEAT_SECONDS = 1800.0


def _check(check_id: str, status: str, severity: str, detail: str, **observed: Any) -> dict[str, Any]:
    return {"id": check_id, "status": status, "severity": severity, "detail": detail,
            "observed": observed}


def _disk_space(ledger: ObservationLedger) -> dict[str, Any]:
    """Free space where the ledger lives. A full disk stops every write while pages keep serving."""
    raw = str(getattr(ledger, "path", "") or ".")
    probe = Path(raw).resolve()
    if not probe.exists():
        probe = probe.parent
    if not probe.exists():
        probe = Path(".")
    try:
        usage = shutil.disk_usage(str(probe))
    except Exception as error:  # noqa: BLE001 - an unmeasurable disk is reported, never assumed healthy
        return _check("disk_space", UNDETERMINED, SEVERITY_MAJOR,
                      f"Could not measure free disk space for {probe}: {error}", path=str(probe))
    total = max(int(usage.total), 1)
    free = int(usage.free)
    free_gb = free / (1024 ** 3)
    free_ratio = free / total
    observed = {"path": str(probe), "free_bytes": free, "total_bytes": int(usage.total),
                "free_ratio": round(free_ratio, 4), "free_gb": round(free_gb, 2)}
    if free_ratio < 0.05 or free_gb < 1.0:
        return _check("disk_space", FAIL, SEVERITY_CRITICAL,
                      f"Only {free_gb:.1f} GiB ({free_ratio:.1%}) free on {probe}; writes can fail.",
                      **observed)
    if (free_ratio < 0.10 and free_gb < 10.0) or free_gb < 2.0:
        return _check("disk_space", WARN, SEVERITY_MAJOR,
                      f"Disk is {1 - free_ratio:.1%} used, {free_gb:.1f} GiB free on {probe}; "
                      "clean up before it fills.", **observed)
    return _check("disk_space", PASS, SEVERITY_MAJOR,
                  f"{free_gb:.1f} GiB ({free_ratio:.1%}) free on {probe}.", **observed)


def _seconds_since(value: Any, now: datetime) -> float | None:
    moment = _parse(value)
    return None if moment is None else (now - moment).total_seconds()


def _ledger_writable(ledger: ObservationLedger) -> dict[str, Any]:
    """Does the ledger still accept a write? Answered by taking and releasing a write lock.

    A full, locked or read-only database can still serve a cached page while it silently stops
    recording what it observes. That loses evidence, so it is a critical check. A connection that
    was opened read-only on purpose cannot answer the question, which is reported as UNKNOWN
    rather than as a failure.
    """
    if getattr(ledger, "read_only", False):
        return _check("ledger_writable", UNDETERMINED, SEVERITY_CRITICAL,
                      "This connection was opened read-only, so writability was not probed.")
    if ledger.con.in_transaction:
        return _check("ledger_writable", UNDETERMINED, SEVERITY_CRITICAL,
                      "A transaction is already open on this connection, so writability was not probed.")
    try:
        ledger.con.execute("BEGIN IMMEDIATE")
        ledger.con.execute("ROLLBACK")
        return _check("ledger_writable", PASS, SEVERITY_CRITICAL,
                      "The ledger accepted a write lock and released it.")
    except Exception as error:  # noqa: BLE001 - any refusal is the finding
        try:
            ledger.con.execute("ROLLBACK")
        except Exception:  # pragma: no cover - nothing left to roll back
            pass
        return _check("ledger_writable", FAIL, SEVERITY_CRITICAL,
                      f"The ledger refused a write lock: {type(error).__name__}: {str(error)[:200]}")


#: 上游探测文件超过这个小时数就不再是"今天"的证据（定时器每 6 小时跑一次）。
UPSTREAM_PROBE_STALE_HOURS = 14.0


def _upstream_lag(ledger: ObservationLedger, now: datetime) -> dict[str, Any]:
    """Are we level with the publishers we mirror? Answered from the probe file, never from the network.

    Round 744 (EVOLUTION-002 R34). R33's card is visible only to someone already looking at `/ops`; a source that
    quietly falls behind is exactly what nobody notices by reading a page. So the same evidence becomes a health
    check that a patrol script can act on.

    The three-state choice is deliberate. `FAIL` for BEHIND (a source we cannot see is the product failing, and
    it is MAJOR rather than CRITICAL because the ledger and the pipeline are healthy). `UNDETERMINED` - never
    `PASS` - when the probe has not run or is stale: a check that did not run is not evidence that nothing is
    wrong, and "I did not look" must not become "all clear".
    """
    import json as _json

    root = Path(str(getattr(ledger, "path", ""))).parent
    probe = root / "upstream_lag.json"
    if not probe.is_file():
        return _check("upstream_lag", UNDETERMINED, SEVERITY_MAJOR,
                      f"No upstream-lag probe has run yet ({probe.name} is absent); nothing is claimed about"
                      " whether any source is behind its publisher.", probe=str(probe))
    try:
        payload = _json.loads(probe.read_text(encoding="utf-8"))
    except (OSError, ValueError) as error:
        return _check("upstream_lag", UNDETERMINED, SEVERITY_MAJOR,
                      f"The upstream-lag probe file cannot be read ({type(error).__name__}); nothing is claimed.",
                      probe=str(probe))
    age_hours = _seconds_since(payload.get("checked_at"), now)
    # Clamp: a stamp written in local time by an older build yields a negative age, and "probe -7.9 h old"
    # is a clock mismatch, not a finding.
    age_hours = None if age_hours is None else max(0.0, age_hours / 3600.0)
    rows = payload.get("rows") or []
    behind = [row for row in rows if row.get("verdict") == "BEHIND"]
    unknown = [row for row in rows if row.get("verdict") == "UNKNOWN"]

    if age_hours is None:
        return _check("upstream_lag", UNDETERMINED, SEVERITY_MAJOR,
                      "The probe file has no readable checked_at; its verdicts cannot be dated.", probe=str(probe))
    if age_hours > UPSTREAM_PROBE_STALE_HOURS:
        return _check("upstream_lag", UNDETERMINED, SEVERITY_MAJOR,
                      f"The last upstream probe was {age_hours:.1f} h ago (limit"
                      f" {UPSTREAM_PROBE_STALE_HOURS:.0f} h); the timer may be down, so no verdict is claimed.",
                      probe=str(probe), age_hours=round(age_hours, 1))
    if behind:
        detail = "; ".join(
            f"{row.get('source')} is {row.get('upstream_ahead_days')} day(s) behind its publisher"
            f" (upstream {row.get('upstream_newest')}, ours {row.get('ledger_newest')})" for row in behind)
        return _check("upstream_lag", FAIL, SEVERITY_MAJOR,
                      f"{len(behind)} source(s) are behind what has already been published: {detail}",
                      probe=str(probe), age_hours=round(age_hours, 1),
                      behind=[row.get("source") for row in behind])

    note = ""
    if unknown:
        note = f" ({len(unknown)} source(s) could not be asked this time: " +                ", ".join(str(row.get("source")) for row in unknown) + ")"
    return _check("upstream_lag", PASS, SEVERITY_MAJOR,
                  f"All {len(rows)} checked source(s) are level with their publisher{note}."
                  f" Probe {age_hours:.1f} h old.",
                  probe=str(probe), age_hours=round(age_hours, 1), checked=len(rows))


def _source_throughput(ledger: ObservationLedger, now: datetime) -> dict[str, Any]:
    """Is every source still supplying? Judged by each source's own rhythm, not a flat 48 hours.

    Round 745 (EVOLUTION-002 R36). R35 built the measurement; this makes it a check, for the same reason R34 did
    for upstream lag - a table nobody reads is not a control.

    Two verdicts, and the split is the point:

    * **FAIL (MAJOR)** - a source went silent *without being declared*. That is a surprise worth a page.
    * **WARN** - silent but declared in `KNOWN_SILENT` with a written reason and review date (two vendor sites that
      answer 403 to everything). Reported and counted, not dressed up as health - and not allowed to turn every
      patrol into a FAIL either, which is how the real alarm gets buried.
    """
    from .throughput import KNOWN_SILENT, measure

    path = str(getattr(ledger, "path", ""))
    data = measure(path, now=now)
    if not data.get("available"):
        return _check("source_throughput", UNDETERMINED, SEVERITY_MAJOR,
                      "The observation table could not be read"
                      f" ({data.get('reason')}); nothing is claimed about supply.", ledger=path)
    unexpected = data.get("unexpected_silent") or []
    exempt = data.get("exempt_silent") or []
    # Round 747 (EVOLUTION-002 R38). Three blanks the supply table used to hide by omission. NEVER-RAN is a
    # coverage claim we never delivered (a source on the list that has never once succeeded), so it fails like an
    # undeclared silence; EVENTS-ONLY and UNTRACKED are measurement gaps - the data flows, the metric cannot
    # judge it - so they warn.
    never_ran = data.get("never_ran") or []
    events_only = data.get("events_only") or []
    # Round 759 (R59). **最严重的条件必须先判，不能按「先匹配到哪条」返回。**
    # 实测 2026-12-11：生产里有一个「停放」的源（`gehealthcare_official`），于是这个函数在 never_ran 分支
    # 就直接返回 WARN（停放）——**另一个源真的静默（FAIL）永远不会被说出来**。R59 的反向检验把这条抓出来了：
    # 把 `fresh_a` 推旧 400 天、并把抓取标坏，健康检查给的却是 WARN。
    # 顺序改了之后：未声明的静默(Fail) > 声称但从未运行(Fail) > 停放/缺口(Warn) > 一切正常。
    untracked = data.get("untracked") or []
    # Round 748 (R39). An events-only source whose records are immutable facts (a clearance, a recall, an MDR, a
    # filing) is not a gap: a new fact is a new record, and there is nothing to version. What remains a gap is an
    # events-only source nobody has explained, and a source with no state row at all.
    accepted_only = data.get("events_only_accepted") or []
    unexplained_only = data.get("events_only_unexplained") or []
    if unexpected:
        detail = "; ".join(
            f"{row['source']} has produced nothing for {row['days_since_new']} day(s)"
            f" (its own rhythm allows {row['silent_after_days']})"
            for row in data["rows"] if row["source"] in unexpected)
        return _check("source_throughput", FAIL, SEVERITY_MAJOR,
                      f"{len(unexpected)} source(s) went silent without a declared reason: {detail}",
                      unexpected=unexpected, sources=data["sources"])
    if never_ran:
        # Round 747. A source on the list and **enabled** that has never produced anything is a coverage claim we
        # never delivered -> FAIL. A **disabled** one is parked on purpose (`gehealthcare_official` is BLOCKED with
        # enabled=0), so it is reported and counted rather than failed - and if it is meant to be forgotten, it
        # should leave the list rather than sit there looking like coverage.
        parked = [row["source"] for row in data["rows"] if row["verdict"] == "NEVER-RAN"
                  and row.get("enabled") is False]
        claimed = [source for source in never_ran if source not in parked]
        if claimed:
            return _check("source_throughput", FAIL, SEVERITY_MAJOR,
                          f"{len(claimed)} enabled source(s) have never produced anything: {claimed}",
                          never_ran=claimed, parked=parked, sources=data["sources"])
        return _check("source_throughput", WARN, SEVERITY_MINOR,
                      f"{len(parked)} disabled source(s) have never produced anything and are parked:"
                      f" {parked}", parked=parked, sources=data["sources"])
    if unexplained_only or untracked:
        parts = []
        if unexplained_only:
            parts.append(f"{len(unexplained_only)} source(s) write events but no observations, unexplained"
                         f" ({unexplained_only})")
        if untracked:
            parts.append(f"{len(untracked)} source(s) write observations with no state row ({untracked})")
        return _check("source_throughput", WARN, SEVERITY_MINOR,
                      "; ".join(parts), events_only=unexplained_only, untracked=untracked,
                      sources=data["sources"])
    # Round 218: a declared silence is a WARN and must outrank the informational PASS below.
    # Measured 2026-12-31: with draeger_official declared-but-silent and real accepted events-only sources
    # present, putting PASS first would say all sources supply while hiding the exemption. Severity wins:
    # FAIL cases above, then WARN (parked/gaps/declared), then PASS.
    if exempt:
        detail = "; ".join(f"{source} ({KNOWN_SILENT[source]['reason']})" for source in exempt)
        return _check("source_throughput", WARN, SEVERITY_MINOR,
                      f"{data['sources']} source(s) checked; {len(exempt)} silent and declared: {detail}",
                      exempt=exempt, sources=data["sources"])
    if accepted_only:
        # Reported, not warned: the doc states which sources these are and what the missing history costs.
        return _check("source_throughput", PASS, SEVERITY_MINOR,
                      f"{data['sources']} source(s) checked; {len(accepted_only)} write events only by design"
                      f" (immutable facts: {accepted_only})",
                      events_only_accepted=accepted_only, sources=data["sources"])
    return _check("source_throughput", PASS, SEVERITY_MAJOR,
                  f"All {data['sources']} source(s) are supplying within their own rhythm.",
                  sources=data["sources"])


def health_checks(ledger: ObservationLedger, sources: list[dict[str, Any]],
                  consistency: Mapping[str, Any], *, last_cycle: Mapping[str, Any] | None = None,
                  now: datetime | None = None) -> list[dict[str, Any]]:
    """Every reason the top-level verdict is what it is, as a measured value.

    Each check answers one question an operator asks. A question that cannot be answered is
    reported as UNKNOWN with the reason, never as PASS.
    """
    now = now or _now()
    checks: list[dict[str, Any]] = [_ledger_writable(ledger), _upstream_lag(ledger, now),
                                    _source_throughput(ledger, now), _disk_space(ledger),
                                    # 反向检验结果与 upstream_lag 同目录：都在台账目录下的一个 JSON 里。
                                    _coverage_trust(Path(str(getattr(ledger, "path", ""))).parent
                                                    / "coverage_proof.json", now,
                                                    combined=Path(str(getattr(ledger, "path", ""))).parent
                                                    / "indicators_proof.json")]
    problems = list(consistency.get("problems") or [])

    # ---- the stored history does not contradict itself
    structural = [item for item in problems if item.get("kind") in _STRUCTURAL_PROBLEMS]
    if structural:
        checks.append(_check(
            "ledger_integrity", FAIL, SEVERITY_CRITICAL,
            "The stored history contradicts itself; no derived view can be trusted until this is"
            " explained.", problems=structural))
    else:
        checks.append(_check(
            "ledger_integrity", PASS, SEVERITY_CRITICAL,
            "No orphan version, orphan change, broken version chain or drifted first-observed"
            " timestamp was found.",
            observations=consistency.get("counts", {}).get("observations")))

    # ---- every watermark is a coverage claim that can actually be served
    watermark = [item for item in problems if item.get("kind") in _WATERMARK_PROBLEMS]
    future = [item for item in watermark if item.get("kind") == "watermark_in_future"]
    unbacked = [item for item in watermark if item.get("kind") == "watermark_without_successful_run"]
    affected = sorted({str(name) for item in watermark for name in (item.get("sources") or [])})
    # How far ahead is the worst offender? The adapter clamps to today, so the cost of a small
    # lead is overlap rather than discovery; a large lead means the stored claim is meaningless.
    today = now.date()
    lead_days = 0
    for row in sources:
        moment = parse_moment(row.get("watermark"))
        if moment is not None:
            lead_days = max(lead_days, (moment.date() - today).days)
    if unbacked or (future and lead_days > WATERMARK_FUTURE_GRACE_DAYS):
        critical_hit = bool(set(affected) & V1_CRITICAL_SOURCES)
        # Name the sources and the values. Measured while auditing this: the detail said "at least
        # one source" and an operator had to open three layers of JSON to learn which one and what
        # date - which is the difference between an alert and a puzzle.
        detail_rows = []
        for row in sources:
            source_id = str(row.get("source_id"))
            if source_id not in affected:
                continue
            moment = parse_moment(row.get("watermark"))
            lead = None if moment is None else (moment.date() - today).days
            detail_rows.append(
                f"{source_id}: watermark={row.get('watermark') or 'none'}"
                f" last_success={str(row.get('last_success_check_at') or 'never')[:19]}"
                + (f" lead={lead}d" if lead is not None else ""))
        checks.append(_check(
            "watermark_legal", FAIL,
            SEVERITY_CRITICAL if critical_hit else SEVERITY_MAJOR,
            "At least one source states a coverage watermark it cannot have covered by more than"
            f" {WATERMARK_FUTURE_GRACE_DAYS} day(s), or holds a watermark with no successful run"
            " behind it. Discovery on that source cannot be trusted even though its checks still"
            " succeed. "
            + ("; ".join(detail_rows[:4]) if detail_rows else ""),
            problems=watermark, sources=affected, max_lead_days=lead_days,
            critical_sources=sorted(set(affected) & V1_CRITICAL_SOURCES)))
    elif future:
        checks.append(_check(
            "watermark_legal", WARN, SEVERITY_MAJOR,
            f"A watermark leads the UTC date by {lead_days} day(s), inside the"
            f" {WATERMARK_FUTURE_GRACE_DAYS}-day grace for source clock skew. The adapter clamps it"
            " for the query, so this costs overlap rather than discovery; the stored claim is still"
            " wrong and is reported (an inclusive observation is deliberately stored as"
            " tomorrow's exclusive bound, so a 1-day lead is the documented convention).",
            problems=watermark, sources=affected, max_lead_days=lead_days))
    else:
        checks.append(_check(
            "watermark_legal", PASS, SEVERITY_MAJOR,
            "Every stored watermark is in the past or present and is backed by a successful run.",
            sources_with_watermark=sum(1 for row in sources if row.get("watermark"))))

    # ---- the sources the product depends on are actually being collected
    monitored = [row for row in sources
                 if row.get("enabled") and row.get("access_state") != "BLOCKED"
                 and not is_retired(str(row.get("source_id") or ""))]
    cadences = [float(row.get("cadence_hours") or 12.0) for row in monitored] or [12.0]
    critical_failures: list[dict[str, Any]] = []
    critical_warnings: list[dict[str, Any]] = []
    quiet: list[dict[str, Any]] = []
    deferred: list[dict[str, Any]] = []
    for row in monitored:
        source_id = str(row.get("source_id"))
        critical = source_id in V1_CRITICAL_SOURCES
        cadence = float(row.get("cadence_hours") or 12.0)
        failures = int(row.get("consecutive_failures") or 0)
        since_check = _seconds_since(row.get("last_checked_at"), now)
        since_update = _seconds_since(row.get("last_observed_update_at"), now)
        entry = {"source_id": source_id, "status": row.get("status"),
                 "hours_since_check": None if since_check is None else round(since_check / 3600, 2),
                 "hours_since_observed_update": (None if since_update is None
                                                 else round(since_update / 3600, 2)),
                  "consecutive_failures": failures, "critical": critical,
                  "last_checked_at": row.get("last_checked_at"),
                  "last_success_check_at": row.get("last_success_check_at"),
                  "last_failure_at": row.get("last_failure_at"),
                  "last_failure_message": row.get("last_failure_message")}
        try:
            latest_failure = ledger.failures(source=source_id, limit=1)
        except Exception:  # noqa: BLE001 - a ledger that cannot answer is not a deferred source
            latest_failure = []
        deferred_until = None
        if latest_failure:
            deferred_until = _parse(latest_failure[0].get("retry_after_at"))
        if failures > 0 and deferred_until is not None and deferred_until > now:
            entry["deferred_until"] = str(latest_failure[0].get("retry_after_at"))
            note = f"deferred until {entry['deferred_until']} by the source's Retry-After"
            if critical:
                critical_warnings.append({**entry, "reason": note})
            else:
                deferred.append({**entry, "reason": note})
            continue
        if since_check is None:
            target = critical_failures if critical else critical_warnings
            target.append({**entry, "reason": "never checked since this ledger was created"})
        elif failures >= 3:
            target = critical_failures if critical else critical_warnings
            target.append({**entry, "reason": f"{failures} consecutive failed checks"})
        elif failures > 0:
            critical_warnings.append({**entry, "reason": f"{failures} consecutive failed check(s)"})
        elif since_check > 3.0 * cadence * 3600:
            target = critical_failures if critical else critical_warnings
            target.append({**entry, "reason": f"last check was {round(since_check / 3600, 1)} h ago"
                                                 f" but the declared cadence is {cadence:g} h"})
        elif since_update is not None and since_update > QUIET_INTERVALS_BEFORE_NOTE * cadence * 3600:
            # Not a fault, and deliberately not in any failure list.
            quiet.append({**entry, "reason": "no new or updated record for many cadence intervals"})
    # A ledger that has never completed a single check is warming up, not broken. Reporting it as
    # a failure on the first day is exactly the false alarm that teaches operators to ignore the
    # light, so the question is left open until there is something to measure.
    first_check_pending = not any(row.get("last_success_check_at") for row in sources)
    if first_check_pending:
        checks.append(_check(
            "critical_sources", UNDETERMINED, SEVERITY_CRITICAL,
            "No source has completed a successful check on this ledger yet, so whether the core"
            " channels are being collected is unknown rather than assumed.",
            monitored_sources=sorted(str(row.get("source_id")) for row in monitored)))
    elif critical_failures:
        checks.append(_check(
            "critical_sources", FAIL, SEVERITY_CRITICAL,
            "A source the product cannot serve without is failing, or has not been checked for far"
            " longer than its cadence. The system is not collecting the evidence its output claims"
            " to rest on.", sources=critical_failures))
    elif critical_warnings:
        checks.append(_check(
            "critical_sources", WARN, SEVERITY_MAJOR,
            "A monitored source has failed at least once or has never run; one successful cycle may"
            " clear it.", sources=critical_warnings))
    else:
        checks.append(_check(
            "critical_sources", PASS, SEVERITY_CRITICAL,
            "Every monitored source was checked inside its declared cadence.",
            monitored_sources=sorted(str(row.get("source_id")) for row in monitored),
            deferred_sources=deferred))

    # ---- something has to be moving, but "no new records" is not a fault
    progressing = [row for row in sources if row.get("last_observed_update_at")]
    if not progressing:
        checks.append(_check(
            "acquisition_progress", UNDETERMINED, SEVERITY_MINOR,
            "No source has recorded a new or updated observation yet, so there is no evidence"
            " either way about whether collection progresses."))
    else:
        newest = max(str(row.get("last_observed_update_at")) for row in progressing)
        checks.append(_check(
            "acquisition_progress", WARN if quiet else PASS, SEVERITY_MINOR,
            ("At least one source has been quiet for many of its own intervals. A quiet source is"
             " not a failing one; this line exists so the two can be told apart.") if quiet else
            "At least one source produced a new or updated observation recently.",
            newest_observed_update_at=newest, quiet_sources=quiet))

    # ---- the scheduler is alive
    cycle = dict(last_cycle or {})
    heartbeat = _seconds_since(cycle.get("finished_at") or cycle.get("started_at"), now)
    min_cadence = min(cadences) if cadences else 12.0
    budget = max(MIN_HEARTBEAT_SECONDS, HEARTBEAT_INTERVALS * min_cadence * 3600)
    if heartbeat is None:
        checks.append(_check(
            "scheduler_heartbeat", UNDETERMINED, SEVERITY_CRITICAL,
            "No cycle has been recorded on this ledger yet, so whether the scheduler is running is"
            " unknown rather than assumed.", last_cycle=cycle or None))
    elif heartbeat > budget:
        checks.append(_check(
            "scheduler_heartbeat", FAIL, SEVERITY_CRITICAL,
            f"The last recorded cycle finished {round(heartbeat / 3600, 2)} h ago, past the"
            f" {round(budget / 3600, 2)} h liveness budget. Sources are not being polled.",
            seconds_since_cycle=round(heartbeat, 1), budget_seconds=round(budget, 1),
            last_cycle=cycle))
    else:
        checks.append(_check(
            "scheduler_heartbeat", PASS, SEVERITY_CRITICAL,
            "The scheduler recorded a cycle inside its liveness budget.",
            seconds_since_cycle=round(heartbeat, 1), budget_seconds=round(budget, 1)))
    return checks


def verdict(checks: Iterable[Mapping[str, Any]], *, observations: int,
            ever_checked: bool) -> str:
    """Collapse the checks into one of four verdicts.

    Order matters: a critical failure outranks missing evidence. An unreadable history is not
    "unknown", it is broken.
    """
    checked = list(checks)
    if any(item["status"] == FAIL and item["severity"] == SEVERITY_CRITICAL for item in checked):
        return UNHEALTHY
    if not ever_checked or observations <= 0:
        return UNKNOWN
    if any(item["status"] == FAIL for item in checked):
        return DEGRADED
    if any(item["status"] == WARN and item["severity"] in (SEVERITY_CRITICAL, SEVERITY_MAJOR)
           for item in checked):
        return DEGRADED
    return HEALTHY


#: 反向检验结果多久算新鲜。每天跑一次，48 小时是「漏了一天也还没过期」。
COVERAGE_PROOF_STALE_HOURS = 48.0


def _coverage_trust(path: Path | None, now: datetime | None = None,
                    *, combined: Path | None = None) -> dict[str, Any]:
    """Is the coverage indicator itself trustworthy?

    Round 756 (EVOLUTION-002 R57). `verification_coverage` has four verdict branches, and R56 proved each one fires on
    a copy of the real ledger. If a branch stops firing, the indicator still prints `OK` for everything - which looks
    exactly like a healthy system. A daily proof is written to JSON; this reads it.

    Three outcomes, and the middle one matters: a failed branch is a **real** finding (the indicator cannot be
    trusted), a missing or stale proof is simply **unknown** - we did not check, which is not the same as broken.
    """
    import json as _json

    import json as _json2

    moment = now or datetime.now(timezone.utc)
    # R61: `prove_indicators.py` 每天写一份**合并**结果（覆盖率 / 产出速率 / 上游滞后 各四条分支）。
    # 合并文件在时优先读它——只证一块、把另两块当默认可信，等于用一份局部证据去支撑全局结论。
    if combined is not None and Path(combined).is_file():
        try:
            payload = _json2.loads(Path(combined).read_text(encoding="utf-8"))
        except (OSError, ValueError) as error:
            return _check("coverage_trust", UNDETERMINED, SEVERITY_MINOR,
                          f"合并的反向检验结果读不出来（{type(error).__name__}）：不作判定",
                          path=str(combined))
        stamp = payload.get("checked_at")
        parsed = None
        if stamp:
            try:
                parsed = datetime.fromisoformat(str(stamp).replace("Z", "+00:00"))
            except ValueError:
                parsed = None
        if parsed is not None and parsed.tzinfo is None:
            parsed = parsed.replace(tzinfo=timezone.utc)
        age = (moment - parsed).total_seconds() / 3600 if parsed else None
        if age is None or age > COVERAGE_PROOF_STALE_HOURS:
            shown = f"{age:.1f}h" if age is not None else "时间不明"
            return _check("coverage_trust", UNDETERMINED, SEVERITY_MINOR,
                          f"合并反向检验已过期（{shown} > {COVERAGE_PROOF_STALE_HOURS:.0f}h）：不作判定",
                          age_hours=age)
        indicators = payload.get("indicators") or {}
        failed = [name for name, item in indicators.items() if not item.get("all_fired")]
        counted = ", ".join(f"{name} {sum(1 for b in (item.get('branches') or []) if b.get('ok'))}"
                            f"/{len(item.get('branches') or [])}" for name, item in indicators.items())
        if failed or not indicators:
            return _check("coverage_trust", FAIL, SEVERITY_MAJOR,
                          f"合并反向检验有指标未全部触发：{failed or '（空）'}；明细 {counted}——"
                          f"这些指标现在不能算数", missing=failed, age_hours=age)
        if not payload.get("all_fired"):
            return _check("coverage_trust", FAIL, SEVERITY_MAJOR,
                          f"合并反向检验自报未全部触发（明细 {counted}）", age_hours=age)
        return _check("coverage_trust", PASS, SEVERITY_MINOR,
                      f"三块指标全部被证伪成功（{counted}），读它们得到的结论有依据", age_hours=age)

    if path is None or not Path(path).is_file():
        return _check("coverage_trust", UNDETERMINED, SEVERITY_MINOR,
                      "反向检验没有结果文件：这项指标本次未被证伪，不作判定", path=str(path))
    try:
        payload = _json.loads(Path(path).read_text(encoding="utf-8"))
    except (OSError, ValueError) as error:
        return _check("coverage_trust", UNDETERMINED, SEVERITY_MINOR,
                      f"反向检验结果读不出来（{type(error).__name__}）：不作判定", path=str(path))
    stamp = payload.get("checked_at")
    parsed = None
    if stamp:
        try:
            parsed = datetime.fromisoformat(str(stamp).replace("Z", "+00:00"))
        except ValueError:
            parsed = None
    if parsed is not None and parsed.tzinfo is None:
        parsed = parsed.replace(tzinfo=timezone.utc)
    age = (moment - parsed).total_seconds() / 3600 if parsed else None
    if age is None or age > COVERAGE_PROOF_STALE_HOURS:
        shown = f"{age:.1f}h" if age is not None else "时间不明"
        return _check("coverage_trust", UNDETERMINED, SEVERITY_MINOR,
                      f"反向检验已过期（{shown} > {COVERAGE_PROOF_STALE_HOURS:.0f}h）：不作判定", age_hours=age)
    if payload.get("all_fired"):
        branches = ", ".join(str(item.get("branch")) for item in payload.get("branches") or [])
        return _check("coverage_trust", PASS, SEVERITY_MINOR,
                      f"四条判定分支全部被证伪成功（{branches}），核对覆盖率这项指标可以看", age_hours=age)
    missing = payload.get("missing") or []
    return _check("coverage_trust", FAIL, SEVERITY_MAJOR,
                  f"反向检验有分支没能触发：{missing}——这项指标现在不能算数", missing=missing, age_hours=age)


def drivers(checks: Iterable[Mapping[str, Any]], state: str) -> list[dict[str, Any]]:
    """Which checks *cause* the verdict - as opposed to merely not passing.

    Round 746 (EVOLUTION-002 R37). The payload already listed every non-PASS check as `reasons`, which is not the
    same thing: on 2026-12-11 the product listed `source_throughput WARN MINOR` next to `critical_sources WARN
    MAJOR`, and a reader could not tell which of them made the state DEGRADED. `verdict()` decides with a specific
    rule; this names exactly the checks that rule fired on, so the answer to "why is it degraded?" is one line
    instead of six.

    Kept deliberately separate from `verdict()` in one respect: it does not re-decide the state, it takes it. Two
    functions computing the same thing is how they start disagreeing.
    """
    checked = list(checks)
    if state == UNHEALTHY:
        return [item for item in checked
                if item["status"] == FAIL and item["severity"] == SEVERITY_CRITICAL]
    if state == DEGRADED:
        failing = [item for item in checked if item["status"] == FAIL]
        noisy = [item for item in checked
                 if item["status"] == WARN and item["severity"] in (SEVERITY_CRITICAL, SEVERITY_MAJOR)]
        # A FAIL outranks a WARN in the sentence as well, because that is the order an operator acts in.
        return failing + noisy
    return []


def because(items: Iterable[Mapping[str, Any]]) -> str:
    """One sentence an operator can read in a log line."""
    parts = [f"{item['id']}={item['status']}({item['severity']})" for item in items]
    return ", ".join(parts) if parts else ""


def _legacy_state(state: str) -> str:
    """The pre-PILOT vocabulary, kept so a reader of the old strings keeps its meaning."""
    return {HEALTHY: "ok", DEGRADED: "degraded", UNHEALTHY: "blocked",
            UNKNOWN: "warming_up"}.get(state, state)


def system_status(ledger: ObservationLedger, graph=None, taxonomy=None, *,
                  data_dir: str | None = None) -> dict[str, Any]:
    sources = source_status(ledger, taxonomy)
    queue = ledger.queue_summary()
    counts = ledger.counts()
    consistency = ledger.consistency_check()
    last_cycle = ledger.get_runtime("last_cycle", {}) or {}
    now = _now()
    ever_checked = any(row.get("last_success_check_at") for row in sources)
    checks = health_checks(ledger, sources, consistency, last_cycle=last_cycle, now=now)
    state = verdict(checks, observations=counts.observations, ever_checked=ever_checked)
    _drivers = drivers(checks, state)
    blocking = [row["source_id"] for row in sources if row["status"] == SOURCE_STATUS_BLOCKED]
    degraded = [row["source_id"] for row in sources
                if row["status"] in (SOURCE_STATUS_DEGRADED, SOURCE_STATUS_FAILED)]
    never = [row["source_id"] for row in sources if row["status"] == SOURCE_STATUS_NEVER_RUN]
    ai_state = ledger.get_runtime("ai_state", {}) or {}
    payload = {
        "state": state,
        "legacy_state": _legacy_state(state),
        "verdict": {
            "state": state,
            "critical_sources": sorted(V1_CRITICAL_SOURCES),
            # `reasons` is everything that is not PASS; `drivers` is the subset that decided the state.
            # Reported together so a reader can see both without asking which is which.
            "reasons": [item for item in checks if item["status"] in (FAIL, WARN, UNDETERMINED)],
            "drivers": _drivers,
            "because": because(_drivers),
            "checks": checks,
            "statement": (
                "The verdict is derived from the checks below, not from the absence of an error."
                " A quiet source is not a failing one; a failing core source is never reported as"
                " healthy."),
        },
        "generated_at": now.strftime("%Y-%m-%dT%H:%M:%SZ"),
        "counts": {
            "observations": counts.observations,
            "versions": counts.versions,
            "change_events": counts.change_events,
            "sources": counts.sources,
            "ai_candidates": counts.ai_candidates,
        },
        "sources": sources,
        "blocked_sources": blocking,
        "degraded_sources": degraded,
        "never_checked_sources": never,
        "backlog": queue,
        "resources": (resource_snapshot(data_dir).as_dict() if data_dir
                      else resource_snapshot().as_dict()),
        "ai": ai_state,
        "last_cycle": last_cycle,
        "consistency": consistency,
        "change_counts": ledger.change_counts(),
        "terminology": {
            "continuously_monitored": any(row["status"] == SOURCE_STATUS_OK for row in sources),
            "real_time_claim": False,
            "statement": (
                "MedRadar can only discover a source update after that source publishes it and"
                " a scheduled check runs. No real-time or pre-publication access is claimed."),
        },
    }
    if graph is not None:
        # 2026-12-14 第 54 轮：graph.summary() 改为 snapshot_cached；冷缓存时它会抛 SnapshotBuilding。
        # 健康度这一帧不该因为图谱正在重建而失败 —— 跳过 graph 块，其余照常。
        try:
            summary = graph.summary()
        except Exception as problem:  # noqa: BLE001
            if type(problem).__name__ != "SnapshotBuilding":
                raise
            summary = None
        if summary is not None:
            payload["graph"] = {
                "nodes": summary["nodes"],
                "edges": summary["edges"],
                "edges_by_type": summary["edges_by_type"],
                "confirmations": summary["confirmations"],
                "graph_version": summary["graph_version"],
                "taxonomy_version": summary["taxonomy_version"],
            }
    if blocking:
        payload["blocked_explanation"] = (
            "A blocked source is one whose operator refuses anonymous automated access. It is "
            "not a failing connector and it is not no results: the restriction is reported, and"
            " no attempt is made to bypass it.")
    return payload
