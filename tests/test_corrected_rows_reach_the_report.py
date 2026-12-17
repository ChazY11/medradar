"""The clock correction was collected but never reached the report.

Round 303 added read-time correction for rows written before the parser learned `SOURCE_TZ`,
but `measure()` returned a dict without `"corrected"`, so `main()`'s
「已按源声明时区纠正 N 条旧行」 block (which only runs `if report.get("corrected")`) was dead
code and `--json` never showed which rows were corrected.

The existing tests for this feature only asserted that the strings `corrected_rows` and
`已按源声明时区纠正` exist in the source file - both were present while the data was silently
dropped, which is why this behavioural test builds a real ledger and reads the return value.
"""

from __future__ import annotations

import io
import json
import sqlite3
from contextlib import redirect_stdout

from tools.ops.discovery_latency import main, measure

_SCHEMA = """
CREATE TABLE intel_event (
    event_id TEXT PRIMARY KEY,
    source_id TEXT,
    source_published_at TEXT,
    event_date TEXT,
    first_detected_at TEXT,
    discovery_phase TEXT,
    title TEXT
)
"""


def _ledger(tmp_path, rows: list[tuple[str, str, str, str, str, str, str]]) -> str:
    db = str(tmp_path / "radar.db")
    connection = sqlite3.connect(db)
    connection.execute(_SCHEMA)
    connection.executemany("INSERT INTO intel_event VALUES (?,?,?,?,?,?,?)", rows)
    connection.commit()
    connection.close()
    return db


# hkex_news publishes in UTC+8 without saying so: a naive 22:52 published time parsed against a
# 15:19 UTC detection reads as -7.55h, the exact value measured in round 303.
_HKEX = ("ev_hkex", "hkex_news", "2026-12-07T22:52:00", "2026-12-07",
         "2026-12-07T15:19:00", "live", "HKEX announcement")


def test_a_negative_explained_by_the_offset_is_corrected_and_counted(tmp_path):
    report = measure(_ledger(tmp_path, [_HKEX]))
    assert len(report["corrected"]) == 1
    row = report["corrected"][0]
    assert row["event_id"] == "ev_hkex"
    assert row["raw_hours"] < 0
    assert row["corrected_hours"] >= 0
    assert row["offset_hours"] == 8
    # The corrected row is no longer a clock disagreement, and the live median is positive.
    assert report["negative"] == []
    assert report["live"]["median_hours"] == row["corrected_hours"]


def test_a_negative_the_offset_cannot_explain_stays_unexplained(tmp_path):
    unexplained = ("ev_bad", "hkex_news", "2026-12-10T12:00:00", "2026-12-10",
                   "2026-12-09T16:00:00", "live", "20h off, not 8")
    report = measure(_ledger(tmp_path, [_HKEX, unexplained]))
    assert [row["event_id"] for row in report["corrected"]] == ["ev_hkex"]
    assert [row["event_id"] for row in report["negative"]] == ["ev_bad"]
    # The unexplained negative is excluded from the live statistic, not averaged into it.
    assert report["live"]["events"] == 1


def test_the_json_report_carries_the_corrected_rows(tmp_path):
    db = _ledger(tmp_path, [_HKEX])
    buffer = io.StringIO()
    with redirect_stdout(buffer):
        assert main(["--db", db, "--json"]) == 0
    payload = json.loads(buffer.getvalue())
    assert [row["event_id"] for row in payload["corrected"]] == ["ev_hkex"]


def test_the_text_report_prints_the_correction(tmp_path):
    db = _ledger(tmp_path, [_HKEX])
    buffer = io.StringIO()
    with redirect_stdout(buffer):
        assert main(["--db", db]) == 0
    out = buffer.getvalue()
    assert "已按源声明时区纠正 1 条旧行" in out
    assert "偏移 +8h" in out


def test_correcting_on_read_does_not_rewrite_the_ledger(tmp_path):
    db = _ledger(tmp_path, [_HKEX])
    measure(db)
    connection = sqlite3.connect(db)
    try:
        stored = connection.execute(
            "SELECT source_published_at FROM intel_event WHERE event_id = 'ev_hkex'").fetchone()[0]
    finally:
        connection.close()
    assert stored == "2026-12-07T22:52:00"
