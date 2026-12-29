"""A later FPDS record revision is not a clock bug and still cannot create negative speed."""
from __future__ import annotations

import json
import sqlite3
from pathlib import Path

from medradar.radar.latency import block, summary
from tools.ops.discovery_latency import measure


def _ledger(path: Path, rows: list[tuple]) -> str:
    con = sqlite3.connect(path)
    con.execute("""CREATE TABLE intel_event(
        event_id TEXT PRIMARY KEY, source_id TEXT, source_published_at TEXT, event_date TEXT,
        first_detected_at TEXT, discovery_phase TEXT, title TEXT, extra_json TEXT)""")
    con.executemany("INSERT INTO intel_event VALUES (?,?,?,?,?,?,?,?)", rows)
    con.commit()
    con.close()
    return str(path)


def _fixture(path: Path) -> str:
    basis = json.dumps({"latency_basis": "lower_bound_from_fpds_last_modified"})
    return _ledger(path, [
        # Later record revision after our first capture: negative vs current FPDS last_modified, but not a clock bug.
        ("p_revised", "usaspending_procurement", "2026-12-21T14:12:41+00:00", "2026-12-09",
         "2026-12-13T01:26:19+00:00", "live", "revised procurement", basis),
        # Same shape without the explicit FPDS lower-bound basis remains an unexplained clock disagreement.
        ("p_unexplained", "usaspending_procurement", "2026-12-21T14:12:41+00:00", "2026-12-09",
         "2026-12-13T01:26:19+00:00", "live", "unexplained procurement", "{}"),
        ("r_positive", "openfda_recall", "2026-12-10T08:00:00+00:00", "2026-12-10",
         "2026-12-10T10:00:00+00:00", "live", "two hour recall", "{}"),
        ("p_positive", "usaspending_procurement", "2026-12-10T08:00:00+00:00", "2026-12-01",
         "2026-12-10T10:00:00+00:00", "live", "two hour procurement", basis),
    ])


def test_later_fpds_modification_is_separate_from_clock_disagreements_and_excluded_from_speed(tmp_path: Path):
    db = _fixture(tmp_path / "radar.db")
    data = summary(db)
    # Only the 2h recall is a live disclosure. Both procurement rows are
    # current-snapshot backfill, even when their computed latency is positive.
    assert data["live"] == 1 and data["live_median_hours"] == 2.0
    assert data["backfill"] == 1
    assert data["clock_disagreements"] == 1
    assert data["corrected_rows"] == 0
    special = data["source_timestamps_after_detection"]
    assert data["source_timestamps_after_detection_rows"] == 1 and len(special) == 1
    assert special[0]["source"] == "usaspending_procurement" and special[0]["raw_hours"] < 0
    rendered = block(db)
    assert "来源记录修改时间晚于首次观测" in rendered
    assert "FPDS last_modified" in rendered and "不是时钟故障" in rendered
    assert "1 条时钟不一致" in rendered


def test_cli_instrument_uses_the_same_classification(tmp_path: Path):
    db = _fixture(tmp_path / "radar.db")
    report = measure(db)
    assert report["live"]["events"] == 1 and report["live"]["median_hours"] == 2.0
    assert report["backfill"]["events"] == 1, "positive procurement stays in backfill; negative lower-bound row is excluded from speed"
    assert [item["event_id"] for item in report["negative"]] == ["p_unexplained"]
    special = report["source_timestamps_after_detection"]
    assert [item["event_id"] for item in special] == ["p_revised"]
    assert special[0]["hours"] < 0 and special[0]["basis"] == "lower_bound_from_fpds_last_modified"
