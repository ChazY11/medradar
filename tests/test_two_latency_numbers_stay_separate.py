"""R41: two latency numbers, side by side, never averaged.

Round 750. R29 measured the radar's speed from the events table (disclosure -> an event exists): live median
1.04 h. R40 measured the ledger's ingestion lag from observations (disclosure -> the raw record is stored): median
611 h over 111 exact samples, after fixing a mislabelled precision field and a recency-truncated sample.

They are both true and they answer different questions. A reader experiences the first; the second says how well
the plumbing works. Averaging them, or showing one and calling it "the latency", hides whichever is inconvenient -
which is exactly what happened when the API reported `exact_samples: 2` as a distribution.

This module reads the ingestion side for the ops page. The page shows both, labelled, and says they are not
addable. A missing ledger prints a dash rather than a zero, for the same reason as R31: a confident zero is worse
than a blank.
"""
from __future__ import annotations

import sqlite3
from datetime import datetime, timedelta, timezone
from pathlib import Path

from medradar.radar.latency import ingestion


def _ledger(path: Path, rows: list[tuple[str, str, str]]) -> str:
    """rows: (published_at, published_at_precision, first_observed_at)"""
    db = path
    connection = sqlite3.connect(db)
    connection.execute("CREATE TABLE observation (source TEXT, published_at TEXT,"
                       " published_at_precision TEXT, first_observed_at TEXT, discovery_phase TEXT)")
    connection.executemany(
        "INSERT INTO observation VALUES ('s', ?, ?, ?, 'live')", rows)
    connection.commit()
    connection.close()
    return str(db)


def test_ingestion_uses_the_exact_shape_and_reports_the_sample_size(tmp_path: Path):
    db = _ledger(tmp_path / "radar.db", [
        ("2026-12-10T08:00:00+00:00", "date", "2026-12-10T10:00:00+00:00"),   # 2 h, has a time
        ("2026-12-10T08:00:00+00:00", "date", "2026-12-10T14:00:00+00:00"),   # 6 h, has a time
        ("2026-12-01", "date", "2026-12-10T10:00:00+00:00"),                  # day-only, excluded
    ])
    data = ingestion(db)
    assert data["available"] is True
    assert data["exact_samples"] == 2
    assert data["exact_median_hours"] == 4.0


def test_a_ledger_with_no_exact_timestamps_is_unavailable_not_zero(tmp_path: Path):
    db = _ledger(tmp_path / "radar.db", [("2026-12-01", "date", "2026-12-10T10:00:00+00:00")])
    data = ingestion(db)
    assert data["available"] is False
    assert data["exact_samples"] == 0


def test_a_missing_ledger_does_not_raise(tmp_path: Path):
    data = ingestion(str(tmp_path / "nope.db"))
    assert data["available"] is False
    assert "reason" in data


def test_the_radar_number_and_the_ingestion_number_are_separate_functions():
    """Two questions, two functions - so nobody can 'fix' one by averaging it with the other."""
    from medradar.radar import latency

    assert latency.summary.__name__ != latency.ingestion.__name__
    source = Path(latency.__file__).read_text(encoding="utf-8")
    assert "live_median_hours" in source, "the radar side still reports its own median"
    assert "exact_median_hours" in source or "exact_samples" in source, "the ingestion side reports its own"
