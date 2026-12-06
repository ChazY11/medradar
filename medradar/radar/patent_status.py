"""Whether patent collection is working, in the same vocabulary as everything else here.

The problem this exists for
---------------------------
Measured on the live deployment: every nightly patent batch returned
`TransientHttpError: 503 Service Unavailable` for all eight companies, for at least a week. Nothing
recorded that. `/sources` went on printing "专利只覆盖了 92 个受让人" as though the number were simply
behind, and the only trace of the block was a journal line.

A coverage number that cannot move because its source refuses us is a different fact from a coverage
number that is behind because nobody has run the job. This module records the attempt, so the page can
say which one it is.
"""

from __future__ import annotations

from medradar.radar.patents_bulk import _norm

from typing import Any

STATUS_SCHEMA = """
CREATE TABLE IF NOT EXISTS patent_fetch_state (
    id            INTEGER PRIMARY KEY CHECK (id = 1),
    attempted_at  TEXT NOT NULL,
    attempted     INTEGER NOT NULL DEFAULT 0,
    failed        INTEGER NOT NULL DEFAULT 0,
    detail        TEXT
);
"""


#: How long to leave a company alone after N consecutive refusals.
#: Measured 2026-11-30: a 503 burst cleared in about 25 minutes (26 requests succeeded, then refused; re-tested 25 min later
#: and it was still shut, ~11 h later it was open again), so a fixed 12-hour window punished a company for a five-minute
#: storm. The schedule starts short and lengthens only when the same name keeps failing.
BACKOFF_SCHEDULE = ((1, 0.5), (2, 2.0))     # (consecutive failures, hours); 3+ falls back to BACKOFF_MAX_HOURS
BACKOFF_MAX_HOURS = 12.0


def backoff_hours(streak: int) -> float:
    """Hours to wait after `streak` consecutive refusals."""
    for limit, hours in BACKOFF_SCHEDULE:
        if streak <= limit:
            return hours
    return BACKOFF_MAX_HOURS


def cooldown(reference: Any, *, hours: float | None = None) -> dict[str, dict[str, Any]]:
    """Companies to leave alone right now, with when each becomes eligible and why.

    Round 54 derived this from `patent_fetch_attempt` so there is one record of an attempt, not two. Round 55 replaced the
    fixed window with a backoff ladder: the first refusal costs 30 minutes, a second 2 hours, a third 12 - because the
    measured outage was 25 minutes, not half a day.

    `hours` overrides the whole ladder (0 disables it), which keeps "try everything once" reachable on purpose.
    """
    from datetime import datetime, timedelta, timezone

    now = datetime.now(timezone.utc)
    out: dict[str, dict[str, Any]] = {}
    try:
        rows = reference.conn.execute(
            "SELECT assignee, at, ok, http_status FROM patent_fetch_attempt ORDER BY at DESC").fetchall()
    except Exception:  # noqa: BLE001 - no table means no cooldown, never a failed read
        return {}
    # Group first, decide second: the first version decided per row and short-circuited on the first one, so every
    # company looked like a single failure and the ladder never left its bottom rung (caught by the ladder test).
    grouped: dict[str, list[tuple[Any, Any, Any]]] = {}
    for assignee, at, ok, status in rows:
        key = _norm(str(assignee or ""))
        if key:
            grouped.setdefault(key, []).append((at, ok, status))
    for key, attempts in grouped.items():
        at, ok, status = attempts[0]                 # newest first
        try:
            when = datetime.fromisoformat(str(at).replace("Z", "+00:00"))
        except ValueError:
            continue
        if when.tzinfo is None:
            when = when.replace(tzinfo=timezone.utc)
        if int(ok or 0):
            out[key] = {"cooling": False}
            continue
        # Count consecutive refusals from the newest backwards - a company that failed, succeeded, then failed is on the
        # first rung again, because the success reset the evidence.
        streak = 0
        for _at, _ok, _status in attempts:
            if int(_ok or 0):
                break
            streak += 1
        wait = float(hours) if hours is not None else backoff_hours(streak)
        if wait <= 0:
            out[key] = {"cooling": False}
            continue
        retry = when + timedelta(hours=wait)
        out[key] = {"cooling": retry > now, "retry_at": retry.isoformat(timespec="minutes"),
                    "last_failure_at": when.isoformat(timespec="seconds"),
                    "http_status": int(status or 0), "streak": streak, "wait_hours": wait}
    return {key: value for key, value in out.items() if value.get("cooling")}


def cooldown_names(reference: Any, *, hours: float | None = None) -> set[str]:
    """The same rule as `cooldown`, as a set. The signature default must match, or one caller silently overrides the
    ladder while the other uses it (this bit immediately: `hours=12.0` here made an expired failure look cooling)."""
    return set(cooldown(reference, hours=hours))


def ensure_table(reference) -> None:
    reference.conn.executescript(STATUS_SCHEMA)


def record_attempt(reference, *, attempted: int, failed: int, detail: str = "",
                   at: str | None = None) -> None:
    """Remember that a batch was tried, and how much of it the source refused."""
    from .records import utc_now_iso

    ensure_table(reference)
    reference.conn.execute(
        "INSERT OR REPLACE INTO patent_fetch_state (id, attempted_at, attempted, failed, detail)"
        " VALUES (1, ?, ?, ?, ?)",
        (at or utc_now_iso(), int(attempted), int(failed), (detail or "")[:300]))
    reference.conn.commit()


def read(reference) -> dict[str, Any]:
    """The last attempt, or an empty answer for a store that has never tried."""
    try:
        row = reference.conn.execute(
            "SELECT attempted_at, attempted, failed, detail FROM patent_fetch_state").fetchone()
    except Exception:  # noqa: BLE001 - no table yet is an answer
        return {"available": False}
    if not row:
        return {"available": False}
    attempted, failed = int(row[1] or 0), int(row[2] or 0)
    return {
        "available": True,
        "attempted_at": row[0],
        "attempted": attempted,
        "failed": failed,
        # "Refused" means the source answered and said no - a 503 block - as opposed to a partial
        # batch where some companies came back and some did not.
        "refused": bool(attempted) and failed >= attempted,
        "detail": row[3] or "",
    }


__all__ = ["ensure_table", "read", "record_attempt"]

#: Per-company attempts. The batch table above answers "did the batch run"; this answers "which names did the source
#: refuse, when, and with what answer" - the difference between "2 家被拒" and a reader being able to see that the same
#: two companies have been refused every night for a week.
ATTEMPT_SCHEMA = """
CREATE TABLE IF NOT EXISTS patent_fetch_attempt (
    at           TEXT NOT NULL,
    assignee     TEXT NOT NULL,
    source       TEXT NOT NULL DEFAULT 'google_patents',
    ok           INTEGER NOT NULL DEFAULT 0,
    http_status  INTEGER NOT NULL DEFAULT 0,
    reason       TEXT NOT NULL DEFAULT '',
    PRIMARY KEY (at, assignee)
);
"""


def ensure_attempt_table(reference) -> None:
    reference.conn.executescript(ATTEMPT_SCHEMA)


#: What the source said existed for each search name, beside what we hold.
#:
#: Round 71 of the deployed line, ported here in audit round 3/20. A fetch run reports 「Boston Scientific:
#: total_reported 125,037」 and **the number was being dropped** - patent_fetch_attempt.reason is empty on
#: success, so nothing recorded it. The site could therefore never say 「we hold 52 of 125,037」, which is the most
#: important thing to say about a 0.04% sample.
#:
#: **Measured 2026-12-05, before this port**: the group pages read patent_query_total and nothing in this
#: repository wrote it - the table held **2 rows, both Boston Scientific**, from the deployed release. So six of
#: the ten group pages showed a fetch-progress column that could never fill. The reader had been ported; the writer
#: had not. That is the 「谁跑它、从哪儿跑」 question this programme keeps asking, answered wrong by omission.
_PATENT_TOTAL_SCHEMA = """
CREATE TABLE IF NOT EXISTS patent_query_total (
    assignee TEXT PRIMARY KEY,
    reported INTEGER,
    fetched INTEGER,
    at TEXT
)
"""


def ensure_total_table(reference) -> None:
    reference.conn.execute(_PATENT_TOTAL_SCHEMA)


def record_total(reference, assignee: str, *, reported: int, fetched: int,
                 at: str | None = None) -> None:
    """Remember what the source reported for this search name. Never raises: a batch must not fail over
    bookkeeping."""
    from .records import utc_now_iso

    try:
        ensure_total_table(reference)
        reference.conn.execute(
            "INSERT OR REPLACE INTO patent_query_total (assignee, reported, fetched, at) VALUES (?,?,?,?)",
            (str(assignee)[:120], int(reported or 0), int(fetched or 0), at or utc_now_iso()))
        reference.conn.commit()
    except Exception:  # noqa: BLE001 - see the docstring
        pass


def totals(reference) -> dict[str, dict[str, int]]:
    """Read back the denominators, keyed by search name. Empty when the table has never been written."""
    try:
        rows = reference.conn.execute(
            "SELECT assignee, reported, fetched FROM patent_query_total").fetchall()
    except Exception:  # noqa: BLE001
        return {}
    return {str(name): {"reported": int(rep or 0), "fetched": int(fet or 0)}
            for name, rep, fet in rows}


def record_fetch(reference, assignee: str, *, ok: bool, source: str = "google_patents",
                 http_status: int = 0, reason: str = "", at: str | None = None) -> None:
    """One company, one attempt. Never raises: recording must not be able to fail a batch."""
    from .records import utc_now_iso

    stamp = at or utc_now_iso()
    try:
        ensure_attempt_table(reference)
        reference.conn.execute(
            "INSERT OR REPLACE INTO patent_fetch_attempt"
            " (at, assignee, source, ok, http_status, reason) VALUES (?,?,?,?,?,?)",
            (stamp, str(assignee)[:120], str(source)[:40], 1 if ok else 0,
             int(http_status or 0), str(reason)[:200]))
        reference.conn.commit()
    except Exception:  # noqa: BLE001 - see the docstring
        pass


def recent_failures(reference, *, limit: int = 5) -> list[dict[str, Any]]:
    """The most recent refusals, newest first. Empty list when the table does not exist yet."""
    try:
        rows = reference.conn.execute(
            "SELECT at, assignee, source, http_status, reason FROM patent_fetch_attempt"
            " WHERE ok = 0 ORDER BY at DESC LIMIT ?", (int(limit),)).fetchall()
    except Exception:  # noqa: BLE001 - absent table is a state, not a crash
        return []
    return [{"at": str(row[0]), "assignee": str(row[1]), "source": str(row[2]),
             "http_status": int(row[3] or 0), "reason": str(row[4] or "")} for row in rows]


def failure_counts(reference) -> dict[str, int]:
    """How many distinct companies failed at least once, and how many attempts failed in total."""
    try:
        row = reference.conn.execute(
            "SELECT COUNT(*), COUNT(DISTINCT assignee) FROM patent_fetch_attempt WHERE ok = 0").fetchone()
    except Exception:  # noqa: BLE001
        return {}
    if not row:
        return {}
    return {"failed_attempts": int(row[0] or 0), "failed_assignees": int(row[1] or 0)}

def daily_series(reference, *, days: int = 7) -> list[dict[str, Any]]:
    """Per-day attempt/failure counts, newest first.

    The nightly now probes a small batch every night, so "is the source still refusing us" becomes a series rather than
    one number. A row of days with 0/0 is not the same as a missing day: the first means the job ran and nothing was
    attempted, the second means nothing ran - and only the second is a problem.
    """
    try:
        rows = reference.conn.execute(
            "SELECT substr(at, 1, 10) AS day, COUNT(*), SUM(CASE WHEN ok = 0 THEN 1 ELSE 0 END),"
            " SUM(CASE WHEN ok = 1 THEN 1 ELSE 0 END) FROM patent_fetch_attempt"
            " GROUP BY day ORDER BY day DESC LIMIT ?", (int(days),)).fetchall()
    except Exception:  # noqa: BLE001 - absent table is a state, not a crash
        return []
    return [{"day": str(row[0]), "attempts": int(row[1] or 0),
             "failed": int(row[2] or 0), "ok": int(row[3] or 0)} for row in rows]
