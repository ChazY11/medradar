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


def cooldown(reference: Any, *, hours: float = 12.0) -> dict[str, dict[str, Any]]:
    """Companies whose last attempt failed recently, and when each becomes eligible again.

    Round 54. Derived from `patent_fetch_attempt` rather than a new table: that table already records every attempt with
    its time and HTTP status, and a second store of the same fact is a second thing that can drift. Measured 2026-11-30:
    the same four names were tried at 02:30 and again at 14:09, eight wasted requests, the same 503 each time.

    One implementation, used by the fetcher (to skip) and by the page (to say what is skipped).
    """
    from datetime import datetime, timedelta, timezone

    if hours <= 0:
        return {}
    now = datetime.now(timezone.utc)
    cutoff = now - timedelta(hours=hours)
    out: dict[str, dict[str, Any]] = {}
    try:
        rows = reference.conn.execute(
            "SELECT assignee, at, ok, http_status FROM patent_fetch_attempt ORDER BY at DESC").fetchall()
    except Exception:  # noqa: BLE001 - no table means no cooldown, never a failed read
        return {}
    for assignee, at, ok, status in rows:
        key = _norm(str(assignee or ""))
        if not key or key in out:
            continue                      # only the newest attempt per company decides
        try:
            when = datetime.fromisoformat(str(at).replace("Z", "+00:00"))
        except ValueError:
            continue
        if when.tzinfo is None:
            when = when.replace(tzinfo=timezone.utc)
        if int(ok or 0):
            out[key] = {"cooling": False}
            continue
        retry = when + timedelta(hours=hours)
        out[key] = {"cooling": retry > now,
                    "retry_at": retry.isoformat(timespec="minutes"),
                    "last_failure_at": when.isoformat(timespec="seconds"),
                    "http_status": int(status or 0)}
    return {key: value for key, value in out.items() if value.get("cooling")}


def cooldown_names(reference: Any, *, hours: float = 12.0) -> set[str]:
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
