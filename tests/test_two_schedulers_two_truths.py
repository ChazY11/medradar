"""R44: there are two schedulers, and R43 judged the wrong one.

R43 reported `openfda_recall` as UNDER-RUN 12x (declared 2 h, `sync_run` says 24 h). Checking the actual chain, the
events path runs on its own log - `events_scan.jsonl` - and for the timer-driven gaps its median is **2.0 h**,
exactly the declared cadence. The 24 h belongs to `sync_run`, which is the **ledger sync** path and does not feed
`intel_event` at all.

So the finding was true of one scheduler and false of the path that produces reader-visible output. That is the same
error class this repository keeps meeting - a number correct about the wrong subject - and it happened in a round
whose entire point was measuring the right clock.

Two consequences, both encoded here:

* `cadence_audit` reports **both** paths and names which one produces events, so a single "actual cadence" can no
  longer be quoted without saying which scheduler it describes.
* the correction is stated in the module docstring rather than quietly patched, because the next reader of
  `sync_run` will otherwise reach R43's conclusion again.
"""
from __future__ import annotations

import json
import sqlite3
from datetime import datetime, timezone
from pathlib import Path
from statistics import median

from tools.ops.cadence_audit import MIN_RUNS_TO_JUDGE, audit, events_path

NOW = datetime(2026, 12, 11, 3, 0, tzinfo=timezone.utc)


def _db(path: Path, *, source: str, declared: float | None, hours_ago: list[float]) -> str:
    connection = sqlite3.connect(path)
    connection.execute("CREATE TABLE source_state (source_id TEXT, cadence_hours REAL)")
    connection.execute("CREATE TABLE sync_run (source TEXT, started_at TEXT)")
    if declared is not None:
        connection.execute("INSERT INTO source_state VALUES (?,?)", (source, declared))
    for hours in hours_ago:
        connection.execute("INSERT INTO sync_run VALUES (?,?)",
                           (source, (NOW - __import__("datetime").timedelta(hours=hours)).isoformat()))
    connection.commit()
    connection.close()
    return str(path)


def _scan(path: Path, rows: list[tuple[str, float]]) -> str:
    """rows: (source_label, hours_ago)"""
    with path.open("w", encoding="utf-8") as handle:
        for label, hours in rows:
            at = NOW - __import__("datetime").timedelta(hours=hours)
            handle.write(json.dumps({"at": at.isoformat(), "source": label, "ok": True}) + "\n")
    return str(path)


def test_the_events_path_reads_its_own_log(tmp_path: Path):
    scan = _scan(tmp_path / "events_scan.jsonl", [("openfda", 6.0), ("openfda", 4.0), ("openfda", 2.0)])
    data = events_path(scan)
    assert data["available"] is True
    assert data["sources"]["openfda"]["runs"] == 3
    assert data["sources"]["openfda"]["median_hours"] == 2.0


def test_sub_sources_inherit_the_umbrella_chain_cadence(tmp_path: Path):
    """`openfda_recall` has no umbrella of its own: it rides the `openfda` chain, three sub-rows per run."""
    scan = _scan(tmp_path / "events_scan.jsonl",
                 [("openfda", 4.0), ("openfda_recall", 3.99), ("openfda", 2.0), ("openfda_recall", 1.99)])
    data = events_path(scan)
    assert data["sources"]["openfda"]["median_hours"] == 2.0
    assert data["umbrella"]["openfda_recall"] == "openfda"


def test_both_paths_are_reported_side_by_side(tmp_path: Path):
    db = _db(tmp_path / "radar.db", source="openfda_recall", declared=2.0, hours_ago=[48.0, 24.0, 0.0])
    scan = _scan(tmp_path / "events_scan.jsonl", [("openfda", h) for h in (6.0, 4.0, 2.0, 0.0)])
    report = audit(db, events_scan=scan)
    row = next(item for item in report["rows"] if item["source"] == "openfda_recall")
    assert row["actual_hours"] == 24.0, "the ledger path is still what sync_run says"
    assert row["events_path_hours"] == 2.0, "the events path is the one that produces intel_event"
    assert row["verdict"] == "OK", "the verdict follows the path that feeds the reader"
    assert row["ledger_verdict"] == "UNDER-RUN"


def test_a_missing_scan_log_is_unavailable_not_ok(tmp_path: Path):
    data = events_path(tmp_path / "nope.jsonl")
    assert data["available"] is False
    assert data["sources"] == {}


def test_the_sample_floor_applies_to_both_paths(tmp_path: Path):
    db = _db(tmp_path / "radar.db", source="openfda_recall", declared=2.0, hours_ago=[48.0, 0.0])
    scan = _scan(tmp_path / "events_scan.jsonl", [("openfda", 2.0), ("openfda", 0.0)])
    row = next(item for item in audit(db, events_scan=scan)["rows"] if item["source"] == "openfda_recall")
    assert row["verdict"] == "UNKNOWN"
    assert MIN_RUNS_TO_JUDGE == 3
