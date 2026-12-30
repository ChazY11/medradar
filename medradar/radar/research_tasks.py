"""Round 725: **turn a discovered event into a research task, so nobody has to ask.**

L3's first half. The queue exists (`research_queue.py`: leases, dedupe, failure ceiling, and the rule that a queue
with no consumer stays empty). This module is the other half: which events deserve research, and how a submission
number is found inside one.

**Submission-number events become `device_research` tasks; strategic events become `event_research` tasks.**
The submission-number path is 725's limit: a device research record is keyed by something the reference store can
resolve (`K#######`, `P#######`), and an event that names only a company ("Philips announces a monitor") has no
device identity yet. The second path (`include_strategic=True`, the default enqueue) keys a record by the
`event_id` instead, so an acquisition or recall is researched even without a submission number. Events that fit
neither path are counted in the `statistics` readout as `no_subject`, so the gap is visible instead of silently dropped -
the alternative is a queue full of tasks that produce "身份：查不到" nine times.

Measured on production 2026-12-11, 1,938 events: the extraction below is what decides how many of them the system
can research on its own, and the answer is small. That number is the honest size of L3's reach today.
"""

from __future__ import annotations

import json
import re
import sqlite3
from datetime import datetime, timezone
from pathlib import Path
from typing import Any, Iterable

from .research import EVENT_KIND_PRIORITY, STRATEGIC_EVENT_KINDS

#: A 510(k) is `K` + 6 digits, a PMA is `P` + 6 digits. Both appear in FDA titles, entity names and evidence quotes.
_SUBMISSION = re.compile(r"\b([KP]\d{6})\b")

#: Generic health/business newswire events are only strategic-research candidates when they name a medical-device
#: signal. Measured 2026-12-17: 60/80 strategic event reports came from news_prnews_health and about 49 of them
#: were non-device noise (Ford/Red Cross, Tampa Bay Buccaneers, fertility financing, pharma licences).
#: Mixed corporate feeds are gated too (ir_jnj retains device launches such as MONARCH but its drug
#: approvals are off-topic).  Device/regulatory sources remain curated enough to pass without the test.
from .event_focus import (DEVICE_SIGNAL_TERMS, FOCUS_OFF_TOPIC, classify_event, device_signal,
                          requires_device_signal)

MEDTECH_DEVICE_TERMS = DEVICE_SIGNAL_TERMS


def is_medtech_strategic_event(event: dict[str, Any]) -> bool:
    """Whether a strategic event is a medical-device signal worth an event_research task.

    Generic newswires and mixed-topic corporate feeds (for example ir_jnj, which publishes both
    oncology drug and device news) need a device keyword in title+summary.  Curated device/regulatory
    sources remain accepted.  The gate is a precision filter on candidates, never a claim that every
    accepted item is itself a device event.
    """
    # corporate_change is dominated by routine 8-K filings (importance 0.45); only material changes
    # (importance >= 0.5, measured 3/101 in 90 days on 2026-12-17) deserve a research record.
    if str(event.get("event_type") or "") in ("corporate_change", "procurement_award", "regulatory_approval", "patent"):
        try:
            if float(event.get("importance") or 0) < 0.5:
                return False
        except (TypeError, ValueError):
            return False
    source = str(event.get("source_id") or "")
    if source == "nih_reporter":
        # NIH intramural awards use activity codes starting with ZI (ZIA/ZIC…): the agency funds its own
        # institutes (e.g. NATIONAL INSTITUTE OF NEUROLOGICAL DISORDERS AND STROKE), not an industry
        # recipient. Measured 2026-12-17: 11 of 20 investment event reports were such intramural grants.
        try:
            extra = json.loads(event.get("extra_json") or "{}")
        except (TypeError, ValueError):
            extra = {}
        project_num = str(extra.get("project_num") or "") if isinstance(extra, dict) else ""
        if re.match(r"^\d+ZI", project_num.strip(), re.I):
            return False
    # Generic/mixed feeds and SEC explicit-biopharma acquisitions share one classifier; device
    # deals (including sparse or device-worded SEC filings) remain accepted.
    return classify_event(event)["focus"] != FOCUS_OFF_TOPIC


#: Events that are windowed by when we *discovered* them, not by the event's own date.
#: A recall initiated in January and disclosed to us today is today's intelligence (round 1285);
#: windowing it by `event_date` would drop it from the 30-day view on the day it arrived.
#: The other kinds keep `event_date` so an old NIH award discovered late is not queued.
DISCOVERY_WINDOW_KINDS = ("patent", "procurement_award", "safety_event", "regulatory_approval",
                          "acquisition", "licensing", "corporate_change", "product_launch")


def window_date_sql() -> str:
    """The one SQL expression both `candidates` and `statistics` window on.

    Before this helper the two disagreed: `candidates` windowed the discovery kinds by
    `first_detected_at` while `statistics` still read `COALESCE(event_date, first_detected_at)`
    for every kind. Measured on a fixture with a recall found 2026-12-18 whose event_date is
    2026-01-15: candidates returned the subject, `statistics` said `events: 0` in a 90-day
    window - the queue's own readout denied the population the queue was consuming.
    """
    kinds = ", ".join(f"'{kind}'" for kind in DISCOVERY_WINDOW_KINDS)
    return (f"CASE WHEN event_type IN ({kinds}) THEN COALESCE(first_detected_at, event_date)"
            " ELSE COALESCE(event_date, first_detected_at) END")


def _ro(path: str | Path) -> sqlite3.Connection:
    handle = sqlite3.connect(f"file:{path}?mode=ro", uri=True, timeout=30)
    handle.row_factory = sqlite3.Row
    return handle


def _submission_in(text: str | None) -> str | None:
    if not text:
        return None
    match = _SUBMISSION.search(text)
    return match.group(1) if match else None


def subject_of(event: dict[str, Any]) -> str | None:
    """Find the submission number an event is about, in the order the source is most likely to be right.

    1. an entity whose `identifier` or `name` is a submission number (the extractor resolved it deliberately);
    2. the title (FDA writes the number in it);
    3. the evidence quotes (the raw line the event was mined from).
    """
    for entity in _json_list(event.get("entities_json")):
        found = _submission_in(str(entity.get("identifier") or "")) or _submission_in(str(entity.get("name") or ""))
        if found:
            return found
    found = _submission_in(event.get("title") or "")
    if found:
        return found
    for item in _json_list(event.get("evidence_json")):
        found = _submission_in(str(item.get("quote") or ""))
        if found:
            return found
    return None


def _json_list(text: Any) -> list[dict[str, Any]]:
    if not text:
        return []
    try:
        value = json.loads(text) if isinstance(text, str) else text
    except (TypeError, ValueError):
        return []
    return [item for item in value if isinstance(item, dict)] if isinstance(value, list) else []


def _canonical_accessions(connection: sqlite3.Connection) -> dict[tuple[str, str], str]:
    """The one row research will take per `(source_id, accession)`: the earliest detected.

    SEC 8-K re-extraction can emit a second event row for the same accession (measured 2026-12-17:
    Zimmer Biomet and ClearPoint Neuro each had 2 rows). The discovery ledger keeps both rows - that is
    not changed here - but `candidates()` researches only the earliest, so the audit readout has to
    count the same population or the queue and its numbers disagree by exactly those rows.
    """
    best: dict[tuple[str, str], tuple[tuple[str, str], str]] = {}
    for row in connection.execute(
            "SELECT event_id, source_id, first_detected_at, extra_json FROM intel_event"
            " WHERE json_extract(extra_json, '$.accession') IS NOT NULL"):
        try:
            accession = str(json.loads(row["extra_json"] or "{}").get("accession") or "").strip()
        except (TypeError, ValueError):
            accession = ""
        if not accession:
            continue
        key = (str(row["source_id"] or ""), accession)
        rank = (str(row["first_detected_at"] or ""), str(row["event_id"] or ""))
        current = best.get(key)
        if current is None or rank < current[0]:
            best[key] = (rank, str(row["event_id"] or ""))
    return {key: value[1] for key, value in best.items()}



def candidates(radar_db: str | Path, *, limit: int = 50, since_days: int = 30,
               kinds: Iterable[str] | None = None,
               exclude_subjects: Iterable[str] | None = None,
               include_strategic: bool = False) -> list[dict[str, Any]]:
    """Research candidates, highest-priority first, one per (kind, subject).

    By default only events naming a K/P submission number become candidates. With
    ``include_strategic=True``, acquisition / licensing / product_launch / safety_event events
    without a submission number become event_research candidates keyed by their event_id (their 70%
    share of the ledger had zero research tasks before this option existed).
    """
    wanted = tuple(kinds) if kinds else tuple(EVENT_KIND_PRIORITY)
    excluded = {str(item) for item in (exclude_subjects or ())}
    placeholders = ",".join("?" * len(wanted))
    # Round 763 (EVOLUTION-002 R63). **过滤不能跟在 LIMIT 后面。** 旧写法先取 `limit*6` 行（按 importance 排序），
    # 再在 Python 里丢掉「标题里没有申报号」的行。于是**扩大窗口反而可能减少候选**：实测 2026-12-11，
    # `days=30` 取 20 条、`days=90` 取 **0** 条——90 天的前 120 行被高 importance 的专利/采购事件占满，
    # 它们全都没有申报号。这正是 L3 队列空掉三十轮的机制：不是没有设备，是**头部被没有申报号的条目堵死**。
    # 改成翻页扫描到收满 `limit` 条或扫完为止：窗口变大只会让候选变多，不可能变少。
    connection = _ro(radar_db)
    seen: set[tuple[str, str]] = set()
    out: list[dict[str, Any]] = []
    page = max(int(limit) * 6, 200)
    offset = 0
    canonical_accession: dict[tuple[str, str], str] = {}
    try:
        event_columns = {str(col[1]) for col in connection.execute("PRAGMA table_info(intel_event)")}
        has_extra = "extra_json" in event_columns
        if include_strategic and has_extra:
            # one row per (source_id, accession): the earliest, see `_canonical_accessions`
            canonical_accession = _canonical_accessions(connection)
        while len(out) < limit:
            rows = connection.execute(
                f"SELECT event_id, event_type, title, summary, event_date, first_detected_at,"
                f" importance, confidence, entities_json, evidence_json, source_id"
                + (", extra_json" if has_extra else ", NULL AS extra_json")
                + f" FROM intel_event WHERE event_type IN ({placeholders})"
                + f" AND julianday('now') - julianday({window_date_sql()}) <= ?"
                + " ORDER BY importance DESC, first_detected_at DESC LIMIT ? OFFSET ?",
                (*wanted, float(since_days), page, offset)).fetchall()
            if not rows:
                break
            offset += len(rows)
            for row in rows:
                event = dict(row)
                task_kind = "device_research"
                subject = subject_of(event)
                if not subject:
                    if (include_strategic and event["event_type"] in STRATEGIC_EVENT_KINDS
                            and is_medtech_strategic_event(event)):
                        subject = str(event["event_id"] or "")
                        task_kind = "event_research"
                        try:
                            accession = str(json.loads(event.get("extra_json") or "{}").get("accession") or "").strip()
                        except (TypeError, ValueError):
                            accession = ""
                        if accession:
                            canonical = canonical_accession.get((str(event["source_id"] or ""), accession))
                            if canonical and canonical != subject:
                                continue
                    if not subject:
                        continue
                if subject in excluded:
                    continue
                key = (event["event_type"], subject)
                if key in seen:
                    continue
                seen.add(key)
                out.append({"event_id": event["event_id"], "event_type": event["event_type"],
                            "subject": subject, "title": event["title"],
                            "event_date": event["event_date"], "source_id": event["source_id"],
                            "importance": event["importance"], "kind": task_kind,
                            "priority": EVENT_KIND_PRIORITY.get(event["event_type"], 100)})
                if len(out) >= limit:
                    return out
            if len(rows) < page:
                break
    finally:
        connection.close()
    return out


def statistics(radar_db: str | Path, *, since_days: int = 30) -> dict[str, Any]:
    """How much of the event stream is research-addressable at all.

    **Two paths, not one.** `with_subject / total` used to be described here as the number that bounds L3 -
    but `research-enqueue` runs with `include_strategic=True` (the default enqueue path since event-keyed
    research), so it also consumes *no-submission* events: an acquisition, recall, approval, licensing,
    procurement, patent, corporate change or product launch that passes `is_medtech_strategic_event` becomes an
    `event_research` task keyed by its `event_id`. Measured on the PROMETHEUS fixture (procurement award
    discovered 2026-12-17 with no K/P number): `candidates(include_strategic=True)` returned the subject while
    this readout said `with_subject: 0` - i.e. the audit said nothing was researchable on the very fixture the
    queue was draining.

    So the readout now reports both: `with_subject` (device_research) and `strategic` (event_research), and
    `researchable_rate` is the sum - the honest bound. `addressable_rate` keeps its old meaning
    (`with_subject / total`) because existing readers and tests quote it as the submission-number share.

    **Same population, not just the same gate.** `candidates(include_strategic=True)` researches only the
    earliest row per `(source_id, accession)` (`_canonical_accessions`), because SEC 8-K re-extraction can
    emit a second row for the same filing. A `strategic` count that included the duplicate row would claim
    research work the queue will never take, so those rows are counted in `duplicate_accession` instead.

    **The breakdowns are per path.** `by_kind` counts the submission-number path only; the no-submission rows
    that clear the strategic gate are counted in `strategic_by_kind`. `by_kind` alone used to be printed
    unlabelled under the combined total, where a reader takes it for the whole researchable population and
    finds the kinds missing for the exact rows `event_research` is draining. `by_kind` keeps its old meaning.
    """
    connection = _ro(radar_db)
    try:
        columns = {str(col[1]) for col in connection.execute("PRAGMA table_info(intel_event)")}

        def _col(name: str) -> str:
            return name if name in columns else f"NULL AS {name}"

        canonical_accession = _canonical_accessions(connection) if "extra_json" in columns else {}

        rows = connection.execute(
            f"SELECT event_id, event_type, title, {_col('summary')}, {_col('importance')},"
            f" {_col('source_id')}, entities_json, evidence_json, {_col('extra_json')}"
            " FROM intel_event"
            f" WHERE julianday('now') - julianday({window_date_sql()}) <= ?",
            (float(since_days),)).fetchall()
    finally:
        connection.close()
    total = len(rows)
    by_kind: dict[str, int] = {}
    strategic_by_kind: dict[str, int] = {}
    with_subject = 0
    strategic = 0
    duplicate_accession = 0
    subjects: set[str] = set()
    for row in rows:
        event = dict(row)
        subject = subject_of(event)
        if subject:
            with_subject += 1
            subjects.add(subject)
            by_kind[event["event_type"]] = by_kind.get(event["event_type"], 0) + 1
        elif (event["event_type"] in STRATEGIC_EVENT_KINDS
              and is_medtech_strategic_event(event)):
            # the same gate `candidates(include_strategic=True)` applies: a strategic event with no
            # submission number becomes an event_research task, so it is researchable too...
            try:
                accession = str(json.loads(event.get("extra_json") or "{}").get("accession") or "").strip()
            except (TypeError, ValueError):
                accession = ""
            canonical = canonical_accession.get(
                (str(event.get("source_id") or ""), accession)) if accession else None
            if canonical and canonical != str(event["event_id"]):
                # ...unless it is a second extraction of a filing already keyed by another row
                duplicate_accession += 1
                continue
            strategic += 1
            strategic_by_kind[event["event_type"]] = (
                strategic_by_kind.get(event["event_type"], 0) + 1)
    researchable = with_subject + strategic
    return {"events": total, "with_subject": with_subject, "subjects": len(subjects),
            "strategic": strategic, "duplicate_accession": duplicate_accession,
            "no_subject": total - researchable,
            "by_kind": by_kind,
            "strategic_by_kind": strategic_by_kind,
            "addressable_rate": round(with_subject / total, 4) if total else 0.0,
            "researchable_rate": round(researchable / total, 4) if total else 0.0,
            "window_days": since_days}
