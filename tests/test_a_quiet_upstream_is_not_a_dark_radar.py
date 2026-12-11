"""R47: a quiet upstream is not a dark radar.

R46 read `sec_edgar` as STALE-HEAD - head 59 h old, 192 filings, nothing verified in 48 h. Digging in: the scan runs
every two hours and reports `found=0`, and widening the window to 30 days shows the newest 8-K in the watchlist is
**2026-12-03**. Those eight companies had filed nothing for eight days. The scanner was never broken; the companies
were quiet.

So "stale head" has two causes that need opposite responses, and only one piece of evidence separates them: did this
source's own scan run recently and report zero?

    QUIET-UPSTREAM   head old, but the scan ran within hours and found nothing   -> report, do not flag
    STALE-HEAD       head old, and no such proof                                 -> nobody is looking

R36 established exactly this distinction for supply (`SILENT` vs `UPSTREAM-QUIET`). This round applies it to the
second metric that needed it, because otherwise a quiet publisher is reported as an incident every few days - and an
alarm that fires on normal behaviour stops being read.
"""
from __future__ import annotations

import json
import sqlite3
from datetime import datetime, timedelta, timezone
from pathlib import Path

from tools.ops.verification_coverage import coverage

NOW = datetime.now(timezone.utc)


def _db(path: Path, *, source: str, verified_hours_ago: float, events: int = 3) -> str:
    connection = sqlite3.connect(path)
    connection.execute("CREATE TABLE intel_event (event_id TEXT, source_id TEXT, source_published_at TEXT,"
                       " event_date TEXT, first_detected_at TEXT, last_verified_at TEXT)")
    stamp = (NOW - timedelta(hours=verified_hours_ago)).isoformat()
    for index in range(events):
        connection.execute("INSERT INTO intel_event VALUES (?,?,?,?,?,?)",
                           (f"e{index}", source, "2026-12-01", "2026-12-01", stamp, stamp))
    connection.commit()
    connection.close()
    return str(path)


def _scan(path: Path, rows: list[dict]) -> str:
    with path.open("w", encoding="utf-8") as handle:
        for row in rows:
            handle.write(json.dumps(row, ensure_ascii=False) + "\n")
    return str(path)


def _row(report: dict, source: str) -> dict:
    return next(item for item in report["rows"] if item["source"] == source)


def test_an_old_head_with_a_recent_empty_scan_is_quiet_not_stale(tmp_path: Path):
    db = _db(tmp_path / "r.db", source="sec_edgar", verified_hours_ago=59)
    scan = _scan(tmp_path / "events_scan.jsonl", [
        {"at": (NOW - timedelta(hours=1)).isoformat(), "source": "sec_edgar", "ok": True, "found": 0}])
    report = coverage(db, events_scan=scan)
    assert _row(report, "sec_edgar")["verdict"] == "QUIET-UPSTREAM"
    assert report["quiet_upstream"] == ["sec_edgar"]
    assert report["stale_head"] == []


def test_an_old_head_with_no_scan_evidence_is_still_stale(tmp_path: Path):
    db = _db(tmp_path / "r.db", source="sec_edgar", verified_hours_ago=59)
    report = coverage(db, events_scan=str(tmp_path / "missing.jsonl"))
    assert _row(report, "sec_edgar")["verdict"] == "STALE-HEAD"


def test_a_scan_that_found_something_does_not_explain_an_old_head(tmp_path: Path):
    """If the scan is finding filings but the head never moves, the problem is on our side."""
    db = _db(tmp_path / "r.db", source="sec_edgar", verified_hours_ago=59)
    scan = _scan(tmp_path / "events_scan.jsonl", [
        {"at": (NOW - timedelta(hours=1)).isoformat(), "source": "sec_edgar", "ok": True, "found": 3}])
    assert _row(coverage(db, events_scan=scan), "sec_edgar")["verdict"] == "STALE-HEAD"


def test_a_stale_scan_row_is_not_proof_of_watching(tmp_path: Path):
    """A scan that last ran 30 hours ago cannot explain a 59-hour-old head: nobody has looked since."""
    db = _db(tmp_path / "r.db", source="sec_edgar", verified_hours_ago=59)
    scan = _scan(tmp_path / "events_scan.jsonl", [
        {"at": (NOW - timedelta(hours=30)).isoformat(), "source": "sec_edgar", "ok": True, "found": 0}])
    assert _row(coverage(db, events_scan=scan), "sec_edgar")["verdict"] == "STALE-HEAD"


def test_a_fresh_head_stays_ok_regardless_of_scans(tmp_path: Path):
    db = _db(tmp_path / "r.db", source="pubmed", verified_hours_ago=1)
    report = coverage(db, events_scan=str(tmp_path / "missing.jsonl"))
    assert _row(report, "pubmed")["verdict"] == "OK"
