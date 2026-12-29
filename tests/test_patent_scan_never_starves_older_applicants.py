"""The scheduled patent scan must cover every eligible applicant row.

Measured on production 2026-12-30: reference_slim.db had 1,130 rows with
assignee_type='applicant' and a non-null patent_date, while radar.db held 413
patent events.  The scheduled `--limit 400` window contained only 378 of those
413 events; 35 older events (all with null evidence.published_at) were already
outside it.  Raising the evidence writer alone could therefore never repair
them.  `--limit` stays available as an explicit bounded sample, but omission
means the complete eligible set.
"""
from __future__ import annotations

import datetime as dt
import sqlite3
import subprocess
import sys
from pathlib import Path

from medradar.intelligence.events import patents_events

ROOT = Path(__file__).resolve().parents[1]


def _reference(path: Path, rows: int = 405) -> Path:
    db = path / "reference.sqlite"
    con = sqlite3.connect(db)
    con.executescript(
        """
        CREATE TABLE bulk_patent(patent_id TEXT, title TEXT, patent_date TEXT);
        CREATE TABLE bulk_patent_assignee(
            patent_id TEXT, organization TEXT, organization_norm TEXT, assignee_type TEXT
        );
        """
    )
    base = dt.date(2024, 1, 1)
    patents = []
    assignees = []
    for i in range(rows):
        patent_id = f"US{1000000 + i}B2"
        patents.append((patent_id, f"Steerable catheter {i}", (base + dt.timedelta(days=i)).isoformat()))
        assignees.append((patent_id, f"Applicant {i:03d} Inc.", f"APPLICANT {i:03d} INC", "applicant"))
        # Search-term matches are not owners and must never become events.
        assignees.append((patent_id, "Wrong Search Term Corp", "WRONG SEARCH TERM CORP", "query_matched"))
    con.executemany("INSERT INTO bulk_patent VALUES (?,?,?)", patents)
    con.executemany("INSERT INTO bulk_patent_assignee VALUES (?,?,?,?)", assignees)
    con.commit()
    con.close()
    return db


def test_default_collect_covers_rows_beyond_the_old_top_400_window(tmp_path):
    ref = _reference(tmp_path)
    events = patents_events.collect(ref)
    ids = {event.extra["patent_id"] for event in events}
    assert len(events) == 405
    assert len(ids) == 405
    assert "US1000000B2" in ids, "the oldest eligible applicant row must not be starved"
    assert all(event.evidence[0].published_at == event.source_published_at == event.event_date for event in events)
    assert all(event.extra["assignee_type"] == "applicant" for event in events)
    assert all("Wrong Search Term" not in event.title for event in events)


def test_an_explicit_limit_remains_a_deterministic_bounded_sample(tmp_path):
    ref = _reference(tmp_path)
    events = patents_events.collect(ref, limit=400)
    ids = {event.extra["patent_id"] for event in events}
    assert len(events) == 400
    assert "US1000000B2" not in ids, "the oldest row is outside the bounded newest-400 sample"
    assert "US1000404B2" in ids


def test_scan_cli_without_limit_scans_the_full_eligible_set(tmp_path):
    ref = _reference(tmp_path)
    proc = subprocess.run(
        [sys.executable, str(ROOT / "tools" / "ops" / "scan_patents.py"),
         "--reference-db", str(ref), "--dry"],
        cwd=ROOT, capture_output=True, text=True, encoding="utf-8", errors="replace", timeout=30,
    )
    assert proc.returncode == 0, proc.stderr
    assert "专利事件 405 条" in proc.stdout


def test_scheduled_lane_no_longer_passes_the_starving_limit():
    script = (ROOT / "deploy" / "intel" / "scan_events.sh").read_text(encoding="utf-8")
    calls = [line for line in script.splitlines() if "tools/ops/scan_patents.py" in line and not line.lstrip().startswith("#")]
    assert len(calls) == 1
    assert "--limit" not in calls[0]
    assert 'scan_patents.py --store "$DB"' in calls[0]
