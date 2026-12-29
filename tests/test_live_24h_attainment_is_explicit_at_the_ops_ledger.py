"""The mandatory 95%-within-24h quality target must be visible on /ops.

Production read-only 2026-12-30 under the corrected snapshot-lane policy:
live280, within24h265 (94.64%), over24h15. The ledger previously exposed only
median and p90, so a reader could not see the threshold result without
recomputing every live sample. This locks the exact numerator, denominator,
percentage, inclusive24.0h boundary and target verdict.
"""
from __future__ import annotations

import sqlite3

from medradar.radar.latency import block, summary


def _ledger(path, rows):
    con = sqlite3.connect(path)
    con.execute("""CREATE TABLE intel_event(
        event_id TEXT PRIMARY KEY, source_id TEXT, source_published_at TEXT, event_date TEXT,
        first_detected_at TEXT, discovery_phase TEXT, title TEXT, extra_json TEXT)""")
    con.executemany("INSERT INTO intel_event VALUES (?,?,?,?,?,?,?,?)", rows)
    con.commit()
    con.close()
    return str(path)


def _row(event_id, source, published, detected, phase="live"):
    return (event_id, source, published, "2026-12-10", detected, phase, event_id, "{}")


def test_exactly_24h_counts_as_within_and_snapshot_lanes_stay_out_of_denominator(tmp_path):
    db = _ledger(tmp_path / "radar.db", [
        _row("r1", "openfda_recall", "2026-12-10T08:00:00+00:00", "2026-12-10T09:00:00+00:00"),
        _row("r24", "openfda_recall", "2026-12-10T08:00:00+00:00", "2026-12-11T08:00:00+00:00"),
        _row("r2401", "openfda_recall", "2026-12-10T08:00:00+00:00", "2026-12-11T08:00:36+00:00"),
        _row("b5", "bfarm_fsn", "2026-12-10T08:00:00+00:00", "2026-12-10T13:00:00+00:00"),
        _row("proc2", "usaspending_procurement", "2026-12-10T08:00:00+00:00", "2026-12-10T10:00:00+00:00"),
        _row("old", "openfda_recall", "2026-12-05T08:00:00+00:00", "2026-12-10T08:00:00+00:00", "backfill"),
    ])
    data = summary(db)
    assert data["live"] == 4 and data["backfill"] == 2
    assert data["live_within_24h"] == 3 and data["live_over_24h"] == 1
    assert data["live_within_24h_pct"] == 75.0
    assert data["live_24h_target_pct"] == 95.0 and data["live_24h_target_met"] is False
    rendered = block(db)
    assert "24h内 3/4（75.00%，未达95%目标）" in rendered


def test_target_met_is_explicit_when_attainment_reaches_95_percent(tmp_path):
    rows = [_row(f"r{i}", "openfda_recall", "2026-12-10T08:00:00+00:00", "2026-12-10T09:00:00+00:00") for i in range(19)]
    rows.append(_row("r_over", "openfda_recall", "2026-12-10T08:00:00+00:00", "2026-12-11T09:00:00+00:00"))
    db = _ledger(tmp_path / "radar.db", rows)
    data = summary(db)
    assert data["live"] == 20 and data["live_within_24h"] == 19
    assert data["live_within_24h_pct"] == 95.0 and data["live_24h_target_met"] is True
    assert "24h内 19/20（95.00%，达到95%目标）" in block(db)


def test_no_live_samples_says_unknown_not_zero(tmp_path):
    db = _ledger(tmp_path / "radar.db", [])
    data = summary(db)
    assert data["live"] == 0 and data["live_within_24h"] == 0
    assert data["live_within_24h_pct"] is None and data["live_24h_target_met"] is None
    assert "24h内 —（无live样本）" in block(db)


def test_date_only_publications_report_bounds_and_exact_timestamp_diagnostic(tmp_path):
    rows = [_row(f"exact{i}", "openfda_recall", "2026-12-10T08:00:00+00:00", "2026-12-10T09:00:00+00:00") for i in range(18)]
    rows.append(_row("exact_over", "openfda_recall", "2026-12-10T08:00:00+00:00", "2026-12-11T09:00:00+00:00"))
    # Date-only source time: midnight convention yields34h; true time-of-day is unknown.
    rows.append(("date_only", "fda_device_alerts", "2026-12-10", "2026-12-10", "2026-12-11T10:00:00+00:00", "live", "date only", "{}"))
    db = _ledger(tmp_path / "radar.db", rows)
    data = summary(db)
    assert data["live"] == 20 and data["live_within_24h"] == 18 and data["live_over_24h"] == 2
    assert data["live_24h_target_met"] is False, "conservative gate stays failed"
    assert data["live_exact_time_rows"] == 19 and data["live_exact_time_within_24h"] == 18
    assert data["live_exact_time_pct"] == 94.74
    assert data["live_date_only_rows"] == 1 and data["live_date_only_over_24h_conservative"] == 1
    assert data["live_within_24h_best_case"] == 19
    assert data["live_within_24h_pct_bounds"] == [90.0, 95.0]
    rendered = block(db)
    assert "精确时间戳 18/19（94.74%）" in rendered
    assert "仅日期 1 条（按UTC零点保守计1条>24h，日内时刻未知）" in rendered
